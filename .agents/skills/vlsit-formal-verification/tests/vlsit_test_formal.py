#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_formal.py
# Function : unit tests for the lint, the inventory, the report and the approval gate of vlsit-formal-verification
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_formal.py   (standard library only; no formal tool is needed; exit 0 when every test passes)."""
import argparse
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import vlsit_formal_inventory as INV  # noqa: E402
import vlsit_formal_config as CONFIG  # noqa: E402
import vlsit_formal_constraints as CONSTRAINTS  # noqa: E402
import vlsit_formal_mutate as MUT  # noqa: E402
import vlsit_formal_report as REP  # noqa: E402
import vlsit_formal_rtl_profile as RTL  # noqa: E402
import vlsit_formal_run as RUN  # noqa: E402
import vlsit_formal_sva as SVA  # noqa: E402
import vlsit_spec_review as REVIEW  # noqa: E402
import vlsit_sva_lint as LINT  # noqa: E402

PROFILE = SKILL / "reference" / "vlsit_tool_profile_q3aformal.json"
PROBES = SKILL / "reference" / "vlsit_tool_probes_q3aformal.json"
RTL_PROBES = SKILL / "reference" / "vlsit_tool_probes_rtl_q3aformal.json"
FOUR = "Q3A-FOUR-STATE-DEVELOPMENT"
MASK = "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"
CLK = "@(posedge $root.t.i_clk)"


def findings(text, allow=(), min_terms=4):
    profile = LINT.load_profile(PROFILE)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "x.sv"
        path.write_text(text, encoding="utf-8")
        result, _items = LINT.lint_files([str(path)], profile, set(allow), min_terms, set())
    return [(sev, code) for sev, code, _where, _msg in result]


class LintTests(unittest.TestCase):
    def test_a_long_allowed_property_passes(self):
        text = ("as_a: assert property (%s $root.t.i_rst_n && $root.t.i_req |=> $root.t.o_ack && "
                "$root.t.o_cnt == $past($root.t.i_data) ##1 !$root.t.o_busy);" % CLK)
        self.assertEqual(findings(text), [])

    def test_forbidden_keywords_are_errors(self):
        for body in ("disable iff (!r) a |=> b", "a[->1] |=> b", "a |-> ##[1:$] b", "a[*0:2] |=> b", "not (a ##1 b)", "a -> b"):
            text = "as_a: assert property (%s %s);" % (CLK, body)
            self.assertIn(("ERROR", "FORBIDDEN"), findings(text), body)

    def test_opt_in_needs_the_confirmed_profile(self):
        text = "as_a: assert property (%s $rose(a) |=> b);" % CLK
        self.assertIn(("ERROR", "OPT-IN"), findings(text))
        self.assertNotIn(("ERROR", "OPT-IN"), findings(text, allow=["Q3A-SAMPLED-VALUE-DEVELOPMENT"]))

    def test_unlisted_system_function_is_an_error(self):
        text = "as_a: assert property (%s a |-> $sampled(b) == b);" % CLK
        self.assertIn(("ERROR", "UNLISTED"), findings(text))

    def test_label_and_clock_rules(self):
        self.assertIn(("ERROR", "LABEL"), findings("p_a: assert property (%s a |=> b);" % CLK))
        self.assertIn(("ERROR", "CLOCK"), findings("as_a: assert property (a |=> b);"))
        self.assertIn(("ERROR", "CLOCK"), findings("as_a: assert property (@(posedge x.y) a |=> b ##1 @(posedge x.z) c);"))

    def test_assume_may_read_an_output_only_in_the_antecedent(self):
        ok = "am_a: assume property (%s $root.t.o_ready |=> $root.t.i_valid);" % CLK
        bad = "am_b: assume property (%s $root.t.i_valid |=> $root.t.o_ready);" % CLK
        self.assertNotIn(("ERROR", "ASSUME-OUTPUT"), findings(ok))
        self.assertIn(("ERROR", "ASSUME-OUTPUT"), findings(bad))

    def test_small_property_warns(self):
        self.assertIn(("WARN", "SMALL"), findings("as_a: assert property (%s a |=> b);" % CLK))

    def test_comments_and_strings_are_ignored(self):
        text = "// disable iff here\nas_a: assert property (%s $root.t.i_a && $root.t.i_b |=> $root.t.o_c && $root.t.o_d); /* not */" % CLK
        self.assertEqual(findings(text), [])

    def test_several_clocks_need_the_event_mask_profile(self):
        text = ("as_a: assert property (@(posedge clk) i_a && i_b |=> o_c && o_d);\n"
                "as_b: assert property (@(posedge clk2) i_e && i_f |=> o_g && o_h);\n")
        self.assertIn(("ERROR", "CLOCK"), findings(text))
        self.assertNotIn(("ERROR", "CLOCK"), findings(text, allow=["Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]))

    def test_disable_iff_only_inside_a_module_with_event_mask(self):
        inline = "as_a: assert property (@(posedge clk) disable iff (!rst_n) i_a && i_b |=> o_c && o_d);"
        self.assertIn(("ERROR", "OPT-IN"), findings(inline))
        self.assertEqual(findings(inline, allow=["Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]), [])
        rooted = "as_a: assert property (%s disable iff (!$root.t.rst_n) $root.t.i_a |=> $root.t.o_c);" % CLK
        self.assertIn(("ERROR", "FORBIDDEN"), findings(rooted, allow=["Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]))

    def test_negedge_needs_a_profile_that_admits_it_and_no_mixture(self):
        neg = "as_a: assert property (@(negedge clk) i_a && i_b |=> o_c && o_d);"
        self.assertIn(("ERROR", "OPT-IN"), findings(neg))
        self.assertEqual(findings(neg, allow=["Q3A-FOUR-STATE-DEVELOPMENT"]), [])
        self.assertEqual(findings(neg, allow=["Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]), [])
        two = neg + "\nas_c: assert property (@(negedge clk2) i_a && i_b |=> o_c && o_d);"
        self.assertEqual(findings(two, allow=["Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]), [])
        mixed = neg + "\nas_b: assert property (@(posedge clk) i_a && i_b |=> o_c && o_d);"
        self.assertIn(("ERROR", "CLOCK"), findings(mixed, allow=["Q3A-FOUR-STATE-DEVELOPMENT", "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"]))

    def test_r010_operators_need_the_r010_profile(self):
        for body in ("i_a && (&i_data) |=> o_c && o_d", "i_a && i_b |=> (o_c * 2) == o_d",
                     "i_a && i_b |=> ($signed(o_c) >>> 1) == o_d", "i_a && i_b |=> 4'(o_c + 1) == o_d"):
            text = "as_a: assert property (@(posedge clk) %s);" % body
            self.assertIn(("ERROR", "OPT-IN"), findings(text), body)
            self.assertEqual(findings(text, allow=["Q3A-P0-R0.10"]), [], body)

    def test_binary_and_is_not_a_reduction(self):
        text = "as_a: assert property (@(posedge clk) i_a & i_b && i_c |=> (o_c ^ o_d) == o_e);"
        self.assertEqual(findings(text), [])

    def test_bits_cast_needs_module_scope(self):
        text = "as_a: assert property (%s $root.t.i_a |=> $root.t.o_c == $bits($root.t.o_c)'($root.t.i_d));" % CLK
        self.assertIn(("ERROR", "FORBIDDEN"), findings(text, allow=["Q3A-P0-R0.10"]))

    def test_probe_cases_name_known_rules(self):
        profile = LINT.load_profile(PROFILE)
        known = {r["id"] for g in ("allowed", "forbidden", "opt_in", "review") for r in profile[g]} | {"UNLISTED"}
        for case in json.loads(PROBES.read_text(encoding="utf-8"))["cases"]:
            self.assertIn(case["rule"], known, case["name"])
            self.assertIn(case["expect"], ("accept", "reject"))


class NewKeywordTests(unittest.TestCase):
    def errors(self, text, allow=()):
        return [code for sev, code in findings(text, allow, min_terms=0) if sev == "ERROR"]

    def test_else_error_needs_four_state_or_event_mask(self):
        text = 'as_a: assert property (%s a |=> b) else $error("x %%0t", $time);' % CLK
        self.assertEqual(self.errors(text), ["OPT-IN"])
        self.assertEqual(self.errors(text, [FOUR]), [])
        self.assertEqual(self.errors(text, [MASK]), [])
        block = 'as_a: assert property (%s a |=> b) else begin $error("x"); end' % CLK
        self.assertEqual(self.errors(block, [MASK]), [])

    def test_other_action_blocks_stay_forbidden(self):
        for tail in ('else $display("x");', 'else $fatal(1, "x");', '$info("p");', 'else $error("%h", data);'):
            text = "as_a: assert property (%s a |=> b) %s" % (CLK, tail)
            self.assertIn("FORBIDDEN", self.errors(text, [FOUR]), tail)

    def test_inside_literal_and_indexed_select_are_opt_in(self):
        for body in ("a |-> d inside {1, 2}", "a |-> d == 'h3", "a |-> d[2 +: 2] == e"):
            text = "as_a: assert property (%s %s);" % (CLK, body)
            self.assertIn("OPT-IN", self.errors(text), body)
            self.assertEqual(self.errors(text, [FOUR]), [], body)

    def test_sized_and_fill_literals_stay_in_the_baseline(self):
        text = "as_a: assert property (%s a |-> d == 4'h3 && e != '0 && f != '1);" % CLK
        self.assertEqual(self.errors(text), [])

    def test_sampled_value_functions_are_also_in_four_state_and_event_mask(self):
        text = "as_a: assert property (%s $rose(a) |=> $onehot0(b));" % CLK
        self.assertEqual(self.errors(text, [FOUR]), [])
        self.assertEqual(self.errors(text, [MASK]), [])

    def test_bits_of_a_signal_needs_module_scope(self):
        self.assertIn("FORBIDDEN", self.errors("as_a: assert property (%s a |-> $bits($root.t.d) == 4);" % CLK))
        self.assertEqual(self.errors("as_a: assert property (@(posedge clk) a |-> $bits(d) == 4);"), [])


class RtlProfileTests(unittest.TestCase):
    BASE = "Q3A-P0-R0.9.1"

    @classmethod
    def setUpClass(cls):
        cls.profile = LINT.load_profile(PROFILE)
        cls.cases = json.loads(RTL_PROBES.read_text(encoding="utf-8"))["cases"]
        cls.support = {row["id"]: set(row["support"]) for row in cls.profile["rtl_constructs"]}

    def scan_text(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "dut.sv"
            path.write_text(text, encoding="utf-8")
            rows, _texts = RTL.scan([path], self.profile)
        return {row["id"] for row in rows}, RTL.candidates(rows, self.profile["rtl_profiles"])

    def test_profile_support_matches_the_probe_outcomes(self):
        for case in self.cases:
            if case["rule"] == "T-00" or case.get("variant"):
                continue
            accepted = {name for name, outcome in case["expect"].items() if outcome != "reject"}
            self.assertEqual(accepted, self.support[case["rule"]], "%s %s" % (case["rule"], case["name"]))

    def test_every_construct_has_a_probe(self):
        self.assertEqual(set(self.support) - {case["rule"] for case in self.cases}, set())

    def test_scan_finds_the_construct_of_each_probe(self):
        for case in self.cases:
            if case["rule"] == "T-00" or case.get("variant"):
                continue
            found, _names = self.scan_text("\n".join(case["design"]))
            self.assertIn(case["rule"], found, case["name"])

    def test_scan_never_offers_a_profile_that_the_tool_rejected(self):
        for case in self.cases:
            if case.get("variant"):
                continue
            _found, names = self.scan_text("\n".join(case["design"]))
            for name in names:
                self.assertNotEqual(case["expect"][name], "reject", "%s offered %s" % (case["name"], name))

    def test_scan_offers_every_profile_that_the_tool_accepted(self):
        for case in self.cases:
            if case.get("variant"):
                continue
            _found, names = self.scan_text("\n".join(case["design"]))
            accepted = {name for name, outcome in case["expect"].items() if outcome != "reject"}
            self.assertEqual(accepted - set(names), set(), case["name"])

    def test_constant_arithmetic_and_comments_do_not_block_the_baseline(self):
        text = ("`timescale 1ns/1ps\nmodule m #(parameter int W = 4*2, parameter D = W/2) (input logic clk,\n"
                "  input logic [W*2-1:0] d, output logic q);\n  // while (x) class interface a % b\n"
                "  localparam int N = (W+1)/2;\n  (* keep *) logic r;\n  always @* r = d[0];\n"
                "  always_ff @(posedge clk) q <= r;\n  child u (.*);\nendmodule\n")
        found, names = self.scan_text(text)
        self.assertEqual(names[0], self.BASE, found)

    def test_wildcard_patterns_are_not_unknown_values(self):
        text = ("module m(input logic c, input logic [3:0] d, output logic q, output logic [3:0] y);\n"
                "  always_comb begin\n    casez (d)\n      4'b1zzz: q = 1'b1;\n      4'b01zz, 4'b001z: q = 1'b0;\n"
                "      default: q = d ==? 4'b000x;\n    endcase\n  end\n  assign y = (d inside {4'b1x00}) ? d : 4'd0;\nendmodule\n")
        self.assertNotIn("T-47", self.scan_text(text)[0])
        self.assertIn("T-47", self.scan_text(text.replace("q = 1'b0;", "q = 1'bx;"))[0])

    def test_loading_errors_that_are_not_a_profile_limit_get_a_hint(self):
        lines = RTL.hints(["a.sv:1:1: instance references unresolved module 'm_sync'",
                           "a.sv:2:3: instance 'u_ed' is missing connection for port 'o_fall'"])
        self.assertIn("m_sync", lines[0])
        self.assertIn("u_ed.o_fall", lines[1])
        self.assertEqual(RTL.hints(["a.sv:1:1: multi-clock lowering is outside the Phase 0 profile"]), [])

    def test_command_line_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            good = Path(folder) / "good.sv"
            good.write_text("module m(input logic c, output logic q); always_ff @(posedge c) q <= 1'b1; endmodule\n", encoding="utf-8")
            bad = Path(folder) / "bad.sv"
            bad.write_text("interface i; endinterface\n", encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(RTL.main([str(good)]), 0)
                self.assertEqual(RTL.main([str(bad)]), 1)
        self.assertIn("T-37", out.getvalue())


class InventoryTests(unittest.TestCase):
    def inventory(self, rows):
        folder = tempfile.mkdtemp()
        path = Path(folder) / "inv.csv"
        INV.write_rows(path, rows)
        return folder, path

    def row(self, **kw):
        base = {c: "" for c in INV.COLUMNS}
        base.update(plan_id="F-1", property="as_a", kind="assert", requirement="REQ-1", source="spec", config="C", engine="pdr",
                    bound="unbounded", claim="proof", status="WRITTEN")
        base.update(kw)
        return base

    def run_check(self, rows, requirements=None, review=None):
        folder, path = self.inventory(rows)
        argv = type("A", (), {"inventory": str(path), "requirements": requirements, "sva_emit": None, "review": review})()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = INV.action_check(argv)
        return code, out.getvalue()

    def test_assertion_without_cover_fails(self):
        code, text = self.run_check([self.row()])
        self.assertEqual(code, 1)
        self.assertIn("cover", text)

    def test_cover_pairs_and_passes(self):
        code, _ = self.run_check([self.row(), self.row(property="c_a", kind="cover")])
        self.assertEqual(code, 0)

    def test_uncovered_requirement_and_not_required_line(self):
        folder, _ = self.inventory([])
        req = Path(folder) / "req.txt"
        req.write_text("REQ-1\nREQ-2\nREQ-3 | Not required (confirmed by user, 2026-11-29): limitation\n", encoding="utf-8")
        code, text = self.run_check([self.row(), self.row(property="c_a", kind="cover")], str(req))
        self.assertEqual(code, 1)
        self.assertIn("REQ-2", text)
        self.assertNotIn("REQ-3", text)

    def test_standard_row_needs_a_clause(self):
        rows = [self.row(source="standard"), self.row(property="c_a", kind="cover")]
        code, text = self.run_check(rows)
        self.assertEqual(code, 1)
        self.assertIn("clause", text)


class ReportAndGateTests(unittest.TestCase):
    def test_report_check_finds_holes_and_missing_cause(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            results = {"tool": "t", "date": "d", "results": [
                {"plan_id": "F", "property": "as_a", "kind": "assert", "status": "FAILED", "tool_status": "FAIL", "exit_code": 0,
                 "evidence": "", "bundle": "b", "assumptions": []}]}
            (folder / "results.json").write_text(json.dumps(results), encoding="utf-8")
            INV.write_rows(folder / "inv.csv", [{**{c: "" for c in INV.COLUMNS}, "plan_id": "F", "property": "as_a", "kind": "assert",
                                                  "requirement": "REQ-1", "source": "spec"}])
            args = type("A", (), {"inventory": str(folder / "inv.csv"), "results": str(folder / "results.json"),
                                  "out": str(folder / "r.md"), "title": "x", "plan_name": "p", "force": False})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REP.action_generate(args), 0)
            check = type("A", (), {"report": str(folder / "r.md"), "results": str(folder / "results.json"),
                                   "inventory": str(folder / "inv.csv")})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REP.action_check(check), 1)
            text = (folder / "r.md").read_text(encoding="utf-8")
            text = text.replace("<<FILL", "").replace(">>", "")
            text = text.replace("one of DESIGN_BUG_SUSPECTED", "DESIGN_BUG_SUSPECTED")
            (folder / "r.md").write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REP.action_check(check), 0)

    def test_requirement_verdict_never_calls_a_bounded_pass_proven(self):
        verdict = REP.requirement_verdict([
            {"kind": "assert", "status": "BOUNDED_PASS", "bound": "20", "required_depth": "12"},
            {"kind": "cover", "status": "COVERED", "engine": "bmc", "bound": "20"}])
        self.assertEqual(verdict, "BOUNDED (not proven)")

    def approval_fixture(self, folder):
        (folder / "plan.md").write_text("plan", encoding="utf-8")
        (folder / "sva.sv").write_text("as_a: assert property (@(posedge c) a |=> b);\n", encoding="utf-8")
        helper = InventoryTests()
        INV.write_rows(folder / "inv.csv", [helper.row(), helper.row(property="c_a", kind="cover")])
        (folder / "p.q3a").write_text('Q3AFORMAL_PROJECT 2\ntop t\nsource systemverilog "dut.sv"\n'
                                      'property_source systemverilog "sva.sv"\n', encoding="utf-8")
        (folder / "dut.sv").write_text("module t; endmodule\n", encoding="utf-8")
        args = type("A", (), {"approval": str(folder / "approval.json"), "plan": str(folder / "plan.md"),
                              "inventory": str(folder / "inv.csv"), "project": str(folder / "p.q3a"),
                              "tool": "q3aformal", "sva": None})()
        approve = type("A", (), {"plan": str(folder / "plan.md"), "sva": [str(folder / "sva.sv")],
                                 "inventory": str(folder / "inv.csv"), "approver": "u", "statement": "s",
                                 "out": str(folder / "approval.json"), "force": False,
                                 "compile": [str(folder / "compile.json")], "not_compiled": None,
                                 "load": None, "not_loaded": "no RTL in this test"})()
        self.compile_record(folder)
        return args, approve

    def compile_record(self, folder, result="PASS", properties=("as_a", "c_a")):
        (folder / "compile.json").write_text(json.dumps({
            "result": result, "build_id": "b", "property_files": [{"name": "sva.sv", "sha256": RUN.sha256_file(folder / "sva.sv")}],
            "inventory_planned_sha256": INV.planned_digest(folder / "inv.csv"),
            "results": [{"property": p} for p in properties]}), encoding="utf-8")

    def test_approval_needs_a_compile_record_that_covers_everything(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            args, approve = self.approval_fixture(folder)
            with contextlib.redirect_stdout(io.StringIO()):
                for result, properties in (("FAIL", ("as_a", "c_a")), ("PASS", ("as_a",))):
                    self.compile_record(folder, result, properties)
                    self.assertEqual(RUN.action_approve(approve), 1, result)
                self.compile_record(folder)
                (folder / "sva.sv").write_text("// changed after the compile\n", encoding="utf-8")
                self.assertEqual(RUN.action_approve(approve), 1)
                approve.compile = None
                self.assertEqual(RUN.action_approve(approve), 1)
                approve.not_compiled = "no tool"
                self.assertEqual(RUN.action_approve(approve), 0)
                self.assertIsNone(RUN.check_approval(args), "code that was not compiled never runs in Q3AFORMAL")

    def load_record(self, folder, result="PASS"):
        files = [{"name": n, "sha256": RUN.sha256_file(folder / n)} for n in ("dut.sv", "sva.sv")]
        (folder / "load.json").write_text(json.dumps({"result": result, "files": files, "problem": "p",
                                                      "project_sha256": RUN.sha256_file(folder / "p.q3a")}), encoding="utf-8")

    def test_approval_needs_the_load_check_and_binds_the_project_file(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            args, approve = self.approval_fixture(folder)
            approve.not_loaded = None
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(RUN.action_approve(approve), 1, "neither a load record nor a reason")
                approve.load = str(folder / "load.json")
                self.load_record(folder, "FAIL")
                self.assertEqual(RUN.action_approve(approve), 1)
                self.load_record(folder)
                self.assertEqual(RUN.action_approve(approve), 0)
                self.assertIsNotNone(RUN.check_approval(args))
                (folder / "dut.sv").write_text("module t; /* fixed */ endmodule\n", encoding="utf-8")
                self.assertIsNotNone(RUN.check_approval(args), "an RTL fix is rerun under the same approval")
                with (folder / "p.q3a").open("a", encoding="utf-8") as handle:
                    handle.write("define EXTRA\n")
                self.assertIsNone(RUN.check_approval(args))
            self.assertIn("RTL differs", out.getvalue())
            self.assertIn("project file", out.getvalue())

    def test_event_commands_carry_the_time_limit_and_the_cone_model(self):
        args = argparse.Namespace(exe="t", project="p", tool="q3aformal", engine="pdr", frames=20, timeout_ms=7000,
                                  parameter=[], command_template=None, event_model="cone")
        row = {"property": "as_a", "kind": "assert", "mode": "events", "engine": "bmc", "bound": "12"}
        command = RUN.build_command(args, row, Path("ev"), Path("w"))
        self.assertEqual(command[-4:], ["--timeout-ms", "7000", "--model", "cone"])
        args.event_model = "full"
        self.assertNotIn("--model", RUN.build_command(args, row, Path("ev"), Path("w")))
        proof = RUN.build_command(args, dict(row, engine="pdr"), Path("ev"), Path("w"))
        self.assertIn("dev-prove-events", proof)
        self.assertIn("--timeout-ms", proof)
        self.assertNotIn("--model", proof)

    def test_bounded_event_checks_must_fit_in_one_cycle(self):
        text = ("property p_two; @(posedge c) a ##1 b |-> d; endproperty\n"
                "as_next: assert property (@(posedge c) a |=> b);\n"
                "as_named: assert property (p_two);\n"
                "as_one: assert property (@(posedge c) disable iff (!r) ref_q |-> b[1:0] == 2'b01);\n"
                "c_seq: cover property (@(posedge c) a ##1 b);\n"
                "am_seq: assume property (@(posedge c) a |=> a);\n")
        rows = [{"property": n, "kind": "assert", "mode": "events", "engine": "bmc"} for n in ("as_next", "as_named", "as_one")]
        self.assertEqual(sorted(SVA.multi_cycle([text], rows)), ["am_seq", "as_named", "as_next"])
        self.assertEqual(SVA.multi_cycle([text], [dict(r, engine="pdr") for r in rows]), [])
        self.assertEqual(SVA.multi_cycle([text], [dict(r, mode="prove") for r in rows]), [])

    def test_run_refuses_without_a_valid_approval(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            args, approve = self.approval_fixture(folder)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(RUN.check_approval(args))
                self.assertEqual(RUN.action_approve(approve), 0)
                self.assertIsNotNone(RUN.check_approval(args))
                for edited in ("plan.md", "sva.sv"):
                    original = (folder / edited).read_text(encoding="utf-8")
                    (folder / edited).write_text(original + "// edited\n", encoding="utf-8")
                    self.assertIsNone(RUN.check_approval(args), edited)
                    (folder / edited).write_text(original, encoding="utf-8")
                self.assertIsNotNone(RUN.check_approval(args))

    def test_approval_covers_the_planned_columns_only(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            args, approve = self.approval_fixture(folder)
            helper = InventoryTests()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(RUN.action_approve(approve), 0)
                INV.write_rows(folder / "inv.csv", [helper.row(status="PROVEN", evidence="e"), helper.row(property="c_a", kind="cover")])
                self.assertIsNotNone(RUN.check_approval(args))
                INV.write_rows(folder / "inv.csv", [helper.row(bound="3"), helper.row(property="c_a", kind="cover")])
                self.assertIsNone(RUN.check_approval(args))

    def test_start_directives_and_instance_names(self):
        with tempfile.TemporaryDirectory() as name:
            project = Path(name) / "p.q3a"
            project.write_text('Q3AFORMAL_PROJECT 2\ntop t\n# reset in a comment\n', encoding="utf-8")
            self.assertEqual(RUN.start_directives(project), [])
            project.write_text('Q3AFORMAL_PROJECT 2\nreset r active_low cycles 2\nreset_step clk\n', encoding="utf-8")
            self.assertEqual(RUN.start_directives(project), ["reset r active_low cycles 2"])
        self.assertEqual(RUN.tool_name({"property": "as_a", "instance": "u_mon"}), "u_mon.as_a")
        self.assertEqual(RUN.tool_name({"property": "as_a"}), "as_a")

    def test_status_classes(self):
        self.assertEqual(RUN.classify("FAIL"), "FAILED")
        self.assertEqual(RUN.classify("BOUNDED_PASS"), "BOUNDED_PASS")
        self.assertEqual(RUN.classify("TIMEOUT"), "INCONCLUSIVE")
        self.assertEqual(RUN.classify("INCONSISTENT_MODEL_OR_ASSUMPTIONS"), "INCONSISTENT_ASSUMPTIONS")
        self.assertTrue(RUN.classify("SOMETHING_NEW").startswith("OTHER:"))


class VerdictTests(unittest.TestCase):
    def item(self, kind, status, **kw):
        return dict({"kind": kind, "status": status, "plan_id": "F-1"}, **kw)

    def verdict(self, *items):
        return REP.requirement_verdict(list(items))

    def test_a_proof_with_an_unreachable_cover_is_vacuous(self):
        self.assertEqual(self.verdict(self.item("assert", "PROVEN"), self.item("cover", "UNREACHABLE")), "VACUOUS")

    def test_open_missing_or_any_state_covers_leave_activation_unchecked(self):
        proven = self.item("assert", "PROVEN")
        self.assertEqual(self.verdict(proven), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(proven, self.item("cover", "NOT_RUN")), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(proven, self.item("cover", "COVERED", plan_id="F-2")), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(proven, self.item("cover", "COVERED", start_state="any: r")), "ACTIVATION UNCHECKED")
        unconstrained = self.item("cover", "COVERED", start_state="the profile accepts no start-state directive")
        self.assertEqual(self.verdict(proven, unconstrained), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(proven, self.item("cover", "COVERED")), "PROVEN")
        self.assertEqual(self.verdict(self.item("assert", "PROVEN", notes="cover_na=constant")), "PROVEN")

    def test_bounded_pass_needs_depth_and_a_cover_inside_the_bound(self):
        short = self.item("assert", "BOUNDED_PASS", bound="4", required_depth="12")
        self.assertEqual(self.verdict(short, self.item("cover", "COVERED", engine="bmc", bound="4")), "BOUND SHORT")
        deep = self.item("assert", "BOUNDED_PASS", bound="12", required_depth="12")
        self.assertEqual(self.verdict(deep, self.item("cover", "COVERED", engine="bmc", bound="20")), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(deep, self.item("cover", "COVERED", engine="pdr", bound="")), "ACTIVATION UNCHECKED")
        self.assertEqual(self.verdict(deep, self.item("cover", "COVERED", engine="bmc", bound="12")), "BOUNDED (not proven)")

    def test_inconsistent_assumptions_and_failures(self):
        self.assertEqual(self.verdict(self.item("assert", "INCONSISTENT_ASSUMPTIONS")), "INCONSISTENT ASSUMPTIONS")
        self.assertEqual(self.verdict(self.item("assert", "FAILED"), self.item("cover", "UNREACHABLE")), "FAILED")

    def test_inventory_rejects_a_vacuous_pass_and_a_short_bound(self):
        helper = InventoryTests()
        code, text = helper.run_check([helper.row(status="PROVEN"), helper.row(property="c_a", kind="cover", status="UNREACHABLE")])
        self.assertEqual(code, 1)
        self.assertIn("VACUOUS", text)
        code, text = helper.run_check([helper.row(engine="bmc", bound="4"), helper.row(property="c_a", kind="cover")])
        self.assertIn("required_depth", text)
        code, text = helper.run_check([helper.row(engine="bmc", bound="4", required_depth="9", depth_reason="wrap"),
                                       helper.row(property="c_a", kind="cover")])
        self.assertIn("below the required depth", text)

    def test_old_inventory_without_the_new_columns_is_read(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / "old.csv"
            old = [c for c in INV.COLUMNS if c not in INV.OPTIONAL]
            path.write_text(",".join(old) + "\n" + ",".join("x" for _ in old) + "\n", encoding="utf-8")
            self.assertEqual(INV.read_rows(path)[0]["required_depth"], "")

    def test_vplan_does_not_call_a_vacuous_pass_passing(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            helper = InventoryTests()
            INV.write_rows(folder / "inv.csv", [helper.row(status="PROVEN"), helper.row(property="c_a", kind="cover", status="UNREACHABLE")])
            args = type("A", (), {"inventory": str(folder / "inv.csv"), "out": str(folder / "v.csv"), "level": "block",
                                  "owner": "o", "force": False})()
            with contextlib.redirect_stdout(io.StringIO()):
                INV.action_to_vplan(args)
            self.assertNotIn(",passing,", (folder / "v.csv").read_text(encoding="utf-8"))

    def test_compare_flags_weaker_and_missing_results(self):
        def results(*pairs):
            return {"results": [{"property": n, "status": s, "engine": "pdr"} for n, s in pairs]}
        weaker, changed = REP.compare_results(results(("as_a", "PROVEN"), ("as_b", "PROVEN")), results(("as_a", "BOUNDED_PASS")))
        self.assertEqual(len(weaker), 2)
        weaker, changed = REP.compare_results(results(("as_a", "BOUNDED_PASS")), results(("as_a", "PROVEN"), ("as_c", "PROVEN")))
        self.assertEqual((weaker, len(changed)), ([], 2))


class CoverAndMutationTests(unittest.TestCase):
    def test_cover_shapes(self):
        for body in ("a |-> b", "a |=> b", "!a || b", "i_r && (!a || b)"):
            self.assertIn(("ERROR", "COVER-SHAPE"), findings("c_a: cover property (%s %s);" % (CLK, body)), body)
        for body in ("i_r && o_a ##1 o_b", "o_a || o_b", "i_r && !o_a"):
            self.assertNotIn(("ERROR", "COVER-SHAPE"), findings("c_a: cover property (%s %s);" % (CLK, body)), body)

    def test_input_only_cover_and_duplicate_property_warn(self):
        self.assertIn(("WARN", "INPUT-ONLY"), findings("c_a: cover property (%s $root.t.i_a && $root.t.i_b);" % CLK))
        self.assertNotIn(("WARN", "INPUT-ONLY"), findings("c_a: cover property (%s $root.t.i_a ##1 $root.t.o_b);" % CLK))
        two = "as_a: assert property (%s a |=> b);\nas_b: assert property (%s a  |=>  b);" % (CLK, CLK)
        self.assertIn(("WARN", "DUPLICATE"), findings(two, min_terms=0))

    def test_mutants_leave_comments_ranges_parameters_and_assertions_alone(self):
        source = ("module m #(parameter W = 4+1) (input logic c, input logic [W-1:0] d, output logic [W-1:0] q);\n"
                  "  // a == b\n  always_ff @(posedge c) begin\n    if (d == 4'd3) q <= d;\n    else q <= q + 4'd1;\n  end\n"
                  "  for (genvar i = 0; i < W; i++) begin end\n"
                  "  as_a: assert property (@(posedge c) d == q);\nendmodule\n")
        found = MUT.mutants_of(source)
        self.assertEqual({m[1] for m in found}, {4, 5})
        names = {m[0] for m in found}
        for name in ("cond_neg", "eq_flip", "off_by_one", "stuck_reg", "arith"):
            self.assertIn(name, names)
        self.assertEqual(len(MUT.choose([{"operator": m[0]} for m in found], 3)), 3)

    def test_mutant_run_names_the_project_of_the_copy(self):
        args = argparse.Namespace(exe="tool", project="/approved/p.q3a", tool="q3aformal", engine="pdr", frames=20,
                                  timeout_ms=1000, parameter=[], command_template=None)
        seen = []
        original = RUN.run_tool
        RUN.run_tool = lambda command, cwd, timeout: seen.append(command) or (0, '{"status":"PROVEN"}', "", 0.0)
        try:
            with tempfile.TemporaryDirectory() as folder:
                copy = Path(folder)
                MUT.run_row(args, {"property": "as_a", "kind": "assert"}, copy, copy / "p.q3a")
        finally:
            RUN.run_tool = original
        self.assertIn(str(copy / "p.q3a"), seen[0])
        self.assertNotIn("/approved/p.q3a", seen[0])
        self.assertEqual(args.project, "/approved/p.q3a")


PORTS = [{"name": "i_clk", "direction": "Input", "width": "1"}, {"name": "i_d", "direction": "Input", "width": "PARA_W"},
         {"name": "o_q", "direction": "Output", "width": "[3:0]"}]
FACTS = {"ports": PORTS, "clocks": ["i_clk"]}


class WrapperAndStubTests(unittest.TestCase):
    def scaffold(self, folder, params):
        (folder / "facts.json").write_text(json.dumps(FACTS), encoding="utf-8")
        argv = ["scaffold", "--facts", str(folder / "facts.json"), "--design", "m_x", "--out", str(folder / "w.sv")]
        for name, value in params:
            argv += ["--param", name, value]
        with contextlib.redirect_stdout(io.StringIO()):
            return SVA.main(argv)

    def test_scaffold_connects_every_port_and_needs_the_width_parameters(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.assertEqual(self.scaffold(folder, []), 2)
            self.assertEqual(self.scaffold(folder, [("PARA_W", "8")]), 0)
            text = (folder / "w.sv").read_text(encoding="utf-8")
            for part in ("module m_x_formal #(", "m_x #(.PARA_W(PARA_W)) u_dut", ".o_q(o_q)", "logic [(PARA_W)-1:0] i_d"):
                self.assertIn(part, text)
            self.assertEqual(self.scaffold(folder, [("PARA_W", "8")]), 2, "never replaces property code")
            self.assertEqual(SVA.find_wrapper([SVA.strip_comments(text)], "m_x")[0], "m_x_formal")
            stub = SVA.stub_source(FACTS, "m_x", SVA.find_wrapper([text], "m_x"), [])
            self.assertIn("parameter int PARA_W = 8", stub)
            self.assertIn("assign o_q = r_stub_0;", stub)

    def test_the_design_is_the_top_without_a_wrapper(self):
        self.assertIsNone(SVA.find_wrapper(["bind m_x mon u_mon(.a(a));"], "m_x"))
        with self.assertRaises(SVA.InputError):
            SVA.stub_source(FACTS, "m_x", None, [])
        self.assertIn("PARA_W = 4", SVA.stub_source(FACTS, "m_x", None, [("PARA_W", "4")]))

    def test_lint_rejects_the_forms_the_tool_rejects(self):
        for body, code in (("a |-> b |-> c", "FORBIDDEN"), ("1 |-> b", "FORBIDDEN"), ("a == $past(b, 0)", "FORBIDDEN"),
                           ("$past(d)[0] |-> a", "FORBIDDEN"), ("!$isunknown(d)", "OPT-IN"), ("|d |-> a", "OPT-IN"),
                           ("int'(d) < 3", "OPT-IN")):
            self.assertIn(("ERROR", code), findings("as_a: assert property (%s %s);" % (CLK, body), min_terms=0), body)
        for body in ("1'b1 |-> b", "a ##1 b |=> c", "(a | b) |-> c", "a == $past(d[0])"):
            self.assertNotIn("ERROR", [s for s, _ in findings("as_a: assert property (%s %s);" % (CLK, body), min_terms=0)], body)
        for text in ("  logic m [4];", "  logic m = 1'b0;", "bind t m u(.*);"):
            self.assertIn("ERROR", [s for s, _ in findings(text, min_terms=0)], text)
        self.assertNotIn("ERROR", [s for s, _ in findings("  localparam logic [3:0] L = 4'd9;\n  logic [3:0] m;", min_terms=0)])


@unittest.skipUnless(os.environ.get("Q3AFORMAL_EXE"), "set Q3AFORMAL_EXE to compile the documented example with the tool")
class ToolTests(unittest.TestCase):
    def test_the_example_of_the_style_guide_compiles(self):
        guide = (Path(__file__).resolve().parent.parent / "reference" / "vlsit_sva_style_guide.md").read_text(encoding="utf-8")
        source = [b for b in re.findall(r"```systemverilog\n(.*?)```", guide, re.S) if "module t_formal" in b][0]
        wide = {"i_data": "4", "o_cnt": "4"}
        ports = [{"name": m.group(2), "direction": m.group(1), "width": wide.get(m.group(2), "1")}
                 for m in re.finditer(r"(?m)^\s*(input|output)\s+logic\s+(?:\[3:0\]\s+)?(\w+)", source)]
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "facts.json").write_text(json.dumps({"ports": ports, "clocks": ["i_clk"]}), encoding="utf-8")
            (folder / "t_formal.sv").write_text(source, encoding="utf-8")
            helper = InventoryTests()
            rows = [helper.row(property=n, kind=k, engine="pdr", bound="unbounded")
                    for n, k in (("as_func_001", "assert"), ("c_func_001", "cover"), ("as_empty", "assert"), ("c_empty", "cover"))]
            INV.write_rows(folder / "inv.csv", rows)
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = SVA.main(["compile", "--exe", os.environ["Q3AFORMAL_EXE"], "--facts", str(folder / "facts.json"),
                                 "--design", "t", "--sva", str(folder / "t_formal.sv"), "--inventory", str(folder / "inv.csv"),
                                 "--out-dir", str(folder / "c")])
            self.assertEqual(code, 0, output.getvalue())


@unittest.skipUnless(os.environ.get("Q3AFORMAL_EXE"), "set Q3AFORMAL_EXE to load and run sample projects with the tool")
class ToolRunTests(unittest.TestCase):
    DUT = ("module m_d (input logic clk, input logic rst_n, input logic a, output logic y, output logic z);\n"
           "  assign z = a;\n  always_ff @(posedge clk or negedge rst_n) begin\n    if (!rst_n) y <= 1'b0;\n"
           "    else        y <= a;\n  end\nendmodule\n")
    TOP = ("module m_d_formal (input logic clk, input logic rst_n, input logic a, output logic y);\n"
           "  logic w_z;\n  m_d u_dut (.clk(clk), .rst_n(rst_n), .a(a), .y(y), .z(w_z));\n  logic ref_q;\n"
           "  always_ff @(posedge clk or negedge rst_n) begin\n    if (!rst_n) ref_q <= 1'b0;\n"
           "    else        ref_q <= a;\n  end\n"
           "  as_hold: assert property (@(posedge clk) disable iff (!rst_n) ref_q |-> y);\n"
           "  as_bad: assert property (@(posedge clk) disable iff (!rst_n) ref_q |-> !y);\n"
           "  c_hold: cover property (@(posedge clk) disable iff (!rst_n) ref_q);\nendmodule\n")

    def test_load_approve_and_run_an_event_mask_project(self):
        exe = os.environ["Q3AFORMAL_EXE"]
        helper = InventoryTests()
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "dut.sv").write_text(self.DUT, encoding="utf-8")
            (folder / "top.sv").write_text(self.TOP.replace(", .z(w_z)", ""), encoding="utf-8")
            (folder / "plan.md").write_text("plan", encoding="utf-8")
            (folder / "p.q3a").write_text('Q3AFORMAL_PROJECT 2\ntop m_d_formal\nsource systemverilog "dut.sv"\n'
                                          'property_source systemverilog "top.sv"\noption profile %s\n'
                                          "initial_reset rst_n active_low\n" % MASK, encoding="utf-8")
            rows = [helper.row(property=n, kind=k, mode="events", engine="bmc", bound="8")
                    for n, k in (("as_hold", "assert"), ("as_bad", "assert"), ("c_hold", "cover"))]
            INV.write_rows(folder / "inv.csv", rows)
            load = argparse.Namespace(exe=exe, project=str(folder / "p.q3a"), inventory=str(folder / "inv.csv"),
                                      out=str(folder / "load.json"), parameter=[], timeout_ms=60000, force=True)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(RUN.action_load(load), 1, "an omitted output port is found before the approval")
                (folder / "top.sv").write_text(self.TOP, encoding="utf-8")
                self.assertEqual(RUN.action_load(load), 0)
            self.assertIn(".name()", out.getvalue())
            (folder / "approval.json").write_text(json.dumps({
                "plan_sha256": RUN.sha256_file(folder / "plan.md"), "compiled": [],
                "property_files": [{"name": "top.sv", "sha256": RUN.sha256_file(folder / "top.sv")}],
                "inventory_planned_sha256": INV.planned_digest(folder / "inv.csv")}), encoding="utf-8")
            run = argparse.Namespace(exe=exe, project=str(folder / "p.q3a"), inventory=str(folder / "inv.csv"),
                                     plan=str(folder / "plan.md"), approval=str(folder / "approval.json"), sva=None,
                                     no_state=False, any_start_state=None, out_dir=str(folder / "r"), tool="q3aformal",
                                     engine="pdr", frames=8, timeout_ms=60000, parameter=[], only=None,
                                     command_template=None, pass_regex=None, fail_regex=None, event_model="cone")
            with contextlib.redirect_stdout(out):
                self.assertEqual(RUN.action_run(run), 0, out.getvalue())
            results = {r["property"]: r for r in json.loads((folder / "r" / "results.json").read_text(encoding="utf-8"))["results"]}
            self.assertEqual({n: r["status"] for n, r in results.items()},
                             {"as_hold": "BOUNDED_PASS", "as_bad": "FAILED", "c_hold": "COVERED"}, out.getvalue())
            self.assertTrue(Path(results["as_bad"]["waveform"]).is_file())


class SpecReviewTests(unittest.TestCase):
    SPEC = """# m_x spec

