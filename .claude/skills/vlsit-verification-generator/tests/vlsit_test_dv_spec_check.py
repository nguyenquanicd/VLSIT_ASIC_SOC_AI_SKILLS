#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_dv_spec_check.py
# Function : unit tests of vlsit_dv_spec_check.py (R-248, R-249, R-290 to R-296)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_dv_spec_check.py   (standard library only; exit 0 when every test passes)."""
import io
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import vlsit_dv_spec_check as C  # noqa: E402

TEMPLATE = (ROOT / "reference" / "templates" / "vlsit_dv_spec.md.tpl").read_text(encoding="utf-8")
# a structurally complete design issue: every placeholder replaced by its own text
FILLED = re.sub(r"<([^<>\n]+)>", r"\1", TEMPLATE)


def run(text, issue):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "dv_spec.md"
        path.write_text(text, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = C.main([str(path), "--issue", issue])
        return code, out.getvalue()


class DvSpecCheck(unittest.TestCase):
    def test_raw_template_fails_on_placeholders(self):
        code, out = run(TEMPLATE, "design")
        self.assertEqual(code, 1)
        self.assertIn("placeholder left", out)

    def test_filled_design_issue_passes(self):
        code, out = run(FILLED, "design")
        self.assertEqual(code, 0, out)

    def test_one_option_and_missing_choice(self):
        start, end = FILLED.index("#### Option B"), FILLED.index("### 3.2")
        text = FILLED[:start] + FILLED[end:]
        text = re.sub(r"\| Chosen option \|[^\n]*\|", "| Chosen option |  |", text)
        code, out = run(text, "design")
        self.assertIn("1 environment option(s)", out)
        self.assertIn("'Chosen option'", out)

    def test_oracle_without_blind_spot(self):
        text = FILLED.replace("| anything the author did not check |", "| - |")
        code, out = run(text, "design")
        self.assertEqual(code, 1)
        self.assertIn("states nothing it cannot detect", out)

    def test_every_link_needs_an_independent_model(self):
        row = next(x for x in FILLED.splitlines() if "MDL-01" in x)
        cells = row.split("|")
        code, out = run(FILLED.replace(row, "|".join(cells[:3] + [" none "] + cells[4:])), "design")
        self.assertEqual(code, 1)
        self.assertIn("has no Verification model", out)
        code, out = run(FILLED.replace(row, "|".join(cells[:6] + [" yes, the CRC package "] + cells[7:])), "design")
        self.assertIn("must share no code with the design", out)
        code, out = run(FILLED.replace("### 8.10 ", "### Other "), "design")
        self.assertIn('subsection "### 8.10" is missing', out)

    def test_external_device_models(self):
        head = FILLED.index("### 8.11 ")
        end = FILLED.index("\n---", head)
        code, out = run(FILLED[:head] + "### 8.11 External device models\n\n" + FILLED[end:], "design")
        self.assertEqual(code, 1)
        self.assertIn("external device model table of 8.11 has no table row", out)
        code, out = run(FILLED[:head] + "### 8.11 External device models\n\nNo external device: on-chip bus only.\n" + FILLED[end:], "design")
        self.assertEqual(code, 0, out)

    def test_component_without_limitations_and_status_without_sign_off(self):
        text = FILLED.replace("**Limitations.**", "**Notes.**")
        text = re.sub(r"\| Status \|[^\n]*\|", "| Status | Approved |", text)
        code, out = run(text, "design")
        self.assertIn("no Limitations. paragraph", out)
        self.assertIn("not a sign-off", out)

    def test_as_built_needs_results(self):
        code, out = run(FILLED, "as-built")
        self.assertEqual(code, 1)
        self.assertIn('still says "Not run: design issue"', out)

    def test_testbench_structure_figure_and_legend_required(self):
        start, end = FILLED.index("![Figure 2"), FILLED.index("![Figure 3")
        text = (FILLED[:start] + FILLED[end:]).replace("legend", "key")
        code, out = run(text, "design")
        self.assertEqual(code, 1)
        self.assertIn('captioned "Testbench structure"', out)
        self.assertIn("legend", out)

    def test_internal_diagram_entry_and_component_names(self):
        text = FILLED.replace("**Internal diagram.**", "**Inside.**")
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "env.drawio").write_text("<mxfile>tb_top m_agent</mxfile>", encoding="utf-8")
            text = re.sub(r"\| Diagram source \|[^\n]*\|", "| Diagram source | env.drawio |", text)
            text = text.replace("### 5.1 component name: role", "### 5.1 m_scoreboard.sv: scoreboard")
            path = Path(d) / "dv_spec.md"
            path.write_text(text, encoding="utf-8")
            out = io.StringIO()
            with redirect_stdout(out):
                C.main([str(path), "--issue", "design"])
        self.assertIn('no "Internal diagram." paragraph', out.getvalue())
        self.assertIn("'m_scoreboard' is not named in any diagram source", out.getvalue())

    def test_missing_section(self):
        text = FILLED.replace("### 8.2 Qualification of the oracles", "### Qualification")
        code, out = run(text, "design")
        self.assertIn('subsection "### 8.2" is missing', out)

    def test_build_flow_rejects_local_paths(self):
        text = FILLED.replace("| sim/env/filelist_cfg.f |", "| C:/Users/me/scratch/filelist.f |")
        code, out = run(text, "design")
        self.assertEqual(code, 1)
        self.assertIn("R-299", out)

    def test_interface_table_needs_clock(self):
        text = FILLED.replace("| in, in, out | clk_a |", "| in, in, out |  |")
        code, out = run(text, "design")
        self.assertEqual(code, 1)
        self.assertIn("interface table of 4.6", out)

    def test_checkers_need_unexercised_rule_and_branches(self):
        text = FILLED.replace("Unexercised checkers:", "Checkers:")
        text = text.replace("| Metastability (randomized synchronizer delay) |", "| Other |")
        code, out = run(text, "design")
        self.assertIn("unexercised assertion", out)
        self.assertIn("metastab branch", out)

    def test_seed_policy_and_traceability_command(self):
        start, end = FILLED.index("### 7.8"), FILLED.index("## 8. How")
        text = FILLED[:start] + "### 7.8 Testcase structure\n\nTests are written as usual.\n\n" + FILLED[end:]
        s2, e2 = text.index("### 2.6"), text.index("| Requirement | Testcases")
        text = text[:s2] + "### 2.6 Traceability\n\n" + text[e2:]
        code, out = run(text, "design")
        self.assertIn("seed policy", out)
        self.assertIn("generates the traceability table", out)


if __name__ == "__main__":
    unittest.main()
