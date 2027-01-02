#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_spec_tool.py
# Function : unit tests for the content checks of vlsit_spec_tool.py check (R-005, R-013, R-015, R-031, R-079, R-080, R-089)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_spec_tool.py   (standard library only; exit 0 when every test passes)."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import vlsit_spec_tool as T  # noqa: E402


class ContentChecks(unittest.TestCase):
    def test_synthesizable_snippet_rejects_case_equality(self):
        for operator in ("===", "!==", "==?", "!=?"):
            errors = []
            T.check_synthesis_snippets(f"```sv\nassign o_y = a {operator} b;\n```", errors)
            self.assertIn("ARI-06", errors[0])
        errors = []
        T.check_synthesis_snippets("```sv\n// !==\n/* ==? */ assign o_y = a == b;\n```", errors)
        self.assertEqual(errors, [])

    def test_english_flags_vietnamese(self):
        e = []
        T.check_english("a line\nXin chào, đây là tiếng Việt\n```\nkhông tính trong code\n```\n", e)
        self.assertEqual(len(e), 1)
        self.assertIn("[2]", e[0])

    def test_english_passes_english(self):
        e = []
        T.check_english("Only English text here.\n", e)
        self.assertEqual(e, [])

    def test_empty_subsection(self):
        e = []
        T.check_empty_subsections("## 5. Architecture\n### 5.3 Data path\n\n### 5.4 Control\nText.\n", e)
        self.assertEqual(len(e), 1)
        self.assertIn("5.3", e[0])

    def test_template_text_left(self):
        line = next(l.strip() for l in T.strip_code(T.read(T.TEMPLATE)).split("## 4.")[1].splitlines()
                    if len(l.strip()) > 50 and l.strip()[0] not in "|#<!>" and "<" not in l)
        e = []
        T.check_template_text("## 4. Features\n%s\n## 5. Architecture\nOwn text.\n" % line, e)
        self.assertEqual(len(e), 1)

    def test_template_text_not_flagged_in_section_14(self):
        e = []
        T.check_template_text("## 14. RTL implementation contract\n"
                              "The VLSIT RTL Design Rules v2 in VLSIT_RTL_Design_Rule.md (same folder as this template) i\n", e)
        self.assertEqual(e, [])

    def test_verification_ids(self):
        sec = {15: "| TEST-001 | REQ-FUNC-001 | a | b |\n| SVA-001 / COV-001 | x |\n",
               19: "| REQ-FUNC-001 | a | TEST-001 | b |\n| REQ-FUNC-002 | a | TEST-009 | b |\n"
                   "| REQ-FUNC-003 | a | - | b |\n| REQ-FUNC-004 | a | Inspection | b |\n"}
        e = []
        T.check_verification_ids(sec, e)
        self.assertEqual(len(e), 2)
        self.assertTrue(any("TEST-009" in x for x in e))
        self.assertTrue(any("REQ-FUNC-003" in x for x in e))

    def test_verification_id_of_another_ip_is_ignored(self):
        e = []
        T.check_verification_ids({15: "| TEST-001 | x |\n", 19: "", 12: "see AXI-SVA-02 of the bridge"}, e)
        self.assertEqual(e, [])

    def test_wave_plan_exempt_figure_needs_no_source(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "w.svg").write_text("<svg/>", encoding="utf-8")
            sec10 = "\n".join([
                "### 10.2 Operations", "| OP-001 | a |", "### 10.3 Cycle-level behavior",
                "| Waveform ID | Function / operation | Scenario | Signals | Figure | Confirmed |",
                "|---|---|---|---|---|---|",
                "| WF-001 | OP-001 write | success | a | w.svg R-017 exempt | 2026-10-30 |", ""])
            e = []
            T.check_wave_plan(sec10, d, e)
            self.assertEqual(e, [])
            e = []
            T.check_wave_plan(sec10.replace(" R-017 exempt", ""), d, e)
            self.assertTrue(any("no .json or .tex source" in x for x in e))

    def test_csr_sections_need_workbook(self):
        text = "### 11.1 CSR source\nx\n### 11.3 Connection\n\n### 11.4 APB\ny\n"
        with tempfile.TemporaryDirectory() as d:
            e = []
            T.check_csr_sections(text, d, e)
            self.assertEqual(e, [])
            (Path(d) / "IP_CSR.xlsx").write_bytes(b"")
            T.check_csr_sections(text, d, e)
            self.assertEqual(len(e), 2)
            self.assertTrue(any("11.3" in finding and "R-031" in finding for finding in e))
            self.assertTrue(any("m_vlsit_tie" in finding and "R-067" in finding for finding in e))
            e.clear()
            text = text.replace("### 11.3 Connection\n\n", "### 11.3 Connection\nVersion fields use m_vlsit_tie.\n")
            T.check_csr_sections(text, d, e)
            self.assertEqual(e, [])

    def test_remainder_operator_in_rtl_code_is_flagged(self):
        e = []
        T.check_remainder("```systemverilog\nassign w_idx = r_cnt % 3;\n```\n", e)
        self.assertEqual(len(e), 1)
        self.assertIn("R-078", e[0])

    def test_remainder_check_ignores_prose_comments_and_format_strings(self):
        e = []
        text = ("A 50 % duty cycle.\n```systemverilog\n// r_cnt % 4 in words\n"
                "assign w_idx = r_cnt[1:0];\ninitial $display(\"%d\", w_idx);\n```\n```python\nx = a % b\n```\n")
        T.check_remainder(text, e)
        self.assertEqual(e, [])

    def _timing_spec(self, s131, s132):
        return ("## 7. Clock, reset, and power\n### 7.1 Clock domains\n| Domain | Clock port |\n|---|---|\n"
                "| CLK-CORE | i_clk_core |\n| CLK-APB | i_clk_apb |\n"
                "## 13. Performance, power, and area\n### 13.1 Frequency and combinational logic depth targets\n%s\n"
                "### 13.2 Deep combinational paths and architecture decisions\n%s\n## 14. RTL implementation contract\n"
                % (s131, s132))

    def test_timing_targets_missing_clock_and_decision(self):
        s131 = ("| Target ID | Clock domain | f | h | u | depth | io | tech | src |\n|---|---|---|---|---|---|---|---|---|\n"
                "| FREQ-001 | CLK-CORE | 500 MHz (2.0 ns) | Hard | 1.7 ns | 60 FO4 | 30 % | lib X, 25 ps FO4 | User answer 2026-12-05 |")
        s132 = ("| Path ID | Block | Path | Depth | Target | Decision | Impact | Req |\n|---|---|---|---|---|---|---|---|\n"
                "| DP-001 | Adder | a -> b | 90 FO4 (64-bit ripple) | FREQ-001 |  | none | REQ-PERF-001 |")
        e = []
        T.check_timing_targets(self._timing_spec(s131, s132), e)
        self.assertTrue(any("CLK-APB" in x and "R-079" in x for x in e), e)
        self.assertTrue(any("DP-001" in x and "decision" in x for x in e), e)

    def test_timing_targets_complete_and_missing_sections(self):
        s131 = ("| Target ID | Clock domain | f | h | u | depth | io | tech | src |\n|---|---|---|---|---|---|---|---|---|\n"
                "| FREQ-001 | CLK-CORE, CLK-APB | 200 MHz (5.0 ns) | Goal | 4.7 ns | 40 FO4 | 30 % | technology-independent FO4 | ASM-003 |")
        s132 = ("| Path ID | Block | Path | Depth | Target | Decision | Impact | Req |\n|---|---|---|---|---|---|---|---|\n"
                "| DP-001 | Counter | cnt -> cnt | 12 FO4 (16-bit increment) | FREQ-001 | Meets target | None | REQ-PERF-001 |")
        e = []
        T.check_timing_targets(self._timing_spec(s131, s132), e)
        self.assertEqual(e, [])
        e = []
        T.check_timing_targets("## 7. Clock, reset, and power\n## 13. Performance, power, and area\nText.\n", e)
        self.assertEqual(len(e), 2, e)