## 6. Interfaces

| Port | Direction | Width | Meaning (function) | Clock domain | Signal type |
|---|---|---:|---|---|---|
| i_clk_x | Input | 1 | Clock | CLK | Clock |
| i_rst_n_x | Input | 1 | Reset | RST | Reset |
| i_x_req | Input | 1 | Request | CLK | Level |
| o_x_ack | Output | 1 | Acknowledge | CLK | Level |
| o_x_err | Output | 1 | Error flag | CLK | Level |

The block follows the AMBA AXI protocol. The response should come soon after the request.
REQ-X-001: o_x_ack follows i_x_req after the request.
Parameter PARA_DEPTH sets the depth.
"""

    def scan(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "s.md"
            path.write_text(self.SPEC, encoding="utf-8")
            found, _facts = REVIEW.scan(path)
        return found

    def test_scan_finds_the_expected_categories(self):
        categories = {c["category"] for c in self.scan()}
        for name in ("Reset values", "Output without a rule", "Parameter range", "Standard claim", "Ambiguous wording",
                     "Unbounded wording", "Relative timing without a bound"):
            self.assertIn(name, categories)

    def test_every_candidate_carries_a_reason_and_a_risk(self):
        for c in self.scan():
            self.assertGreater(len(c["why"]), 60)
            self.assertGreater(len(c["risk"]), 60)

    def write_report(self, folder, extra=""):
        scan = Path(folder) / "scan.json"
        scan.write_text(json.dumps(self.scan()[:1]), encoding="utf-8")
        report = Path(folder) / "review.md"
        args = type("A", (), {"scan": str(scan), "out": str(report), "title": "x", "spec_name": "s", "date": "2026-11-29", "force": False})()
        with contextlib.redirect_stdout(io.StringIO()):
            REVIEW.action_init(args)
        return report

    def test_report_with_holes_fails_and_a_complete_one_passes(self):
        with tempfile.TemporaryDirectory() as folder:
            report = self.write_report(folder)
            args = type("A", (), {"report": str(report)})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REVIEW.action_check(args), 1)
            text = report.read_text(encoding="utf-8")
            import re
            text = re.sub(r"<<FILL[^>]*>>", "this design", text)
            report.write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REVIEW.action_check(args), 0)

    def test_unknown_owner_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            report = self.write_report(folder)
            import re
            text = re.sub(r"<<FILL[^>]*>>", "this design", report.read_text(encoding="utf-8"))
            report.write_text(text.replace("- Owner: spec", "- Owner: somebody"), encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(REVIEW.action_check(type("A", (), {"report": str(report)})()), 1)
            self.assertIn("owner", out.getvalue())

    def test_short_reason_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            report = self.write_report(folder)
            import re
            text = re.sub(r"<<FILL[^>]*>>", "this design", report.read_text(encoding="utf-8"))
            text = re.sub(r"(- Risk if the specification is not updated: ).*", r"\g<1>It is risky.", text)
            report.write_text(text, encoding="utf-8")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(REVIEW.action_check(type("A", (), {"report": str(report)})()), 1)
            self.assertIn("too short", out.getvalue())

    def test_open_blocker_stops_a_property_that_cites_it(self):
        with tempfile.TemporaryDirectory() as folder:
            scan = Path(folder) / "scan.json"
            blocker = [c for c in self.scan() if c["severity"] == "Blocker"][:1]
            scan.write_text(json.dumps(blocker), encoding="utf-8")
            report = Path(folder) / "review.md"
            with contextlib.redirect_stdout(io.StringIO()):
                REVIEW.action_init(type("A", (), {"scan": str(scan), "out": str(report), "title": "x", "spec_name": "s",
                                                   "date": "d", "force": False})())
                self.assertEqual(REVIEW.action_status(type("A", (), {"report": str(report)})()), 1)
            inv = InventoryTests()
            row = inv.row(notes="rests on SR-001")
            _f, path = inv.inventory([row, inv.row(property="c_a", kind="cover")])
            argv = type("A", (), {"inventory": str(path), "requirements": None, "sva_emit": None, "review": str(report)})()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(INV.action_check(argv), 1)
            self.assertIn("open Blocker", out.getvalue())


class FormalConfigurationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.matrix_path = self.root / "matrix.json"
        template = Path(CONFIG.__file__).parents[1] / "reference" / "vlsit_formal_configurations.json.tpl"
        self.matrix = json.loads(template.read_text(encoding="utf-8"))
        self.report = self.root / "report.md"

    def checker(self, *extra):
        self.matrix_path.write_text(json.dumps(self.matrix), encoding="utf-8")
        diagnostics = io.StringIO()
        with patch.object(sys, "argv", ["check", str(self.matrix_path), *map(str, extra)]):
            with contextlib.redirect_stderr(diagnostics), contextlib.redirect_stdout(io.StringIO()):
                return CONFIG.main(), diagnostics.getvalue()

    def write_run(self, name, value, omit_cover=False):
        run = self.matrix["configurations"][name]["runs"][0]
        inventory = self.root / run["inventory"]
        result_file = self.root / run["results"]
        result_file.parent.mkdir(parents=True)
        rows = [{"plan_id": "P1", "requirement": "REQ-1", "property": label, "kind": kind, "status": "PLANNED"}
                for label, kind in (("as_fifo", "assert"), ("c_fifo", "cover"))]
        INV.write_rows(inventory, [{**dict.fromkeys(INV.COLUMNS, ""), **row} for row in rows])
        properties = []
        for row, status in zip(rows, ("PROVEN", "COVERED")):
            properties.append({**row, "parameters": {"FIFO_DEPTH": value}, "status": status, "tool_status": status,
                               "command": ["formal", "--property", row["property"]], "start_state": "declared: reset"})
        result_file.write_text(json.dumps({"inventory_planned_sha256": INV.planned_digest(inventory),
                                          "results": properties[:1] if omit_cover else properties}), encoding="utf-8")

    def test_all_options_have_formal_results(self):
        self.write_run("depth_4", "4")
        self.write_run("depth_8", "8")
        self.assertEqual(self.checker(), (0, ""))
        self.assertEqual(self.checker("--out", self.report), (0, ""))
        report = self.report.read_text(encoding="utf-8")
        for value in ("4", "8"):
            self.assertIn(f"## depth_{value}\n\nParameters: FIFO_DEPTH={value}", report)
        self.assertEqual(report.count("| REQ-1 | PROVEN |"), 2)

    def test_missing_option_in_plan(self):
        del self.matrix["configurations"]["depth_8"]
        status, diagnostics = self.checker()
        self.assertEqual(status, 1)
        self.assertIn("no planned configuration for option FIFO_DEPTH=8", diagnostics)

    def test_missing_option_execution(self):
        self.write_run("depth_4", "4")
        status, diagnostics = self.checker("--out", self.report)
        self.assertEqual(status, 1)
        self.assertIn("no complete formal execution for option FIFO_DEPTH=8", diagnostics)
        self.assertIn("MISSING EVIDENCE", self.report.read_text(encoding="utf-8"))

    def test_run_with_wrong_parameters_cannot_cover_an_option(self):
        self.write_run("depth_4", "4")
        self.write_run("depth_8", "4")
        status, diagnostics = self.checker("--out", self.report)
        self.assertEqual(status, 1)
        self.assertIn("executed parameters do not match", diagnostics)

    def test_run_missing_activation_cover_is_incomplete(self):
        self.write_run("depth_4", "4")
        self.write_run("depth_8", "8", omit_cover=True)
        status, diagnostics = self.checker("--out", self.report)
        self.assertEqual(status, 1)
        self.assertIn("properties not run: c_fifo", diagnostics)
        self.assertIn("ACTIVATION UNCHECKED", self.report.read_text(encoding="utf-8"))

    def test_runner_records_manifest_parameters_in_each_result(self):
        configuration = self.matrix["configurations"]["depth_4"]["runs"][0]
        self.write_run("depth_4", "4")
        inventory = self.root / configuration["inventory"]
        project = self.root / "formal.q3a"
        project.write_text("Q3AFORMAL_PROJECT 2\nparameter FIFO_DEPTH 4\n", encoding="utf-8")
        output = self.root / "runner-output"
        args = argparse.Namespace(exe=sys.executable, project=str(project), inventory=str(inventory),
                                  out_dir=str(output), tool="q3aformal", only=None, no_state=True,
                                  any_start_state=None, parameter=[], engine="pdr", frames=8, timeout_ms=1000)
        tool_output = [(0, json.dumps({"status": status}), "", 0.0) for status in ("PROVEN", "COVERED")]
        with patch.object(RUN, "check_approval", return_value={}), patch.object(RUN, "load_problem", return_value=None):
            with patch.object(RUN, "run_tool", side_effect=tool_output), contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(RUN.action_run(args), 0)
        configuration["results"] = "runner-output/results.json"
        self.write_run("depth_8", "8")
        self.assertEqual(self.checker("--out", self.report), (0, ""))

    def test_r053_configuration_rejects_diagnostic_proof_and_cover(self):
        self.write_run("depth_4", "4")
        self.write_run("depth_8", "8")
        path = self.root / self.matrix["configurations"]["depth_8"]["runs"][0]["results"]
        data = json.loads(path.read_text(encoding="utf-8"))
        data["signoff_eligible"] = False
        path.write_text(json.dumps(data), encoding="utf-8")
        status, message = self.checker("--out", self.report)
        self.assertEqual(status, 1)
        self.assertIn("R-053 diagnostic run", message)


class ConstraintBoundaryTests(unittest.TestCase):
    FACTS = {"ports": [{"name": "clk", "direction": "Input"}, {"name": "req", "direction": "Input"},
                       {"name": "ready", "direction": "Output"}], "parameters": {"PARA_EN": {}}}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project = self.root / "dut.q3a"
        self.project.write_text('Q3AFORMAL_PROJECT 2\ntop formal_top\nproperty_source systemverilog "checks.sv"\n',
                                encoding="utf-8")
        self.sva = self.root / "checks.sv"
        self.facts = self.root / "facts.json"
        self.facts.write_text(json.dumps(self.FACTS), encoding="utf-8")
        self.inventory = self.root / "inventory.csv"
        rows = [dict(dict.fromkeys(INV.COLUMNS, ""), property=name, plan_id="P1", requirement="REQ-1",
                     status="PLANNED", kind=kind) for name, kind in (("as_ok", "assert"), ("c_ok", "cover"))]
        INV.write_rows(self.inventory, rows)
        self.output = self.root / "results"
        self.args = argparse.Namespace(exe=sys.executable, project=str(self.project), inventory=str(self.inventory),
                                       out_dir=str(self.output), tool="q3aformal", only=None, no_state=True,
                                       any_start_state=None, parameter=[], engine="pdr", frames=8, timeout_ms=1000,
                                       facts=self.facts)

    def write_sva(self, text):
        self.sva.write_text("module formal_top(input logic clk, req, output logic ready);\n" + text
                            + "\nendmodule\n", encoding="utf-8")

    def execute(self, approved=None):
        outcomes = [(0, json.dumps({"status": status}), "", 0.0) for status in ("PROVEN", "COVERED")]
        messages = io.StringIO()
        with patch.object(RUN, "check_approval", return_value=approved or {}), \
                patch.object(RUN, "load_problem", return_value=None), \
                patch.object(RUN, "run_tool", side_effect=outcomes) as tool, contextlib.redirect_stdout(messages):
            result = RUN.action_run(self.args)
        return result, tool.call_count, messages.getvalue()

    def test_legal_input_assumptions_and_passive_internal_observation(self):
        self.write_sva("// force u_dut.state = 1;\nam_req: assume property "
                       "(@(posedge clk) ready |-> req && PARA_EN);\n"
                       "c_ok: cover property (@(posedge clk) u_dut.state);")
        self.assertEqual(self.execute()[:2], (0, 2))

    def test_force_and_internal_assumptions_refused_before_tool(self):
        for constraint in ("initial force u_dut.state = 1'b1;", "assume property (@(posedge clk) hidden);",
                           "assume property (@(posedge clk) u_dut.req |-> req);",
                           "assume property (@(posedge clk) $root.formal_top.u_dut.state |-> req);",
                           "assume property (@(posedge clk) req |-> ready);"):
            with self.subTest(constraint=constraint):
                self.write_sva(constraint)
                code, calls, message = self.execute()
                self.assertEqual((code, calls), (3, 0))
                self.assertIn("R-053 requires prior user approval", message)
        self.assertFalse(self.output.exists())

    def test_force_in_literal_include_is_refused(self):
        self.write_sva('`include "constraints.svh"')
        (self.root / "constraints.svh").write_text("initial force u_dut.state = 1;", encoding="utf-8")
        code, calls, message = self.execute()
        self.assertEqual((code, calls), (3, 0))
        self.assertIn("constraints.svh:1", message)

    def test_spec_name_does_not_turn_an_internal_net_into_an_input(self):
        self.sva.write_text("module formal_top(input logic clk); logic req;\n"
                            "assume property (@(posedge clk) req);\nendmodule\n", encoding="utf-8")
        code, calls, message = self.execute()
        self.assertEqual((code, calls), (3, 0))
        self.assertIn("unresolved reference(s): req", message)

    def approved_exception(self):
        findings = CONSTRAINTS.audit([self.sva], "formal_top", self.FACTS)
        record = dict(decision="approved", approved_by="Test user", approved_at="2000-01-01T00:00:00Z",
                      evidence="Synthetic approval", reason="Isolate the behavior", alternatives="Legal inputs tried",
                      impact="May suppress reachable failures", scope="REQ-1 state diagnostic", sites=findings)
        path = self.root / "exception.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        self.args.constraint_exception = path
        return {"constraint_exception_sha256": RUN.sha256_file(path)}

    def test_approved_override_is_diagnostic_even_if_proven_and_covered(self):
        self.write_sva("assume property (@(posedge clk) u_dut.state);")
        approved = self.approved_exception()
        self.assertEqual(self.execute(approved)[:2], (0, 2))
        result_file = self.output / "results.json"
        data = json.loads(result_file.read_text(encoding="utf-8"))
        self.assertIs(data["signoff_eligible"], False)
        self.assertEqual([row["status"] for row in data["results"]], ["DIAGNOSTIC", "DIAGNOSTIC"])
        self.assertEqual([row["tool_status"] for row in data["results"]], ["PROVEN", "COVERED"])
        inventory_out = self.root / "updated.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(INV.action_update(argparse.Namespace(inventory=self.inventory, results=result_file,
                                                                  out=inventory_out, force=False)), 1)
        self.assertFalse(inventory_out.exists())
        report = self.root / "report.md"
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(REP.action_generate(argparse.Namespace(inventory=self.inventory, results=result_file,
                                                                    out=report, title="Test", plan_name="Plan",
                                                                    force=False)), 0)
        self.assertIn("| REQ-1 | DIAGNOSTIC ONLY |", report.read_text(encoding="utf-8"))

    def test_source_change_invalidates_exception_approval(self):
        self.write_sva("initial force u_dut.state = 1'b1;")
        approved = self.approved_exception()
        self.write_sva("initial force u_dut.state = 1'b0;")
        code, calls, message = self.execute(approved)
        self.assertEqual((code, calls), (3, 0))
        self.assertIn("unapproved or changed site", message)


if __name__ == "__main__":
    unittest.main()
