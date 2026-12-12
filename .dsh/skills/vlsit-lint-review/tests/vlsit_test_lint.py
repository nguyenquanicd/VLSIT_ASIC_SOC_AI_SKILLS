#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_lint.py
# Function : End-to-end test of vlsit-lint-review: parsers, log scan, two phases, closure counts, freeze, findings register and RTL read-only check
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""End-to-end test of the vlsit-lint-review scripts.

Usage: vlsit_test_lint.py [--keep]
Runs in a temporary folder; --keep leaves it for inspection. Exit 0 when every
test passes, 1 otherwise.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
FIX = HERE / "fixtures"
PY = sys.executable
RESULTS = []

RTL_V1 = """module demo (
  input  logic       clk,
  input  logic       rst_n,
  input  logic [7:0] a,
  input  logic [3:0] sel,
  output logic [3:0] y,
  output logic       z
);
  logic [7:0] r;
  logic unused_sig;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) r <= 0;
    else        r <= a + 1;
  always_comb begin
    case (sel)
      4'd0: y = r;
      4'd1: y = a[3:0];
    endcase
  end
  assign z = r[8];
endmodule
"""

# phase 2: the case gets a default (fixes CASEINCOMPLETE and LATCH), two comment lines
# move every line down, the width issue stays, and a new out-of-range select appears
RTL_V2 = RTL_V1.replace("  logic [7:0] r;\n", "  // revised by the designer\n  // second comment line\n  logic [7:0] r;\n") \
    .replace("      4'd1: y = a[3:0];\n", "      4'd1: y = a[3:0];\n      default: y = 4'd0;\n") \
    .replace("  assign z = r[8];\n", "  assign z = r[8];\n  logic w_x;\n  assign w_x = r[8];\n")


