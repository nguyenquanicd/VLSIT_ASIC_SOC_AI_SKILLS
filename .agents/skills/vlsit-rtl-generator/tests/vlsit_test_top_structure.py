#!/usr/bin/env python3
"""Tests of HIE-02 (R-109) in vlsit_rtl_check.py: the IP top holds connections only."""
import contextlib
import io
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vlsit_rtl_check as chk

LEAF = """module m_leaf (
  input  wire        i_clk_core,
  input  wire  [7:0] i_data,
  output logic [7:0] o_data
);
  always_ff @(posedge i_clk_core) begin : p_ff_data
    o_data <= i_data & 8'h0F;
  end
endmodule
"""
TOP = """module m_x_top #(
  parameter logic [31:0] PARA_W = 32'd8
) (
  input  wire        i_clk_core,
  input  wire        i_en,
  input  wire  [1:0] i_sel,
  input  wire  [7:0] i_data,
  output logic [7:0] o_data
);
  localparam logic [31:0] LPARA_HALF = PARA_W / 2;
  logic [7:0] w_a;
  logic [15:0] w_b;
%s
  m_leaf u_leaf (
    .i_clk_core (i_clk_core),
    .i_data     (%s),
    .o_data     (w_a)
  );
endmodule
"""


def run(body="", conn="i_data", args=(), files=None):
    """(exit code, [HIE-02 finding lines]) of the checker on a leaf and a top."""
    with tempfile.TemporaryDirectory() as folder:
        for name, text in (files or {"m_leaf.sv": LEAF, "m_x_top.sv": TOP % (body, conn)}).items():
            (Path(folder) / name).write_text(text, encoding="utf-8")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = chk.main(["check", folder, "--limit", "1000"] + list(args))
    return code, [l for l in out.getvalue().splitlines() if re.match(r"(ERROR|WARN|INFO) HIE-02 ", l)]


class TopStructure(unittest.TestCase):
    def test_connections_are_allowed(self):
        for body in ("  assign o_data = w_a;", "  assign o_data = {w_a[3:0], w_a[7:4]};", "  assign o_data = 8'd0;",
                     "  assign w_b = {{(16-PARA_W){1'b0}}, w_a};", "  assign w_b = {2{w_a}};",
                     "  assign o_data = w_a[PARA_W-1:0];", "  assign o_data[LPARA_HALF-1:0] = w_b[LPARA_HALF +: 4];",
                     "  assign w_b = 16'(w_a);", "  assign w_b = PARA_W'(w_a);", "  assign w_b = '0;",
                     "  assign o_data[0] = (PARA_W > 32'd4) ? 1'b1 : 1'b0;",
                     "  for (genvar g_i = 0; g_i < 2; g_i++) begin : gen_x\n    assign w_b[g_i*8 +: 8] = w_a;\n  end",
                     "  if (PARA_W == 32'd8) begin : gen_y\n    assign o_data = w_a;\n  end",
                     "  // assign o_data = w_a & i_data;"):
            with self.subTest(body=body):
                self.assertEqual(run(body)[1], [])

    def test_logic_is_an_error(self):
        for body in ("  assign o_data = ~w_a;", "  assign o_data = w_a & i_data;", "  assign o_data = i_en ? w_a : i_data;",
                     "  assign o_data = w_a + 8'd1;", "  assign o_data[0] = |w_a;", "  assign o_data[0] = w_a[i_sel];",
                     "  assign o_data = f_x(w_a);", "  assign o_data[0] = (w_a == 8'd3);", "  assign o_data = w_a << 1;",
                     "  always_comb begin : p_com_x\n    o_data = w_a;\n  end",
                     "  always_ff @(posedge i_clk_core) begin : p_ff_x\n    o_data <= w_a;\n  end",
                     "  function automatic logic f_x(input logic a);\n    f_x = a;\n  endfunction",
                     "  and (o_data[0], w_a[0], w_a[1]);", "  logic w_c = i_en & w_a[0];",
                     "  for (genvar g_i = 0; g_i < 2; g_i++) begin : gen_x\n    assign w_b[g_i] = !w_a[g_i];\n  end"):
            with self.subTest(body=body):
                code, found = run(body)
                self.assertEqual(code, 1)
                self.assertEqual(len(found), 1, found)
                self.assertTrue(found[0].startswith("ERROR"), found)

    def test_line_number(self):
        found = run("  assign o_data = ~w_a;")[1]
        self.assertIn("m_x_top.sv:13 ", found[0])

    def test_port_connection_with_logic(self):
        self.assertIn(".i_data", run(conn="~i_data")[1][0])
        self.assertEqual(run(conn="{i_data[3:0], 4'd0}")[1], [])

    def test_existing_rtl_logic_is_an_error(self):
        for args in ([], ["--top", "m_x_top"]):
            for extra in ([], ["--existing-rtl"]):
                with self.subTest(args=args + extra):
                    code, found = run("  assign o_data = ~w_a;", args=args + extra)
                    self.assertEqual(code, 1)
                    self.assertEqual([f.split()[0] for f in found], ["ERROR"])
                    self.assertEqual(run("  assign o_data = w_a;", args=args + extra)[1], [])

    def test_ip_top_name_matches_spec_in_both_modes(self):
        for existing in ([], ["--existing-rtl"]):
            for name in ("m_x", "m_x_top", "m_other"):
                with self.subTest(existing=existing, name=name):
                    files = {"m_leaf.sv": LEAF, name + ".sv": (TOP % ("  assign o_data = w_a;", "i_data"))
                             .replace("module m_x_top", "module " + name)}
                    code, findings = run(files=files, args=["--top", name, "--ip-name", "m_x", *existing])
                    if name == "m_x":
                        self.assertEqual(findings, [])
                    else:
                        self.assertEqual(code, 1)
                        self.assertTrue(any("must be named 'm_x'" in f for f in findings), findings)

    def test_wrong_top_name_and_pure_rtl_report_separately(self):
        code, findings = run("  assign o_data = w_a & i_data;",
                             args=["--ip-name", "x", "--existing-rtl"])
        self.assertEqual(code, 1)
        self.assertTrue(any("must be named 'm_x'" in f for f in findings), findings)
        self.assertTrue(any("move pure RTL logic into a child module" in f for f in findings), findings)

    def test_inline_logic_is_an_error(self):
        for body in ("wire w_ok; and (o_data[0], w_a[0], w_a[1]);",
                     "pullup (w_a[0]);",
                     "logic w_initialized = 1'b0;",
                     "assign w_b = w_a, o_data = ~w_a;",
                     "assign w_b = w_a, o_data = (w_a == 8'd0);",
                     "assign o_data = $random;"):
            with self.subTest(body=body):
                code, found = run("  " + body, args=["--existing-rtl", "--top", "m_x_top"])
                self.assertEqual(code, 1)
                self.assertTrue(any(f.startswith("ERROR HIE-02 ") for f in found), found)

    def test_child_logic_is_not_reported(self):
        self.assertEqual(run("  assign o_data = w_a;", args=["--top", "m_x_top"])[1], [])

    def test_single_module(self):
        found = run(files={"m_leaf.sv": LEAF})[1]
        self.assertEqual([f.split()[0] for f in found], ["INFO"])
        found = run(files={"m_leaf.sv": LEAF}, args=["--top", "m_leaf"])[1]
        self.assertEqual([f.split()[0] for f in found], ["ERROR"])

    def test_top_not_written_yet(self):
        found = run(files={"m_leaf.sv": LEAF}, args=["--top", "m_x_top"])[1]
        self.assertEqual([f.split()[0] for f in found], ["INFO"])


if __name__ == "__main__":
    unittest.main()
