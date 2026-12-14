#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_soc_address_map.py
# Function : check a SoC address-map spec and export the address-map workbook
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check a SoC address-map spec and export the address-map workbook.

Actions:
  ready   report which optional engines (PyYAML, openpyxl) this machine has (read-only)
  init    write a starter spec (JSON or YAML) to fill in
  check   check a spec: overlap, alignment, reachability, address-cut reasons and support
  yaml    export a spec as a YAML review copy (or as JSON)
  build   export the workbook <prefix>_<project>_Address_Map_All_Views.xlsx
  verify  read a built workbook back and compare it with the spec

Spec input: .json (standard library) or .yaml / .yml (needs PyYAML; ask the user).
Workbook engine: --engine stdlib (default, zip of XML) or --engine openpyxl (needs openpyxl;
ask the user). Both engines write the same sheets and cells.

Exit codes: 0 success, 1 error (the message is the last line), 3 a prerequisite
is missing.

Standard library only by default. Text files are always read and written as UTF-8, because
the default encoding on Windows is the local code page.

Examples:
  vlsit_soc_address_map.py init DEMO2_address_map_spec.json --project DEMO2
  vlsit_soc_address_map.py check DEMO2_address_map_spec.json
  vlsit_soc_address_map.py yaml DEMO2_address_map_spec.json --out DEMO2_address_map_spec.yaml
  vlsit_soc_address_map.py build DEMO2_address_map_spec.json --out-dir . --engine stdlib
  vlsit_soc_address_map.py verify DEMO2_address_map_spec.json VLSIT_DEMO2_Address_Map_All_Views.xlsx
