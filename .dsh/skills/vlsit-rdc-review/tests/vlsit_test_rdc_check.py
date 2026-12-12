#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_rdc_check.py
# Function : Test vlsit_rdc_check.py on a minimal report: the findings register and the engineer confirmation
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Test the findings register check of vlsit_rdc_check.py (rule R-037).

Usage: vlsit_test_rdc_check.py
Runs in a temporary folder. Exit 0 when every test passes, 1 otherwise.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE.parent / 'scripts' / 'vlsit_rdc_check.py'
RESULTS = []
REGISTER = ('| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |\n'
            '|---|---|---|---|---|---|---|---|---|\n'
            '| G-01 | High | Missing reset synchroniser | top.sv:3 | fix RTL | %s |\n')
REPORT = """# RDC review of top

## 1. Summary

| Item | Value |
|---|---|
| groups | 1 |

## 2. Inputs

## 3. Reset domains

## 4. Reset domain crossings

## 5. Reset mechanisms

![sync](svg/01_reset_sync.svg)

## 6. Tool violation summary

## 7. Groups by root cause

| Group | Root cause | Members | Paths | Verdict | Evidence |
|---|---|---|---|---|---|
| G-01 | missing reset synchroniser | V-1 | a to b | fix RTL | top.sv:3 |

%s
## 8. SDC gaps

## 9. Open questions and limits

- none
"""


def run(out, *extra):
    res = subprocess.run([sys.executable, str(CHECK), str(out), '--data', str(out / 'rdc_data.json')] + list(extra),
                         capture_output=True, text=True, encoding='utf-8', errors='replace')
    return res.returncode, res.stdout + res.stderr


def make(work, cells, group=None):
    out = work / ('case_%d' % len(list(work.iterdir())))
    (out / 'svg').mkdir(parents=True)
    (out / 'svg' / '01_reset_sync.svg').write_text('<svg/>', encoding='utf-8')
    (out / 'svg' / '01_reset_sync.drawio').write_text('<mxfile/>', encoding='utf-8')
    (out / 'violations.json').write_text('{"violations": []}', encoding='utf-8')
    register = REGISTER % cells if cells is not None else ''
    (out / 'RDC_REVIEW_top.md').write_text(REPORT % register, encoding='utf-8')
    entry = {'id': 'G-01', 'verdict': 'fix RTL', 'engineer_confirmation': 'Pending', 'engineer': '', 'date': ''}
    entry.update(group or {})
    data = {'counts': {'groups': 1}, 'groups': [entry],
            'mechanisms': [{'name': 'reset synchroniser', 'figure': 'svg/01_reset_sync.svg'}]}
    (out / 'rdc_data.json').write_text(json.dumps(data), encoding='utf-8')
    return out


def test(name, work, cells, want_code, want_text, *extra, group=None):
    code, text = run(make(work, cells, group), *extra)
    ok = code == want_code and want_text in text
    RESULTS.append(ok)
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok else ': exit %d\n%s' % (code, text)))


def main():
    work = Path(tempfile.mkdtemp(prefix='vlsit_rdc_test_'))
    try:
        test('a Pending row passes before sign-off', work, 'Pending | | | ', 0, 'engineer confirmed 0, pending 1')
        test('a decided row with name and date passes', work, 'Fix RTL | A. Nguyen | 2026-12-12 | abc123',
             0, 'engineer confirmed 1, pending 0', '--require-confirmation',
             group={'engineer_confirmation': 'Fix RTL', 'engineer': 'A. Nguyen', 'date': '2026-12-12'})
        test('a missing register fails', work, None, 1, 'no findings register')
        test('a decided row without name and date fails', work, 'Waive | | | W-1', 1, 'without the engineer name')
        test('a value outside the allowed set fails', work, 'Update HAS | A. Nguyen | 2026-12-12 | x', 1,
             'is not one of Fix RTL, Fix SDC, Waive, Need more info')
        test('--require-confirmation fails a Pending row', work, 'Pending | | | ', 1,
             'is still waiting for the engineer decision', '--require-confirmation')
        test('a decided group in the data needs a date', work, 'Pending | | | ', 1, 'without a YYYY-MM-DD date',
             group={'engineer_confirmation': 'Fix SDC', 'engineer': 'A. Nguyen', 'date': '12/12/2026'})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('RESULT: %d passed, %d failed' % (RESULTS.count(True), RESULTS.count(False)))
    return 0 if all(RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
