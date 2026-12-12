#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_lec_check.py
# Function : unit tests for the findings register of vlsit_lec_check.py (rule R-041)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_lec_check.py   (standard library only; exit 0 when every test passes)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / 'scripts' / 'vlsit_lec_check.py'
HEADER = ('| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation '
          '| Engineer | Date | Resolution |\n|---|---|---|---|---|---|---|---|---|')
PENDING_ROWS = ['| C-00 | Critical | dont_verify on u_core | run.tcl:12 | fix | Pending |  |  |  |',
                '| `F-01` | High | out_q differs | run.log:40 | fix | Pending |  |  |  |']


def build(folder, register):
    """Write a minimal delivered folder with the given register lines."""
    out = Path(folder)
    sections = []
    for title in ('## 1. Environment', '## 2. Configuration risks', '## 3. Logs',
                  '## 4. Five failing points', '## 5. Summary and actions'):
        sections += [title, '', 'x', '', '### Tiếng Việt', '', 'x', '']
    sections += ['`F-01` ![cone](svg/F-01_cone.svg)', ''] + register
    (out / 'LEC_REVIEW_top.md').write_text('\n'.join(sections) + '\n', encoding='utf-8')
    (out / 'checks.json').write_text('{}', encoding='utf-8')
    (out / 'svg').mkdir()
    (out / 'svg' / 'F-01_cone.svg').write_text('<svg/>', encoding='utf-8')
    data = {'counts': {}, 'traced': [{'id': 'F-01'}],
            'risks': [{'id': 'C-00', 'severity': 'Critical'}], 'findings': []}
    (out / 'lec_data.json').write_text(json.dumps(data), encoding='utf-8')
    return out


def run(out, *extra):
    result = subprocess.run([sys.executable, str(CHECK), str(out), '--data', str(out / 'lec_data.json')]
                            + list(extra), capture_output=True, text=True, encoding='utf-8', errors='replace')
    return result.returncode, result.stdout + result.stderr


class FindingsRegister(unittest.TestCase):
    def test_pending_register_passes_and_fails_at_sign_off(self):
        with tempfile.TemporaryDirectory() as folder:
            out = build(folder, [HEADER] + PENDING_ROWS)
            code, text = run(out)
            self.assertEqual(code, 0, text)
            self.assertIn('pending 2', text)
            code, text = run(out, '--require-confirmation')
            self.assertEqual(code, 1)
            self.assertIn('register row C-00 is still waiting for the engineer decision', text)

    def test_decided_rows_pass_sign_off(self):
        with tempfile.TemporaryDirectory() as folder:
            out = build(folder, [HEADER,
                                 '| C-00 | Critical | t | run.tcl:12 | fix | Fix setup | A. Tran | 2026-12-01 | rev 2 |',
                                 '| F-01 | High | t | run.log:40 | waive | Waive | A. Tran | 2026-12-01 | W-7 |'])
            code, text = run(out, '--require-confirmation')
            self.assertEqual(code, 0, text)

    def test_missing_register_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text = run(build(folder, []))
            self.assertEqual(code, 1)
            self.assertIn('no findings register', text)

    def test_missing_row_and_bad_decision_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            out = build(folder, [HEADER,
                                 '| C-00 | Critical | t | run.tcl:12 | fix | Fix SDC | A. Tran | 2026-12-01 | x |'])
            code, text = run(out)
            self.assertEqual(code, 1)
            self.assertIn('F-01 is not listed in the findings register', text)
            self.assertIn("'Fix SDC' is not one of Fix setup, Fix RTL, Waive, Need more info", text)

    def test_decided_row_without_engineer_or_date_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            out = build(folder, [HEADER, PENDING_ROWS[0],
                                 '| F-01 | High | t | run.log:40 | fix | Fix RTL |  | 1 Dec |  |'])
            code, text = run(out)
            self.assertEqual(code, 1)
            self.assertIn('register row F-01 is decided (Fix RTL) without the engineer name', text)
            self.assertIn('register row F-01 is decided (Fix RTL) without a YYYY-MM-DD date', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
