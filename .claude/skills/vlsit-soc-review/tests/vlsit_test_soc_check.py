#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_soc_check.py
# Function : Test vlsit_soc_check.py on a minimal report: the findings register and the engineer confirmation
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Test the findings register check of vlsit_soc_check.py (rule R-036).

Usage: vlsit_test_soc_check.py
Runs in a temporary folder. Exit 0 when every test passes, 1 otherwise.
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHECK = HERE.parent / 'scripts' / 'vlsit_soc_check.py'
RESULTS = []
REGISTER = ('| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |\n'
            '|---|---|---|---|---|---|---|---|---|\n'
            '| F-01 | Critical | Floating interrupt input | top.sv:3 | fix RTL | %s |\n')
REPORT = """# SoC review of chip - 2026-12-12 / Đánh giá SoC chip - 2026-12-12

## 1. Summary

| Item | Value |
|---|---|
| findings | 1 |

### 1.1 Tiếng Việt

## 2. Inputs

### 2.1 Tiếng Việt

## 3. HAS coverage

### 3.1 Tiếng Việt

## 4. System facts

### 4.1 Tiếng Việt

## 5. Hierarchy and connections

### 5.1 Tiếng Việt

## 6. Connection findings

### 6.1 Tiếng Việt

## 7. Tie, pulse and limitation findings

### 7.1 Tiếng Việt

## 8. Findings and fixes

%s
### F-01 Floating interrupt input

- Severity: `Critical`
- Evidence: `top.sv:3`
- Assessment: the irq input of u_gic has no connection.
- Verdict: `fix RTL`
- Fix: connect u_uart.irq to u_gic.irq[3].
- Why: the HAS interrupt map assigns line 3 to the UART.

### 8.1 Tiếng Việt

## 9. Actions and limits

- none
"""


def run(out, *extra):
    res = subprocess.run([sys.executable, str(CHECK), str(out), '--data', str(out / 'soc_data.json')] + list(extra),
                         capture_output=True, text=True, encoding='utf-8', errors='replace')
    return res.returncode, res.stdout + res.stderr


def make(work, cells, group=None):
    out = work / ('case_%d' % len(list(work.iterdir())))
    (out / 'assets').mkdir(parents=True)
    for artefact in ('has.md', 'has.json', 'rtl.json', 'findings.json'):
        (out / artefact).write_text('{}', encoding='utf-8')
    register = REGISTER % cells if cells is not None else ''
    (out / 'vlsit_soc_2026-12-12.md').write_text(REPORT % register, encoding='utf-8')
    entry = {'id': 'F-01', 'verdict': 'fix RTL', 'engineer_confirmation': 'Pending', 'engineer': '', 'date': ''}
    entry.update(group or {})
    data = {'counts': {'findings': 1}, 'findings': [entry]}
    (out / 'soc_data.json').write_text(json.dumps(data), encoding='utf-8')
    return out


def test(name, work, cells, want_code, want_text, *extra, group=None):
    code, text = run(make(work, cells, group), *extra)
    ok = code == want_code and want_text in text
    RESULTS.append(ok)
    print('%s %s%s' % ('PASS' if ok else 'FAIL', name, '' if ok else ': exit %d\n%s' % (code, text)))


def main():
    work = Path(tempfile.mkdtemp(prefix='vlsit_soc_test_'))
    try:
        test('a Pending row passes before sign-off', work, 'Pending | | | ', 0, 'engineer confirmed 0, pending 1')
        test('a decided row with name and date passes', work, 'Fix RTL | A. Nguyen | 2026-12-12 | abc123',
             0, 'engineer confirmed 1, pending 0', '--require-confirmation',
             group={'engineer_confirmation': 'Fix RTL', 'engineer': 'A. Nguyen', 'date': '2026-12-12'})
        test('a missing register fails', work, None, 1, 'no findings register')
        test('a decided row without name and date fails', work, 'Waive | | | W-1', 1, 'without the engineer name')
        test('a value outside the allowed set fails', work, 'Fix SDC | A. Nguyen | 2026-12-12 | x', 1,
             'is not one of Fix RTL, Update HAS, Waive, Need more info')
        test('--require-confirmation fails a Pending row', work, 'Pending | | | ', 1,
             'is still waiting for the engineer decision', '--require-confirmation')
        test('a decided finding in the data needs a date', work, 'Pending | | | ', 1, 'without a YYYY-MM-DD date',
             group={'engineer_confirmation': 'Update HAS', 'engineer': 'A. Nguyen', 'date': '12/12/2026'})
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print('RESULT: %d passed, %d failed' % (RESULTS.count(True), RESULTS.count(False)))
    return 0 if all(RESULTS) else 1


if __name__ == '__main__':
    sys.exit(main())
