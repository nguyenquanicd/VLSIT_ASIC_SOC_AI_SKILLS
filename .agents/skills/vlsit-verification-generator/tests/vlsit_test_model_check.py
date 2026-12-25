#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_model_check.py
# Function : unit tests of vlsit_model_check.py (R-320 to R-322)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_model_check.py   (standard library only; exit 0 when every test passes)."""
import copy
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vlsit_model_check as C  # noqa: E402

GOOD = {
    "ip": "x", "spec_revision": "1.0", "rtl": ["rtl"],
    "models": [{"id": "MDL-01", "name": "frame model", "language": "SystemVerilog", "origin": "self-written",
                "sources": ["models/ref.sv"], "derived_from": ["spec 4.2"], "requirements": ["REQ-001"],
                "qualification": "docs/qual.json"}],
    "links": [{"id": "LNK-01", "function": "serial frame", "dut": "u_a", "peer": "u_b", "peer_kind": "rtl", "models": ["MDL-01"],
               "compared": "every bit", "sampled_at": "bus monitor"}],
    "discrepancies": []}
DIFF = {
    "id": "DIS-001", "model": "MDL-01", "test": "tc_1", "seed": "7", "first_difference": "120 ns, bit 3",
    "rtl_behaviour": "drives 1", "model_behaviour": "expects 0", "spec_reference": "spec 4.2", "spec_status": "ambiguous",
    "analysis": "the clause names two values", "verdict": "undecided", "argument_for_rtl": "a", "argument_for_model": "b",
    "options": [{"choice": "fix_rtl", "change": "c", "impact": "d"}, {"choice": "fix_model", "change": "c", "impact": "d"}],
    "recommendation": "ask the owner", "decision": {"choice": "pending"}}


class ModelCheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        for name, text in (("rtl/a.sv", "package p_x; endpackage\nmodule m_crc (input a); endmodule\n"), ("rtl/d.svh", "`define A 1\n"),
                           ("models/ref.sv", "// m_crc u_crc (a) is not used\nmodule ref_model; endmodule\n")):
            path = self.dir / name
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def run_check(self, reg, *args):
        path = self.dir / "reg.json"
        path.write_text(json.dumps(reg), encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = C.main(["check", str(path), "--root", str(self.dir), *args])
        return code, out.getvalue()

    def fails(self, change, want, *args):
        reg = copy.deepcopy(GOOD)
        change(reg)
        code, out = self.run_check(reg, *args)
        self.assertEqual(code, 1, out)
        self.assertIn(want, out)

    def test_two_designs_with_a_model_pass(self):
        code, out = self.run_check(GOOD)
        self.assertEqual(code, 0, out)

    def test_two_designs_without_a_model_fail(self):
        self.fails(lambda r: r["links"][0].update(models=[]), "two designs only talk to each other")
        self.fails(lambda r: r.update(models=[]), "no self-written verification model")
        self.fails(lambda r: r.update(links=[]), "links is empty")
        self.fails(lambda r: r["models"][0].update(origin="purchased VIP"), "origin must be self-written")
        self.fails(lambda r: r["models"][0].update(derived_from=[]), "derived_from is empty")

    def test_model_that_uses_the_design_fails(self):
        ref = self.dir / "models" / "ref.sv"
        for text, want in (("module ref_model;\n m_crc u_crc (a);\nendmodule\n", "instance of RTL module m_crc"),
                           ("module r;\n wire a = p_x::K;\nendmodule\n", "RTL package p_x"),
                           ('`include "d.svh"\n', "RTL header d.svh"),
                           ((self.dir / "rtl" / "a.sv").read_text(encoding="utf-8"), "is a copy of the RTL file a.sv")):
            ref.write_text(text, encoding="utf-8")
            self.fails(lambda r: None, want)
        self.fails(lambda r: r["models"][0].update(sources=["rtl/a.sv"]), "belongs to the RTL")

    def test_differences(self):
        def put(**kw):
            def change(reg):
                reg["discrepancies"] = [dict(copy.deepcopy(DIFF), **kw)]
            return change
        reg = copy.deepcopy(GOOD)
        put()(reg)
        code, out = self.run_check(reg)
        self.assertEqual(code, 0, out)
        self.assertIn("waiting for the engineer", out)
        out = C.review(reg)
        self.assertIn("Option fix_rtl", out)
        self.assertIn("Option fix_model", out)
        self.fails(put(), "DIS-001 is open", "--sign-off")
        self.fails(put(verdict="rtl_wrong", bug="BUG-001"), "the user decides")
        self.fails(put(options=DIFF["options"][:1]), "needs the option fix_model")
        self.fails(put(analysis=""), "analysis is empty")
        self.fails(put(decision={"choice": "fix_model"}), "needs by, date and reason")
        self.fails(put(spec_status="clear", verdict="rtl_wrong"), "needs the BUG-NNN")
        done = {"by": "engineer", "date": "2026-12-25", "reason": "r"}
        self.fails(put(spec_status="clear", verdict="rtl_wrong", bug="BUG-001", decision=dict(done, choice="fix_model")), "contradicts")
        put(decision=dict(done, choice="fix_model"), closure="run 12 passes, model qualified again")(reg)
        code, out = self.run_check(reg, "--sign-off")
        self.assertEqual(code, 0, out)

    def test_template_is_refused_until_filled(self):
        reg = json.loads((ROOT / "reference" / "templates" / "vlsit_model_register.json.tpl").read_text(encoding="utf-8"))
        self.assertEqual(self.run_check(reg)[0], 1)


if __name__ == "__main__":
    unittest.main()
