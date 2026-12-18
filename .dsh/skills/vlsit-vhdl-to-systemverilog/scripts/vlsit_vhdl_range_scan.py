#!/usr/bin/env python3
# Function: Find range-constrained VHDL integer signals that can fail a bound check only in a delta cycle.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Find range-constrained integer signals that can fail a bound check only in a delta cycle.

Purpose
    A VHDL signal declared `integer|natural|positive range A to B` and driven by a concurrent
    (combinational) assignment is checked by the simulator at every delta cycle. When its
    operands change in different deltas, an intermediate value can leave the range although
    every value sampled at a clock edge is legal. GHDL then stops with "bound check failure";
    synthesized hardware and the SV conversion (a plain bit vector) are not affected. See
    reference/vlsit_vhdl_semantics.md, "Range checks in delta cycles".

    scan    lists such signals so the plan names them before diffsim (V2S-030) and a stop of the
            baseline is analyzed instead of reported as an unexplained FAIL (V2S-052).
    unrange writes a copy of one source file with the range of the named signals removed, for
            an adapted baseline built with `vlsit_ghdl_baseline.py build --subst` (V2S-057).
            The input file is never modified (V2S-024).

Usage
    python vlsit_vhdl_range_scan.py scan <vhdl dir or file>... [--json OUT.json]
    python vlsit_vhdl_range_scan.py unrange <file.vhd> --signal NAME [--signal NAME]... --out OUT.vhd

Inputs   VHDL source files (*.vhd, *.vhdl).
Outputs  scan: one line per candidate `RISK file:line signal range <- assignment line (operators)`,
         a total, and optionally JSON. HIGH: the expression has arithmetic, so a mix of old and
         new operands can leave the range; LOW: only a selection (`when`) of values. unrange: the patched copy (LF line endings) and the
         SHA-256 of the input and of the copy for the baseline manifest.
Exit codes  0 done (scan: also when candidates are found; they are review items, not errors);
            1 unrange found no declaration to change; 2 usage error.

The scan is lexical (comments stripped, processes tracked by `process` ... `end process`); it
can miss a declaration written over several lines and does not prove a glitch. Confirm a
candidate with the bound failure message of the simulator and a waveform of its operands.
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DECL = re.compile(r'^\s*signal\s+([\w\s,]+?)\s*:\s*(integer|natural|positive)\s+range\s+'
                  r'(.+?)\s+(to|downto)\s+(.+?)\s*(:=.*)?;', re.I)
PROC_START = re.compile(r'(^|\s|:)process\b', re.I)
PROC_END = re.compile(r'\bend\s+process\b', re.I)
ARITH = re.compile(r'[+\-*/]|\bmod\b|\brem\b|to_integer|\bwhen\b', re.I)


def strip_comment(line):
    i = line.find('--')
    return line if i < 0 else line[:i]


def files_of(paths):
    for p in paths:
        p = Path(p)
        if p.is_dir():
            yield from sorted(x for x in p.rglob('*') if x.suffix.lower() in ('.vhd', '.vhdl'))
        elif p.is_file():
            yield p


def scan_file(path):
    lines = path.read_text(encoding='utf-8', errors='replace').splitlines()
    clean = [strip_comment(l) for l in lines]
    decls = {}
    for i, l in enumerate(clean):
        m = DECL.match(l)
        if m:
            for name in (n.strip() for n in m.group(1).split(',')):
                if name:
                    decls[name.lower()] = (i + 1, name, f'{m.group(3)} {m.group(4)} {m.group(5)}')
    if not decls:
        return []
    # Split into statements at ';' so that a continuation line such as "x <= LIMIT or" (a
    # comparison) is not taken for an assignment.
    out = []
    depth = 0
    stmt, start = '', None
    for i, l in enumerate(clean):
        for part in re.split(r'(;)', l):
            if part == ';':
                s = stmt.strip()
                if PROC_END.search(s):
                    depth = max(0, depth - 1)
                elif re.search(r'\bprocess\b', s, re.I):
                    depth += 1      # declarative part (variables) may come before 'begin'
                if depth == 0:
                    s = re.sub(r'^(?:\w+\s*:\s*)?(?:(?:begin|generate|else|then)\b\s*)*', '', s,
                               flags=re.I)
                    m = re.match(r'(\w+)\s*<=(.*)', s, re.S)
                    if m and m.group(1).lower() in decls:
                        ops = sorted(set(o.lower() for o in ARITH.findall(m.group(2))))
                        if ops:
                            dl, name, rng = decls[m.group(1).lower()]
                            risk = 'high' if set(ops) - {'when'} else 'low'
                            out.append({'file': str(path), 'decl_line': dl, 'signal': name,
                                        'range': rng, 'assign_line': start, 'operators': ops,
                                        'risk': risk})
                stmt, start = '', None
            elif part.strip():
                if start is None:
                    start = i + 1
                stmt += ' ' + part
    return out


def cmd_scan(a):
    found = []
    nfiles = 0
    for f in files_of(a.paths):
        nfiles += 1
        found += scan_file(f)
    for c in found:
        print(f"{c['risk'].upper():4} {c['file']}:{c['decl_line']} {c['signal']} range "
              f"{c['range']} <- line {c['assign_line']} ({' '.join(c['operators'])})")
    high = sum(1 for c in found if c['risk'] == 'high')
    print(f'TOTAL {len(found)} combinational range-constrained signals in {nfiles} files, '
          f'{high} with arithmetic (HIGH)')
    if a.json:
        Path(a.json).write_text(json.dumps(found, indent=1), encoding='utf-8')
    return 0


def cmd_unrange(a):
    src = Path(a.file)
    out = Path(a.out)
    if out.resolve() == src.resolve():
        print('ERROR: --out must differ from the input file (V2S-024)', file=sys.stderr)
        return 2
    data = src.read_bytes()
    lines = data.decode('utf-8', errors='replace').replace('\r\n', '\n').split('\n')
    want = {s.lower() for s in a.signal}
    done = set()
    for i, l in enumerate(lines):
        m = DECL.match(strip_comment(l))
        if not m:
            continue
        names = [n.strip() for n in m.group(1).split(',') if n.strip()]
        hit = [n for n in names if n.lower() in want]
        if not hit:
            continue
        if len(hit) != len(names):
            print(f'ERROR: line {i + 1} declares {names}; split the declaration first',
                  file=sys.stderr)
            return 2
        indent = re.match(r'\s*', l).group(0)
        init = f' {m.group(6)}' if m.group(6) else ''
        lines[i] = (f'{indent}signal {", ".join(names)} : {m.group(2)}{init}; '
                    f'-- VLSIT baseline patch: range {m.group(3)} {m.group(4)} {m.group(5)} removed')
        done.update(n.lower() for n in hit)
    if done != want:
        print(f'ERROR: no declaration found for {sorted(want - done)}', file=sys.stderr)
        return 1
    text = '\n'.join(lines)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding='utf-8', newline='\n')
    h = lambda b: hashlib.sha256(b).hexdigest()
    print(f'written {out}')
    print(f'sha256 input {h(data)}')
    print(f'sha256 copy  {h(out.read_bytes())}')
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('scan')
    s.add_argument('paths', nargs='+')
    s.add_argument('--json')
    u = sub.add_parser('unrange')
    u.add_argument('file')
    u.add_argument('--signal', action='append', required=True)
    u.add_argument('--out', required=True)
    a = ap.parse_args()
    return cmd_scan(a) if a.cmd == 'scan' else cmd_unrange(a)


if __name__ == '__main__':
    sys.exit(main())
