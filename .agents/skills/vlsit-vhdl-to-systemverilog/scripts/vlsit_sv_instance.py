#!/usr/bin/env python3
# Function: Generate a named SystemVerilog instance from a module header and a connection table.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Generate a named SystemVerilog instance of a module from its ANSI header and a connection table.

Usage: python vlsit_sv_instance.py <child.sv> <instance_name> [--map FILE] [--rule REGEX=>REPL ...]
                                   [--param NAME=VALUE ...] [--module NAME] [--allow-open]
  <child.sv>   file holding the child module (its first module, or --module NAME)
  --map FILE   connection table, one "<child port> <actual expression>" per line; "-" as actual
               leaves an output open ".o_x ()" on purpose; '#' starts a comment
  --rule       regular-expression rename applied to each port not in the map, first match wins,
               for example "^i_(.*)=>w_\\1" (repeatable)
  --param      parameter override (repeatable)
  --allow-open leave unmapped outputs open instead of failing
Output: the instance on stdout with aligned ".port (actual)" columns. Errors on stderr:
  unmapped input (always fatal: a floating input is never generated), unmapped output (fatal
  unless --allow-open), map entries that name no port of the child.
Exit codes: 0 ok, 1 connection error, 2 bad arguments.
Why: wiring a top level by hand (hundreds of ports) is where silent misconnections come from;
     a table is reviewable and every port is accounted for.
"""
import re
import sys
from pathlib import Path


def header(text, name=None):
    t = re.sub(r'//[^\n]*', '', re.sub(r'/\*.*?\*/', '', text, flags=re.S))
    for m in re.finditer(r'\bmodule\s+(\w+)\s*(#\s*\((.*?)\)\s*)?\((.*?)\);', t, re.S):
        if name is None or m.group(1) == name:
            params = re.findall(r'\bparameter\s+(?:[\w:\[\]\s]*?\s)?(\w+)\s*=', m.group(3) or '')
            ports = re.findall(r'\b(input|output|inout)\b[^,;]*?(\w+)\s*(?=,|$)', m.group(4).strip() + ',', re.S)
            return m.group(1), params, [(d, n) for d, n in ports]
    return None, [], []


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    child, inst = argv[0], argv[1]
    args = argv[2:]
    mp, rules, prm, modname, allow_open = {}, [], [], None, False
    i = 0
    while i < len(args):
        a = args[i]
        if a == '--map':
            for line in Path(args[i + 1]).read_text(encoding='utf-8').splitlines():
                line = line.split('#', 1)[0].strip()
                if line:
                    k, v = line.split(None, 1)
                    mp[k] = v.strip()
            i += 2
        elif a == '--rule':
            rx, _, rep = args[i + 1].partition('=>')
            rules.append((re.compile(rx), rep))
            i += 2
        elif a == '--param':
            prm.append(args[i + 1].split('=', 1))
            i += 2
        elif a == '--module':
            modname = args[i + 1]
            i += 2
        elif a == '--allow-open':
            allow_open = True
            i += 1
        else:
            print('unknown option', a, file=sys.stderr)
            return 2
    mod, params, ports = header(Path(child).read_text(encoding='utf-8'), modname)
    if not mod:
        print('no module header found', file=sys.stderr)
        return 2
    errs = []
    names = {n for _, n in ports}
    errs += [f'map entry {k} is not a port of {mod}' for k in mp if k not in names]
    errs += [f'parameter {k} is not a parameter of {mod}' for k, _ in prm if k not in params]
    conns = []
    for d, n in ports:
        if n in mp:
            conns.append((n, '' if mp[n] == '-' else mp[n]))
            if mp[n] == '-' and d != 'output':
                errs.append(f'input {n} left open')
            continue
        act = next((rx.sub(rep, n) for rx, rep in rules if rx.search(n)), None)
        if act is None:
            if d == 'output' and allow_open:
                conns.append((n, ''))
            else:
                errs.append(f'unmapped {d} {n}')
            continue
        conns.append((n, act))
    if errs:
        print('\n'.join(errs), file=sys.stderr)
        return 1
    w = max(len(n) for n, _ in conns)
    out = [mod + (' #(' if prm else ' ' + inst + ' (')]
    if prm:
        pw = max(len(k) for k, _ in prm)
        out += [f'  .{k.ljust(pw)} ({v}){"," if j < len(prm) - 1 else ""}' for j, (k, v) in enumerate(prm)]
        out.append(') ' + inst + ' (')
    out += [f'  .{n.ljust(w)} ({a}){"," if j < len(conns) - 1 else ""}' for j, (n, a) in enumerate(conns)]
    out.append(');')
    print('\n'.join(out))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
