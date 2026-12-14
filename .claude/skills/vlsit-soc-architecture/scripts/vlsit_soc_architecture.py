#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_soc_architecture.py
# Function : Build and check the SoC architecture data, draw.io page specs, gate size and interrupt map workbooks, Summary sheets and cross-file consistency for vlsit-soc-architecture
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""SoC architecture helper for the vlsit-soc-architecture skill.

Actions:
  ready        report which prerequisites are present (read-only)
  init         create the output folders, report skeletons and a starter architecture JSON
  check        check the architecture JSON (sources, areas, floorplan, windows, IRQ, PLL)
  estimate     print the area estimate per physical block
  spec         write a vlsit-physical-block-diagram spec JSON for one page:
               floorplan | top | block | booting | crm
  gatesize     write the gate size collection workbook
  intmap       write the interrupt map workbook (one sheet per interrupt controller)
  summary      add or replace the first sheet "Summary" of a workbook made by another skill
  consistency  cross-check the architecture JSON against the draw.io file and the workbooks

Exit codes: 0 success, 1 error (the reason is the last line), 3 a prerequisite is missing.
Standard library only; openpyxl is used only with --writer auto/openpyxl when installed.
Every text file is read and written as UTF-8.

Examples:
  vlsit_soc_architecture.py init DEMO1 --out D:/work/DEMO1 --lang vi
  vlsit_soc_architecture.py check spec/src/DEMO1_arch.json
  vlsit_soc_architecture.py spec floorplan spec/src/DEMO1_arch.json --out spec/src/Floorplan_spec.json
  vlsit_soc_architecture.py spec block spec/src/DEMO1_arch.json --block NPU --out spec/src/NPU_Block_spec.json
  vlsit_soc_architecture.py gatesize spec/src/DEMO1_arch.json --out spec/DEMO1_Gate_Size_Collection.xlsx
  vlsit_soc_architecture.py summary spec/DEMO1_Address_Map.xlsx --arch spec/src/DEMO1_arch.json --workbook memory_map
  vlsit_soc_architecture.py consistency spec/src/DEMO1_arch.json --drawio spec/DEMO1_Architecture.drawio --xlsx spec
