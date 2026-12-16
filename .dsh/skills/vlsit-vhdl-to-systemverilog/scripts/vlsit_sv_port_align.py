#!/usr/bin/env python3
# Function: Align SystemVerilog ANSI port declarations to the FIL-05 column layout.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Align ANSI port declarations of SystemVerilog files to the FIL-05 four-column layout.

Usage: python vlsit_sv_port_align.py [--check] <file.sv> [...]
Each module's port lines (direction, type, optional packed width, name) are rewritten so that
every column starts at the same position, each column as wide as its longest entry plus one
space. Other lines are unchanged. Files are rewritten in place: run it only on generated output,
never on input RTL (V2S-024). --check rewrites nothing and lists the files that would change.
Exit codes: 0 ok (or nothing to align with --check), 1 --check found misaligned files, 2 bad arguments.
"""
import re
import sys

PORT = re.compile(r'^(\s*)(input|output|inout)\s+(wire|logic)\s*((?:\[[^\]]*\]\s*)*)(\w+)(\s*,?)(\s*//.*)?$')


def align(text):
    lines = text.split('\n')
    out, i = [], 0
    while i < len(lines):
        if re.match(r'^\s*module\s', lines[i]):
            j = i
            while j < len(lines) and not re.match(r'^\s*\);', lines[j]):
                j += 1
            idx = [k for k in range(i, j) if PORT.match(lines[k])]
            if idx:
                parts = {k: PORT.match(lines[k]).groups() for k in idx}
                dw = max(len(p[1]) for p in parts.values()) + 1
                tw = max(len(p[2]) for p in parts.values()) + 1
                ww = max(len(re.sub(r'\s+', '', p[3])) for p in parts.values())
                ww = ww + 1 if ww else 0
                for k, p in parts.items():
                    width = re.sub(r'\s+', '', p[3])
                    tail = p[5].strip() + ((' ' + p[6].strip()) if p[6] else '')
                    lines[k] = (p[0] + p[1].ljust(dw) + p[2].ljust(tw) + width.ljust(ww)
                                + p[4] + tail)
            out.extend(lines[i:j])
            i = j
            continue
        out.append(lines[i])
        i += 1
    return '\n'.join(out)


if __name__ == '__main__':
    args = sys.argv[1:]
    check = '--check' in args
    args = [a for a in args if a != '--check']
    if not args:
        print(__doc__)
        sys.exit(2)
    bad = 0
    for f in args:
        with open(f, encoding='utf-8') as h:
            t = h.read()
        n = align(t)
        if n != t:
            bad += 1
            if check:
                print('misaligned', f)
                continue
            with open(f, 'w', encoding='utf-8', newline='\n') as h:
                h.write(n)
            print('aligned', f)
    sys.exit(1 if check and bad else 0)