"""
import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

KiB, MiB, GiB = 1 << 10, 1 << 20, 1 << 30
METHODS = ('keep', 'slice', 'sub')
MTXT = {'keep': 'Keep full', 'slice': 'Cut MSB (slice)', 'sub': 'Subtract base'}
# protocol -> how the address cut is made (pulp-platform/axi: the xbars route, they never rewrite)
IMPL = {
    'AXI4': 'axi_modify_address at the xbar master port (mst_aw_addr_i / mst_ar_addr_i from the wrapper)',
    'AXI4-Lite': 'wrapper assignment of aw.addr / ar.addr (pulp has no AXI4-Lite modify-address module)',
    'APB': 'paddr slice (axi_to_apb: ApbAddrWidth = n; axi_lite_to_apb: slice in the wrapper)',
    'APB3': 'paddr slice in the APB bridge wrapper',
    'APB4': 'paddr slice (axi_to_apb: ApbAddrWidth = n; axi_lite_to_apb: slice in the wrapper)',
    'AHB-Lite': 'haddr slice in the bridge wrapper',
}
ACCESS_OK = re.compile(r'^(-|[RWX]{1,3}\*?)$')


# ------------------------------------------------------------------ helpers
def num(v, what):
    """Accept 0x1000_0000, 4096, '64 KiB', '1.5GiB'."""
    if isinstance(v, int):
        return v
    s = str(v).strip().replace('_', '')
    if s.lower().startswith('0x'):
        return int(s, 16)
    m = re.fullmatch(r'([0-9.]+)\s*(B|KiB|MiB|GiB|KB|MB|GB)?', s, re.I)
    if m:
        unit = (m.group(2) or 'B').lower()
        mult = {'b': 1, 'kib': KiB, 'kb': KiB, 'mib': MiB, 'mb': MiB, 'gib': GiB, 'gb': GiB}[unit]
        return int(float(m.group(1)) * mult)
    raise ValueError('%s: cannot read number %r' % (what, v))


def hx(v):
    s = '%08X' % v if v < 1 << 32 else '%09X' % v
    return '0x' + s[:-4] + '_' + s[-4:]


def size_txt(n):
    for unit, v in (('GiB', GiB), ('MiB', MiB), ('KiB', KiB)):
        if n >= v:
            return '%g %s' % (n / v, unit)
    return '%d B' % n


def napot(base, size):
    return size > 0 and size & (size - 1) == 0 and base % size == 0


def bits(n):
    return max(1, (n - 1).bit_length())


def load_spec(path):
    p = Path(path)
    if not p.is_file():
        print('ERROR: spec not found: %s' % p)
        sys.exit(1)
    text = p.read_text(encoding='utf-8')
    if p.suffix.lower() in ('.yaml', '.yml'):
        try:
            import yaml  # optional, only when the user chose YAML input
        except ImportError:
            print('NOT READY: PyYAML is not installed; ask the user to install it (pip install pyyaml) '
                  'or use the JSON spec')
            sys.exit(3)
        return yaml.safe_load(text)
    return json.loads(text)


def scalar(v):
    if v is None:
        return 'null'
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, (dict, list)):
        return '{}' if isinstance(v, dict) else '[]'
    return json.dumps(str(v), ensure_ascii=False)


def to_yaml(obj, ind=0):
    """Small YAML emitter for review copies (dicts, lists, scalars)."""
    pad = '  ' * ind
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(v, (dict, list)) and v:
                out.append('%s%s:' % (pad, k))
                out.append(to_yaml(v, ind + 1))
            else:
                out.append('%s%s: %s' % (pad, k, scalar(v)))
    elif isinstance(obj, list):
        for v in obj:
            if isinstance(v, dict) and v:
                first = True
                for k, w in v.items():
                    lead = pad + ('- ' if first else '  ')
                    first = False
                    if isinstance(w, (dict, list)) and w:
                        out.append('%s%s:' % (lead, k))
                        out.append(to_yaml(w, ind + 2))
                    else:
                        out.append('%s%s: %s' % (lead, k, scalar(w)))
            else:
                out.append('%s- %s' % (pad, scalar(v)))
    return '\n'.join(out)


# ------------------------------------------------------------------ model
class Model:
    def __init__(self, spec):
        self.spec = spec
        self.errors, self.warns = [], []
        self.project = spec.get('project', 'SOC')
        self.prefix = spec.get('prefix', 'VLSIT')
        self.aw = int(spec.get('addr_width', 32))
        self.full = 1 << self.aw
        self.masters = spec.get('masters', [])
        self.mkeys = [m['key'] for m in self.masters]
        self.buses = {}
        for b in spec.get('buses', []):
            d = dict(b)
            d.setdefault('parent', None)
            d.setdefault('method', 'keep')
            d.setdefault('note', '')
            d.setdefault('managers', '')
            d.setdefault('width', '')
            d.setdefault('cut_configurable', True)
            d['base'] = num(d.get('base', 0), d['name'])
            d['size'] = num(d.get('size', self.full), d['name'])
            d['rules'] = []
            if d['name'] in self.buses:
                self.errors.append('duplicate BUS %s' % d['name'])
            self.buses[d['name']] = d
        self.order = [b['name'] for b in spec.get('buses', [])]
        self.slaves = []
        self._resolve()

    def _off(self, bn):
        b = self.buses[bn]
        if b['parent'] is None:
            return 0
        return b['base'] if b['method'] in ('slice', 'sub') else self._off(b['parent'])

    def chain(self, bn):
        out = [bn]
        while self.buses[out[-1]]['parent']:
            out.append(self.buses[out[-1]]['parent'])
        return out[::-1]

    def _resolve(self):
        E = self.errors
        for n, b in self.buses.items():
            if b['method'] not in METHODS:
                E.append('%s: method must be one of %s' % (n, ', '.join(METHODS)))
            if b['parent']:
                if b['parent'] not in self.buses:
                    E.append('%s: parent %s is not a BUS' % (n, b['parent']))
                    continue
                self.buses[b['parent']]['rules'].append(
                    dict(sys=b['base'], size=b['size'], target=n, kind='bus', method=b['method'], note=b['note']))
        if E:
            return
        for n, b in self.buses.items():
            b['off'] = self._off(n)
        for lk in self.spec.get('links', []):
            if lk.get('bus') not in self.buses or lk.get('target') not in self.buses:
                E.append('link %s -> %s: unknown BUS' % (lk.get('bus'), lk.get('target')))
                continue
            self.buses[lk['bus']]['rules'].append(dict(sys=num(lk['base'], 'link'), size=num(lk['size'], 'link'),
                                                       target=lk['target'], kind='link', method='keep',
                                                       note=lk.get('note', '')))
        for n, b in self.buses.items():
            if b.get('default_to'):
                b['rules'].append(dict(sys=None, size=None, target=b['default_to'], kind='link', method='keep',
                                       note=b.get('default_note', 'Every other address leaves with the full address.')))
        local = [b for b in self.buses.values() if not b.get('system')]
        for s in self.spec.get('slaves', []):
            d = dict(s)
            d['base'] = num(s['base'], s['name'])
            d['size'] = num(s['size'], s['name'])
            d.setdefault('access', {})
            d.setdefault('note', '')
            self.slaves.append(d)
            ports = s.get('ports') or ([{'bus': s['bus']}] if s.get('bus') else None)
            if ports is None:
                c = [b for b in local if b['base'] <= d['base'] and d['base'] + d['size'] <= b['base'] + b['size']
                     and (b['size'] < self.full or b.get('block') == d.get('block'))]
                if not c:
                    E.append('slave %s at %s: no BUS window contains it; give "bus"' % (d['name'], hx(d['base'])))
                    continue
                ports = [{'bus': min(c, key=lambda x: x['size'])['name']}]
            for p in ports:
                if p['bus'] not in self.buses:
                    E.append('slave %s: unknown BUS %s' % (d['name'], p['bus']))
                    continue
                bb = self.buses[p['bus']]
                in_s = d['base'] - bb['off']
                meth = p.get('method') or ('slice' if napot(in_s, d['size']) else 'sub')
                label = d['name'] + (' (%s)' % p['label'] if p.get('label') else '')
                bb['rules'].append(dict(sys=d['base'], size=d['size'], target=label, kind='comp', method=meth,
                                        note=p.get('note', ''), slave=d))

    # -------------------------------------------------------------- checks
    def check(self):
        E, W = self.errors, self.warns
        if E:
            return
        for k in set(self.mkeys):
            if self.mkeys.count(k) > 1:
                E.append('duplicate master key %s' % k)
        ss = sorted(self.slaves, key=lambda s: s['base'])
        for a, b in zip(ss, ss[1:]):
            if a['base'] + a['size'] > b['base']:
                E.append('global overlap: %s %s / %s %s' % (a['name'], hx(a['base']), b['name'], hx(b['base'])))
        for s in self.slaves:
            if s['base'] + s['size'] > self.full:
                E.append('%s: beyond the %d-bit map' % (s['name'], self.aw))
            if not napot(s['base'], s['size']) and not s['note']:
                E.append('%s: non-NAPOT window %s / %s needs a note with the reason (range decode)'
                         % (s['name'], hx(s['base']), size_txt(s['size'])))
            for k, v in s['access'].items():
                if k not in self.mkeys:
                    E.append('%s: access for unknown master %s' % (s['name'], k))
                elif not ACCESS_OK.match(str(v)):
                    E.append('%s: access %r for %s is not R/W/X, - or a * suffix' % (s['name'], v, k))
            if s.get('assumption'):
                W.append('assumption: %s - %s' % (s['name'], s.get('source', 'no source')))
            if not s['access']:
                W.append('%s: no master access given' % s['name'])
        for n, b in self.buses.items():
            rs = sorted([r for r in b['rules'] if r['sys'] is not None], key=lambda r: r['sys'])
            for x, y in zip(rs, rs[1:]):
                if x['sys'] + x['size'] > y['sys']:
                    E.append('%s: rules overlap: %s / %s' % (n, x['target'], y['target']))
            if b['parent']:
                p = self.buses[b['parent']]
                if p['size'] < self.full and not (p['base'] <= b['base'] and b['base'] + b['size'] <= p['base'] + p['size']):
                    E.append('%s: window is outside the window of its parent %s' % (n, p['name']))
            for r in rs:
                if r['method'] == 'slice' and not napot(r['sys'] - b['off'], r['size']):
                    E.append('%s: %s uses slice on a non-NAPOT window; use sub or realign' % (n, r['target']))
                if r['method'] == 'keep' and r['kind'] != 'link' and not r['note']:
                    E.append('%s: rule %s keeps the full address without a reason in its note' % (n, r['target']))
                if r['method'] == 'sub' and not r['note'] and not (r.get('slave') or {}).get('note'):
                    W.append('%s: rule %s subtracts its base (adder); add a note' % (n, r['target']))
                if r['method'] in ('slice', 'sub') and (b.get('proto') not in IMPL or not b.get('cut_configurable', True)):
                    E.append('ASK DESIGNER: %s (%s, %s) cannot be configured to cut the address for %s'
                             % (n, b.get('proto'), b.get('ip'), r['target']))
            if not b['rules']:
                W.append('%s: no rule' % n)

    # -------------------------------------------------------------- translation
    def leaves(self):
        out = []
        for n in self.order:
            for r in self.buses[n]['rules']:
                if r['kind'] == 'comp':
                    out.append((r['sys'], n, r))
        out.sort(key=lambda x: (x[0], self.order.index(x[1])))
        return out

    def hops(self, bn, r):
        path = self.chain(bn)
        lo, hi = r['sys'], r['sys'] + r['size'] - 1
        res = []
        for i, n in enumerate(path):
            b = self.buses[n]
            nxt = path[i + 1] if i + 1 < len(path) else None
            rr = next(x for x in b['rules'] if x['target'] == nxt) if nxt else r
            i_s, i_e = lo - b['off'], hi - b['off']
            base_in = rr['sys'] - b['off']
            o_s, o_e = (i_s, i_e) if rr['method'] == 'keep' else (i_s - base_in, i_e - base_in)
            res.append((n, rr, i_s, i_e, o_s, o_e))
        return res


# ------------------------------------------------------------------ neutral sheet model
STYLES = {  # name: (font n/b/t, fill rgb or None, border, wrap, horizontal alignment)
    'n': ('n', None, False, False, None), 'title': ('t', None, False, False, None), 'b': ('b', None, False, False, None),
    'txt': ('n', None, False, True, None),
    'hdr': ('b', 'D9D9D9', True, True, 'center'), 'hcpu': ('b', 'BDD7EE', True, True, 'center'),
    'hmst': ('b', 'E2EFDA', True, True, 'center'),
    'c': ('n', None, True, False, None), 'cw': ('n', None, True, True, None), 'cc': ('n', None, True, False, 'center'),
    'keep': ('n', 'FFEB9C', True, False, 'center'), 'slice': ('n', 'C6EFCE', True, False, 'center'),
    'sub': ('n', 'F8CBAD', True, False, 'center'),
    'ayes': ('n', 'C6EFCE', True, False, 'center'), 'ax': ('n', '9BDA9E', True, False, 'center'),
    'ano': ('n', 'F2F2F2', True, False, 'center'), 'astar': ('n', 'FFEB9C', True, False, 'center'),
}
SNAMES = list(STYLES)


class Sheet:
    def __init__(self, name):
        self.name = ''.join(ch for ch in name if ch not in '[]:*?/\\')[:31]
        self.cells, self.widths, self.heights, self.merges, self.freeze = {}, {}, {}, [], None

    def put(self, r, c, v, st='c'):
        self.cells[(r, c)] = (v, st)

    def row(self, r, vals, st='c', styles=None):
        for i, v in enumerate(vals, 1):
            self.put(r, i, v, (styles or {}).get(i, st))


def col(c):
    s = ''
    while c:
        c, m = divmod(c - 1, 26)
        s = chr(65 + m) + s
    return s


def build_sheets(M):
    sheets = []
    # ---- global map: one row per slave, one column per master view
    sh = Sheet('%s Address Map' % M.project)
    sh.put(1, 1, '%s - full address map, all CPU and master-interface views (%d-bit, one global map)'
           % (M.project, M.aw), 'title')
    sh.put(2, 1, M.spec.get('map_note', 'Every master sees the same address for a slave; a cell gives the '
                                        'access that master is allowed.'), 'n')
    fixed = ['No.', 'Physical block', 'Bus port', 'Slave component', 'Base address', 'End address', 'Aperture',
             'Real size', 'Type']
    hdr = fixed + ['%s\n[%s, %s]' % (m['name'], m.get('block', ''), m.get('bus', '')) for m in M.masters] + ['Notes']
    st = {i: ('hcpu' if M.masters[i - 10].get('kind') == 'CPU' else 'hmst') for i in range(10, 10 + len(M.masters))}
    sh.row(4, hdr, 'hdr', st)
    sh.heights[4] = 62
    for i, s in enumerate(sorted(M.slaves, key=lambda s: s['base']), 1):
        r = 4 + i
        ports = s.get('ports') or ([{'bus': s['bus']}] if s.get('bus') else [])
        busport = ' / '.join(p['bus'] + (' ' + p['label'] if p.get('label') else '') for p in ports) or 'auto'
        acc = [s['access'].get(k, '-') for k in M.mkeys]
        note = s['note'] + (' [assumption: %s]' % s.get('source', '') if s.get('assumption') else '')
        sh.row(r, [i, s.get('block', ''), busport, s['name'], hx(s['base']), hx(s['base'] + s['size'] - 1),
                   size_txt(s['size']), s.get('real', ''), s.get('type', '')] + acc + [note],
               styles={1: 'cc', 4: 'cw', len(fixed) + len(acc) + 1: 'cw'})
        for j, v in enumerate(acc):
            sh.put(r, 10 + j, v, 'ano' if v == '-' else ('astar' if '*' in v else ('ax' if 'X' in v else 'ayes')))
    r = 6 + len(M.slaves)
    legend = [('Legend', ''), ('R / W / X', 'Read / write / execute allowed for that master view.'),
              ('-', 'No access (no path in the crossbar connectivity, or blocked by a firewall).'),
              ('*', 'Conditional: debug mode only, or lifecycle / debug authentication.')]
    legend += [('Decision', d) for d in M.spec.get('decisions', [])]
    legend += [('Open item', d) for d in M.spec.get('open_items', [])]
    for k, v in legend:
        sh.put(r, 2, k, 'b')
        sh.put(r, 4, v, 'n')
        r += 1
    sh.widths = dict(enumerate([5, 12, 20, 42, 14, 14, 10, 16, 8] + [13] * len(M.masters) + [70], 1))
    sh.freeze = (4, 4)
    sheets.append(sh)
    # ---- BUS tree
    sh = Sheet('BUS Tree')
    sh.put(1, 1, '%s - BUS hierarchy and address cut per decode level' % M.project, 'title')
    sh.put(2, 1, 'Each decode level cuts the MSBs, so a component sees its window from 0. pulp axi_xbar / '
                 'axi_lite_xbar route but never rewrite the address; the cut is made at the xbar master port. '
                 '"Keep full" only where the next level needs the full address (reason in the note).', 'n')
    sh.row(4, ['Level', 'BUS', 'Physical block', 'Protocol', 'Decoder IP', 'Data width', 'Parent BUS',
               'Window in system map', 'Address cut from parent', 'Input address space', 'Rules',
               'Managers / inputs', 'Sheet', 'Note'], 'hdr')
    sh.heights[4] = 45
    for i, n in enumerate(M.order, 5):
        b = M.buses[n]
        win = 'whole %d-bit map' % M.aw if b['size'] >= M.full else '%s - %s (%s)' % (
            hx(b['base']), hx(b['base'] + b['size'] - 1), size_txt(b['size']))
        inp = 'system address (%d-bit)' % M.aw if b['off'] == 0 else 'offset, %d bits (0x0 - %s)' % (
            bits(b['size']), hx(b['size'] - 1))
        sh.row(i, [len(M.chain(n)), n, b.get('block', ''), b.get('proto', ''), b.get('ip', ''), b['width'],
                   b['parent'] or '-', win, MTXT[b['method']] if b['parent'] else '-', inp, len(b['rules']),
                   b['managers'], Sheet('BUS_' + n).name, b['note']], styles={5: 'cw', 12: 'cw', 14: 'cw'})
        if b['parent']:
            sh.put(i, 9, MTXT[b['method']], b['method'])
    sh.widths = dict(enumerate([6, 15, 12, 10, 34, 7, 13, 26, 16, 22, 6, 40, 16, 60], 1))
    sh.freeze = (4, 2)
    sheets.append(sh)
    # ---- one sheet per BUS
    for n in M.order:
        b = M.buses[n]
        sh = Sheet('BUS_' + n)
        sh.put(1, 1, '%s (%s) - address decode rules' % (n, b.get('block', '')), 'title')
        unmatched = b.get('unmatched') or ('DECERR (pulp xbar internal error slave, read data 0xBADCAB1E)'
                                           if 'xbar' in str(b.get('ip', '')) else 'DECERR / SLVERR of the bridge')
        info = [('Protocol / decoder', '%s, %s, %s-bit data' % (b.get('proto', ''), b.get('ip', ''), b['width'])),
                ('Parent', b['parent'] or '- (root)'),
                ('Input address', 'system address, %d-bit' % M.aw if b['off'] == 0 else
                 'offset from %s, %d bits' % (hx(b['off']), bits(b['size']))),
                ('Managers / inputs', b['managers']),
                ('Address cut implementation', IMPL.get(b.get('proto'), 'NOT SUPPORTED - ask the designer')),
                ('Unmatched address', unmatched)]
        for k, (a, v) in enumerate(info, 2):
            sh.put(k, 1, a, 'b')
            sh.put(k, 3, v, 'n')
        hr = 9
        sh.row(hr, ['Rule', 'Target (BUS or component)', 'Kind', 'Input start', 'Input end', 'Size', 'Decoded bits',
                    'Address method', 'Output start', 'Output end', 'Output addr bits', 'System start', 'System end',
                    'Note'], 'hdr')
        sh.heights[hr] = 45
        rs = sorted(b['rules'], key=lambda r: (r['sys'] is None, r['sys'] or 0))
        ib = M.aw if b['off'] == 0 else bits(b['size'])
        for k, r in enumerate(rs, 1):
            row = hr + k
            if r['sys'] is None:
                sh.row(row, [k, r['target'], r['kind'], 'all other', '', '', '', MTXT['keep'], 'unchanged', '', ib,
                             '', '', r['note']], styles={2: 'cw', 14: 'cw'})
                sh.put(row, 8, MTXT['keep'], 'keep')
                continue
            in_s = r['sys'] - b['off']
            in_e = in_s + r['size'] - 1
            if r['method'] == 'keep':
                o_s, o_e, ob = in_s, in_e, ib
            else:
                o_s, o_e, ob = 0, r['size'] - 1, bits(r['size'])
            dec = 'ADDR[%d:%d]' % (ib - 1, bits(r['size'])) if napot(in_s, r['size']) else 'range compare'
            note = r['note'] or (r.get('slave') or {}).get('note', '') if r['method'] == 'sub' else r['note']
            sh.row(row, [k, r['target'], r['kind'], hx(in_s), hx(in_e), size_txt(r['size']), dec, MTXT[r['method']],
                         hx(o_s), hx(o_e), ob, hx(r['sys']), hx(r['sys'] + r['size'] - 1), note],
                   styles={2: 'cw', 14: 'cw'})
            sh.put(row, 8, MTXT[r['method']], r['method'])
        sh.widths = dict(enumerate([6, 44, 9, 14, 14, 10, 12, 16, 14, 14, 9, 14, 14, 70], 1))
        sh.freeze = (hr, 2)
        sheets.append(sh)
    # ---- end-to-end translation
    sh = Sheet('Address Translation')
    sh.put(1, 1, '%s - address seen at each decode level: master (system address) -> BUS 1 -> BUS 2 -> ... -> '
                 'component' % M.project, 'title')
    sh.put(2, 1, 'Path from the root BUS the component hangs on. Masters always issue system addresses; only '
                 'subordinate paths are cut. Links between system BUSes keep the full address.', 'n')
    lv = M.leaves()
    NH = max([len(M.hops(n, r)) for _, n, r in lv] + [1])
    hdr = ['No.', 'Component', 'Master view start', 'Master view end']
    for h in range(1, NH + 1):
        hdr += ['BUS %d' % h, 'BUS %d in start' % h, 'BUS %d method' % h, 'BUS %d out start' % h,
                'BUS %d out end' % h]
    hdr += ['Component interface start', 'Component interface end', 'Interface addr bits', 'Note']
    sh.row(4, hdr, 'hdr')
    sh.heights[4] = 45
    for k, (sysb, n, r) in enumerate(lv, 1):
        row = 4 + k
        hp = M.hops(n, r)
        vals = [k, r['target'], hx(sysb), hx(sysb + r['size'] - 1)]
        notes = []
        for h in range(NH):
            if h < len(hp):
                bn, rr, i_s, i_e, o_s, o_e = hp[h]
                vals += [bn, hx(i_s), MTXT[rr['method']], hx(o_s), hx(o_e)]
                if rr['method'] in ('keep', 'sub') and rr['note']:
                    notes.append('%s: %s' % (bn, rr['note']))
            else:
                vals += ['', '', '', '', '']
        last = hp[-1]
        vals += [hx(last[4]), hx(last[5]), bits(r['size']), ' '.join(dict.fromkeys(notes))]
        sh.row(row, vals, styles={2: 'cw', len(vals): 'cw'})
        for h in range(len(hp)):
            sh.put(row, 5 + h * 5 + 2, MTXT[hp[h][1]['method']], hp[h][1]['method'])
        if last[4] != 0:
            sh.put(row, len(vals) - 3, hx(last[4]), 'keep')
    sh.widths = dict(enumerate([5, 44, 13, 13] + [12, 13, 14, 13, 13] * NH + [13, 13, 9, 70], 1))
    sh.freeze = (4, 2)
    sheets.append(sh)
    return sheets


# ------------------------------------------------------------------ engines
def write_stdlib(sheets, out):
    fonts = {'n': '<font><sz val="11"/><name val="Calibri"/></font>',
             'b': '<font><b/><sz val="11"/><name val="Calibri"/></font>',
             't': '<font><b/><sz val="14"/><name val="Calibri"/></font>'}
    fkeys = list(fonts)
    fills = ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>']
    fill_idx = {}
    for _, rgb, _, _, _ in STYLES.values():
        if rgb and rgb not in fill_idx:
            fill_idx[rgb] = len(fills)
            fills.append('<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/><bgColor indexed="64"/>'
                         '</patternFill></fill>' % rgb)
    side = '<%s style="thin"><color rgb="FF808080"/></%s>'
    border = '<border>%s<diagonal/></border>' % ''.join(side % (s, s) for s in ('left', 'right', 'top', 'bottom'))
    xfs = []
    for name in SNAMES:
        f, rgb, bd, wrap, ha = STYLES[name]
        al = '<alignment vertical="center"%s%s/>' % (' wrapText="1"' if wrap else '',
                                                      ' horizontal="%s"' % ha if ha else '')
        xfs.append('<xf numFmtId="0" fontId="%d" fillId="%d" borderId="%d" applyFont="1" applyFill="1" '
                   'applyBorder="1" applyAlignment="1">%s</xf>' % (fkeys.index(f), fill_idx.get(rgb, 0),
                                                                    1 if bd else 0, al))
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="%d">%s</fonts><fills count="%d">%s</fills>'
              '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>%s</borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="%d">%s</cellXfs>'
              '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
              '</styleSheet>') % (len(fonts), ''.join(fonts.values()), len(fills), ''.join(fills), border,
                                  len(xfs), ''.join(xfs))

    def sheet_xml(sh):
        rows = {}
        for (r, c), v in sh.cells.items():
            rows.setdefault(r, {})[c] = v
        parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                 '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">']
        if sh.freeze:
            fr, fc = sh.freeze
            parts.append('<sheetViews><sheetView workbookViewId="0"><pane xSplit="%d" ySplit="%d" topLeftCell="%s%d" '
                         'activePane="bottomRight" state="frozen"/></sheetView></sheetViews>'
                         % (fc, fr, col(fc + 1), fr + 1))
        if sh.widths:
            parts.append('<cols>%s</cols>' % ''.join('<col min="%d" max="%d" width="%s" customWidth="1"/>'
                                                     % (c, c, w) for c, w in sorted(sh.widths.items())))
        parts.append('<sheetData>')
        for r in sorted(rows):
            ht = ' ht="%s" customHeight="1"' % sh.heights[r] if r in sh.heights else ''
            parts.append('<row r="%d"%s>' % (r, ht))
            for c in sorted(rows[r]):
                v, st = rows[r][c]
                s = SNAMES.index(st)
                ref = '%s%d' % (col(c), r)
                if v is None or v == '':
                    parts.append('<c r="%s" s="%d"/>' % (ref, s))
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    parts.append('<c r="%s" s="%d"><v>%s</v></c>' % (ref, s, v))
                else:
                    parts.append('<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>'
                                 % (ref, s, escape(str(v))))
            parts.append('</row>')
        parts.append('</sheetData>')
        if sh.merges:
            parts.append('<mergeCells count="%d">%s</mergeCells>' % (
                len(sh.merges), ''.join('<mergeCell ref="%s"/>' % m for m in sh.merges)))
        parts.append('</worksheet>')
        return ''.join(parts)

    ct_sheet = ('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-'
                'officedocument.spreadsheetml.worksheet+xml"/>')
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                   'spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                   'spreadsheetml.styles+xml"/>'
                   + ''.join(ct_sheet % (i + 1) for i in range(len(sheets))) + '</Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="%sofficeDocument" Target="xl/workbook.xml"/></Relationships>' % rel)
        z.writestr('xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + ''.join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(sh.name, {'"': '&quot;'}),
                                                                             i + 1, i + 1)
                             for i, sh in enumerate(sheets)) + '</sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + ''.join('<Relationship Id="rId%d" Type="%sworksheet" Target="worksheets/sheet%d.xml"/>'
                             % (i + 1, rel, i + 1) for i in range(len(sheets)))
                   + '<Relationship Id="rId%d" Type="%sstyles" Target="styles.xml"/></Relationships>'
                   % (len(sheets) + 1, rel))
        z.writestr('xl/styles.xml', styles)
        for i, sh in enumerate(sheets):
            z.writestr('xl/worksheets/sheet%d.xml' % (i + 1), sheet_xml(sh))


def write_openpyxl(sheets, out):
    try:
        from openpyxl import Workbook  # optional, only when the user chose this engine
        from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    except ImportError:
        print('NOT READY: openpyxl is not installed; ask the user to install it (pip install openpyxl) '
              'or use --engine stdlib')
        sys.exit(3)
    thin = Side(style='thin', color='808080')
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    wb = Workbook()
    wb.remove(wb.active)
    for sh in sheets:
        ws = wb.create_sheet(sh.name)
        for (r, c), (v, st) in sh.cells.items():
            f, rgb, bd, wrap, ha = STYLES[st]
            cell = ws.cell(r, c, v if v != '' else None)
            cell.font = Font(bold=f in ('b', 't'), size=14 if f == 't' else 11)
            if rgb:
                cell.fill = PatternFill('solid', fgColor=rgb)
            if bd:
                cell.border = box
            cell.alignment = Alignment(wrap_text=wrap, vertical='center', horizontal=ha)
        for c, w in sh.widths.items():
            ws.column_dimensions[col(c)].width = w
        for r, h in sh.heights.items():
            ws.row_dimensions[r].height = h
        for m in sh.merges:
            ws.merge_cells(m)
        if sh.freeze:
            ws.freeze_panes = '%s%d' % (col(sh.freeze[1] + 1), sh.freeze[0] + 1)
    wb.save(out)


def read_xlsx(path):
    """Return {sheet name: {(row, col): text}} with the standard library (inline or shared strings)."""
    import xml.etree.ElementTree as ET
    m_ns = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    r_ns = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
    out = {}
    with zipfile.ZipFile(path) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('{%s}si' % m_ns):
                shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % m_ns)))
        rels = {x.get('Id'): x.get('Target') for x in ET.fromstring(z.read('xl/_rels/workbook.xml.rels'))}
        for s in ET.fromstring(z.read('xl/workbook.xml')).find('{%s}sheets' % m_ns):
            target = rels[s.get('{%s}id' % r_ns)].lstrip('/')
            target = target if target.startswith('xl/') else 'xl/' + target
            cells = {}
            for c in ET.fromstring(z.read(target)).iter('{%s}c' % m_ns):
                m = re.match(r'([A-Z]+)(\d+)', c.get('r'))
                cn = 0
                for ch in m.group(1):
                    cn = cn * 26 + ord(ch) - 64
                t = c.get('t')
                if t == 'inlineStr':
                    v = ''.join(x.text or '' for x in c.iter('{%s}t' % m_ns))
                else:
                    ve = c.find('{%s}v' % m_ns)
                    v = '' if ve is None else ve.text
                    if t == 's':
                        v = shared[int(v)]
                cells[(int(m.group(2)), cn)] = v
            out[s.get('name')] = cells
    return out


# ------------------------------------------------------------------ actions
def model_or_exit(path):
    try:
        M = Model(load_spec(path))
        M.check()
    except (KeyError, ValueError, TypeError) as e:
        print('ERROR: spec format: %s' % e)
        sys.exit(1)
    return M


def report(M):
    for w in M.warns:
        print('WARN', w)
    for e in M.errors:
        print('ERROR', e)
    asks = [e for e in M.errors if e.startswith('ASK DESIGNER')]
    print('RESULT: %s (%d errors, %d warnings, %d questions for the designer, %d slaves, %d masters, %d BUSes)' % (
        'FAIL' if M.errors else 'PASS', len(M.errors), len(M.warns), len(asks), len(M.slaves), len(M.masters),
        len(M.buses)))
    return 1 if M.errors else 0


def action_ready(_args):
    have = {}
    for mod in ('yaml', 'openpyxl'):
        try:
            __import__(mod)
            have[mod] = 'yes'
        except ImportError:
            have[mod] = 'no'
    print('READY: JSON spec and stdlib engine always available; PyYAML %s; openpyxl %s'
          % (have['yaml'], have['openpyxl']))
    return 0


def action_init(args):
    out = Path(args.out)
    if out.exists() and not args.force:
        print('ERROR: %s already exists; pass --force to overwrite it' % out)
        return 1
    spec = {
        'project': args.project, 'prefix': args.prefix, 'addr_width': 32,
        'sources': ['<block diagram, block / IP description or RTL behind each fact>'],
        'decisions': ['<decision confirmed by the designer, with date>'],
        'open_items': ['<question still open>'],
        'masters': [{'key': 'C0', 'name': 'CPU0', 'block': 'BLKCPU', 'bus': 'SYSBUS', 'kind': 'CPU'},
                    {'key': 'D0', 'name': 'DMA0', 'block': 'BLKPERI', 'bus': 'SYSBUS', 'kind': 'DMA'}],
        'buses': [
            {'name': 'SYSBUS', 'block': 'BLKBUS', 'proto': 'AXI4', 'ip': 'pulp axi_xbar 2 x 2', 'width': 64,
             'managers': 'CPU0, DMA0', 'system': True},
            {'name': 'PERIPBUS', 'block': 'BLKPERI', 'proto': 'APB', 'ip': 'axi_to_apb', 'width': 32,
             'managers': 'SYSBUS', 'parent': 'SYSBUS', 'base': '0x0400_0000', 'size': '16 MiB', 'method': 'slice'}],
        'links': [],
        'slaves': [
            {'name': 'UART0', 'block': 'BLKPERI', 'base': '0x0400_0000', 'size': '64 KiB', 'real': '4 KiB',
             'type': 'MMIO', 'access': {'C0': 'RW', 'D0': 'RW'}, 'note': '', 'source': '<document, page>'},
            {'name': 'DDR', 'block': 'BLKDDR', 'bus': 'SYSBUS', 'base': '0x8000_0000', 'size': '1 GiB',
             'type': 'Memory', 'access': {'C0': 'RWX', 'D0': 'RW'}, 'note': '', 'assumption': True,
             'source': 'size assumed; ask the designer'}],
    }
    text = to_yaml(spec) + '\n' if out.suffix.lower() in ('.yaml', '.yml') else json.dumps(spec, indent=1) + '\n'
    out.write_text(text, encoding='utf-8')
    print('OK: wrote starter spec %s' % out)
    return 0


def action_check(args):
    return report(model_or_exit(args.spec))


def action_yaml(args):
    spec = load_spec(args.spec)
    out = Path(args.out)
    if out.exists() and not args.force:
        print('ERROR: %s already exists; pass --force to overwrite it' % out)
        return 1
    if out.suffix.lower() in ('.yaml', '.yml'):
        out.write_text('# Review copy of %s\n' % Path(args.spec).name + to_yaml(spec) + '\n', encoding='utf-8')
    else:
        out.write_text(json.dumps(spec, indent=1, ensure_ascii=False) + '\n', encoding='utf-8')
    print('OK: wrote %s' % out)
    return 0


def action_build(args):
    M = model_or_exit(args.spec)
    if report(M):
        print('ERROR: fix the spec (or get the designer answers) before building')
        return 1
    name = args.name or '%s_%s_Address_Map_All_Views.xlsx' % (M.prefix, M.project)
    out = Path(args.out_dir) / name
    if out.exists() and not args.force:
        print('ERROR: %s already exists; pass --force to overwrite it (ask the user first)' % out)
        return 1
    sheets = build_sheets(M)
    (write_openpyxl if args.engine == 'openpyxl' else write_stdlib)(sheets, out)
    print('OK: wrote %s with %d sheets (%d BUS sheets, %d translation rows), engine %s' % (
        out, len(sheets), len(M.buses), len(M.leaves()), args.engine))
    return 0


def action_verify(args):
    M = model_or_exit(args.spec)
    if M.errors:
        return report(M)
    book = read_xlsx(args.xlsx)
    err = []
    for sh in build_sheets(M):
        if sh.name not in book:
            err.append('missing sheet %s' % sh.name)
    tr = book.get('Address Translation', {})
    hdr = {v: c for (r, c), v in tr.items() if r == 4}
    ci = hdr.get('Component interface start')
    lv = M.leaves()
    nonzero = 0
    for k, (sysb, n, r) in enumerate(lv, 1):
        if tr.get((4 + k, 2)) != r['target']:
            err.append('translation row %d: expected %s, found %s' % (k, r['target'], tr.get((4 + k, 2))))
            continue
        exp = M.hops(n, r)[-1][4]
        if ci and tr.get((4 + k, ci)) != hx(exp):
            err.append('translation row %d: interface start %s, expected %s' % (k, tr.get((4 + k, ci)), hx(exp)))
        if exp != 0:
            nonzero += 1
    gm = book.get(Sheet('%s Address Map' % M.project).name, {})
    for i, s in enumerate(sorted(M.slaves, key=lambda s: s['base']), 1):
        for j, key in enumerate(M.mkeys):
            got = gm.get((4 + i, 10 + j))
            if got != s['access'].get(key, '-'):
                err.append('%s / %s: access %s, spec %s' % (s['name'], key, got, s['access'].get(key, '-')))
    for e in err[:40]:
        print('ERROR', e)
    print('RESULT: %s (%d errors, %d sheets, %d translation rows, %d components not seen from 0 by design)' % (
        'FAIL' if err else 'PASS', len(err), len(book), len(lv), nonzero))
    return 1 if err else 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('ready', help='report the optional engines on this machine')
    p = sub.add_parser('init', help='write a starter spec')
    p.add_argument('out')
    p.add_argument('--project', default='SOC')
    p.add_argument('--prefix', default='VLSIT')
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('check', help='check a spec')
    p.add_argument('spec')
    p = sub.add_parser('yaml', help='export a YAML review copy, or convert to JSON')
    p.add_argument('spec')
    p.add_argument('--out', required=True)
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('build', help='export the workbook')
    p.add_argument('spec')
    p.add_argument('--out-dir', default='.')
    p.add_argument('--name', help='file name (default <prefix>_<project>_Address_Map_All_Views.xlsx)')
    p.add_argument('--engine', choices=('stdlib', 'openpyxl'), default='stdlib')
    p.add_argument('--force', action='store_true')
    p = sub.add_parser('verify', help='compare a built workbook with the spec')
    p.add_argument('spec')
    p.add_argument('xlsx')
    args = parser.parse_args()
    return {'ready': action_ready, 'init': action_init, 'check': action_check, 'yaml': action_yaml,
            'build': action_build, 'verify': action_verify}[args.action](args)


if __name__ == '__main__':
    sys.exit(main())
