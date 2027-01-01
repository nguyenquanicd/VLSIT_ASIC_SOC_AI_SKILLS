"""Capability checker cases, including simulated bus readback."""

import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from vlsit_capability_check import check_observations, contract


DOC = {
    "registers": [
        {"name": "dma_version", "offset": 0},
        {"name": "dma_cap", "offset": "0x4", "fields": [
            {"name": "fifo_depth", "bits": "[7:0]", "type": "ro", "reset": "0x10"},
            {"name": "reserved", "bits": "[31:8]", "type": "ro", "reset": 0},
        ]},
    ],
    "capabilities": {"mode": "local", "parameters": {
        "PARA_FIFO_DEPTH": {"field": "dma_cap.fifo_depth", "unit": "entries", "default": 16, "options": [16, 32]},
        "PARA_PRIVATE": {"internal_reason": "No driver-visible impact."},
    }},
}


def result(depth, before, written, after):
    return {"id": f"depth-{depth}", "parameters": {"PARA_FIFO_DEPTH": depth}, "registers": {
        "0x4": {"before": before, "write": written, "write_result": "ignored", "after": after},
    }}


class CapabilityTests(unittest.TestCase):
    def test_contract_requires_read_only_and_complete_mapping(self):
        contract(DOC, ["PARA_FIFO_DEPTH", "PARA_PRIVATE"])
        writable = copy.deepcopy(DOC)
        writable["registers"][1]["fields"][0]["type"] = "rw"
        with self.assertRaisesRegex(ValueError, "fields must be RO"):
            contract(writable)
        with self.assertRaisesRegex(ValueError, "missing.*PARA_MISSING"):
            contract(DOC, ["PARA_FIFO_DEPTH", "PARA_PRIVATE", "PARA_MISSING"])

    def test_default_override_and_stale_default(self):
        default = result(16, 16, 0xEF, 16)
        check_observations(DOC, {"runs": [default, result(32, 32, 0xDF, 32)]})
        with self.assertRaisesRegex(ValueError, r"missing capability readback for \[32\]"):
            check_observations(DOC, {"runs": [default]})
        with self.assertRaisesRegex(ValueError, "read 0x10; expected 0x20"):
            check_observations(DOC, {"runs": [default, result(32, 16, 0xDF, 16)]})
        with self.assertRaisesRegex(ValueError, "after: read 0xDF"):
            check_observations(DOC, {"runs": [default, result(32, 32, 0xDF, 0xDF)]})

    @unittest.skipUnless(os.environ.get("CAPABILITY_VERILATOR") or
                         (os.environ.get("CAPABILITY_IVERILOG") and os.environ.get("CAPABILITY_VVP")),
                         "set CAPABILITY_VERILATOR or CAPABILITY_IVERILOG and CAPABILITY_VVP")
    def test_real_bus_readback_detects_hard_coded_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "tb.sv"
            source.write_text(APB_FIXTURE, encoding="utf-8")
            observed = []
            for depth, broken in ((16, 0), (32, 0), (32, 1)):
                verilator = os.environ.get("CAPABILITY_VERILATOR")
                if verilator:
                    build = root / f"obj_{depth}_{broken}"
                    compile_cmd = [verilator, "--binary", "--timing", "--top-module", "tb", "-j", "2",
                                   "--Mdir", str(build), f"-GDEPTH={depth}", f"-GBROKEN={broken}", str(source)]
                    run_cmd = [str(build / "Vtb")]
                else:
                    image = root / "tb.vvp"
                    compile_cmd = [os.environ["CAPABILITY_IVERILOG"], "-g2012", "-s", "tb",
                                   f"-Ptb.DEPTH={depth}", f"-Ptb.BROKEN={broken}", "-o", str(image), str(source)]
                    run_cmd = [os.environ["CAPABILITY_VVP"], str(image)]
                compiled = subprocess.run(compile_cmd, cwd=root, capture_output=True, text=True, timeout=120)
                self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
                run = subprocess.run(run_cmd, cwd=root, check=True,
                                     capture_output=True, text=True, timeout=30)
                line = next(line for line in run.stdout.splitlines() if line.startswith("CAP "))
                observed.append(result(depth, *(int(value, 16) for value in line.split()[1:])))
            check_observations(DOC, {"runs": observed[:2]})
            with self.assertRaisesRegex(ValueError, "read 0x10; expected 0x20"):
                check_observations(DOC, {"runs": [observed[0], observed[2]]})


APB_FIXTURE = """\
module capability_fixture #(parameter integer DEPTH = 16, BROKEN = 0)
  (input wire psel, penable, pwrite, input wire [7:0] paddr,
   input wire [31:0] pwdata, output wire [31:0] prdata, output wire pready);
  localparam [31:0] CAPABILITY = (BROKEN != 0) ? 16 : DEPTH;
  assign pready = psel && penable;
  assign prdata = (pready && !pwrite && paddr == 8'h04) ? CAPABILITY : 32'h0;
endmodule

module tb #(parameter integer DEPTH = 16, BROKEN = 0);
  logic psel = 0, penable = 0, pwrite = 0;
  logic [7:0] paddr = 0;
  logic [31:0] pwdata = 0;
  wire [31:0] prdata;
  wire pready;
  logic [31:0] first_read, final_read, probe;
  capability_fixture #(.DEPTH(DEPTH), .BROKEN(BROKEN)) dut
    (.psel(psel), .penable(penable), .pwrite(pwrite), .paddr(paddr),
     .pwdata(pwdata), .prdata(prdata), .pready(pready));
  task automatic access_word(input logic writing, input logic [31:0] value,
                             output logic [31:0] readback);
    psel = 1; penable = 0; pwrite = writing; paddr = 8'h04; pwdata = value;
    #2; penable = 1; #2;
    if (!pready) $fatal(1, "no APB completion");
    readback = prdata;
    psel = 0; penable = 0; #2;
  endtask
  logic [31:0] ignored;
  initial begin
    probe = DEPTH ^ 32'hFF;
    access_word(0, 0, first_read);
    access_word(1, probe, ignored);
    access_word(0, 0, final_read);
    $display("CAP %08x %08x %08x", first_read, probe, final_read);
    $finish;
  end
endmodule
"""


if __name__ == "__main__":
    unittest.main()
