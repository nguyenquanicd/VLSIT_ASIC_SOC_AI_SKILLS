#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_bug_report.py
# Function : unit tests of vlsit_bug_report.py
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_bug_report.py   (standard library only; exit 0 when every test passes)."""
import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vlsit_bug_report as C  # noqa: E402

VALUES = {"Source ID": "none", "Level": "block", "Found by": "assertion A_TMO_001", "Testcase": "t_timeout_max, cfg_default",
          "Seed": "12345", "Log": "`sim/runs/r001/run.log:812`", "Reproduction": "make -C sim TEST=t_timeout_max SEED=12345",
          "Symptom": "o_pready never rises", "Expected": "PSLVERR after the timeout (spec 10.2)",
          "Root-cause analysis": "reg_cnt wraps, see `rtl/m_fsm.sv:55`", "Evidence": "waves/t.fst 0-700 us",
          "Classification": "RTL defect", "Confidence": "FACT", "Severity": "High - the bus hangs",
          "Proposed action": "Fix RTL: compare with the maximum minus one", "Conclusion": "The timeout is unreachable."}
REGISTER = """| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-01 | High | a | `a.sv:1` | fix RTL | Pending |  |  |  |
| F-02 | Low | b | `a.sv:2` | waive | Pending |  |  |  |
| F-03 | Low | c | `a.sv:3` | not CDC | Pending |  |  |  |
| F-10 | Low | d | `a.sv:4` | fix SDC | Waive | N. Engineer | 2026-12-12 | W-1 |
"""


def field(text, bug, name, value):
    """Set one row of one bug table."""
    start = text.index("### " + bug)
    pattern = re.compile(r"^\| %s \|.*$" % re.escape(name), re.M)
    return text[:start] + pattern.sub(lambda _m: "| %s | %s |" % (name, value), text[start:], count=1)


class BugReport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.overall = self.root / "spec" / "VLSIT_DEMO_IP_BUG_REPORT.md"

    def run_tool(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = C.main([str(a) for a in args])
        return code, out.getvalue()

    def report(self, step="verification"):
        return self.root / "bug_report" / ("vlsit_demo_ip_%s.md" % step)

    def init(self, step="verification"):
        return self.run_tool("init", "--root", self.root, "--ip", "Demo IP", "--step", step)

    def add(self, step="verification", title="Counter wraps", **changes):
        path = self.report(step)
        code, out = self.run_tool("add", path, "--title", title, "--date", "2026-12-10")
        self.assertEqual(code, 0, out)
        bug = re.search(r"BUG-\d+", out).group(0)
        text = path.read_text(encoding="utf-8")
        for name, value in dict(VALUES, **changes).items():
            text = field(text, bug, name, value)
        path.write_text(text, encoding="utf-8")
        self.run_tool("sync", path)
        return bug

    def edit(self, bug, step="verification", **changes):
        path = self.report(step)
        text = path.read_text(encoding="utf-8")
        for name, value in changes.items():
            text = field(text, bug, name.replace("_", " "), value)
        path.write_text(text, encoding="utf-8")
        self.run_tool("sync", path)

    def decide(self, bug, **more):
        self.edit(bug, **dict({"Engineer_Confirmation": "Fix RTL", "Engineer": "N. Engineer", "Date": "2026-12-12"}, **more))

    def check(self, *flags, step="verification"):
        return self.run_tool("check", self.report(step), *flags)

    def summary(self, step="verification", *flags, date="2026-12-13"):
        return self.run_tool("summary", "--root", self.root, "--ip", "Demo IP", "--step", step, "--date", date, *flags)

    # ---- step report
    def test_init_names_the_file_and_keeps_an_existing_one(self):
        self.init()
        self.assertEqual(self.check()[0], 0)
        self.add()
        self.assertIn("KEPT", self.init()[1])
        self.assertIn("BUG-001", self.report().read_text(encoding="utf-8"))

    def test_skeleton_fails_until_filled(self):
        self.init()
        self.run_tool("add", self.report(), "--title", "x")
        code, out = self.check()
        self.assertEqual(code, 1)
        self.assertIn("placeholder", out)

    def test_filled_report_passes_and_sign_off_needs_a_decision(self):
        self.init()
        self.add(title="Pipe | in title")
        self.assertEqual(self.check(), (0, self.check()[1]))
        code, out = self.check("--require-confirmation")
        self.assertEqual(code, 1)
        self.assertIn("still Pending", out)

    def test_decision_rules(self):
        self.init()
        bug = self.add()
        self.edit(bug, Engineer="AI agent")
        self.assertIn("only the deciding engineer", self.check()[1])
        self.edit(bug, Engineer="", Engineer_Confirmation="Fix RTL", Date="12/12")
        out = self.check()[1]
        self.assertIn("without the engineer name", out)
        self.assertIn("YYYY-MM-DD", out)
        self.edit(bug, Engineer_Confirmation="Maybe")
        self.assertIn("is not Pending or one of", self.check()[1])
        self.decide(bug, Status="Closed", Resolution="")
        self.assertIn("Closed without a resolution", self.check()[1])

    def test_old_waive_spelling_is_read(self):
        self.init()
        bug = self.add()
        self.decide(bug, Engineer_Confirmation="Ignore (waive)")
        self.assertEqual(self.check("--require-confirmation")[0], 0)

    def test_index_mismatch_missing_entry_and_file_line(self):
        self.init()
        bug = self.add()
        good = self.report().read_text(encoding="utf-8")
        self.report().write_text(good.replace("| Fix RTL | Pending | Open |", "| Fix RTL | Fix RTL | Closed |"), encoding="utf-8")
        self.assertIn("the index says BUG-001", self.check()[1])
        self.report().write_text(re.sub(r"^\| BUG-001 \|.*\n", "", good, flags=re.M), encoding="utf-8")
        self.assertIn("BUG-001 is not in the index", self.check()[1])
        self.edit(bug, **{"Root-cause analysis": "the compare is never true"})
        self.assertIn("file:line", self.check()[1])

    def test_source_finds_unpublished_rows(self):
        source = self.root / "vlsit_cdc_2026-12-10.md"
        source.write_text(REGISTER, encoding="utf-8")
        self.init("cdc_review")
        code, out = self.check("--source", source, step="cdc_review")
        self.assertEqual(code, 1)
        self.assertIn("F-01 of", out)
        for rid in ("F-02", "F-03", "F-10"):
            self.assertNotIn(rid, out)
        self.add("cdc_review", **{"Source ID": "`vlsit_cdc_2026-12-10.md#F-01`"})
        code, out = self.check("--source", source, step="cdc_review")
        self.assertEqual(code, 0, out)

    def test_lint_groups_are_told_apart_by_phase(self):
        source = self.root / "lint_review_report.md"
        table = REGISTER.replace("fix RTL", "real-bug: option A").replace("not CDC", "style").replace("F-", "G")
        source.write_text("## Phase 01\n\n%s\n## Phase 02\n\n%s" % (table, table), encoding="utf-8")
        self.init("lint_review")
        self.add("lint_review", **{"Source ID": "lint_review_report.md#P01-G01"})
        out = self.check("--source", source, step="lint_review")[1]
        self.assertNotIn("P01-G01 of", out)
        self.assertIn("P02-G01 of", out)

    # ---- overall report
    def test_summary_numbers_links_and_history(self):
        for step in ("verification", "cdc_review"):
            self.init(step)
        self.assertEqual([self.add(), self.add("cdc_review", "Pulse lost"), self.add()], ["BUG-001", "BUG-002", "BUG-003"])
        code, out = self.summary()
        self.assertEqual(code, 0, out)
        text = self.overall.read_text(encoding="utf-8")
        self.assertIn("[BUG-002](../bug_report/vlsit_demo_ip_cdc_review.md#bug-002-pulse-lost)", text)
        self.assertIn("| Bugs | 3 |", text)
        self.decide("BUG-001", Status="Closed", Resolution="commit abc1234; r002 fails before, r003 passes after")
        self.assertEqual(self.summary("bug_fix", "--note", "BUG-001 fixed", date="2026-12-14")[0], 0)
        text = self.overall.read_text(encoding="utf-8")
        self.assertIn("| 2026-12-13 | verification | BUG-001 | New |", text)
        self.assertIn("| 2026-12-14 | bug_fix | BUG-001 | Status | Open -> Closed |", text)
        self.assertIn("BUG-001 fixed", text)
        self.assertNotIn("| BUG-001 |", text.split("## 4.")[1].split("## 5.")[0].replace("](", "|"))

    def test_same_run_twice_changes_nothing(self):
        self.init()
        self.add()
        self.summary()
        first = self.overall.read_text(encoding="utf-8")
        self.summary()
        self.assertEqual(first, self.overall.read_text(encoding="utf-8"))

    def test_removed_bug_stays_in_history(self):
        self.init()
        self.add()
        self.summary()
        self.report().unlink()
        self.init()
        self.assertIn("in no step report any more", self.summary(date="2026-12-15")[1])
        self.assertIn("| BUG-001 | Removed |", self.overall.read_text(encoding="utf-8"))

    def test_errors_leave_the_overall_report_unchanged(self):
        self.assertEqual(self.summary()[0], 1)
        self.init()
        self.add()
        self.init("cdc_review")
        self.report("cdc_review").write_text(self.report().read_text(encoding="utf-8"), encoding="utf-8")
        code, out = self.summary()
        self.assertEqual(code, 1)
        self.assertIn("BUG-001 is used in", out)
        self.assertFalse(self.overall.exists())

    def test_hand_written_report_is_kept(self):
        self.init()
        self.overall.parent.mkdir()
        self.overall.write_text("# My history\n\n## 1. Summary\n\nkeep me\n", encoding="utf-8")
        self.assertEqual(self.summary()[0], 1)
        self.assertEqual(self.summary("verification", "--adopt")[0], 0)
        self.assertEqual(self.summary(date="2026-12-20")[0], 0)
        text = self.overall.read_text(encoding="utf-8")
        self.assertIn("keep me", text)
        self.assertEqual(text.count(C.BEGIN), 1)


if __name__ == "__main__":
    unittest.main()