class TopHoldsConnectionsOnly(unittest.TestCase):
    """R-089"""
    HEAD = ("### 14.2 RTL hierarchy\n\n| Module | Responsibility | Parent / instance | Domains | Interface | Source | Module specification |\n"
            "|---|---|---|---|---|---|---|\n")
    CHILD = "| m_x_core | Counter | u_core | CLK | bus | new | [M01](modules/M01_m_x_core.md) |\n"

    def spec(self, role="Structural top: interface, interconnect and instances only", child=CHILD, block="instance",
             ip_name="x", top="m_x"):
        return ('---\nip_name: "%s"\n---\n\n' % ip_name
                + '### 5.2 Block diagram\n\n```json\n{"blocks": [{"key": "core", "block_type": "%s", "row": 0}]}\n```\n\n' % block
                + self.HEAD + "| %s | %s | Parent of all | CLK | bus | top | N/A: this file |\n" % (top, role) + child)

    def test_structural_top_passes(self):
        self.assertEqual(T.top_findings(self.spec()), [])

    def test_top_with_logic(self):
        e = T.top_findings(self.spec(role="Counter and register decode"))
        self.assertEqual(len(e), 1, e)
        self.assertIn("m_x", e[0])

    def test_top_without_child(self):
        e = T.top_findings(self.spec(child=""))
        self.assertTrue(any("no child module" in x for x in e), e)

    def test_function_block_in_the_top_diagram(self):
        e = T.top_findings(self.spec(block="function"))
        self.assertEqual(len(e), 1, e)
        self.assertIn("core", e[0])

    def test_no_top_row(self):
        self.assertEqual(len(T.top_findings(self.HEAD + self.CHILD)), 1)

    def test_structural_top_is_required_in_both_modes(self):
        for existing in (False, True):
            for role, block in (("Counter", "instance"), ("Non-structural counter", "instance"),
                                ("Structural top: implements a counter", "instance"),
                                ("Structural top", "function"), ("Structural top", "instance")):
                with self.subTest(existing=existing, role=role, block=block):
                    text = self.spec(role=role, block=block)
                    errors = [x for x in T.findings_for(text, existing=existing) if "R-089" in x]
                    self.assertEqual(bool(errors), (role, block) != ("Structural top", "instance"))

    def test_top_name_is_exact_in_both_modes(self):
        for existing in (False, True):
            for actual in ("m_quad_spi", "m_quad_spi_top", "m_other", "M_QUAD_SPI"):
                with self.subTest(existing=existing, top=actual):
                    text = self.spec(ip_name="Quad-SPI", top=actual)
                    errors = [e for e in T.findings_for(text, naming="user", existing=existing) if "R-089" in e]
                    if actual == "m_quad_spi":
                        self.assertEqual(errors, [])
                    else:
                        self.assertEqual(len(errors), 1, errors)
                        self.assertIn("must be named 'm_quad_spi'", errors[0])

    def test_ip_name_has_one_prefix_and_must_be_explicit(self):
        self.assertEqual(T.top_findings(self.spec(ip_name="m_x")), [])
        errors = T.top_findings(self.spec().split("---", 2)[2])
        self.assertTrue(any("set ip_name" in e for e in errors))


