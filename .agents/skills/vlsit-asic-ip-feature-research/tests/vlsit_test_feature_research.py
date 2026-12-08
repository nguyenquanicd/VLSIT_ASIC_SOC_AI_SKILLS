#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_feature_research.py
# Function : unit tests of vlsit_asic_ip_feature_research.py and vlsit_rtl_repo_search.py (offline)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_feature_research.py   (standard library only, no network; exit 0 when every test passes)."""
import csv
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vlsit_asic_ip_feature_research as R  # noqa: E402
import vlsit_rtl_repo_search as S  # noqa: E402


def run(*argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = R.main([str(a) for a in argv])
    return code, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name) / "study"
        self.docs = Path(self.tmp.name) / "docs"
        self.docs.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def init(self, profile="high", mode="documents-first"):
        self.assertEqual(run("init", self.dir, "--profile", profile, "--mode", mode)[0], 0)

    def doc(self, name, text):
        path = self.docs / name
        path.write_text(text, encoding="utf-8")
        return path

    def add_datasheet(self, n):
        return run("register", self.dir, "--category", "datasheet", "--title", "DS %d" % n,
                   "--family-key", "fam_%d" % n, "--file", self.doc("ds%d.pdf" % n, "datasheet %d" % n),
                   "--access-basis", "user-authorized", "--approved")

    def add_paper(self, n):
        return run("register", self.dir, "--category", "paper", "--title", "Paper %d" % n,
                   "--doi", "10.1/p%d" % n, "--peer-reviewed", "yes", "--file", self.doc("p%d.pdf" % n, "paper %d" % n),
                   "--access-basis", "user-authorized", "--approved")

    def add_repo(self, n, licence="MIT", url=None):
        return run("add-repo", self.dir, "--title", "repo %d" % n, "--url", url or "https://github.com/o/r%d" % n,
                   "--revision", "%07x" % (0xabc0000 + n), "--hdl", "Verilog", "--testbench", "yes",
                   "--license-notice", licence, "--access-basis", "open-access", "--approved")

    def report(self, name="report.md", text="report"):
        (self.dir / name).write_text(text, encoding="utf-8")
        return run("deliverable", self.dir, "--id", "report", "--kind", "report", "--path", name)