"""
import argparse
import base64
import datetime
import json
import math
import re
import shutil
import sys
import urllib.parse
import xml.etree.ElementTree as ET
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILL = HERE.parent
sys.path.insert(0, str(HERE))
import vlsit_xlsx as X  # noqa: E402  (sibling module of this skill)

WB_KINDS = {'memory_map': 'Memory Map', 'gate_size': 'Gate Size Collection', 'interrupt_map': 'Interrupt Map',
            'clock_reset': 'Clock and Reset Information'}
DEFAULT_EST = {'ge_area_um2': None, 'util': 0.6, 'sram_mm2_per_mbit': None, 'sram_halo': 0.15,
               'block_overhead': 0.15}


# ------------------------------------------------------------------ helpers
def fail(msg, code=1):
    print('ERROR: ' + msg)
    return code


def load(path):
    p = Path(path)
    if not p.is_file():
        raise FileNotFoundError('file not found: %s' % p)
    return json.loads(p.read_text(encoding='utf-8'))


def size_of(v):
    """'16M', '1.5G', '64K', '0x1000', 4096 -> bytes."""
    if isinstance(v, (int, float)):
        return int(v)
    s = str(v).strip().replace('_', '').upper()
    if s.startswith('0X'):
        return int(s, 16)
    s = s.rstrip('B').rstrip('I')
    mult = {'K': 1 << 10, 'M': 1 << 20, 'G': 1 << 30}
    if s and s[-1] in mult:
        return int(float(s[:-1]) * mult[s[-1]])
    return int(float(s))


def addr_of(v):
    if isinstance(v, int):
        return v
    s = str(v).replace('_', '')
    return int(s, 16) if s.lower().startswith('0x') else int(s)


def hx(v):
    s = '%08X' % v
    return '0x%s_%s' % (s[:-4], s[-4:])


def backup(out):
    out = Path(out)
    if out.exists():
        stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        dst = out.with_name('%s.bak_%s%s' % (out.stem, stamp, out.suffix))
        shutil.copy2(str(out), str(dst))
        return dst
    return None


def write_json(obj, out, force):
    out = Path(out)
    if out.exists() and not force:
        raise FileExistsError('%s exists; pass --force to overwrite it (a backup is kept)' % out)
    backup(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(obj, indent=1, ensure_ascii=False), encoding='utf-8')


def meta(arch, arch_path=''):
    return {'soc': arch.get('soc', 'SoC'), 'version': arch.get('version', '0.1'),
            'date': arch.get('date', datetime.date.today().isoformat()), 'author': arch.get('author', ''),
            'status': arch.get('status', 'Proposal - not approved'), 'arch_file': str(arch_path)}


def blocks(arch):
    return arch.get('blocks', [])


def blk_label(b):
    return b.get('label') or 'BLK' + b['name']


def est(arch):
    e = dict(DEFAULT_EST)
    e.update(arch.get('estimation', {}))
    return e


# ------------------------------------------------------------------ area estimate
def block_area(arch, b):
    e = est(arch)
    ge = e['ge_area_um2'] or 0
    logic_um2 = sram_kb = macro = 0.0
    for ip in b.get('ips', []):
        q = ip.get('qty', 1)
        if ip.get('area_um2') is not None:
            logic_um2 += q * ip['area_um2']
        elif ip.get('kge') is not None:
            logic_um2 += q * ip['kge'] * 1000 * ge
        sram_kb += q * (ip.get('sram_kb') or 0)
        macro += q * (ip.get('macro_mm2') or 0)
    logic = logic_um2 / (e['util'] or 1) / 1e6
    sram = sram_kb * 8 / 1024 * (e['sram_mm2_per_mbit'] or 0) * (1 + e['sram_halo'])
    total = (logic + sram + macro) * (1 + e['block_overhead'])
    return {'logic_um2': logic_um2, 'kge': logic_um2 / ge / 1000 if ge else 0, 'sram_kb': sram_kb,
            'logic_mm2': logic, 'sram_mm2': sram, 'macro_mm2': macro, 'total_mm2': total * b.get('instances', 1),
            'per_inst_mm2': total}


def die_size(arch):
    d = arch.get('die', {})
    if d.get('core_w_mm') and d.get('core_h_mm'):
        return d['core_w_mm'], d['core_h_mm']
    tot = sum(block_area(arch, b)['total_mm2'] for b in blocks(arch)) * (1 + d.get('channel_overhead', 0.08))
    ar = d.get('aspect', 1.0)
    h = math.sqrt(tot / ar) if tot else 5.0
    return round(h * ar, 2), round(h, 2)


def placements(arch):
    """Block rectangles (x0, y0, x1, y1) in mm; explicit 'place' wins, the rest are shelf-packed by area."""
    W, H = die_size(arch)
    out, todo = {}, []
    for b in blocks(arch):
        if b.get('place'):
            out[b['name']] = tuple(b['place'])
        else:
            todo.append(b)
    if todo:
        y = max([r[3] for r in out.values()] or [0])
        x, row_h = 0.0, 0.0
        for b in sorted(todo, key=lambda bb: -block_area(arch, bb)['total_mm2']):
            a = max(block_area(arch, b)['per_inst_mm2'], 0.04)
            h = max(min(math.sqrt(a), H / 2), 0.2)
            w = a / h
            if x + w > W + 1e-6:
                x, y, row_h = 0.0, y + row_h, 0.0
            out[b['name']] = (round(x, 3), round(y, 3), round(x + w, 3), round(y + h, 3))
            x += w
            row_h = max(row_h, h)
    return out


# ------------------------------------------------------------------ interrupt numbering
def irq_table(arch):
    """{controller: [(slot, block, line, id, source dict, index)]}; ID = first_id + lines_per_slot * slot + line."""
    res = {}
    for ctl in arch.get('irq_controllers', []):
        lps = ctl.get('max_lines_per_block', 16)
        base = ctl.get('first_id', 1)
        rows, slot = [], 0
        for b in blocks(arch):
            srcs = [s for s in b.get('irq', []) if ctl['name'] in s.get('to', [])]
            if not srcs:
                continue
            line = 0
            for s in srcs:
                for k in range(s.get('lines', 1)):
                    rows.append((slot, b['name'], line, base + lps * slot + line, s, k))
                    line += 1
            slot += 1
        res[ctl['name']] = rows
    return res


def pll_legal(arch, p):
    """Return the problems of one PLL against pll_spec and the oscillator."""
    spec = arch.get('pll_spec')
    osc = (arch.get('oscillator') or {}).get('mhz')
    if not spec or not osc:
        return []
    probs = []
    nd, md, od = p.get('ndiv', 1), p.get('mdiv'), p.get('odiv', 1)
    if md is None:
        return ['%s has no mdiv' % p['name']]
    pfd = osc / nd
    vco = pfd * md
    if 'ref_min' in spec and not spec['ref_min'] <= osc <= spec['ref_max']:
        probs.append('%s reference %.4g MHz outside %s..%s' % (p['name'], osc, spec['ref_min'], spec['ref_max']))
    if 'pfd_min' in spec and not spec['pfd_min'] <= pfd <= spec['pfd_max']:
        probs.append('%s PFD %.4g MHz outside %s..%s' % (p['name'], pfd, spec['pfd_min'], spec['pfd_max']))
    if 'vco_min' in spec and not spec['vco_min'] <= vco <= spec['vco_max']:
        probs.append('%s VCO %.4g MHz outside %s..%s' % (p['name'], vco, spec['vco_min'], spec['vco_max']))
    if spec.get('odiv') and od not in spec['odiv']:
        probs.append('%s ODIV %s not in %s' % (p['name'], od, spec['odiv']))
    if p.get('out_mhz') and abs(vco / od - p['out_mhz']) > 0.01:
        probs.append('%s output %.4g MHz differs from out_mhz %s' % (p['name'], vco / od, p['out_mhz']))
    return probs


# ------------------------------------------------------------------ check
def check_arch(arch):
    err, warn = [], []
    names = [b.get('name') for b in blocks(arch)]
    for n in sorted(set(names)):
        if names.count(n) > 1:
            err.append('duplicate block name %s' % n)
    if not arch.get('soc'):
        err.append('soc name missing')
    e = est(arch)
    if not e['ge_area_um2']:
        warn.append('estimation.ge_area_um2 missing: logic areas from kGE are 0 (give it with a source)')
    if not e['sram_mm2_per_mbit']:
        warn.append('estimation.sram_mm2_per_mbit missing: SRAM areas are 0')
    if not arch.get('estimation', {}).get('source'):
        err.append('estimation.source missing (every number needs a source)')
    for b in blocks(arch):
        for ip in b.get('ips', []):
            nums = [k for k in ('kge', 'area_um2', 'sram_kb', 'macro_mm2') if ip.get(k) is not None]
            if nums and not ip.get('source'):
                err.append('%s/%s has %s without a source' % (b['name'], ip.get('name'), ','.join(nums)))
        crm = b.get('crm', {})
        if 'parent' not in crm:
            err.append('%s has no crm.parent (null for the root CRM)' % b['name'])
        elif crm['parent'] and crm['parent'] not in names:
            err.append('%s crm.parent %s is not a block' % (b['name'], crm['parent']))
        for c in crm.get('clocks', []):
            if c.get('mhz') is not None and not c.get('reason'):
                warn.append('%s clock %s has no reason for its Fmax' % (b['name'], c.get('name')))
    roots = [b['name'] for b in blocks(arch) if b.get('crm', {}).get('parent', 1) is None]
    if len(roots) != 1:
        err.append('expected exactly one root CRM (crm.parent null), found %s' % (roots or 'none'))
    par = {b['name']: b.get('crm', {}).get('parent') for b in blocks(arch)}
    for n in names:
        seen, cur = set(), n
        while cur and cur in par:
            if cur in seen:
                err.append('CRM loop through %s' % n)
                break
            seen.add(cur)
            cur = par[cur]
    W, H = die_size(arch)
    pl = placements(arch)
    items = list(pl.items())
    for i, (n, r) in enumerate(items):
        if r[0] < -1e-6 or r[1] < -1e-6 or r[2] > W + 1e-6 or r[3] > H + 1e-6:
            err.append('floorplan: %s %s outside the core %sx%s mm' % (n, list(r), W, H))
        for m, s in items[i + 1:]:
            if min(r[2], s[2]) - max(r[0], s[0]) > 1e-6 and min(r[3], s[3]) - max(r[1], s[1]) > 1e-6:
                err.append('floorplan: %s overlaps %s' % (n, m))
    for b in blocks(arch):
        a = block_area(arch, b)
        if b['name'] in pl and a['per_inst_mm2'] > 0:
            r = pl[b['name']]
            drawn = (r[2] - r[0]) * (r[3] - r[1])
            if drawn < 0.9 * a['per_inst_mm2']:
                warn.append('floorplan: %s drawn %.2f mm2 < estimate %.2f mm2' % (b['name'], drawn, a['per_inst_mm2']))
    wins = []
    for b in blocks(arch):
        for w in b.get('windows', []):
            base, size = addr_of(w['base']), size_of(w['size'])
            if size & (size - 1) or base % size:
                warn.append('window %s/%s %s+%s is not naturally aligned (NAPOT)' % (b['name'], w.get('name', ''), hx(base),
                                                                                   w['size']))
            wins.append((base, base + size, '%s/%s' % (b['name'], w.get('name', ''))))
    wins.sort()
    for a, c in zip(wins, wins[1:]):
        if c[0] < a[1]:
            err.append('address window %s overlaps %s' % (a[2], c[2]))
    ctls = {c['name']: c for c in arch.get('irq_controllers', [])}
    for b in blocks(arch):
        for s in b.get('irq', []):
            for t in s.get('to', []):
                if t not in ctls:
                    err.append('%s irq %s goes to unknown controller %s' % (b['name'], s.get('name'), t))
    for cname, rows in irq_table(arch).items():
        ctl = ctls[cname]
        lps = ctl.get('max_lines_per_block', 16)
        per = {}
        for row in rows:
            per[row[1]] = per.get(row[1], 0) + 1
        for bn, n in per.items():
            if n > lps:
                err.append('%s: block %s needs %d lines > %d per block' % (cname, bn, n, lps))
        need = ctl.get('first_id', 1) + lps * len(per) - 1
        if ctl.get('sources') and per and need > ctl['sources']:
            err.append('%s: highest ID %d > %d sources' % (cname, need, ctl['sources']))
    for p in arch.get('plls', []):
        err.extend(pll_legal(arch, p))
    if arch.get('plls') and not arch.get('pll_spec'):
        warn.append('plls given but no pll_spec: PLL ratios are not checked')
    return err, warn


# ------------------------------------------------------------------ draw.io page specs
def N(nodes, i, label, x, y, w, h, **kw):
    d = dict(id=i, label=label, x=int(round(x)), y=int(round(y)), w=int(round(w)), h=int(round(h)))
    d.update(kw)
    nodes.append(d)
    return d


def notes_node(nodes, lines, x, y, w):
    per_line = max((w - 30) // 9, 40)
    h = 50 + 24 * sum(1 + len(re.sub('<[^>]+>', '', str(t))) // per_line for t in lines)
    N(nodes, 'notes', '<b>Notes</b><br>' + '<br>'.join('%d. %s' % (i + 1, t) for i, t in enumerate(lines)),
      x, y, w, h, kind='text', align='left', verticalAlign='top')
    return y + h


def spec_floorplan(arch):
    W, H = die_size(arch)
    S = arch.get('drawing', {}).get('floorplan_px_per_mm', max(60, min(260, int(1600 / max(W, H)))))
    X0, Y0 = 40, 140
    nodes = []
    N(nodes, 'title', '<b>%s DRAFT FLOORPLAN</b> - core %.2f x %.2f mm, 1 mm = %d px (estimate, not a PD result)'
      % (arch['soc'], W, H, S), 0, 60, max(W * S, 1000), 40, kind='text', align='left')
    pl = placements(arch)
    for b in blocks(arch):
        r = pl[b['name']]
        a = block_area(arch, b)
        drawn = (r[2] - r[0]) * (r[3] - r[1])
        lab = '<b>%s</b><br>est %.2f / drawn %.2f mm2' % (blk_label(b), a['per_inst_mm2'], drawn)
        if (r[3] - r[1]) * S > 100 and (r[2] - r[0]) * S > 200 and b.get('summary'):
            lab += '<br>' + b['summary']
        N(nodes, 'f_' + b['name'].lower(), lab, X0 + r[0] * S + 1, Y0 + r[1] * S + 1, (r[2] - r[0]) * S - 2,
          (r[3] - r[1]) * S - 2, physical=True, gray=False, verticalAlign='top', align='left', spacingLeft=6)
    y = Y0 + H * S + 60
    head = ['Block', 'Logic (kGE)', 'Std-cell (mm2)', 'SRAM (KB)', 'SRAM (mm2)', 'Hard macro (mm2)', 'Est. per inst (mm2)',
            'Inst', 'Source']
    rows = []
    for b in blocks(arch):
        a = block_area(arch, b)
        srcs = sorted({re.sub(r'\s*\(.*?\)', '', ip['source']).strip() for ip in b.get('ips', []) if ip.get('source')})
        rows.append([blk_label(b), '%.0f' % a['kge'], '%.2f' % a['logic_mm2'], '%.0f' % a['sram_kb'], '%.2f' % a['sram_mm2'],
                     '%.2f' % a['macro_mm2'], '%.2f' % a['per_inst_mm2'], str(b.get('instances', 1)), ', '.join(srcs)])
    tot = sum(block_area(arch, b)['total_mm2'] for b in blocks(arch))
    rows.append(['<b>Total</b>', '', '', '', '', '', '<b>%.2f</b>' % tot, '', ''])
    td = '<td style="border:1px solid #000000;padding:2px 4px;">%s</td>'
    html = ('<b>Table 1 - Gate size and area per physical block</b><table style="border-collapse:collapse;">'
            '<tr>' + ''.join(td % ('<b>%s</b>' % h) for h in head) + '</tr>'
            + ''.join('<tr>' + ''.join(td % c for c in r) + '</tr>' for r in rows) + '</table>')
    tw = max(W * S, 1400)
    th = 60 + 26 * (len(rows) + 1)
    N(nodes, 't_gate', html, X0, y, tw, th, kind='text', align='left', verticalAlign='top')
    e = est(arch)
    lines = ['Estimate: std-cell area = kGE x 1000 x %s um2 / utilization %s; SRAM = Mbit x %s mm2/Mbit x (1 + %s halo); '
             'block = (std-cell + SRAM + hard macro) x (1 + %s overhead). Source: %s.'
             % (e['ge_area_um2'], e['util'], e['sram_mm2_per_mbit'], e['sram_halo'], e['block_overhead'],
                arch.get('estimation', {}).get('source', 'TBD'))]
    lines += arch.get('floorplan_notes', [])
    notes_node(nodes, lines, X0, y + th + 40, tw)
    return {'page': 'Draft Floorplan', 'source': 'architecture JSON (%s)' % arch['soc'], 'nodes': nodes, 'edges': []}


def spec_top(arch):
    nodes, edges = [], []
    bus_blocks = [b for b in blocks(arch) if b.get('kind') == 'bus']
    others = [b for b in blocks(arch) if b.get('kind') != 'bus']
    bw, bh, gap = 320, 170, 80
    buses = [b['name'] for b in bus_blocks]
    if not buses:
        raise ValueError('the TOP page needs at least one block of kind "bus"')
    rows = {'above': [], 'between': [], 'below': []}
    for b in others:
        bset = [p['bus'] for p in b.get('ports', []) if p['bus'] in buses]
        if len(buses) > 1 and buses[0] in bset and buses[-1] in bset:
            rows['between'].append(b)
        elif len(buses) > 1 and bset and bset[0] == buses[-1]:
            rows['below'].append(b)
        else:
            rows['above'].append(b)
    ncol = max(len(r) for r in rows.values()) or 1
    width = 140 + ncol * (bw + gap)
    y_above = 140
    y_bus0 = y_above + bh + 120
    y_between = y_bus0 + 60 + 120
    y_bus1 = y_between + bh + 120 if rows['between'] else y_bus0 + 60 + 140
    y_below = y_bus1 + 60 + 120
    N(nodes, 'title', '<b>%s TOP</b> - physical blocks and system buses (every block-to-block link is asynchronous)'
      % arch['soc'], 0, 60, width, 40, kind='text', align='left')
    bus_y = {buses[0]: y_bus0}
    if len(buses) > 1:
        bus_y[buses[-1]] = y_bus1
    for i, bn in enumerate(buses[:2]):
        bb = bus_blocks[i if i == 0 else -1]
        N(nodes, 'bus_' + bb['name'].lower(), '<b>%s</b> %s' % (blk_label(bb), bb.get('summary', '')), 100,
          bus_y[bb['name']], width - 100, 60, physical=True, gray=False)

    def place(row, y):
        for i, b in enumerate(row):
            x = 140 + i * (bw + gap)
            a = block_area(arch, b)
            names = [ip['name'] for ip in b.get('ips', [])]
            ips = ', '.join(names[:3]) + (' +%d more' % (len(names) - 3) if len(names) > 3 else '')
            pll = b.get('crm', {}).get('pll')
            lab = '<b>%s</b><br>%s<br>%sCRM: %s' % (blk_label(b), ips, b['name'], pll or 'no PLL')
            if a['per_inst_mm2']:
                lab += '<br>%.1f mm2' % a['per_inst_mm2']
            N(nodes, 'b_' + b['name'].lower(), lab, x, y, bw, bh, physical=True, gray=False)
    place(rows['above'], y_above)
    place(rows['between'], y_between)
    place(rows['below'], y_below)
    pos = {n['id']: n for n in nodes}
    bounds = []
    ys = [y_above + bh + 60, y_bus0 + 60 + 60]
    if rows['between'] or len(buses) > 1:
        ys += [y_between + bh + 60 if rows['between'] else y_bus0 + 60 + 70, y_bus1 + 60 + 60]
    for yb in sorted(set(ys)):
        bounds.append([60, yb, width + 20, yb])
    for b in others:
        me = pos['b_' + b['name'].lower()]
        ports = [p for p in b.get('ports', []) if 'bus_' + p['bus'].lower() in pos]
        for k, p in enumerate(ports):
            bus = pos['bus_' + p['bus'].lower()]
            x = me['x'] + me['w'] * (k + 1) / (len(ports) + 1)
            down = bus['y'] > me['y']
            mine = 'b_' + b['name'].lower()
            if p.get('role', 'S') == 'M':
                src, dst, fs, ts = mine, bus['id'], ('B' if down else 'T'), ('T' if down else 'B')
            else:
                src, dst, fs, ts = bus['id'], mine, ('T' if down else 'B'), ('B' if down else 'T')
            edges.append({'from': src, 'to': dst, 'from_side': fs, 'to_side': ts, 'at': int(x), 'kind': 'bus'})
    if len(buses) > 1:
        a, c = pos['bus_' + buses[0].lower()], pos['bus_' + buses[-1].lower()]
        edges.append({'from': a['id'], 'to': c['id'], 'from_side': 'B', 'to_side': 'T', 'at': 115, 'kind': 'bus'})
        edges.append({'from': c['id'], 'to': a['id'], 'from_side': 'T', 'to_side': 'B', 'at': 135, 'kind': 'bus'})
    ymax = max(n['y'] + n['h'] for n in nodes)
    notes_node(nodes, arch.get('top_notes', []) + ['Arrows point from manager to subordinate. Each link is a two-half '
                                                   'asynchronous bridge with one half in each block.'], 0, ymax + 60, width)
    return {'page': 'TOP', 'source': 'architecture JSON (%s)' % arch['soc'], 'nodes': nodes, 'edges': edges,
            'boundaries': bounds}


def spec_block(arch, name):
    b = next((bb for bb in blocks(arch) if bb['name'] == name), None)
    if b is None:
        raise KeyError('block %s not found' % name)
    B = b['name']
    nodes, edges, bounds = [], [], []
    ports = b.get('ports', [])
    ips = b.get('ips', [])
    lane, y0 = 110, 230
    y_lane_end = y0 + max(len(ports), 1) * lane
    y_ip_end = y0 + max(len(ips), 1) * 90
    y_csr = max(y_lane_end, y_ip_end) + 40
    top, frame_h = 120, y_csr + 140 - 120
    fx = 410
    sb_w = max(110, int(len(B + 'SBUS') * 13) + 24)
    ipx = 720 + sb_w + 60
    fw = max(1040, ipx + 290 - fx)
    N(nodes, 'title', '<b>%s - %s</b> (block diagram, generic physical block structure)' % (blk_label(b), b.get('full', B)),
      0, 40, 1700, 40, kind='text', align='left')
    N(nodes, 'blkbus', 'BUS side (BUS clock)', 0, top, 380, frame_h, physical=True, verticalAlign='bottom')
    N(nodes, 'bus', 'BUS', 20, y0 - 20, 60, y_csr - y0 + 100, align='center')
    N(nodes, 'frame', '%s (%s clock)' % (blk_label(b), B), fx, top, fw, frame_h, physical=True, gray=False,
      verticalAlign='bottom')
    bounds.append([395, top - 10, 395, top + frame_h + 10])
    bounds.append([fx + fw + 15, top - 10, fx + fw + 15, top + frame_h + 10])
    N(nodes, 'sbus', '%sSBUS' % B, 720, y0 - 20, sb_w, max(y_lane_end, y_ip_end) - y0 + 10, align='center', gray=False)

    def lane_nodes(k, y, tag, busname):
        N(nodes, 'ps%s' % k, 'P', 120, y + 5, 50, 50)
        N(nodes, 'hs%s' % k, '%s half<br>(%s)' % (tag, busname), 210, y, 140, 60)
        N(nodes, 'hb%s' % k, '%s half<br>(%s)' % (tag, B), 440, y, 140, 60, gray=False)
        N(nodes, 'pb%s' % k, 'P', 620, y + 5, 50, 50, gray=False)

    for k, p in enumerate(ports):
        y = y0 + k * lane
        lane_nodes(k, y, p.get('protocol', 'AXI4'), p['bus'])
        chain = ['bus', 'ps%s' % k, 'hs%d' % k, 'hb%d' % k, 'pb%d' % k, 'sbus']
        if p.get('role', 'S') == 'M':
            chain = chain[::-1]
            edges += [{'from': a, 'to': c, 'from_side': 'L', 'to_side': 'R', 'kind': 'bus'} for a, c in zip(chain, chain[1:])]
        else:
            edges += [{'from': a, 'to': c, 'kind': 'bus'} for a, c in zip(chain, chain[1:])]
    for i, ip in enumerate(ips):
        q = ' x%d' % ip['qty'] if ip.get('qty', 1) > 1 else ''
        N(nodes, 'ip%d' % i, '%s%s' % (ip['name'], q), ipx, y0 + i * 90, 250, 60, gray=False, dashed=bool(ip.get('optional')))
        if ip.get('role') == 'M':
            edges.append({'from': 'ip%d' % i, 'to': 'sbus', 'from_side': 'L', 'to_side': 'R', 'kind': 'bus'})
        else:
            edges.append({'from': 'sbus', 'to': 'ip%d' % i, 'kind': 'bus'})
    nirq = sum(s.get('lines', 1) for s in b.get('irq', []))
    lane_nodes('c', y_csr, 'AXI4-Lite', 'CSR')
    N(nodes, 'csr', '%sCSR<br>+ IRQ combiner (%d irq)' % (B, nirq), 720, y_csr, 280, 60, gray=False)
    chain = ['bus', 'psc', 'hsc', 'hbc', 'pbc', 'csr']
    edges += [{'from': a, 'to': c, 'kind': 'bus'} for a, c in zip(chain, chain[1:])]
    tos = sorted({t for s in b.get('irq', []) for t in s.get('to', [])})
    N(nodes, 'irqo', 'IRQ to %s' % (', '.join(tos) or 'TBD'), fx + fw + 50, y_csr, 240, 60, dashed=True)
    edges.append({'from': 'csr', 'to': 'irqo', 'kind': 'irq'})
    crm = b.get('crm', {})
    N(nodes, 'crm', '%sCRM<br>%s' % (B, ('with ' + crm['pll']) if crm.get('pll') else 'no PLL'), fx + fw - 260, top + 30, 220,
      60, gray=False)
    if crm.get('parent'):
        N(nodes, 'crmin', 'from %sCRM' % crm['parent'], fx + fw + 50, top + 30, 240, 60, dashed=True)
        edges.append({'from': 'crmin', 'to': 'crm', 'from_side': 'L', 'to_side': 'R', 'kind': 'crm'})
    else:
        osc = arch.get('oscillator', {})
        N(nodes, 'crmin', 'from %s %s MHz' % (osc.get('name', 'XTAL OSC'), osc.get('mhz', 'TBD')), fx + fw + 50, top + 30,
          240, 60, dashed=True)
        edges.append({'from': 'crmin', 'to': 'crm', 'from_side': 'L', 'to_side': 'R', 'kind': 'crm'})
    lines = ['Every block-to-block link is an async bridge with two halves, one in each block on the clock of its own block; '
             'P is a pipeline stage whose depth is a parameter.',
             '%sCSR includes the IRQ combiner: %d interrupt inputs, level outputs to %s.' % (B, nirq, ', '.join(tos) or 'TBD'),
             '%sCRM: %s; controlled by %s. Every IP has a reset synchroniser (RSYNC) on each clock it uses.'
             % (B, ('PLL ' + crm['pll']) if crm.get('pll') else 'no PLL', (crm.get('parent') or 'none (root)') + 'CRM')]
    if not crm.get('parent'):
        lines.append('%sCRM is the root CRM: it receives the oscillator and controls the downstream CRMs (Clock Reset '
                     'Network tab), so it has no connector on this page.' % B)
    lines += b.get('notes', [])
    notes_node(nodes, lines, 0, top + frame_h + 40, fx + fw + 290)
    return {'page': b.get('page', '%s Block' % B), 'block': {'name': B, 'frame': 'frame'},
            'source': 'architecture JSON (%s)' % arch['soc'], 'nodes': nodes, 'edges': edges, 'boundaries': bounds}


def spec_booting(arch):
    """One row per actor, one column per step; edges run in the gaps between rows and columns."""
    boot = arch.get('boot', {})
    actors = boot.get('actors', [])
    steps = boot.get('steps', [])
    if not actors or not steps:
        raise ValueError('boot.actors and boot.steps are needed for the booting page')
    nodes, edges = [], []
    col_w, sw, gap = 360, 270, 60
    lane_h = gap + 24 * max(2 + len(s.get('lines', [])) for s in steps)
    top0 = 140
    width = 260 + len(steps) * col_w
    N(nodes, 'title', '<b>%s BOOTING FLOW</b> - one row per actor, steps run left to right' % arch['soc'],
      0, 40, width, 40, kind='text', align='left')
    lane_of = {a: i for i, a in enumerate(actors)}
    for a, i in lane_of.items():
        N(nodes, 'lane%d' % i, '<b>%s</b>' % a, 0, top0 + i * lane_h, 200, lane_h - gap, kind='text', align='left')
    ids = [s['id'] for s in steps]
    for k, s in enumerate(steps):
        if s['actor'] not in lane_of:
            raise KeyError('boot step %s: actor %s is not in boot.actors' % (s['id'], s['actor']))
        i = lane_of[s['actor']]
        lab = '<b>%s</b><br>%s' % (s.get('title', s['id']), '<br>'.join('- ' + t for t in s.get('lines', [])))
        N(nodes, 's_' + s['id'], lab, 260 + k * col_w, top0 + i * lane_h, sw, lane_h - gap, gray=False,
          align='left', spacingLeft=6)
    pos = {n['id']: n for n in nodes}
    links = []
    for s in steps:
        for nx in s.get('next', []):
            if nx not in ids:
                raise KeyError('boot step %s: next step %s not found' % (s['id'], nx))
            links.append((s['id'], nx))
    outs = {i: [l for l in links if l[0] == i] for i in ids}
    ins = {i: [l for l in links if l[1] == i] for i in ids}
    row_used = {}
    for l in links:
        a, c = pos['s_' + l[0]], pos['s_' + l[1]]
        no, ni = len(outs[l[0]]), len(ins[l[1]])
        io, ii = outs[l[0]].index(l), ins[l[1]].index(l)
        if no == 1 and ni == 1 and a['y'] == c['y'] and ids.index(l[1]) == ids.index(l[0]) + 1:
            edges.append({'from': a['id'], 'to': c['id']})
            continue
        fo, fi = (io + 1) / (no + 1.0), (ii + 1) / (ni + 1.0)
        if ni == 1 and a['y'] == c['y'] and ids.index(l[1]) == ids.index(l[0]) + 1:
            fi = fo
        ya, yc = a['y'] + a['h'] * fo, c['y'] + c['h'] * fi
        x1 = a['x'] + a['w'] + 12 + 10 * io
        x2 = c['x'] - 12 - 10 * ii
        if ids.index(l[1]) == ids.index(l[0]) + 1 and abs(ya - yc) < 1:
            edges.append({'from': a['id'], 'to': c['id'], 'exit': [1, fo], 'entry': [0, fi]})
            continue
        if ids.index(l[1]) == ids.index(l[0]) + 1:
            pts = [[x1, ya], [x1, yc]]
        else:
            lane_top = c['y']
            k = row_used.get(lane_top, 0)
            row_used[lane_top] = k + 1
            yg = lane_top - gap / 2 + 12 * ((k % 3) - 1)
            pts = [[x1, ya], [x1, yg], [x2, yg], [x2, yc]]
        edges.append({'from': a['id'], 'to': c['id'], 'points': pts, 'exit': [1, fo], 'entry': [0, fi]})
    ymax = max(n['y'] + n['h'] for n in nodes)
    notes_node(nodes, boot.get('notes', []) or ['The boot flow is a proposal; see the pre-analysis report.'], 0, ymax + 60,
               max(width, 1200))
    return {'page': 'Booting Flow', 'source': 'architecture JSON (%s)' % arch['soc'], 'nodes': nodes, 'edges': edges}


def spec_crm(arch):
    """CRM tree: one row per depth, parent above children; floorplan position is written in each label."""
    nodes, edges = [], []
    bl = {b['name']: b for b in blocks(arch)}
    kids = {n: [] for n in bl}
    root = None
    for b in blocks(arch):
        p = b.get('crm', {}).get('parent')
        if p:
            kids[p].append(b['name'])
        else:
            root = b['name']
    if root is None:
        raise ValueError('no root CRM (crm.parent null)')
    pl = placements(arch)
    for n in kids:
        kids[n].sort(key=lambda c: (pl[c][0] + pl[c][2]) / 2)
    cw, ch = 160, 60
    pw = max([120] + [len(b.get('crm', {}).get('pll') or '') * 13 + 24 for b in blocks(arch)])

    def slot(n):
        return cw + (pw + 50 if bl[n].get('crm', {}).get('pll') else 0) + 70

    def width(n):
        return max(slot(n), sum(width(c) for c in kids[n]))

    xs = {}

    def assign(n, x0):
        w = width(n)
        xs[n] = x0 + (w - slot(n) + 70) / 2
        x = x0
        for c in kids[n]:
            assign(c, x)
            x += width(c)

    assign(root, 60)
    depth = {root: 0}
    order = [root]
    for n in order:
        for c in kids[n]:
            depth[c] = depth[n] + 1
            order.append(c)
    y_of = lambda d: 260 + d * 300
    total_w = width(root) + 120
    N(nodes, 'title', '<b>%s CLOCK RESET NETWORK</b> - CRM tree; arrows run from the upstream CRM to the downstream CRM'
      % arch['soc'], 0, 60, max(total_w, 1200), 40, kind='text', align='left')
    for n in order:
        b = bl[n]
        pll = b.get('crm', {}).get('pll')
        N(nodes, 'crm_' + n.lower(), '%sCRM<br>%s' % (n, 'with PLL' if pll else 'no PLL'), xs[n], y_of(depth[n]), cw, ch,
          gray=False)
        if pll:
            N(nodes, 'pll_' + n.lower(), pll, xs[n] + cw + 50, y_of(depth[n]), pw, ch, gray=True)
            edges.append({'from': 'pll_' + n.lower(), 'to': 'crm_' + n.lower(), 'from_side': 'L', 'to_side': 'R', 'kind': 'crm'})
    osc = arch.get('oscillator', {})
    N(nodes, 'osc', '%s<br>%s MHz' % (osc.get('name', 'XTAL OSC'), osc.get('mhz', 'TBD')), xs[root], 130, cw, ch, gray=True)
    edges.append({'from': 'osc', 'to': 'crm_' + root.lower(), 'from_side': 'B', 'to_side': 'T', 'kind': 'crm'})
    for n in order:
        cs = kids[n]
        if not cs:
            continue
        px, py = xs[n], y_of(depth[n]) + ch
        k_n = len(cs)
        exits = [px + cw * (k + 1) / (k_n + 1) for k in range(k_n)]
        left = [k for k in range(k_n) if xs[cs[k]] + cw / 2 < exits[k] - 1]
        right = [k for k in range(k_n) if xs[cs[k]] + cw / 2 > exits[k] + 1]
        ybase = py + 40
        step = min(16, int(160 / max(k_n, 1)))
        for k, c in enumerate(cs):
            cx = xs[c] + cw / 2
            src, dst = 'crm_' + n.lower(), 'crm_' + c.lower()
            if k in left:
                yk = ybase + step * left.index(k)
            elif k in right:
                yk = ybase + step * (len(right) - 1 - right.index(k))
            else:
                edges.append({'from': src, 'to': dst, 'points': [[exits[k], ybase]], 'exit': [(k + 1) / (k_n + 1), 1],
                              'entry': [0.5, 0], 'kind': 'crm'})
                continue
            edges.append({'from': src, 'to': dst, 'points': [[exits[k], yk], [cx, yk]], 'exit': [(k + 1) / (k_n + 1), 1],
                          'entry': [0.5, 0], 'kind': 'crm'})
    ymax = max(n['y'] + n['h'] for n in nodes)
    where = '; '.join('%sCRM in %s at (%.1f, %.1f) mm' % (n, blk_label(bl[n]), (pl[n][0] + pl[n][2]) / 2,
                                                           (pl[n][1] + pl[n][3]) / 2) for n in order)
    lines = ['Every reset leaves a CRM asynchronously; every IP has a reset synchroniser (RSYNC) on each clock it uses.',
             'Root CRM: %sCRM (oscillator %s MHz). A CRM without a PLL divides and gates the clock it receives from its parent.'
             % (root, osc.get('mhz', 'TBD')),
             'Floorplan position of each CRM (Draft Floorplan tab, core coordinates): ' + where + '.']
    lines += arch.get('crm_notes', [])
    notes_node(nodes, lines, 0, ymax + 60, max(total_w, 1200))
    return {'page': 'Clock Reset Network', 'source': 'architecture JSON (%s)' % arch['soc'], 'nodes': nodes, 'edges': edges}


# ------------------------------------------------------------------ workbooks
GS_HEAD = ['No.', 'IP / instance', 'Category', 'Qty', 'Std-cell area per inst (um2, DC report_area: Combinational + '
           'Noncombinational)', 'Memory per inst (KB)', 'Memory macro config (words x bits, ports, count)',
           'Hard macro per inst (mm2)', 'Hard macro W x H (um)', 'Owner status', 'Data source / evidence (DC report file, '
           'library corner, clock constraint; datasheet)', 'Block owner', 'Date', 'Owner notes', 'Total std-cell area (um2)',
           'Total memory (KB)', 'Logic area (mm2)', 'Memory area (mm2)', 'Hard macro area (mm2)', 'Estimated area (mm2)',
           'PD area per inst (mm2)', 'PD W x H (um)', 'Utilization used', 'Placement / pin / edge constraint', 'PD status',
           'PD engineer', 'Date', 'PD comments', 'Area used (mm2): PD if filled, else estimate']
OWNER_STATUS = ['Not started', 'Assumption', 'RTL synthesis', 'Vendor data', 'Final']
PD_STATUS = ['Not reviewed', 'Accepted', 'Needs update', 'Re-estimated by PD', 'Final']
CATEGORIES = ['Logic', 'CPU core', 'SRAM', 'ROM', 'Register file', 'PHY', 'PLL', 'Analog', 'OTP', 'IO / pad', 'Bridge half',
              'Other']


def wb_info(arch, kind):
    common = arch.get('workbooks', {}).get('common', {})
    own = arch.get('workbooks', {}).get(kind, {})
    return {k: list(common.get(k, [])) + list(own.get(k, [])) for k in ('inputs', 'assumptions', 'requests')}


def build_gatesize(arch, arch_path):
    e = est(arch)
    summ, r = X.build_summary_sheet(meta(arch, arch_path), wb_info(arch, 'gate_size'), WB_KINDS['gate_size'])
    tech = X.Sheet('Technology')
    tech.widths = {1: 14, 2: 44, 3: 12, 4: 10, 5: 60}
    tech.put(1, 1, 'Technology and estimation parameters (named cells used by every block sheet)', 'title')
    tech.row(3, ['Name', 'Parameter', 'Value', 'Unit', 'Source / status'], 'head')
    params = [('GE_AREA', 'Area of 1 gate equivalent (NAND2 X1)', e['ge_area_um2'], 'um2'),
              ('UTIL', 'Placement utilization', e['util'], 'ratio'),
              ('SRAM_DENS', 'SRAM macro density incl. periphery', e['sram_mm2_per_mbit'], 'mm2/Mbit'),
              ('SRAM_HALO', 'SRAM halo and channel', e['sram_halo'], 'ratio'),
              ('BLOCK_OVH', 'Block overhead (CRM, CSR, bridges, routing)', e['block_overhead'], 'ratio')]
    names = {}
    src = arch.get('estimation', {}).get('source', 'TBD')
    for i, (k, d, v, u) in enumerate(params):
        rr = 4 + i
        tech.row(rr, [k, d, None, u, src])
        tech.put(rr, 3, v if v is not None else '', 'input')
        names[k] = 'Technology!$C$%d' % rr
    tech.put(10, 1, 'Technology node: %s' % arch.get('technology', {}).get('node', 'TBD (not given in the input)'), 'plain')
    sheets = [summ, tech]
    srow = r + 1
    summ.put(srow, 1, '4. Area per physical block (from the block sheets)', 'section')
    summ.merges.append('A%d:F%d' % (srow, srow))
    summ.row(srow + 1, ['#', 'Block', 'Instances', 'Total std-cell per inst (um2)', 'Estimate per inst incl. overhead (mm2)',
                        'Area used, all instances (mm2)'], 'head')
    rr = srow + 2
    for bi, b in enumerate(blocks(arch)):
        sh = X.Sheet(b['name'])
        sh.widths = {1: 5, 2: 34, 3: 12, 4: 6, 5: 16, 6: 10, 7: 20, 8: 11, 9: 13, 10: 14, 11: 30, 12: 12, 13: 10, 14: 30,
                     15: 13, 16: 10, 17: 10, 18: 10, 19: 10, 20: 11, 21: 11, 22: 12, 23: 9, 24: 22, 25: 15, 26: 12, 27: 10,
                     28: 30, 29: 13}
        sh.put(1, 1, '%s - IP gate size and area (one row per IP)' % blk_label(b), 'title')
        sh.put(2, 1, 'Instances of this block on the die: %d. Columns A-N: block owner; U-AB: PD team; O-T and AC: formulas, '
               'do not edit.' % b.get('instances', 1), 'plain')
        sh.put(3, 1, 'Column E: area of the IP synthesized alone, from Design Compiler report_area = Combinational area + '
               'Noncombinational area (um2). Do not include Macro/Black Box area (SRAM goes to F/G, hard macros to H) or Net '
               'Interconnect area. Record the report file, library corner and clock constraint in column K.', 'plain')
        sh.put(4, 1, 'Block owner fills', 'section')
        sh.merges.append('A4:N4')
        sh.put(4, 15, 'Estimate (formulas, Technology sheet)', 'section')
        sh.merges.append('O4:T4')
        sh.put(4, 21, 'PD team fills', 'section')
        sh.merges.append('U4:AB4')
        sh.put(4, 29, 'Result', 'section')
        sh.row(5, GS_HEAD, 'head')
        ips = b.get('ips', [])
        nrow = max(len(ips) + 6, 12)
        last = 5 + nrow
        for i in range(nrow):
            f = 6 + i
            ip = ips[i] if i < len(ips) else {}
            area = ip.get('area_um2')
            if area is None and ip.get('kge') is not None and e['ge_area_um2']:
                area = round(ip['kge'] * 1000 * e['ge_area_um2'])
            stat = ''
            if ip:
                stat = ip.get('status', 'Assumption' if (area or ip.get('sram_kb') or ip.get('macro_mm2')) else 'Not started')
            vals = [i + 1, ip.get('name', ''), ip.get('category', ''), ip.get('qty', '') if ip else '',
                    area if area is not None else '', ip.get('sram_kb', ''), ip.get('sram_config', ''), ip.get('macro_mm2', ''),
                    ip.get('macro_wh', ''), stat, ip.get('source', ''), '', '', ip.get('note', '')]
            for c, v in enumerate(vals, 1):
                sh.put(f, c, v, 'input' if 5 <= c <= 9 and v == '' else 'cell')
            sh.put(f, 15, '=IF(OR(D{0}="",E{0}=""),"",D{0}*E{0})'.format(f), 'num')
            sh.put(f, 16, '=IF(OR(D{0}="",F{0}=""),"",D{0}*F{0})'.format(f), 'num')
            sh.put(f, 17, '=IF(O{0}="","",O{0}/UTIL/1000000)'.format(f), 'num')
            sh.put(f, 18, '=IF(P{0}="","",P{0}*8/1024*SRAM_DENS*(1+SRAM_HALO))'.format(f), 'num')
            sh.put(f, 19, '=IF(OR(D{0}="",H{0}=""),"",D{0}*H{0})'.format(f), 'num')
            sh.put(f, 20, '=IF(COUNT(Q{0}:S{0})=0,"",SUM(Q{0}:S{0}))'.format(f), 'num')
            for c in range(21, 29):
                sh.put(f, c, 'Not reviewed' if c == 25 and ip else '', 'cell')
            sh.put(f, 29, '=IF(AND(U{0}<>"",D{0}<>""),D{0}*U{0},T{0})'.format(f), 'num')
        tr = last + 1
        sh.put(tr, 2, 'Total per instance', 'key')
        for c in (15, 16, 17, 18, 19, 20, 29):
            L = X.col_letter(c)
            sh.put(tr, c, '=SUM(%s6:%s%d)' % (L, L, last), 'num')
        sh.put(tr + 1, 2, 'Total per instance incl. block overhead (mm2)', 'key')
        sh.put(tr + 1, 20, '=T%d*(1+BLOCK_OVH)' % tr, 'num')
        sh.put(tr + 1, 29, '=AC%d*(1+BLOCK_OVH)' % tr, 'num')
        sh.lists = [('C6:C%d' % last, CATEGORIES), ('J6:J%d' % last, OWNER_STATUS), ('Y6:Y%d' % last, PD_STATUS)]
        sh.freeze = (5, 2)
        sheets.append(sh)
        q = "'%s'" % sh.name
        summ.row(rr, [bi + 1, blk_label(b), b.get('instances', 1)])
        summ.put(rr, 4, '=%s!O%d' % (q, tr), 'num')
        summ.put(rr, 5, '=%s!T%d' % (q, tr + 1), 'num')
        summ.put(rr, 6, '=C%d*%s!AC%d' % (rr, q, tr + 1), 'num')
        rr += 1
    summ.put(rr, 2, 'Total (die, blocks only)', 'key')
    summ.put(rr, 6, '=SUM(F%d:F%d)' % (srow + 2, rr - 1), 'num')
    return sheets, names


def build_intmap(arch, arch_path):
    summ, r = X.build_summary_sheet(meta(arch, arch_path), wb_info(arch, 'interrupt_map'), WB_KINDS['interrupt_map'])
    sheets = [summ]
    table = irq_table(arch)
    ctls = {c['name']: c for c in arch.get('irq_controllers', [])}
    chk = X.Sheet('Capacity_Check')
    chk.widths = {1: 16, 2: 22, 3: 14, 4: 14, 5: 12, 6: 12, 7: 10, 8: 50}
    chk.put(1, 1, 'Interrupt controller capacity check', 'title')
    chk.row(3, ['Controller', 'CPU / targets', 'Sources (max ID)', 'Blocks (slots)', 'Lines used', 'Highest ID', 'Result',
                'Notes'], 'head')
    cr = 4
    for cname, rows in table.items():
        ctl = ctls[cname]
        lps = ctl.get('max_lines_per_block', 16)
        sh = X.Sheet(cname)
        sh.widths = {1: 6, 2: 12, 3: 6, 4: 8, 5: 28, 6: 10, 7: 10, 8: 50, 9: 34}
        sh.put(1, 1, '%s - interrupts to %s (%s)' % (arch['soc'], cname, ctl.get('cpu', 'CPU TBD')), 'title')
        sh.put(2, 1, 'ID = %d + %d x slot + line. Each physical block owns one slot of %d level lines from the IRQ combiner '
               'of its <block>CSR; one interrupt per small peripheral.' % (ctl.get('first_id', 1), lps, lps), 'plain')
        sh.row(4, ['Slot', 'Block', 'Line', 'ID', 'Source', 'Type', 'Polarity', 'Description', 'Source / reason'], 'head')
        rr = 5
        for slot, bn, line, iid, s, k in rows:
            nm = s.get('name', '') + ('[%d]' % k if s.get('lines', 1) > 1 else '')
            sh.row(rr, [slot, bn, line, iid, nm, s.get('type', 'level'), s.get('polarity', 'high'), s.get('desc', ''),
                        s.get('source', '')])
            rr += 1
        sh.freeze = (4, 0)
        sheets.append(sh)
        per = {}
        for row in rows:
            per[row[1]] = per.get(row[1], 0) + 1
        highest = ctl.get('first_id', 1) + lps * len(per) - 1 if per else 0
        ok = (not ctl.get('sources') or highest <= ctl['sources']) and all(v <= lps for v in per.values())
        chk.row(cr, [cname, '%s / %s' % (ctl.get('cpu', 'TBD'), ctl.get('targets', 'TBD')), ctl.get('sources', 'TBD'),
                     len(per), len(rows), highest, 'OK' if ok else 'NOT OK', ctl.get('note', '')])
        cr += 1
    sheets.append(chk)
    return sheets


def save_book(sheets, out, writer, force, names=None):
    out = Path(out)
    if out.exists() and not force:
        raise FileExistsError('%s exists; pass --force to overwrite it (a backup is kept). A workbook that holds hand-filled '
                              'data must be edited in place instead' % out)
    wname, fn = X.pick_writer(writer)
    b = backup(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fn(sheets, out, names)
    return wname, b


# ------------------------------------------------------------------ consistency
def drawio_pages(path):
    root = ET.parse(str(path)).getroot()
    pages = []
    for d in root.iter('diagram'):
        m = d.find('mxGraphModel')
        if m is None and (d.text or '').strip():
            raw = zlib.decompress(base64.b64decode(d.text), -15).decode('utf-8')
            m = ET.fromstring(urllib.parse.unquote(raw))
        labels = []
        if m is not None:
            for c in m.iter('mxCell'):
                v = (c.get('value') or '').replace('&nbsp;', ' ')
                labels.append(re.sub(r'\s+', ' ', re.sub('<[^>]+>', ' ', v)))
        pages.append((d.get('name'), ' '.join(labels)))
    return pages


def consistency(arch, drawio, xdir):
    err, warn = [], []
    bl = blocks(arch)
    if drawio:
        pages = drawio_pages(drawio)
        names = [p[0] for p in pages]
        want = ['Draft Floorplan', 'TOP'] + [b.get('page', '%s Block' % b['name']) for b in bl] + \
            ['Booting Flow', 'Clock Reset Network']
        missing = [w for w in want if w not in names]
        if missing:
            err.append('draw.io pages missing: %s' % ', '.join(missing))
        present = [n for n in names if n in want]
        if present != [w for w in want if w in present]:
            err.append('draw.io page order is %s, expected %s' % (present, want))
        text = dict(pages)
        for pg in ('Draft Floorplan', 'TOP', 'Clock Reset Network'):
            if pg in text:
                for b in bl:
                    if blk_label(b) not in text[pg]:
                        err.append('page %s does not show block %s' % (pg, blk_label(b)))
        for b in bl:
            pg = b.get('page', '%s Block' % b['name'])
            if pg in text:
                for ip in b.get('ips', []):
                    if ip['name'] not in text[pg]:
                        warn.append('page %s does not show IP %s' % (pg, ip['name']))
                for part in ('CRM', 'CSR'):
                    if '%s%s' % (b['name'], part) not in text[pg]:
                        err.append('page %s has no %s%s' % (pg, b['name'], part))
    if xdir:
        xd = Path(xdir)
        books = {}
        for kind in WB_KINDS:
            f = arch.get('workbooks', {}).get(kind, {}).get('file')
            if not f:
                warn.append('workbooks.%s.file not set; not checked' % kind)
                continue
            p = xd / f
            if not p.is_file():
                err.append('workbook %s (%s) not found' % (p.name, kind))
                continue
            order, cells = X.read_xlsx(p)
            books[kind] = (order, cells)
            if not order or order[0] != 'Summary':
                err.append('%s: first sheet is %s, expected Summary' % (p.name, order[0] if order else 'none'))
            else:
                txt = ' '.join(cells['Summary'].values())
                for sec in ('Input conditions', 'assumptions', 'Information requested'):
                    if sec not in txt:
                        err.append('%s: Summary lacks the section "%s"' % (p.name, sec))
        if 'gate_size' in books:
            for b in bl:
                if b['name'] not in books['gate_size'][0]:
                    err.append('gate size workbook has no sheet %s' % b['name'])
        if 'interrupt_map' in books:
            order, cells = books['interrupt_map']
            for cname, rows in irq_table(arch).items():
                if cname not in order:
                    err.append('interrupt map has no sheet %s' % cname)
                    continue
                got = {v for (rr, cc), v in cells[cname].items() if cc == 4 and rr > 4}
                for row in rows:
                    if str(row[3]) not in got:
                        err.append('interrupt map %s lacks ID %d (%s)' % (cname, row[3], row[4].get('name')))
        if 'memory_map' in books:
            txt = ' '.join(' '.join(c.values()) for c in books['memory_map'][1].values()).upper().replace('_', '')
            for b in bl:
                for w in b.get('windows', []):
                    if '%08X' % addr_of(w['base']) not in txt:
                        err.append('memory map does not show base %s of %s/%s' % (hx(addr_of(w['base'])), b['name'],
                                                                                   w.get('name', '')))
        if 'clock_reset' in books:
            txt = ' '.join(' '.join(c.values()) for c in books['clock_reset'][1].values())
            for b in bl:
                for c in b.get('crm', {}).get('clocks', []):
                    if c['name'] not in txt:
                        err.append('clock/reset workbook does not list clock %s of %s' % (c['name'], b['name']))
    return err, warn


# ------------------------------------------------------------------ actions
def a_ready(_a):
    miss = []
    for s in ('vlsit-physical-block-diagram', 'vlsit-soc-address-map', 'vlsit-soc-clock-reset-info'):
        ok = (SKILL.parent / s / 'SKILL.md').is_file()
        print('%-30s %s' % (s, 'present' if ok else 'MISSING'))
        if not ok:
            miss.append(s)
    try:
        import openpyxl  # noqa: F401  optional
        print('%-30s present (optional)' % 'openpyxl')
    except ImportError:
        print('%-30s absent (optional; the stdlib writer is used)' % 'openpyxl')
    print('NOT READY: missing %s' % ', '.join(miss) if miss else 'READY')
    return 3 if miss else 0


def a_init(a):
    out = Path(a.out)
    soc = a.soc
    if not re.match(r'^[A-Za-z0-9_\-]+$', soc):
        return fail('the SoC name may hold letters, digits, _ and - only')
    tpl = SKILL / 'reference'
    today = datetime.date.today().isoformat()
    jobs = [(tpl / 'vlsit_research_report.md.tpl', out / 'research' / ('%s_research_report.md' % soc)),
            (tpl / 'vlsit_pre_analysis_report.md.tpl', out / 'spec' / ('%s_pre_analysis_report.md' % soc)),
            (tpl / 'vlsit_example_arch.json', out / 'spec' / 'src' / ('%s_arch.json' % soc))]
    for _, dst in jobs:
        if dst.exists() and not a.force:
            return fail('%s exists; pass --force to overwrite it (a backup is kept)' % dst)
    for d in ('research/sources', 'spec/src'):
        (out / d).mkdir(parents=True, exist_ok=True)
    for src, dst in jobs:
        txt = src.read_text(encoding='utf-8')
        if src.suffix == '.json':
            data = json.loads(txt)
            data['soc'], data['date'], data['author'] = soc, today, a.author
            for v in data.get('workbooks', {}).values():
                if 'file' in v:
                    v['file'] = v['file'].replace('DEMO1', soc)
            txt = json.dumps(data, indent=1, ensure_ascii=False)
        else:
            txt = (txt.replace('{{SOC}}', soc).replace('{{DATE}}', today).replace('{{AUTHOR}}', a.author or 'TBD')
                   .replace('{{LANG}}', a.lang))
        backup(dst)
        dst.write_text(txt, encoding='utf-8')
    print('OK: %s initialised in %s (research/, spec/, spec/src/; 2 report skeletons; starter architecture JSON copied from '
          'the example - replace its content)' % (soc, out))
    return 0


def a_check(a):
    arch = load(a.arch)
    err, warn = check_arch(arch)
    for w in warn:
        print('WARN: ' + w)
    for e in err:
        print('ERROR: ' + e)
    print('RESULT: %s (%d errors, %d warnings, %d blocks)' % ('PASS' if not err else 'FAIL', len(err), len(warn),
                                                               len(blocks(arch))))
    return 1 if err else 0


def a_estimate(a):
    arch = load(a.arch)
    W, H = die_size(arch)
    print('%-10s %9s %9s %9s %9s %9s %5s' % ('block', 'kGE', 'logic', 'sram', 'macro', 'per_inst', 'inst'))
    tot = 0
    for b in blocks(arch):
        r = block_area(arch, b)
        tot += r['total_mm2']
        print('%-10s %9.0f %9.3f %9.3f %9.3f %9.3f %5d' % (b['name'], r['kge'], r['logic_mm2'], r['sram_mm2'], r['macro_mm2'],
                                                        r['per_inst_mm2'], b.get('instances', 1)))
    print('TOTAL blocks %.2f mm2 (mm2 columns); core %.2f x %.2f mm = %.2f mm2' % (tot, W, H, W * H))
    return 0


def a_spec(a):
    arch = load(a.arch)
    fn = {'floorplan': spec_floorplan, 'top': spec_top, 'booting': spec_booting, 'crm': spec_crm}
    if a.page == 'block':
        if not a.block:
            return fail('--block is required for the block page')
        sp = spec_block(arch, a.block)
    else:
        sp = fn[a.page](arch)
    write_json(sp, a.out, a.force)
    print('OK: wrote %s (page "%s", %d nodes, %d edges); draw it with vlsit-physical-block-diagram generate, check, render'
          % (a.out, sp['page'], len(sp['nodes']), len(sp['edges'])))
    return 0


def a_gatesize(a):
    arch = load(a.arch)
    sheets, names = build_gatesize(arch, a.arch)
    w, b = save_book(sheets, a.out, a.writer, a.force, names)
    print('OK: wrote %s (writer %s, %d sheets)%s' % (a.out, w, len(sheets), ', backup %s' % b.name if b else ''))
    return 0


def a_intmap(a):
    arch = load(a.arch)
    sheets = build_intmap(arch, a.arch)
    w, b = save_book(sheets, a.out, a.writer, a.force)
    n = sum(len(v) for v in irq_table(arch).values())
    print('OK: wrote %s (writer %s, %d controllers, %d interrupt lines)%s' % (a.out, w, len(sheets) - 2, n,
                                                                            ', backup %s' % b.name if b else ''))
    return 0


def a_summary(a):
    arch = load(a.arch)
    if a.workbook not in WB_KINDS:
        return fail('--workbook must be one of %s' % ', '.join(WB_KINDS))
    sh, _ = X.build_summary_sheet(meta(arch, a.arch), wb_info(arch, a.workbook), WB_KINDS[a.workbook])
    src = Path(a.xlsx)
    if not src.is_file():
        return fail('workbook not found: %s' % src)
    b = backup(src)
    X.insert_summary_sheet(src, sh, src, rename_existing=a.rename_existing)
    order, _ = X.read_xlsx(src)
    print('OK: %s now starts with sheet Summary (%d sheets: %s; backup %s)' % (src.name, len(order), ', '.join(order[:4]) +
                                                                               (' ...' if len(order) > 4 else ''),
                                                                               b.name if b else '-'))
    return 0


def a_consistency(a):
    arch = load(a.arch)
    err, warn = consistency(arch, a.drawio, a.xlsx)
    e2, w2 = check_arch(arch)
    err = ['arch: ' + x for x in e2] + err
    warn = warn + ['arch: ' + x for x in w2]
    for w in warn:
        print('WARN: ' + w)
    for e in err:
        print('ERROR: ' + e)
    print('RESULT: %s (%d errors, %d warnings)' % ('PASS' if not err else 'FAIL', len(err), len(warn)))
    return 1 if err else 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='action', required=True)
    sub.add_parser('ready', help='report which prerequisites are present')
    p = sub.add_parser('init', help='create folders, report skeletons and a starter architecture JSON')
    p.add_argument('soc')
    p.add_argument('--out', required=True, help='project folder that receives research/ and spec/')
    p.add_argument('--lang', default='en', help='language of the reports, written into the skeleton header')
    p.add_argument('--author', default='')
    p.add_argument('--force', action='store_true')
    for nm in ('check', 'estimate'):
        p = sub.add_parser(nm)
        p.add_argument('arch')
    p = sub.add_parser('spec', help='write a page spec for vlsit-physical-block-diagram')
    p.add_argument('page', choices=['floorplan', 'top', 'block', 'booting', 'crm'])
    p.add_argument('arch')
    p.add_argument('--block', help='block name, for the block page')
    p.add_argument('--out', required=True)
    p.add_argument('--force', action='store_true')
    for nm in ('gatesize', 'intmap'):
        p = sub.add_parser(nm)
        p.add_argument('arch')
        p.add_argument('--out', required=True)
        p.add_argument('--writer', choices=['auto', 'stdlib', 'openpyxl'], default='auto')
        p.add_argument('--force', action='store_true')
    p = sub.add_parser('summary', help='add or replace the Summary sheet of a workbook made by another skill')
    p.add_argument('xlsx')
    p.add_argument('--arch', required=True)
    p.add_argument('--workbook', required=True, help='memory_map, clock_reset, gate_size or interrupt_map')
    p.add_argument('--rename-existing', default='Previous_Summary', help='new name of a foreign sheet already called Summary')
    p = sub.add_parser('consistency', help='cross-check the architecture JSON, the draw.io file and the workbooks')
    p.add_argument('arch')
    p.add_argument('--drawio')
    p.add_argument('--xlsx', help='folder holding the workbooks named in workbooks.<kind>.file')
    a = ap.parse_args()
    try:
        return {'ready': a_ready, 'init': a_init, 'check': a_check, 'estimate': a_estimate, 'spec': a_spec,
                'gatesize': a_gatesize, 'intmap': a_intmap, 'summary': a_summary, 'consistency': a_consistency}[a.action](a)
    except (FileNotFoundError, FileExistsError, KeyError, ValueError, RuntimeError) as ex:
        return fail(str(ex))


if __name__ == '__main__':
    sys.exit(main())