def run(script, *args, expect=None):
    res = subprocess.run([PY, str(SCRIPTS / script)] + [str(a) for a in args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace")
    out = (res.stdout + res.stderr).strip()
    if expect is not None and res.returncode != expect:
        raise AssertionError("%s %s -> exit %d (expected %d)\n%s" % (script, args[:2], res.returncode, expect, out))
    return res.returncode, out


def test(name, fn):
    try:
        fn()
        RESULTS.append(True)
        print("PASS %s" % name)
    except AssertionError as exc:
        RESULTS.append(False)
        print("FAIL %s: %s" % (name, exc))


def fill_phase(report, n):
    text = report.read_text(encoding="utf-8")
    start = text.index("<!-- LINT_PHASE %02d START -->" % n)
    head, body = text[:start], text[start:]
    body = re.sub(r"- \*\*Verdict:\*\* <!-- FILL[^>]*-->", "- **Verdict:** real-bug", body)
    body = body.replace("<!-- FILL: verdict, recommended option -->", "real-bug, option A")
    body = re.sub(r"- \*\*RTL evidence:\*\* <!-- FILL[^>]*-->", "- **RTL evidence:** rtl/demo.sv:13 assigns a 9-bit sum to an 8-bit register.", body)
    body = re.sub(r"<!-- FILL[^>]*-->", "Analysed in the test.", body)
    report.write_text(head + body, encoding="utf-8")


def decide(report, row_id, cells):
    """Write the designer decision cells into one row of the findings register."""
    lines = report.read_text(encoding="utf-8").split("\n")
    for i, line in enumerate(lines):
        if line.startswith("| %s |" % row_id):
            head = line.split(" | Pending |")[0] if " | Pending |" in line else "|".join(line.split("|")[:6])
            lines[i] = head.rstrip(" |") + " | " + cells + " |"
    report.write_text("\n".join(lines), encoding="utf-8")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    keep = "--keep" in sys.argv
    work = Path(tempfile.mkdtemp(prefix="vlsit_lint_test_"))
    try:
        rtl = work / "proj" / "rtl"
        rtl.mkdir(parents=True)
        (rtl / "demo.sv").write_text(RTL_V1, encoding="utf-8")
        flist = work / "proj" / "files.f"
        flist.write_text("rtl/demo.sv\n", encoding="utf-8")
        out = work / "review"
        cmd = '"%s" "%s" files.f' % (PY, FIX / "vlsit_fake_lint.py")

        def parsers():
            want = {"vlsit_spyglass_moresimple.rpt": ("spyglass", 5), "vlsit_vcspyglass_report.txt": ("vcspyglass", 2),
                    "vlsit_verible_lint.log": ("verible", 3), "vlsit_verilator_real.log": ("verilator", 4), "vlsit_questa_vlog.log": ("questa", 4), "vlsit_hal.log": ("hal", 3)}
            for f, (tool, count) in want.items():
                _c, o = run("vlsit_lint_parse.py", "parse", FIX / f, "--tool", "auto", expect=0)
                assert o.startswith("OK: %s parser, total %d " % (tool, count)), "%s: %s" % (f, o)
        test("every parser reads its fixture and auto-detects the format", parsers)

        def log_scan_classes():
            bad = work / "bad.log"
            bad.write_text("Error: cannot open file rtl/missing.sv\nWarning: module m_x is a black box\nErrors: 1, Warnings: 2\n", encoding="utf-8")
            c, o = run("vlsit_lint_log_scan.py", "scan", bad)
            assert c == 4 and "BLOCKED (blocking 1, degrading 1, info 1)" in o, o
        test("log scan classifies blocking, degrading and info lines", log_scan_classes)

        rtl_hash = {}

        def phase1():
            run("vlsit_lint_phase.py", "init", "--out", out, "--top", "demo", "--filelist", flist, expect=0)
            rtl_hash["v1"] = sha(rtl / "demo.sv")
            run("vlsit_lint_phase.py", "open", "--out", out, expect=0)
            pd = out / "phase_01"
            _c, o = run("vlsit_lint_run.py", "run", "--phase-dir", pd, "--cmd", cmd, "--cwd", work / "proj", "--source", "verbatim", expect=0)
            assert "exit code 1" in o, o
            assert json.loads((pd / "run.json").read_text(encoding="utf-8"))["command"] == cmd
            _c, o = run("vlsit_lint_log_scan.py", "scan", pd / "run.log", "--exit-code", "1", "--out", pd / "log_scan.json", expect=0)
            assert "LOG_SCAN: CLEAN" in o, o
            run("vlsit_lint_parse.py", "parse", pd / "run.log", "--tool", "auto", "--out", pd / "violations.json", expect=0)
            _c, o = run("vlsit_lint_phase.py", "track", "--out", out, expect=0)
            assert "P01 total 5 " in o and "new 5," in o, o
            run("vlsit_lint_phase.py", "excerpts", "--out", out, expect=0)
            assert "> " in (pd / "excerpts.md").read_text(encoding="utf-8")
            _c, o = run("vlsit_lint_phase.py", "regroup", "--out", out, "--merge", "G01", "G-02", "--title", "missing default", expect=0)
            assert "merged G02 into G01 (2 violations)" in o, o
            run("vlsit_lint_phase.py", "skeleton", "--out", out, expect=0)
            assert "#### P01-G01 CASEINCOMPLETE+LATCH" in (out / "lint_review_report.md").read_text(encoding="utf-8")
            c, o = run("vlsit_lint_check.py", "check", "--out", out)
            assert c == 1 and "FAIL R-015" in o and "FAIL R-016" in o, o
            fill_phase(out / "lint_review_report.md", 1)
            _c, o = run("vlsit_lint_check.py", "check", "--out", out, expect=0)
            assert "RESULT: PASS" in o, o
        test("phase 1: run verbatim, scan, parse, track, skeleton, check fails then passes", phase1)

        def refuse_unchanged():
            c, o = run("vlsit_lint_phase.py", "open", "--out", out)
            assert c == 6 and "RTL is unchanged" in o, o
            assert sha(rtl / "demo.sv") == rtl_hash["v1"], "the scripts changed the RTL"
        test("open refuses a new phase while the RTL is unchanged; RTL untouched", refuse_unchanged)

        def phase2():
            (rtl / "demo.sv").write_text(RTL_V2, encoding="utf-8")
            run("vlsit_lint_phase.py", "open", "--out", out, expect=0)
            pd = out / "phase_02"
            run("vlsit_lint_run.py", "run", "--phase-dir", pd, "--cmd", cmd, "--cwd", work / "proj", expect=0)
            run("vlsit_lint_log_scan.py", "scan", pd / "run.log", "--out", pd / "log_scan.json", expect=0)
            run("vlsit_lint_parse.py", "parse", pd / "run.log", "--out", pd / "violations.json", expect=0)
            _c, o = run("vlsit_lint_phase.py", "track", "--out", out, expect=0)
            assert "P02 total 4 " in o and "new 1, remaining 3, reopened 0, fixed 2" in o, o
            _c, o = run("vlsit_lint_phase.py", "track", "--out", out, expect=0)
            assert "new 1, remaining 3, reopened 0, fixed 2" in o, "repeated track changed the counts: " + o
            run("vlsit_lint_phase.py", "skeleton", "--out", out, expect=0)
            fill_phase(out / "lint_review_report.md", 2)
            _c, o = run("vlsit_lint_check.py", "check", "--out", out, expect=0)
            text = (out / "lint_review_report.md").read_text(encoding="utf-8")
            assert "### P02.4 Closure of phase 01" in text and "| Fixed | 2 |" in text
            assert re.search(r"\| P01 \| closed \|", text) and re.search(r"\| P02 \| open \|", text), "overview table"
        test("phase 2: closure counts fixed 2, remaining 3 (lines moved), new 1; repeated track is stable", phase2)

        def ledger():
            rows = (out / "lint_violations.csv").read_text(encoding="utf-8").splitlines()
            assert rows[0].endswith("P01,P02") and len(rows) == 1 + 6, rows[0]
            assert sum(1 for r in rows if r.endswith(",new,remaining")) == 3
        test("ledger has one row per violation and one status column per phase", ledger)

        def register():
            rep = out / "lint_review_report.md"
            text = rep.read_text(encoding="utf-8")
            groups = json.loads((out / "phase_01" / "groups.json").read_text(encoding="utf-8"))["groups"]
            assert all(g["engineer_confirmation"] == "Pending" and g["engineer"] == "" and g["date"] == "" for g in groups)
            assert "| P01-G01 | " in text and "| Engineer Confirmation | Engineer | Date | Resolution |" in text
            try:
                decide(rep, "P01-G01", "Fix RTL | A. Nguyen | 2026-12-12 | rev 2")
                c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze")
                assert c == 0 and "PASS R-011 closed section P01 unchanged" in o and "designer confirmed 1" in o, o
                decide(rep, "P01-G01", "Fix RTL |  |  | rev 2")
                c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze")
                assert c == 1 and "P01-G01 is decided without the designer name" in o, o
                decide(rep, "P01-G01", "Fix SDC | A. Nguyen | 2026-12-12 | rev 2")
                c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze")
                assert c == 1 and "is not one of Fix RTL, Fix lint setup, Waive, Need more info" in o, o
                c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze", "--require-confirmation")
                assert c == 1 and "is still Pending" in o, o
                for row in re.findall(r"(?m)^\| (P0\d-G\d+) \|", rep.read_text(encoding="utf-8")):
                    decide(rep, row, "Waive | A. Nguyen | 2026-12-12 | waiver W-1")
                c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze", "--require-confirmation")
                assert c == 0 and "pending 0" in o, o
            finally:
                rep.write_text(text, encoding="utf-8")
        test("findings register: decisions in a frozen phase, name, value and --require-confirmation", register)

        def frozen():
            rep = out / "lint_review_report.md"
            text = rep.read_text(encoding="utf-8")
            rep.write_text(text.replace("## Phase 01", "## Phase 01 edited", 1), encoding="utf-8")
            c, o = run("vlsit_lint_check.py", "check", "--out", out)
            assert c == 1 and "FAIL R-011 closed section P01" in o, o
            rep.write_text(text, encoding="utf-8")
            (rtl / "demo.sv").write_text(RTL_V2 + "\n// edit\n", encoding="utf-8")
            c, o = run("vlsit_lint_check.py", "check", "--out", out, "--no-freeze")
            assert c == 1 and "FAIL R-002" in o, o
        test("check detects an edited closed phase and an RTL change after the run", frozen)

        def build_cmd():
            _c, o = run("vlsit_lint_run.py", "build-cmd", "--tool", "spyglass", "--top", "demo", "--filelist", flist,
                        "--phase-dir", work / "bc", "--exe", FIX / "vlsit_fake_lint.py", expect=0)
            tcl = (work / "bc" / "run_lint.tcl").read_text(encoding="utf-8")
            assert "set_option top demo" in tcl and "read_file -type sourcelist" in tcl and "COMMAND (built" in o, o
        test("build-cmd writes the command and the Tcl file for a Tcl-based tool", build_cmd)
    finally:
        if keep:
            print("KEPT: %s" % work)
        else:
            shutil.rmtree(work, ignore_errors=True)
    print("RESULT: %d passed, %d failed" % (RESULTS.count(True), RESULTS.count(False)))
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