class CapabilityContractTests(unittest.TestCase):
    def test_spec_checks_capability_link_parameter_inventory_and_default(self):
        text = "### 11.3 CSR connections\n**Capability contract:** [CSR source](regs.json)\n"
        params = "| PARA_DEPTH | FIFO depth | `32'd16` | 16, 32 |"
        doc = {"registers": [{"name": "dma_cap", "offset": 4, "fields": [
            {"name": "depth", "type": "ro", "bits": "[7:0]", "reset": 16},
        ]}], "capabilities": {"mode": "local", "parameters": {
            "PARA_DEPTH": {"field": "dma_cap.depth", "unit": "entries", "default": 16, "options": [16, 32]},
        }}}
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "regs.json").write_text(json.dumps(doc), encoding="utf-8")
            errors = []
            T.check_capabilities(text, params, tmp, errors)
            self.assertEqual(errors, [])
            T.check_capabilities(text, params.replace("32'd16", "32'd32"), tmp, errors)
            self.assertIn("disagrees with capability default", errors[-1])
            T.check_capabilities(text, params.replace("PARA_DEPTH", "PARA_OTHER"), tmp, errors)
            self.assertIn("missing ['PARA_OTHER']", errors[-1])

    def test_non_software_exception_needs_approval(self):
        text = "### 11.3 CSR connections\n**Capability contract:** [Disposition](regs.json)\n"
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "regs.json"
            path.write_text(json.dumps({"capabilities": {"mode": "none", "reason": "No software consumer"}}))
            errors = []
            T.check_capabilities(text, "", tmp, errors)
            self.assertIn("recorded user approval", errors[0])


if __name__ == "__main__":
    unittest.main()
