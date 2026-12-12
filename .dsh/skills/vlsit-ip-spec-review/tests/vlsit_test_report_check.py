#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_report_check.py
# Function : unit tests for the findings register of vlsit_report_check.py and vlsit_scorecard.py
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_report_check.py   (standard library only; exit 0 when every test passes)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'
CHECK = SCRIPTS / 'vlsit_report_check.py'
SCORE = SCRIPTS / 'vlsit_scorecard.py'
DECIDED = 'Update specification'          # an allowed decision of this review
FOREIGN = 'Update document'          # a decision of another review, not allowed here
CHAPTERS = ['Executive summary', 'Scorecard', 'Application fit', 'Features', 'Functions',
            'Interfaces', 'Clock, reset and CDC', 'Parameters', 'ASIC feasibility', 'SDC and timing',
            'Area and power', 'Performance', 'Software', 'DFT', 'Security', 'Verification quality',
            'Documentation', 'Integration effort', 'Market position', 'Actions', 'Evidence appendix']
HEADER = ('| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation '
          '| Engineer | Date | Resolution |\n|---|---|---|---|---|---|---|---|---|')


def run(script, *args):
    result = subprocess.run([sys.executable, str(script)] + [str(a) for a in args],
                            capture_output=True, text=True, encoding='utf-8', errors='replace')
    return result.returncode, result.stdout + result.stderr


def report(folder, register):
    lines = []
    for index, name in enumerate(CHAPTERS, 1):
        lines += ['## %d. %s' % (index, name), '**EN.** x', '**VI.** x', '']
    lines += ['| ID | Severity | Area | Statement (EN) | Phát hiện (VI) | Locator |',
              '|---|---|---|---|---|---|',
              '| F-001 | Major | interfaces | FACT x | y | section 6.2 |', ''] + register
    path = Path(folder) / 'REVIEW_X.md'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


class FindingsRegister(unittest.TestCase):
    """R-027: every finding has one register row; only the engineer decides."""

    def check(self, folder, register, *extra):
        out = Path(folder) / 'f.json'
        code, text = run(CHECK, report(folder, register), '--out', out, *extra)
        return code, text, out

    def test_pending_row_passes_and_fails_at_sign_off(self):
        with tempfile.TemporaryDirectory() as folder:
            row = '| F-001 | Major | t | section 6.2 | fix | Pending |  |  |  |'
            code, text, out = self.check(folder, [HEADER, row])
            self.assertEqual(code, 0, text)
            finding = json.loads(out.read_text(encoding='utf-8'))['findings'][0]
            self.assertEqual(finding['engineer_confirmation'], 'Pending')
            code, text, _ = self.check(folder, [HEADER, row], '--require-confirmation')
            self.assertEqual(code, 2)
            self.assertIn('register row F-001 is still waiting for the engineer decision', text)

    def test_decided_row_passes_sign_off(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text, _ = self.check(folder, [HEADER,
                '| F-001 | Major | t | section 6.2 | fix | %s | B. Le | 2026-12-02 | rev 4 |' % DECIDED],
                '--require-confirmation')
            self.assertEqual(code, 0, text)

    def test_missing_register_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text, _ = self.check(folder, [])
            self.assertEqual(code, 2)
            self.assertIn('no findings register', text)

    def test_decided_row_without_engineer_or_date_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text, _ = self.check(folder, [HEADER,
                '| F-001 | Major | t | section 6.2 | fix | Waive |  | 2/12/2026 |  |'])
            self.assertEqual(code, 2)
            self.assertIn('without the engineer name', text)
            self.assertIn('without a YYYY-MM-DD date', text)

    def test_foreign_value_and_missing_row_fail(self):
        with tempfile.TemporaryDirectory() as folder:
            code, text, _ = self.check(folder, [HEADER,
                '| F-002 | Major | t | section 6.2 | fix | %s | B. Le | 2026-12-02 | x |' % FOREIGN])
            self.assertEqual(code, 2)
            self.assertIn('F-001 is not listed in the findings register', text)
            self.assertIn('is not one of', text)

    def test_scorecard_decided_finding_needs_engineer(self):
        with tempfile.TemporaryDirectory() as folder:
            card = Path(folder) / 's.json'
            finding = {'id': 'F-001', 'area': 'interfaces', 'severity': 'Major', 'label': 'FACT',
                       'locator': 'section 6.2', 'title': 't', 'engineer_confirmation': DECIDED,
                       'date': '2026-12-02'}
            card.write_text(json.dumps({'areas': [{'id': 'interfaces', 'score': 3, 'justification': 'ok'}],
                                        'findings': [finding]}), encoding='utf-8')
            code, text = run(SCORE, card)
            self.assertEqual(code, 2)
            self.assertIn('without the engineer name', text)
            finding.update({'engineer_confirmation': 'Pending', 'date': ''})
            card.write_text(json.dumps({'areas': [{'id': 'interfaces', 'score': 3, 'justification': 'ok'}],
                                        'findings': [finding]}), encoding='utf-8')
            self.assertEqual(run(SCORE, card)[0], 0)
            code, text = run(SCORE, card, '--require-confirmation')
            self.assertEqual(code, 2)
            self.assertIn('still waiting for the engineer decision', text)


if __name__ == '__main__':
    unittest.main(verbosity=2)
