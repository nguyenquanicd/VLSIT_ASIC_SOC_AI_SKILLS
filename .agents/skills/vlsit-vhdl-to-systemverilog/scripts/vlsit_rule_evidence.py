#!/usr/bin/env python3
# Function: Fill rule_compliance.json with rule checker and lint evidence.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Fill rule_compliance.json with the evidence of the VLSIT rule checker and of Verilator lint.

Usage: python vlsit_rule_evidence.py <rule_compliance.json> <out.json> --checker <vlsit_rtl_check.py>
                                     --report <check_report.md> [--lint <verilator.log> ...]
  <rule_compliance.json>  matrix from vlsit_create_rule_matrix.py (read only)
  <out.json>              assessed matrix; may be a new file or, for this run's own output, the same path
  --checker  the rule checker; its "coverage" command tells which rule IDs it checks, which lint
             checks, and which need reading the RTL
  --report   markdown report of "vlsit_rtl_check.py check ... --report FILE" on the WHOLE rtl/ tree
  --lint     Verilator -Wall log(s) of the whole design (one per supported configuration)
Per entry:
  checked by the script  -> FAIL with the ERROR count, else PASS (WARN count stated)
  checked by lint        -> FAIL if a mapped Verilator code occurs (WIDTH*, IMPLICIT, MULTIDRIVEN,
                            UNOPTFLAT, LATCH ...), PASS if the logs contain none, NOT_RUN without --lint
  checked by reading     -> NOT_RUN, reason "manual review"
  other (AUX, prose)     -> NOT_RUN, reason "not covered by a script"
A manual status already recorded in the input (status other than NOT_RUN with a reviewer) is kept.
The top-level "assessment" becomes PARTIAL while any NOT_RUN remains, else ASSESSED, with counts.
Exit codes: 0 no FAIL, 1 at least one FAIL, 2 bad arguments.
"""
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

LINT = {'TYP-03': ['IMPLICIT', 'UNDRIVEN'], 'P5': ['IMPLICIT'], 'COM-05': ['UNOPTFLAT', 'ALWCOMBORDER'],
        'P23': ['UNOPTFLAT', 'ALWCOMBORDER'], 'ARI-01': ['WIDTH', 'WIDTHEXPAND', 'WIDTHTRUNC', 'WIDTHCONCAT'],
        'P8': ['MULTIDRIVEN']}


def coverage(checker):
    out = subprocess.run([sys.executable, '-I', checker, 'coverage'], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, errors='replace').stdout
    cls, res = None, {}
    for line in out.splitlines():
        if line.startswith('=='):
            cls = 'script' if 'this script' in line else 'lint' if 'lint' in line else 'reading'
        else:
            m = re.match(r'\s+([A-Z]+-?[A-Z0-9]*-?\d*)\s', line)
            if m and cls:
                res[m.group(1)] = cls
    return res


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    src, dst = Path(argv[0]), Path(argv[1])
    opt, lints, i = {}, [], 2
    while i < len(argv):
        if argv[i] == '--lint':
            lints.append(argv[i + 1])
        elif argv[i] in ('--checker', '--report'):
            opt[argv[i]] = argv[i + 1]
        else:
            print('unknown option', argv[i])
            return 2
        i += 2
    if '--checker' not in opt or '--report' not in opt:
        print(__doc__)
        return 2
    cov = coverage(opt['--checker'])
    rep = Path(opt['--report']).read_text(encoding='utf-8', errors='replace')
    err, warn = Counter(), Counter()
    for m in re.finditer(r'^\|\s*(ERROR|WARN)\s*\|\s*([^|\s]+)\s*\|', rep, re.M):
        (err if m.group(1) == 'ERROR' else warn)[m.group(2)] += 1
    codes = Counter()
    for lg in lints:
        for m in re.finditer(r'%Warning-([A-Z]+)', Path(lg).read_text(encoding='utf-8', errors='replace')):
            codes[m.group(1)] += 1
    mat = json.loads(src.read_text(encoding='utf-8'))
    for e in mat['entries']:
        if e.get('status', 'NOT_RUN') != 'NOT_RUN' and e.get('reviewer'):
            continue
        rid = e.get('id', '')
        cls = cov.get(rid)
        if cls == 'script':
            e['status'] = 'FAIL' if err[rid] else 'PASS'
            e['evidence'] = f"{Path(opt['--report']).name}: {err[rid]} ERROR, {warn[rid]} WARN"
            e['reason'] = ''
        elif cls == 'lint' and lints:
            hit = {c: codes[c] for c in LINT.get(rid, []) if codes[c]}
            e['status'] = 'FAIL' if hit else 'PASS'
            e['evidence'] = (', '.join(Path(l).name for l in lints) + ': '
                             + (', '.join(f'{c} {n}' for c, n in hit.items()) if hit else
                                'no ' + '/'.join(LINT.get(rid, ['mapped'])) + ' warning'))
            e['reason'] = ''
        elif cls == 'lint':
            e['status'], e['reason'] = 'NOT_RUN', 'checked by lint; no lint log given'
        elif cls == 'reading':
            e['status'], e['reason'] = 'NOT_RUN', 'manual review: the rule checker lists it as checked by reading the RTL'
        else:
            e['status'], e['reason'] = 'NOT_RUN', 'not covered by the rule checker or lint; manual assessment pending'
    cnt = Counter(e['status'] for e in mat['entries'])
    mat['assessment'] = 'PARTIAL' if cnt['NOT_RUN'] else 'ASSESSED'
    mat['assessment_counts'] = dict(cnt)
    mat['assessment_sources'] = {'checker_report': opt['--report'], 'lint_logs': lints}
    dst.write_text(json.dumps(mat, indent=2), encoding='utf-8')
    print(f"{mat['assessment']}: " + ', '.join(f'{k} {v}' for k, v in sorted(cnt.items())))
    for e in mat['entries']:
        if e['status'] == 'FAIL':
            print(f"FAIL {e['id']}: {e['evidence']}")
    return 1 if cnt['FAIL'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