class Bundle(Base):
    # ------------------------------------------------------------ profiles and thresholds
    def test_high_profile_ready_with_ten_plus_ten(self):
        self.init()
        for n in range(10):
            self.assertEqual(self.add_datasheet(n)[0], 0)
            self.assertEqual(self.add_paper(n)[0], 0)
        self.report()
        code, out = run("check", self.dir)
        self.assertEqual(code, 0, out)
        self.assertIn("READY: profile=high datasheets=10/10 papers=10/10", out)

    def test_low_profile_counts_repositories_only(self):
        self.init("low", "search")
        for n in range(4):
            self.assertEqual(self.add_repo(n)[0], 0)
        self.report()
        code, out = run("check", self.dir)
        self.assertEqual(code, 4)
        self.assertIn("rtl_repos=4/5", out)
        self.assertIn("missing_rtl_repos=1", out)
        self.assertNotIn("datasheets", out)
        self.add_repo(4)
        self.assertEqual(run("check", self.dir)[0], 0)

    def test_repository_without_licence_or_duplicate_url_does_not_count(self):
        self.init("low", "search")
        for n in range(5):
            self.add_repo(n, licence="NOASSERTION" if n == 0 else "MIT")
        code, out = self.add_repo(9, url="https://www.github.com/O/R1.git")
        self.assertEqual(code, 1)
        self.assertIn("already recorded", out)
        self.report()
        self.assertIn("rtl_repos=4/5", run("check", self.dir)[1])

    def test_repository_needs_pinned_revision(self):
        self.init("low")
        code, out = run("add-repo", self.dir, "--title", "x", "--url", "https://github.com/o/x", "--revision", "main",
                        "--hdl", "Verilog", "--access-basis", "open-access", "--approved")
        self.assertEqual(code, 1)
        self.assertIn("pinned commit", out)

    def test_full_profile_needs_all_three(self):
        self.init("full")
        for n in range(10):
            self.add_datasheet(n)
            self.add_paper(n)
        self.report()
        code, out = run("check", self.dir)
        self.assertEqual(code, 4)
        self.assertIn("missing_rtl_repos=5", out)

    def test_idea_mode_is_exploratory(self):
        self.init("low", "idea")
        self.assertEqual(run("deliverable", self.dir, "--id", "block_diagram", "--kind", "diagram",
                             "--status", "not-produced", "--reason", "no reference available")[0], 0)
        (self.dir / "brief.md").write_text("idea", encoding="utf-8")
        run("deliverable", self.dir, "--id", "idea_brief", "--kind", "brief", "--path", "brief.md")
        code, out = run("check", self.dir)
        self.assertEqual(code, 5, out)
        self.assertIn("EXPLORATORY: profile=low mode=idea", out)
        self.assertIn("deliverables_not_produced=1", out)

    def test_set_profile_keeps_history(self):
        self.init("high", "idea")
        self.assertEqual(run("set-profile", self.dir, "--profile", "low", "--mode", "search", "--note", "user")[0], 0)
        data = R.read_profile(self.dir)
        self.assertEqual((data["profile"], data["mode"], len(data["history"])), ("low", "search", 2))

    # ------------------------------------------------------------ deliverable register
    def test_deliverable_versions_and_final_set(self):
        self.init()
        self.report("report.md", "v1")
        code, out = self.report("report.md", "edited in place")
        self.assertEqual(code, 1)
        self.assertIn("new file name", out)
        (self.dir / "report.md").write_text("v1", encoding="utf-8")
        code, out = self.report("report_v2.md", "v2")
        self.assertEqual(code, 0)
        self.assertIn("version 2", out)
        code, out = run("deliverables", self.dir)
        self.assertIn("report_v2.md", out)
        self.assertNotIn("| report.md", out)
        self.assertIn("final=1", out)
        self.assertIn("superseded=1", out)

    def test_check_flags_missing_register_reason_and_changed_final(self):
        self.init()
        code, out = run("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("no final report or idea brief", out)
        self.assertEqual(run("deliverable", self.dir, "--id", "fig", "--kind", "figure",
                             "--status", "not-applicable")[0], 1)
        self.report()
        (self.dir / "report.md").write_text("changed", encoding="utf-8")
        code, out = run("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("changed after it was recorded", out)

    def test_summary_lists_outputs_and_locations(self):
        self.init("low", "idea")
        (self.dir / "brief.md").write_text("v1", encoding="utf-8")
        run("deliverable", self.dir, "--id", "idea_brief", "--kind", "brief", "--path", "brief.md")
        (self.dir / "brief_v2.md").write_text("v2", encoding="utf-8")
        run("deliverable", self.dir, "--id", "idea_brief", "--kind", "brief", "--path", "brief_v2.md")
        run("deliverable", self.dir, "--id", "block_diagram", "--kind", "diagram", "--status", "not-produced",
            "--reason", "no reference available")
        code, out = run("summary", self.dir)
        self.assertEqual(code, 0, out)
        root = str(self.dir.resolve())
        self.assertIn("Research directory: %s" % root, out)
        self.assertIn("Status (check exit 5): EXPLORATORY", out)
        self.assertIn("idea_brief [brief] v2: %s" % (self.dir.resolve() / "brief_v2.md"), out)
        self.assertIn("block_diagram [diagram] not-produced: no reference available", out)
        self.assertIn("Superseded versions (1)", out)
        self.assertIn("source manifest: %s" % (self.dir.resolve() / R.MANIFEST), out)
        self.assertEqual(run("summary", Path(self.tmp.name) / "none")[0], 1)

    def test_legacy_bundle_still_checks(self):
        self.dir.mkdir()
        (self.dir / R.SOURCE_DIR).mkdir()
        R.write_csv(self.dir / R.MANIFEST, R.LEGACY_FIELDS, [])
        code, out = run("check", self.dir)
        self.assertEqual(code, 4)
        self.assertIn("profile=high datasheets=0/10 papers=0/10", out)
        self.add_datasheet(1)
        with open(str(self.dir / R.MANIFEST), encoding="utf-8") as handle:
            self.assertEqual(next(csv.reader(handle)), R.FIELDS)


GOOD_REPORT = """# Study

A first-in, first-out (FIFO) buffer and a cyclic redundancy check (CRC) unit are compared. See `CODE_X` and [S3](http://x/ABC).

## 5. Feature ranking

### 5.1 How to read and score the table

| Column | Meaning | How it is scored | Allowed values |
|---|---|---|---|
| Rank | position | sorted by Ranking % | 1, 2, 3 |
| Feature/function | feature name | merged synonyms | text |
| Products n/N (%) | product families with it | n/N | n/N (p%) |
| IP/RTL repos n/N (%) | repositories with it | n/N | n/N (p%) |
| Papers n/N (%) | papers on it | n/N | n/N (p%) |
| Ranking % | sort value | primary rate | 0-100 |
| Usefulness (1-5) | user value | usefulness scale | 1-5 |
| Why useful | reason | one sentence | text |
| Area/resource (1-5) | cost | area scale | 1-5 |
| Area basis | origin of the level | measured, documented or estimated | text |
| Confidence | trust | number of sources | high, medium, low |

| Level | Meaning |
|---:|---|
| 5 | essential |
| 4 | high |
| 3 | medium |
| 2 | low |
| 1 | marginal |

| Level | Meaning | Typical content |
|---:|---|---|
| 1 | below 1% | flip-flops |
| 2 | 1-5% | counters |
| 3 | 5-15% | small buffer |
| 4 | 15-40% | memories |
| 5 | above 40% | engines |

### 5.2 Feature ranking table

| Rank | Feature/function | Products n/N (%) | IP/RTL repos n/N (%) | Papers n/N (%) | Ranking % | Usefulness (1-5) | Why useful | Area/resource (1-5) | Area basis | Confidence |
|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | Receive FIFO | 10/10 (100%) | 5/5 (100%) | 7/10 (70%) | 100 | 5 | every user | 3 | estimated: 16-word FIFO | high |
| 2 | CRC check | 5/10 (50%) | n/a | 3/10 (30%) | 50 | 3 | noisy links | 2 | measured [S3] | medium |

## 14.1 Abbreviations

| Abbreviation | Full term | Meaning in this report |
|---|---|---|
| FIFO | First-In, First-Out | queue |
| CRC | Cyclic Redundancy Check | error-detecting code |
| LFSR | Linear-Feedback Shift Register | shift register that computes the CRC |
| RAM | Random-Access Memory | storage of the FIFO |

## 14.2 Features

| Feature/function | Definition | How it works | Why a user needs it | Related features |
|---|---|---|---|---|
| Receive FIFO | buffer of received words | dual-pointer RAM | absorbs bursts | CRC check |
| CRC check | detects corrupted frames | LFSR over the frame | data integrity | - |
"""


class ReportCheck(Base):
    def check_report(self, text, profile="high", mode="documents-first"):
        if not self.dir.exists():
            self.init(profile, mode)
        (self.dir / "report.md").write_text(text, encoding="utf-8")
        return run("report-check", self.dir, "--report", "report.md")

    def test_good_report_passes(self):
        code, out = self.check_report(GOOD_REPORT)
        self.assertEqual(code, 0, out)
        self.assertIn("features_ranked=2 abbreviations=4", out)

    def test_unsorted_wrong_rate_and_bad_levels(self):
        text = GOOD_REPORT.replace("| 50 | 3 | noisy links | 2 |", "| 100 | 6 | noisy links | 0 |").replace(
            "5/10 (50%)", "5/10 (100%)")
        code, out = self.check_report(text)
        self.assertEqual(code, 1)
        self.assertIn("does not match 5/10 = 50%", out)
        self.assertIn("Usefulness '6' is not an integer from 1 to 5", out)
        self.assertIn("Area/resource '0'", out)
        text = GOOD_REPORT.replace("| 1 | Receive FIFO | 10/10 (100%)", "| 1 | Receive FIFO | 4/10 (40%)").replace(
            "| 100 | 5 | every user", "| 40 | 5 | every user")
        code, out = self.check_report(text)
        self.assertIn("higher than the row above", out)

    def test_scoring_guide_required(self):
        text = GOOD_REPORT.replace("| Area basis | origin of the level | measured, documented or estimated | text |\n", "")
        text = text.replace("| Rank | position | sorted by Ranking % | 1, 2, 3 |", "| Rank | position |  | 1, 2, 3 |")
        text = text.replace("| 3 | medium |\n", "")
        code, out = self.check_report(text)
        self.assertEqual(code, 1)
        self.assertIn("ranking column 'Area basis' is not explained", out)
        self.assertIn("explanation of 'Rank' lacks its meaning or how it is scored", out)
        self.assertIn("must define levels 1 to 5", out)
        start, end = GOOD_REPORT.index("### 5.1"), GOOD_REPORT.index("### 5.2")
        code, out = self.check_report(GOOD_REPORT[:start] + GOOD_REPORT[end:])
        self.assertIn("no column explanation table", out)
        self.assertIn("0 found", out)

    def test_low_profile_ranks_by_repositories(self):
        code, out = self.check_report(GOOD_REPORT, profile="low")
        self.assertEqual(code, 1)
        self.assertIn("IP/RTL repos rate (primary population of the low profile) is n/a", out)

    def test_glossary_and_abbreviations_required(self):
        text = GOOD_REPORT.replace("| CRC | Cyclic Redundancy Check | error-detecting code |\n", "").replace(
            "| CRC check | detects corrupted frames | LFSR over the frame | data integrity | - |\n", "")
        code, out = self.check_report(text)
        self.assertEqual(code, 1)
        self.assertIn("abbreviation CRC is used but not explained", out)
        self.assertNotIn("abbreviation FIFO", out)
        self.assertIn("'CRC check' of the ranking table is not explained", out)
        self.assertNotIn("CODE_X", out)
        self.assertNotIn("ABC", out)

    def test_idea_mode_needs_no_ranking_but_glossaries(self):
        start, end = GOOD_REPORT.index("## 5."), GOOD_REPORT.index("## 14.1")
        code, out = self.check_report(GOOD_REPORT[:start] + GOOD_REPORT[end:], "low", "idea")
        self.assertEqual(code, 0, out)
        code, out = run("report-check", self.dir, "--report", "missing.md")
        self.assertEqual(code, 1)


class RepoSearch(unittest.TestCase):
    def test_classify(self):
        self.assertEqual(S.classify("MIT", "Verilog", "")[0], "CANDIDATE")
        self.assertEqual(S.classify("NOASSERTION", "Verilog", ""), ("EXCLUDED", "no licence"))
        self.assertEqual(S.classify("MIT", "Python", "a web app")[0], "EXCLUDED")
        self.assertEqual(S.classify("MIT", "Python", "rtl in top.sv")[0], "CANDIDATE")

    def test_summarize_tree(self):
        langs, tbs = S.summarize_tree(["rtl/top.v", "rtl/fsm.sv", "tb/tb_top.sv", "sim/test_fsm.py", "doc/a.md"])
        self.assertEqual(langs, {"Verilog": 1, "SystemVerilog": 2})
        self.assertEqual(tbs, ["tb/tb_top.sv", "sim/test_fsm.py"])

    def test_search_budget(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = S.main(["search", "uart", "--limit", "40"])
        self.assertEqual(code, 1)
        self.assertIn("R-031", out.getvalue())


if __name__ == "__main__":
    unittest.main()
