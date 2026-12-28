"""Regression tests for P38 in the RTL checker."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vlsit_rtl_check as checker


class FunctionResultSelect(unittest.TestCase):
    def check_source(self, source):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "m_select.sv"
            path.write_text(source, encoding="utf-8")
            findings = checker.Findings()
            checker.check_file(path, findings)
        self.assertIn("P38", findings.checked)
        return [(level, line) for level, rule, _, line, _ in findings.items if rule == "P38"]

    def test_call_selects_are_errors(self):
        for expression in (
            "f_oe(i_data)[0]",
            "f_oe(i_data)[7:4]",
            "f_oe(i_data)[i_base +: 4]",
            "f_oe(i_data)[i_base -: 4]",
            "pkg::f_oe(f_input(i_data)) /* gap */ \n [3:0]",
            "f_obj().get_data()[0]",
            "$unsigned(i_data)[0]",
        ):
            with self.subTest(expression=expression):
                code = "module m_select;\nassign w_data = " + expression + ";\nendmodule\n"
                self.assertEqual(self.check_source(code), [("ERROR", 2)])

    def test_legal_2017_forms(self):
        code = """
module m_select;
  `define PACKED_RANGE(width) [width-1:0]
  logic [7:0] w_full;
  assign w_full = f_oe(i_data);
  assign w_lane = w_full[i_base];
  assign w_low = w_full[3:0];
  assign w_chunk = w_full[i_base +: 4];
  assign w_cast = $bits(w_cast)'(f_oe(i_data));
  assign w_concat = {f_oe(i_data)}[3:0];
  assign w_param = `VALUE_MACRO(i_data)[0];
  // assign w_data = f_oe(i_data)[0];
  /* f_oe(i_data)[3:0] */
  initial $display("f_oe(i_data)[0]");
endmodule
"""
        self.assertEqual(self.check_source(code), [])


if __name__ == "__main__":
    unittest.main()
