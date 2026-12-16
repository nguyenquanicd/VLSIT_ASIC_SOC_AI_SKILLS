#!/usr/bin/env python3
# Function: Sample VCD signals per cycle and find the earliest difference between two models.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Sample VCD signals per clock cycle and find the earliest difference between two models.

Usage:
  python vlsit_vcd_trace.py sample <file.vcd> <first_cycle> <last_cycle> [--period NS] [--offset NS]
         [--filter REGEX] [--changes]
  python vlsit_vcd_trace.py diff <vhdl.vcd> <sv_probe.txt> <map.json> [--period NS] [--offset NS]

sample : one line per cycle, "<cycle> <name>=<value> ...", values taken at period*cycle + offset ns
         (the diffsim sampling point: inputs change at 10k ns, outputs are read at 10k+4 ns).
         --changes prints only the cycles where a value changed. --filter keeps matching names.
diff   : <sv_probe.txt> is the per-cycle table that vlsit_diffsim.py writes for its "probe" key
         ("<cycle> <name>=<value> ..."); <map.json> is {"<name>": {"vhdl": "<VCD path or leaf>",
         "enum_map": {...}}}. Prints the first cycle and the signals whose values differ, then a
         window of both models around it. Values are compared as integers when both are binary;
         VHDL values with U, X, Z, W, - are skipped; enumeration names are compared case-blind
         after "enum_map" translation.
Exit codes: 0 no difference (diff) or ok (sample), 1 difference found, 2 bad arguments.
"""
import json
import re
import sys

UNITS = {'fs': 1e-6, 'ps': 1e-3, 'ns': 1.0, 'us': 1e3, 'ms': 1e6, 's': 1e9}


def _timescale(text):
    m = re.match(r'\s*(\d+)\s*(fs|ps|ns|us|ms|s)', text)
    return int(m.group(1)) * UNITS[m.group(2)] if m else 1.0


def sample(path, k0, k1, period=10.0, offset=4.0, keep=None):
    """Return {cycle: {name: value}} for cycles k0..k1. Names are dotted scope paths."""
    ids, scope, vals, snaps = {}, [], {}, {}
    scale, cur = 1.0, k0
    with open(path, errors='replace', encoding='utf-8') as h:
        it = iter(h)
        for line in it:
            s = line.split()
            if not s:
                continue
            if s[0] == '$timescale':
                text = ' '.join(s[1:])
                while '$end' not in text:
                    text += ' ' + next(it).strip()
                scale = _timescale(text.replace('$end', ''))
            elif s[0] == '$scope':
                scope.append(s[2])
            elif s[0] == '$upscope':
                scope.pop()
            elif s[0] == '$var':
                name = '.'.join(scope + [re.sub(r'\[[^\]]*\]$', '', s[4])])
                if keep is None or re.search(keep, name):
                    ids.setdefault(s[3], []).append(name)
            elif line[0] == '#':
                t = int(line[1:]) * scale
                while cur <= k1 and cur * period + offset < t:
                    snaps[cur] = dict(vals)
                    cur += 1
                if cur > k1:
                    break
            elif line[0] in 'bBrR':
                v, i = s[0][1:], s[1]
                for n in ids.get(i, ()):
                    vals[n] = v
            elif line[0] in 'sS':
                for n in ids.get(s[1], ()):
                    vals[n] = s[0][1:]
            elif line[0] in '01xXzZuUwW-':
                for n in ids.get(line.strip()[1:], ()):
                    vals[n] = line[0]
    while cur <= k1:
        snaps[cur] = dict(vals)
        cur += 1
    return snaps


def _norm(v, enum_map=None):
    if v is None:
        return None
    if enum_map and v in enum_map:
        v = enum_map[v]
    if re.fullmatch(r'[01]+', v):
        return int(v, 2)
    if re.search(r'[uUxXzZwW-]', v) and re.fullmatch(r'[01uUxXzZwW-]+', v):
        return None
    return v.lower()


def read_probe(path):
    rows = {}
    for line in open(path, encoding='utf-8'):
        f = line.split()
        if f and f[0].isdigit():
            rows[int(f[0])] = dict(x.split('=', 1) for x in f[1:])
    return rows


def _match(snap, key):
    """Value of a VHDL wave path (/tb_diff/dut/x/y) or a dotted VCD path in one snapshot."""
    return snap.get(key.strip('/').replace('/', '.'))


def diff(vcd, probe, mp, period=10.0, offset=4.0, window=3):
    sv = read_probe(probe)
    if not sv:
        print('empty probe table'); return 2
    k0, k1 = min(sv), max(sv)
    vh = sample(vcd, k0, k1, period, offset)
    first = None
    for k in range(k0, k1 + 1):
        bad = []
        for name, m in mp.items():
            a = _norm(_match(vh.get(k, {}), m['vhdl']), m.get('enum_map'))
            b = _norm(sv.get(k, {}).get(name))
            if a is not None and b is not None and a != b:
                bad.append(name)
        if bad:
            first = (k, bad)
            break
    if not first:
        print(f'no difference in cycles {k0}..{k1} on {len(mp)} signals')
        return 0
    k, bad = first
    print(f'FIRST DIFFERENCE cycle {k}: ' + ', '.join(bad))
    for c in range(max(k0, k - window), min(k1, k + window) + 1):
        for name in mp:
            a = _match(vh.get(c, {}), mp[name]['vhdl'])
            b = sv.get(c, {}).get(name)
            flag = '  <==' if name in bad and c == k else ''
            print(f'  {c:>8} {name:<28} vhdl={a} sv={b}{flag}')
    return 1


def _opt(args, name, default, cast=float):
    if name in args:
        i = args.index(name)
        v = cast(args[i + 1]); del args[i:i + 2]
        return v
    return default


def main(argv):
    args = list(argv)
    if len(args) < 2 or args[0] not in ('sample', 'diff'):
        print(__doc__); return 2
    period = _opt(args, '--period', 10.0)
    offset = _opt(args, '--offset', 4.0)
    if args[0] == 'sample':
        keep = _opt(args, '--filter', None, str)
        changes = '--changes' in args
        if changes:
            args.remove('--changes')
        if len(args) != 4:
            print(__doc__); return 2
        snaps = sample(args[1], int(args[2]), int(args[3]), period, offset, keep)
        prev = None
        for k in sorted(snaps):
            cur = snaps[k]
            if changes and prev is not None:
                ch = [f'{n}:{prev.get(n)}->{v}' for n, v in sorted(cur.items()) if prev.get(n) != v]
                if ch:
                    print(k, ' '.join(ch))
            elif not changes:
                print(k, ' '.join(f'{n}={v}' for n, v in sorted(cur.items())))
            prev = cur
        return 0
    if len(args) != 4:
        print(__doc__); return 2
    return diff(args[1], args[2], json.load(open(args[3], encoding='utf-8')), period, offset)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
