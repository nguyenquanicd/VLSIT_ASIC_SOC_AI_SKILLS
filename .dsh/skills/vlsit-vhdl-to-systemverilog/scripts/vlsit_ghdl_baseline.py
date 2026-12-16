#!/usr/bin/env python3
# Function: Build the GHDL baseline library, record its adaptations and detect racing clock copies.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Build the GHDL library of the VHDL baseline and detect clock copies that race in simulation.

Usage:
  python vlsit_ghdl_baseline.py scan  <src_root> <files.txt>
  python vlsit_ghdl_baseline.py build <src_root> <files.txt> <out_dir> [--subst REL=PATH:REASON ...]
                                      [--alias-clocks] [--ghdl-opts "OPTS"]
files.txt : analysis order, one "<library> <path relative to src_root>" per line ('#' comments).
scan      : list every clock copy, a plain signal assignment "x <= y;" whose target x is used as a
            clock in the same file: rising_edge(x), falling_edge(x), x'event, the actual of a port
            map formal named *clk*/*clock*, or both names contain clk/clock. In VHDL simulation a
            register on x samples one delta cycle after a register on y, so it captures the value
            that the y register writes at the same edge: zero-cycle latency, which synthesized
            hardware and a SystemVerilog translation do not have. Copies through logic
            ("x <= y and en") are listed as GATED and are never rewritten.
build     : analyze every file into <out_dir> (one GHDL library per name) and write
            <out_dir>/baseline_manifest.json: SHA-256 of every source, the substitutions with their
            reasons and every rewritten clock copy. Source files are never modified.
  --subst        analyze PATH instead of REL (repeatable); the reason is mandatory and recorded.
  --alias-clocks rewrite each plain clock copy with a single-name declaration into
                 "ALIAS x : STD_LOGIC IS y;" in <out_dir>/patched/ and analyze the copy. Use it for
                 a separate "hardware-semantics" baseline; keep the unmodified baseline as well.
  --ghdl-opts    default "--std=93c -fsynopsys -fexplicit -frelaxed --ieee=synopsys -Wno-hide -Wno-shared"
Exit codes: 0 ok, 1 analysis error (see <out_dir>/analyze.log), 2 bad arguments, 3 GHDL not found.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

CLK = re.compile(r'(?i)clk|clock')
USE = r'(?:rising_edge\s*\(\s*{n}\s*\)|falling_edge\s*\(\s*{n}\s*\)|\b{n}\s*\'\s*event)'


def read_list(src, lst):
    out = []
    for line in Path(lst).read_text(encoding='utf-8').splitlines():
        line = line.split('#', 1)[0].strip()
        if line:
            lib, rel = line.split(None, 1)
            out.append((lib, rel.strip()))
    return out


def strip_comments(t):
    return re.sub(r'--[^\n]*', '', t)


def clock_copies(text):
    """Return [(target, source, kind, declaration_ok)] for one VHDL file."""
    t = strip_comments(text)
    res = []
    for m in re.finditer(r'(?im)^\s*(?:\w+\s*:\s*)?(\w+)\s*<=\s*([^;]+);', t):
        tgt, rhs = m.group(1), m.group(2).strip()
        q = re.escape(tgt)
        used = re.search(USE.format(n=q), t, re.I)
        to_clock_port = re.search(rf'(?i)\b\w*(?:clk|clock)\w*\s*=>\s*{q}\b', t)
        if not (used or to_clock_port or (CLK.search(tgt) and CLK.search(rhs))):
            continue
        plain = re.fullmatch(r'\w+', rhs) is not None
        decl = re.search(rf'(?im)^\s*signal\s+{re.escape(tgt)}\s*:\s*std_u?logic\s*(?::=[^;]*)?;', t) is not None
        res.append((tgt, rhs, 'PLAIN' if plain else 'GATED', decl))
    return res


def alias(text, tgt, src):
    t, n1 = re.subn(rf'(?im)^(\s*)signal\s+{re.escape(tgt)}\s*:\s*(std_u?logic)\s*(?::=[^;]*)?;',
                    lambda m: f'{m.group(1)}ALIAS {tgt} : {m.group(2).upper()} IS {src};', text)
    t, n2 = re.subn(rf'(?im)^\s*(?:\w+\s*:\s*)?{re.escape(tgt)}\s*<=\s*{re.escape(src)}\s*;[^\n]*\n', '', t)
    return t, n1 == 1 and n2 == 1


def find_ghdl():
    g = os.environ.get('VLSIT_GHDL') or shutil.which('ghdl')
    if g:
        return g
    for root in (os.environ.get('VLSIT_MSYS2'), 'C:/msys64', str(Path.home() / 'Tools' / 'msys64')):
        if root and Path(root, 'ucrt64', 'bin', 'ghdl.exe').exists():
            return str(Path(root, 'ucrt64', 'bin', 'ghdl.exe'))
    return None


def scan(src, files):
    n = 0
    for lib, rel in files:
        for tgt, rhs, kind, decl in clock_copies((src / rel).read_text(encoding='latin-1')):
            n += 1
            note = '' if kind == 'GATED' or decl else '  (declaration not a single std_logic signal: alias by hand)'
            print(f'{kind:5} {rel}: {tgt} <= {rhs}{note}')
    print(f'clock copies: {n}')
    return 0


def build(src, files, out, subst, do_alias, opts):
    ghdl = find_ghdl()
    if not ghdl:
        print('NOT_RUN GHDL not found (set VLSIT_GHDL)')
        return 3
    out.mkdir(parents=True, exist_ok=True)
    for p in out.glob('*.cf'):
        p.unlink()
    man = {'src_root': str(src), 'ghdl_opts': opts, 'files': [], 'substitutions': [], 'clock_aliases': [],
           'not_aliased': []}
    log = open(out / 'analyze.log', 'w', encoding='utf-8')
    rc = 0
    for lib, rel in files:
        path = src / rel
        man['files'].append({'library': lib, 'path': rel,
                             'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        if rel in subst:
            path = Path(subst[rel][0])
            man['substitutions'].append({'path': rel, 'by': str(path), 'reason': subst[rel][1],
                                         'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
        elif do_alias:
            text = path.read_text(encoding='latin-1')
            changed = False
            for tgt, rhs, kind, decl in clock_copies(text):
                if kind == 'PLAIN' and decl:
                    text, ok = alias(text, tgt, rhs)
                    (man['clock_aliases'] if ok else man['not_aliased']).append(f'{rel}: {tgt} <= {rhs}')
                    changed |= ok
                else:
                    man['not_aliased'].append(f'{rel}: {tgt} <= {rhs} ({kind})')
            if changed:
                (out / 'patched').mkdir(exist_ok=True)
                path = out / 'patched' / Path(rel).name
                path.write_text(text, encoding='latin-1', newline='\n')
        r = subprocess.run([ghdl, '-a'] + opts.split() + [f'--work={lib}', f'--workdir={out}', f'-P{out}', str(path)],
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        log.write(r.stdout)
        if r.returncode:
            print(f'FAIL {rel}')
            rc = 1
    log.close()
    (out / 'baseline_manifest.json').write_text(json.dumps(man, indent=1), encoding='utf-8')
    print(f"analyzed {len(files)} files, substitutions {len(man['substitutions'])}, "
          f"clock aliases {len(man['clock_aliases'])}, not aliased {len(man['not_aliased'])}, rc={rc}")
    return rc


def main(argv):
    if len(argv) < 3 or argv[0] not in ('scan', 'build'):
        print(__doc__)
        return 2
    src = Path(argv[1])
    files = read_list(src, argv[2])
    if argv[0] == 'scan':
        return scan(src, files)
    if len(argv) < 4:
        print(__doc__)
        return 2
    subst, do_alias = {}, False
    opts = '--std=93c -fsynopsys -fexplicit -frelaxed --ieee=synopsys -Wno-hide -Wno-shared'
    rest = argv[4:]
    i = 0
    while i < len(rest):
        if rest[i] == '--subst':
            rel, val = rest[i + 1].split('=', 1)
            path, _, reason = val.partition(':') if not re.match(r'^[A-Za-z]:[\\/]', val) else \
                (val[:2] + val[2:].partition(':')[0], ':', val[2:].partition(':')[2])
            if not reason:
                print('--subst needs a reason: REL=PATH:REASON')
                return 2
            subst[rel] = (path, reason)
            i += 2
        elif rest[i] == '--alias-clocks':
            do_alias = True
            i += 1
        elif rest[i] == '--ghdl-opts':
            opts = rest[i + 1]
            i += 2
        else:
            print('unknown option', rest[i])
            return 2
    return build(src, files, Path(argv[3]), subst, do_alias, opts)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
