#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_formal.py
# Function : unit tests for the lint, the inventory, the report and the approval gate of vlsit-formal-verification
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_formal.py   (standard library only; no formal tool is needed; exit 0 when every test passes)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import vlsit_formal_inventory as INV  # noqa: E402
import vlsit_formal_report as REP  # noqa: E402
import vlsit_formal_run as RUN  # noqa: E402
import vlsit_spec_review as REVIEW  # noqa: E402
import vlsit_sva_lint as LINT  # noqa: E402

PROFILE = SKILL / "reference" / "vlsit_tool_profile_q3aformal.json"
PROBES = SKILL / "reference" / "vlsit_tool_probes_q3aformal.json"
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

    def test_negedge_needs_the_four_state_profile_and_no_mixture(self):
        neg = "as_a: assert property (@(negedge clk) i_a && i_b |=> o_c && o_d);"
        self.assertIn(("ERROR", "OPT-IN"), findings(neg))
        self.assertEqual(findings(neg, allow=["Q3A-FOUR-STATE-DEVELOPMENT"]), [])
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
        known = {r["id"] for g in ("allowed", "forbidden", "opt_in") for r in profile[g]} | {"UNLISTED"}
        for case in json.loads(PROBES.read_text(encoding="utf-8"))["cases"]:
            self.assertIn(case["rule"], known, case["name"])
            self.assertIn(case["expect"], ("accept", "reject"))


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
            check = type("A", (), {"report": str(folder / "r.md"), "results": str(folder / "results.json")})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REP.action_check(check), 1)
            text = (folder / "r.md").read_text(encoding="utf-8")
            text = text.replace("<<FILL", "").replace(">>", "")
            text = text.replace("one of DESIGN_BUG_SUSPECTED", "DESIGN_BUG_SUSPECTED")
            (folder / "r.md").write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(REP.action_check(check), 0)

    def test_requirement_verdict_never_calls_a_bounded_pass_proven(self):
        verdict = REP.requirement_verdict([{"kind": "assert", "status": "BOUNDED_PASS"}, {"kind": "cover", "status": "COVERED"}])
        self.assertEqual(verdict, "BOUNDED (not proven)")

    def test_run_refuses_without_a_valid_approval(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            plan = folder / "plan.md"
            plan.write_text("plan", encoding="utf-8")
            args = type("A", (), {"approval": str(folder / "approval.json"), "plan": str(plan)})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertIsNone(RUN.check_approval(args))
            approve = type("A", (), {"plan": str(plan), "approver": "u", "statement": "s", "out": str(folder / "approval.json"), "force": False})()
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(RUN.action_approve(approve), 0)
                self.assertIsNotNone(RUN.check_approval(args))
                plan.write_text("plan edited", encoding="utf-8")
                self.assertIsNone(RUN.check_approval(args))

    def test_status_classes(self):
        self.assertEqual(RUN.classify("FAIL"), "FAILED")
        self.assertEqual(RUN.classify("BOUNDED_PASS"), "BOUNDED_PASS")
        self.assertEqual(RUN.classify("TIMEOUT"), "INCONCLUSIVE")
        self.assertTrue(RUN.classify("SOMETHING_NEW").startswith("OTHER:"))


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


if __name__ == "__main__":
    unittest.main()
