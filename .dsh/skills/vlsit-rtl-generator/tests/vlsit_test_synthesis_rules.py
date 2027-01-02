"""Tests for mandatory synthesis checks and approved configurations."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vlsit_param_elab_check as elab
import vlsit_rtl_check as rtl


class SynthesisRules(unittest.TestCase):
    def findings(self, text, rule):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m_guard.sv"
            path.write_text(text, encoding="utf-8")
            f = rtl.Findings()
            rtl.check_file(path, f)
        return [(level, line) for level, key, _, line, _ in f.items if key == rule]

    def test_case_and_wildcard_operators(self):
        for op in ("===", "!==", "==?", "!=?"):
            with self.subTest(op=op):
                text = "module m_guard;\n assign w_y = i_a " + op + " i_b;\nendmodule\n"
                self.assertEqual(self.findings(text, "ARI-06"), [("ERROR", 2)])
        text = """module m_guard;
    assign w_y = i_a == i_b;
    assign w_z = i_a != i_b;
    // i_a === i_b
    /* i_a ==? i_b */
    localparam string LPARA_NOTE = "!== !=?";
    endmodule
    """
        self.assertEqual(self.findings(text, "ARI-06"), [])

    def test_static_index_and_slice_bounds(self):
        for select in ("w_word[7]", "w_word[16]", "w_word[15:7]", "w_word[14 +: 3]",
                       "w_word[9 -: 3]", "w_word[4'h7]", "w_array[3][0]", "w_array[2][2]",
                       "w_array[-1][1]"):
            with self.subTest(select=select):
                text = ("module m_guard;\n logic [15:8] w_word;\n logic [7:0] w_array[3][1:0];\n"
                        " assign w_y = " + select + ";\nendmodule\n")
                self.assertEqual(self.findings(text, "COM-12"), [("ERROR", 4)])
        for select in ("w_word[8]", "w_word[15:8]", "w_word[13 +: 3]", "w_word[10 -: 3]", "w_array[2][1][7]"):
            text = ("module m_guard;\n logic [15:8] w_word;\n logic [7:0] w_array[3][1:0];\n"
                    " assign w_y = " + select + ";\nendmodule\n")
            self.assertEqual(self.findings(text, "COM-12"), [])

    def test_write_and_computed_slice(self):
        prefix = "module m_guard;\n logic [7:0] w_mem[4];\n logic [3:0] w_base;\n"
        write = prefix + "always_ff @(posedge i_clk) w_mem[4] <= i_d;\nendmodule\n"
        self.assertEqual(self.findings(write, "COM-12"), [("ERROR", 4)])
        slice_read = prefix + "assign w_y = w_mem[0][w_base +: 2];\nendmodule\n"
        self.assertEqual(self.findings(slice_read, "COM-12"), [("WARN", 4)])

    def test_dynamic_guard_must_match_the_bound(self):
        for bound, expected in ((16, [("WARN", 4)]), (8, [])):
            text = ("module m_guard;\n logic [7:0] w_word;\n logic [3:0] w_idx;\n"
                    f" assign w_y = (w_idx < {bound}) ? w_word[w_idx] : 1'b0;\nendmodule\n")
            self.assertEqual(self.findings(text, "COM-12"), expected)

    def test_matrix_requires_the_default_and_preserves_other_rows(self):
        wide = {"id": "wide", "parameters": {"PARA_DEPTH": 12}, "defines": ["VLSIT_SYNTHESIS"]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.json"
            path.write_text(json.dumps({"configurations": [wide]}), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "include id default"):
                elab.reviewed_configurations(path)
            path.write_text(json.dumps({"configurations": [{"id": "default"}, wide]}), encoding="utf-8")
            self.assertEqual(elab.reviewed_configurations(path),
                             [("default", {}, []), ("wide", {"PARA_DEPTH": 12}, ["VLSIT_SYNTHESIS"])])


if __name__ == "__main__":
    unittest.main()
