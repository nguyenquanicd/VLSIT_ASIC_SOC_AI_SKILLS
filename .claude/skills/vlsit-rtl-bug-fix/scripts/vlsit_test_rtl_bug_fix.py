#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_rtl_bug_fix.py
# Function : self-test of vlsit_rtl_bug_fix.py on the samples in reference/samples
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Self-test of vlsit_rtl_bug_fix.py. Run it after any change of the script or the samples.

Usage : vlsit_test_rtl_bug_fix.py
Output: unittest summary; exit 0 when every case passes.
Writes only to a temporary folder that is removed afterwards.
"""
import contextlib
import io
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SAMPLES = HERE.parent / "reference" / "samples"
sys.path.insert(0, str(HERE))
import vlsit_rtl_bug_fix as tool  # noqa: E402


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = tool.main([str(a) for a in argv])
    return code, out.getvalue()


class BugFixTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.report = SAMPLES / "vlsit_sample_bug_report.md"
        self.rtl = SAMPLES / "vlsit_sample_fsm.sv"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def ledger(self, *runs):
        path = self.tmp / "runs.json"
        for i, (test, cfg, rtl, result) in enumerate(runs):
            code, out = run("runs", "add", "--ledger", path, "--test", test, "--config", cfg,
                            "--seed", "1", "--rtl", rtl, "--result", result, "--run-id",
                            "run_%s_%d" % (rtl, i))
            self.assertEqual(code, 0, out)
        return path

    def test_intake_gate(self):
        code, out = run("intake", self.report, "--bug", "BUG-001")
        self.assertEqual(code, 0, out)
        self.assertIn("rtl/vlsit_sample_fsm.sv:24", out)
        self.assertEqual(run("intake", self.report, "--bug", "BUG-002")[0], 4)
        code, out = run("intake", self.report, "--bug", "BUG-003")
        self.assertEqual(code, 1)
        self.assertIn("Reproduction", out)
        self.assertEqual(run("intake", self.report, "--bug", "BUG-009")[0], 1)

    def test_xref_kinds_and_comments(self):
        code, out = run("xref", self.rtl, "--signal", "reg_busy", "--signal", "i_rst_n_sw")
        self.assertEqual(code, 0, out)
        self.assertIn("reg_busy: assign 2, decl 1, read 1", out)
        self.assertIn("p_ff_state", out)
        self.assertIn("i_rst_n_sw is an input", out)
        self.assertIn("parameter branches", out)

    def test_similar(self):
        code, out = run("similar", SAMPLES, "--pattern", r"ST_REL")
        self.assertEqual(code, 0, out)
        self.assertIn("RESULT: 3 hits", out)

    def test_sync(self):
        copy = self.tmp / "copy.sv"
        copy.write_bytes(self.rtl.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertEqual(run("sync", self.rtl, copy)[0], 0)
        copy.write_text("module changed; endmodule\n", encoding="utf-8")
        code, out = run("sync", self.rtl, copy, self.tmp / "missing.sv")
        self.assertEqual(code, 1)
        self.assertIn("DIFFERS", out)
        self.assertIn("MISSING", out)

    def test_lint_diff(self):
        before = SAMPLES / "vlsit_sample_lint_before.log"
        after = SAMPLES / "vlsit_sample_lint_after.log"
        self.assertEqual(run("lint-diff", before, before)[0], 0)
        code, out = run("lint-diff", before, after)
        self.assertEqual(code, 1)
        self.assertIn("NEW     Warning-WIDTHTRUNC", out)
        self.assertIn("added=1", out)

    def test_budget_and_pair(self):
        tests = ["TEST-%03d" % i for i in range(1, 6)]
        path = self.ledger(("TEST-001", "CFG-A", "before", "FAIL"),
                           *[(t, "CFG-A", "after", "PASS") for t in tests])
        code, out = run("runs", "add", "--ledger", path, "--test", "TEST-099", "--config", "CFG-A",
                        "--seed", "1", "--rtl", "after", "--result", "PASS", "--run-id", "x")
        self.assertEqual(code, 4, out)
        code, out = run("runs", "add", "--ledger", path, "--test", "TEST-001", "--config", "CFG-B",
                        "--seed", "1", "--rtl", "after", "--result", "PASS", "--run-id", "run_after_1")
        self.assertEqual(code, 1, out)
        code, out = run("runs", "check", "--ledger", path)
        self.assertEqual(code, 0, out)
        self.assertIn("pairs=1", out)

    def test_pair_missing_and_after_fail(self):
        path = self.ledger(("TEST-001", "CFG-A", "before", "PASS"), ("TEST-001", "CFG-A", "after", "FAIL"))
        code, out = run("runs", "check", "--ledger", path)
        self.assertEqual(code, 1)
        self.assertIn("no fail-before/pass-after pair", out)
        self.assertIn("not passing", out)

    def test_close_check(self):
        path = self.tmp / "runs.json"
        for rid, rtl, res in (("run_before_1", "before", "FAIL"), ("run_after_1", "after", "PASS")):
            run("runs", "add", "--ledger", path, "--test", "TEST-010", "--config", "CFG-BASE",
                "--seed", "1", "--rtl", rtl, "--result", res, "--run-id", rid)
        code, out = run("close-check", self.report, "--bug", "BUG-001", "--ledger", path)
        self.assertEqual(code, 0, out)
        code, out = run("close-check", self.report, "--bug", "BUG-002", "--ledger", path)
        self.assertEqual(code, 1)
        self.assertIn("not 'Fix RTL'", out)
        self.assertIn("no commit hash", out)


if __name__ == "__main__":
    unittest.main(verbosity=1)
