#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_review_report.py
# Function : unit tests of vlsit_review_report.py: review items, potential bugs and the fix proposal
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_review_report.py   (standard library only; exit 0 when every test passes)."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import vlsit_review_report as R  # noqa: E402

BEHAVIOUR = ("After reset reg_cnt is 0. In WAIT the counter increments every cycle while i_tl_d_valid is low; "
             "when it equals PARA_TIMEOUT_CNT the FSM moves to RESP with reg_err set. If i_tl_d_valid rises in "
             "the same cycle as the compare, the response is taken first and the counter clears.")

IMPL = """# Implementation review of demo - 2026-12-05

## 1. Summary

| Item | Value |
|---|---|
| Review items | 2 |
| Items with issues | 1 |
| Potential bugs | 1 |
| Findings | 1 |
| Waivable | 0 |
| Fixable | 1 |

## 2. Review items

### RI-01 Response timeout

- Scope: section 10.2, REQ-ERR-004, timeout feature
- RTL: `rtl/m_fsm.sv:40-72` always_ff of reg_cnt and the next-state case
- Behaviour: %s
- Expected: REQ-ERR-004 asks for PSLVERR after PARA_TIMEOUT_CNT cycles without a response.
- Result: `issue`
- Related: PB-01, F-01

### RI-02 Reset values

- Scope: section 7.2, reset of the control registers
- RTL: `rtl/m_fsm.sv:30-38`
- Behaviour: %s
- Expected: every control register resets to the value of table 7.2.
- Result: `pass`
- Related: none

## 3. Potential bugs

### PB-01 Counter wraps when PARA_TIMEOUT_CNT is the maximum

- Location: `rtl/m_fsm.sv:55`
- Trigger: PARA_TIMEOUT_CNT = 65535 with a 16-bit counter and a device that never answers.
- Behaviour: the compare uses reg_cnt + 1, which wraps to 0 at 65535, so the equality with 65535 is never true and the FSM waits in WAIT forever.
- Expected: the FSM leaves WAIT after 65535 cycles (REQ-ERR-004).
- Impact: the APB bus hangs; no software recovery exists because PREADY never rises.
- Severity: `High`
- Confidence: `INFERENCE`
- Confirm: a directed test with PARA_TIMEOUT_CNT = 65535 and a silent device, plus an assertion that WAIT ends.
- Verdict: `fix`
- Fix: compare reg_cnt itself with PARA_TIMEOUT_CNT - 1 instead of the incremented value.
- Why: the compared value never exceeds the counter width, so the equality is reachable.

## 4. Findings

| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | Timeout compare can wrap | `rtl/m_fsm.sv:55` | fix | Pending |  |  |  |
| PB-01 | High | Counter wraps at the maximum | `rtl/m_fsm.sv:55` | fix | Pending |  |  |  |

### F-01 Timeout compare can wrap

- Evidence: `rtl/m_fsm.sv:55`
- Assessment: see PB-01; the timeout is not reachable at the largest legal parameter value.
- Verdict: `fix`
- Fix: compare the unincremented counter with PARA_TIMEOUT_CNT - 1.
- Why: the compared value stays inside the counter range for every legal parameter.

## 5. Actions

| Action | Owner | Blocks sign-off |
|---|---|---|

## 6. Limits

- No simulation was run.
""" % (BEHAVIOUR, BEHAVIOUR)


def run_check(text, name="vlsit_impl_2026-12-05.md"):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / name
        path.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = R.check(path)
        return code, out.getvalue()


