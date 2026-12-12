#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_bug_report_check.py
# Function : unit tests of vlsit_bug_report_check.py (R-310 to R-312)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_bug_report_check.py   (standard library only; exit 0 when every test passes)."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vlsit_bug_report_check as C  # noqa: E402

TEMPLATE = (ROOT / "reference" / "templates" / "vlsit_bug_report.md.tpl").read_text(encoding="utf-8")

FILLED = TEMPLATE
for old, new in (
        ("<short title>", "Timeout counter wraps at the maximum"),
        ("| <Critical / High / Medium / Low> | <classification> | <Fix RTL / Update document / Ignore (waive) / Need more info> |",
         "| High | RTL defect | Fix RTL |"),
        ("| High | 0 |", "| High | 1 |"),
        ("<one line>", "Timeout counter wraps at the maximum"),
        ("<unit / block / system / review / tool>", "block"),
        ("<test, checker, assertion ID, review item or tool>", "assertion A_TMO_001"),
        ("<t_... and configuration>", "t_timeout_max, cfg_default"),
        ("<seed, or \"not random\">", "12345"),
        ("<`sim/runs/RUN_ID/run.log:line` of the first failure>", "`sim/runs/r001/run.log:812`"),
        ("<exact command>", "make -C sim TEST=t_timeout_max SEED=12345"),
        ("<what was observed, with the time and the signal or register>", "o_pready never rises after 65535 cycles"),
        ("<what the specification or the standard requires, with its section or clause>", "PSLVERR after the timeout (spec 10.2)"),
        ("<the chain from the stimulus to the wrong output, traced to `file:line` of the RTL, the testbench, the specification or the tool>",
         "reg_cnt + 1 wraps to 0, so the compare at `rtl/m_fsm.sv:55` is never true"),
        ("<waveform file, signals and time window; probe, assertion or scoreboard message>", "waves/t_timeout_max.fst 0-700 us, reg_cnt"),
        ("<RTL defect / Specification defect / Specification ambiguity / Testbench defect / Tool or flow issue / Not a defect>", "RTL defect"),
        ("<FACT (shown by a run, a trace or the code) / INFERENCE (reasoned, not yet shown)>", "FACT"),
        ("<Critical / High / Medium / Low, with the impact on the system>", "High - the APB bus hangs"),
        ("<Fix RTL / Update document / Ignore (waive) / Need more info: the change proposed, the files, and the test that will fail before and pass after>",
         "Fix RTL: compare reg_cnt with PARA_TIMEOUT_CNT - 1 in rtl/m_fsm.sv; t_timeout_max fails before and passes after"),
        ("<one or two sentences: what is wrong, where, and what the author recommends>", "The timeout is unreachable at the largest parameter; fix the compare."),
):
    assert old in FILLED, old
    FILLED = FILLED.replace(old, new)
# the document header is not checked by the script; clear its placeholders as an author would
FILLED = FILLED.replace("<IP name>", "demo")


def run(text, *flags):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "bug_report.md"
        path.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = C.main([str(path)] + list(flags))
        return code, out.getvalue()


DECIDED = FILLED.replace("| Engineer Confirmation | Pending |", "| Engineer Confirmation | Fix RTL |") \
    .replace("| Engineer |  |", "| Engineer | N. Engineer |").replace("| Date |  |", "| Date | 2026-12-12 |") \
    .replace("| Resolution |  |", "| Resolution | commit abc1234; r002 fails before, r003 passes after |") \
    .replace("| Fix RTL | Pending | Open |", "| Fix RTL | Fix RTL | Closed |").replace("| Status | Open |", "| Status | Closed |") \
    .replace("| Pending confirmation | 1 |", "| Pending confirmation | 0 |") \
    .replace("| Engineer confirmed | 0 |", "| Engineer confirmed | 1 |").replace("| Closed | 0 |", "| Closed | 1 |")


class BugReportCheck(unittest.TestCase):
    def test_raw_template_fails(self):
        code, out = run(TEMPLATE)
        self.assertEqual(code, 1)
        self.assertIn("placeholder", out)

    def test_filled_pending_report_passes(self):
        code, out = run(FILLED)
        self.assertEqual(code, 0, out)
        self.assertIn("1 pending", out)

    def test_require_confirmation_fails_pending(self):
        code, out = run(FILLED, "--require-confirmation")
        self.assertEqual(code, 1)
        self.assertIn("still Pending", out)

    def test_decided_and_closed_report_passes(self):
        code, out = run(DECIDED, "--require-confirmation")
        self.assertEqual(code, 0, out)
        self.assertIn("1 closed", out)

    def test_decision_needs_name_date_and_valid_value(self):
        text = DECIDED.replace("| Engineer | N. Engineer |", "| Engineer |  |").replace("| Date | 2026-12-12 |", "| Date | 12/12 |")
        code, out = run(text)
        self.assertIn("without the engineer name", out)
        self.assertIn("YYYY-MM-DD", out)
        code, out = run(FILLED.replace("| Engineer Confirmation | Pending |", "| Engineer Confirmation | Maybe |"))
        self.assertIn("is not Pending or one of", out)

    def test_ai_must_not_fill_engineer_rows(self):
        code, out = run(FILLED.replace("| Engineer |  |", "| Engineer | AI agent |"))
        self.assertEqual(code, 1)
        self.assertIn("only the deciding engineer", out)

    def test_closed_without_resolution_and_index_mismatch(self):
        text = DECIDED.replace("| Resolution | commit abc1234; r002 fails before, r003 passes after |", "| Resolution |  |")
        code, out = run(text)
        self.assertIn("Closed without a resolution", out)
        code, out = run(DECIDED.replace("| Fix RTL | Fix RTL | Closed |", "| Fix RTL | Pending | Open |"))
        self.assertIn("the index says BUG-001", out)

    def test_defect_needs_file_line_and_index_entry(self):
        text = FILLED.replace("the compare at `rtl/m_fsm.sv:55` is never true", "the compare is never true")
        code, out = run(text)
        self.assertIn("file:line", out)
        start = FILLED.index("| BUG-001 |")
        end = FILLED.index("\n", start) + 1
        code, out = run(FILLED[:start] + FILLED[end:])
        self.assertIn("BUG-001 is not in the index", out)


if __name__ == "__main__":
    unittest.main()
