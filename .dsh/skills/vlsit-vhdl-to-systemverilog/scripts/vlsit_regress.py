#!/usr/bin/env python3
# Function: Run every diffsim spec of a folder in parallel and write a sorted, grouped summary.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Run every diffsim spec of a folder in parallel and write a sorted, grouped summary.

Usage: python vlsit_regress.py <spec_dir> [--jobs N] [--work DIR] [--summary FILE]
                               [--groups groups.json] [--table FILE.md] [--only REGEX] [--keep]
  <spec_dir>   folder of diffsim JSON specs (vlsit_diffsim.py format); one result per spec
  --jobs       parallel runs (default 4)
  --work       work root, one sub-folder per spec (default <spec_dir>/work)
  --summary    summary file, one line "<spec>: <status line>" (default <spec_dir>/summary_regress.log)
  --groups     JSON list [["<group name>", "<regex on spec name>"], ...]; first match wins,
               unmatched specs go to "Other". Used for the markdown table.
  --table      write a markdown table: group, configurations, PASS, compared bits, not passing
  --only       run only the specs whose name matches the regular expression
  --keep       keep the regenerable files (stimuli, traces, GHDL and Verilator builds). By default
               they are deleted after each spec because a full regression can fill a disk; the
               result, logs and generated testbenches are kept.
Exit codes: 0 every spec PASS, 1 any FAIL or NOT_RUN, 2 bad arguments.
Notes: a spec status is the first line printed by vlsit_diffsim.py (PASS, FAIL, NOT_RUN ...).
       Never edit a summary by hand: rerun the failing specs with --only and merge by rerunning.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRATCH = ('stim.txt', 'vectors.txt', 'tb_diff.exe', 'probe_vhdl.vcd')


def clean(wd):
    shutil.rmtree(wd / 'obj_dir', ignore_errors=True)
    for p in list(wd.glob('*.o')) + list(wd.glob('*.cf')) + [wd / n for n in SCRATCH]:
        if p.exists():
            p.unlink()


def one(spec, work, keep):
    wd = work / spec.stem
    t0 = time.time()
    r = subprocess.run([sys.executable, '-I', str(HERE / 'vlsit_diffsim.py'), str(spec), str(wd)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
    lines = r.stdout.strip().splitlines()
    status = lines[0] if lines else f'FAIL no output (exit {r.returncode})'
    if not keep:
        clean(wd)
    return spec.stem, status, time.time() - t0


def table(rows, groups):
    pat = [(g, re.compile(rx)) for g, rx in groups]
    agg = {}
    order = [g for g, _ in groups] + ['Other']
    for name, st in rows:
        g = next((g for g, rx in pat if rx.search(name)), 'Other')
        a = agg.setdefault(g, [0, 0, 0, []])
        a[0] += 1
        m = re.search(r'checked_bits=(\d+)', st)
        a[2] += int(m.group(1)) if m else 0
        if st.startswith('PASS'):
            a[1] += 1
        else:
            a[3].append(f'{name}: {st}')
    out = ['| Group | Configurations | PASS | Compared bits | Not passing |', '|---|---:|---:|---:|---|']
    tot = [0, 0, 0]
    for g in order:
        if g in agg:
            a = agg[g]
            out.append(f"| {g} | {a[0]} | {a[1]} | {a[2]:,} | {'<br>'.join(a[3]) or '-'} |")
            tot = [tot[0] + a[0], tot[1] + a[1], tot[2] + a[2]]
    out.append(f'| **Total** | **{tot[0]}** | **{tot[1]}** | **{tot[2]:,}** | |')
    return '\n'.join(out) + '\n'


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('spec_dir')
    ap.add_argument('--jobs', type=int, default=4)
    ap.add_argument('--work')
    ap.add_argument('--summary')
    ap.add_argument('--groups')
    ap.add_argument('--table')
    ap.add_argument('--only')
    ap.add_argument('--keep', action='store_true')
    a = ap.parse_args()
    sd = Path(a.spec_dir)
    specs = sorted(p for p in sd.glob('*.json') if not a.only or re.search(a.only, p.stem))
    specs = [p for p in specs if 'sv_module' in p.read_text(encoding='utf-8', errors='replace')[:4000]]
    if not specs:
        print('no diffsim specs found in', sd)
        return 2
    work = Path(a.work) if a.work else sd / 'work'
    work.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    rows = []
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for k, (name, st, dt) in enumerate(ex.map(lambda s: one(s, work, a.keep), specs), 1):
            rows.append((name, st))
            print(f'[{k}/{len(specs)}] {name}: {st} ({dt:.0f} s)', flush=True)
    rows.sort()
    summ = Path(a.summary) if a.summary else sd / 'summary_regress.log'
    summ.write_text(''.join(f'{n}: {s}\n' for n, s in rows), encoding='utf-8')
    npass = sum(s.startswith('PASS') for _, s in rows)
    if a.table:
        groups = json.loads(Path(a.groups).read_text(encoding='utf-8')) if a.groups else []
        Path(a.table).write_text(table(rows, groups), encoding='utf-8')
    print(f'specs: {len(rows)}  pass: {npass}  not pass: {len(rows) - npass}  time: {(time.time() - t0) / 60:.1f} min')
    return 0 if npass == len(rows) else 1


if __name__ == '__main__':
    sys.exit(main())