class ReviewReport(unittest.TestCase):
    def test_complete_impl_report_passes(self):
        code, out = run_check(IMPL)
        self.assertEqual(code, 0, out)
        self.assertIn("2 review item(s), 1 with issues, 1 potential bug(s)", out)

    def test_skeleton_fails_until_filled(self):
        with tempfile.TemporaryDirectory() as d:
            with redirect_stdout(io.StringIO()):
                R.build("impl", "2026-12-05", d, "demo")
                out = io.StringIO()
                with redirect_stdout(out):
                    code = R.check(Path(d) / "vlsit_impl_2026-12-05.md")
        self.assertEqual(code, 1)
        self.assertIn("review item 'RI-01", out.getvalue())

    def test_short_analysis_missing_rtl_and_unrelated_bug(self):
        text = IMPL.replace(BEHAVIOUR, "Counter counts.", 1).replace("`rtl/m_fsm.sv:40-72`", "the FSM", 1)
        text = text.replace("- Related: PB-01, F-01", "- Related: F-01")
        code, out = run_check(text)
        self.assertEqual(code, 1)
        self.assertIn("behaviour analysis has", out)
        self.assertIn("names no <file>.sv:<line>", out)
        self.assertIn("not related to any review item", out)

    def test_issue_needs_related_id_and_summary_counts(self):
        text = IMPL.replace("- Related: PB-01, F-01", "- Related: none").replace("| Potential bugs | 1 |", "| Potential bugs | 3 |")
        code, out = run_check(text)
        self.assertIn("is an issue without a related PB or F ID", out)
        self.assertIn("Potential bugs=3", out)

    def test_no_bug_statement_is_accepted(self):
        start, end = IMPL.index("### PB-01"), IMPL.index("## 4. Findings")
        text = IMPL[:start] + "No potential bug found: the timeout path was traced for every parameter.\n\n" + IMPL[end:]
        text = text.replace("- Related: PB-01, F-01", "- Related: F-01").replace("| Potential bugs | 1 |", "| Potential bugs | 0 |")
        text = text.replace("| PB-01 | High | Counter wraps at the maximum | `rtl/m_fsm.sv:55` | fix | Pending |  |  |  |\n", "")
        code, out = run_check(text)
        self.assertEqual(code, 0, out)

    def test_spec_review_needs_no_rtl_field(self):
        text = IMPL.replace("- RTL: `rtl/m_fsm.sv:40-72` always_ff of reg_cnt and the next-state case\n", "")
        text = text.replace("`rtl/m_fsm.sv:55`", "section 10.2, REQ-ERR-004")
        code, out = run_check(text, "vlsit_spec_2026-12-05.md")
        self.assertEqual(code, 0, out)

    def test_register_lists_every_finding_and_bug(self):
        text = IMPL.replace("| PB-01 | High | Counter wraps at the maximum | `rtl/m_fsm.sv:55` | fix | Pending |  |  |  |\n", "")
        code, out = run_check(text)
        self.assertEqual(code, 1)
        self.assertIn("PB-01 is not listed in the findings register", out)

    def test_missing_register_fails(self):
        start = IMPL.index("| ID | Severity")
        end = IMPL.index("### F-01")
        code, out = run_check(IMPL[:start] + IMPL[end:])
        self.assertEqual(code, 1)
        self.assertIn("no findings register", out)

    def test_engineer_decision_needs_name_and_date(self):
        text = IMPL.replace("| fix | Pending |  |  |  |\n| PB-01", "| fix | Fix RTL |  |  |  |\n| PB-01")
        code, out = run_check(text)
        self.assertIn("without the engineer name", out)
        self.assertIn("without a YYYY-MM-DD date", out)

    def test_decision_value_must_belong_to_the_review(self):
        text = IMPL.replace("| fix | Pending |  |  |  |\n| PB-01", "| fix | Fix SDC | N. Engineer | 2026-12-06 | abc123 |\n| PB-01")
        code, out = run_check(text)
        self.assertIn("is not one of", out)

    def test_confirmed_register_and_sign_off_flag(self):
        text = IMPL.replace("| Pending |  |  |  |", "| Fix RTL | N. Engineer | 2026-12-06 | commit abc123 |")
        code, out = run_check(text)
        self.assertEqual(code, 0, out)
        self.assertIn("engineer confirmed 2, pending 0", out)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "vlsit_impl_2026-12-05.md"
            path.write_text(IMPL, encoding="utf-8")
            with redirect_stdout(io.StringIO()) as out:
                code = R.check(path, require_confirmation=True)
        self.assertEqual(code, 1)
        self.assertIn("waiting for the engineer decision", out.getvalue())

    def test_other_reviews_keep_four_sections(self):
        text = ("## 1. Summary\n\n| Findings | 0 |\n\n## 2. Findings\n\n## 3. Actions\n\n## 4. Limits\n\n- none\n")
        code, out = run_check(text, "vlsit_sdc_2026-12-05.md")
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
