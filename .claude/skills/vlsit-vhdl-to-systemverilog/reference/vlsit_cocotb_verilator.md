# Release cocotb bench on the VHDL baseline and the SV candidate

Terms: cocotb (Python co-simulation framework); Verilog Procedural Interface (VPI); General
Purpose Interface (GPI, the cocotb layer over VPI); Quarter Common Intermediate Format (QCIF).

Use this file when the source release has a cocotb (or other Python) test bench and the plan
names it as a required check (V2S-058). Adaptations stay in test bench files and are reported (V2S-059). The test runs the same bench twice: VHDL baseline on
GHDL, SV candidate on Verilator; the results (for example output files, register reads,
interrupt counts) are compared. It complements the per-bit diffsim, it does not replace it: the
bench drives realistic sequences, the diffsim compares every output bit every cycle.

Script: `scripts/vlsit_cocotb_verilator.py` (`doctor`, `vlt`, `build`, `run`). First applied on
SislabH264 2.5.4 (2026-12-18): `claire_qcif`, 5 frames, two generic configurations, bitstreams
byte-identical; GHDL 50 minutes, Verilator 8 minutes per run.

## 1. Environment

| Item | Choice that worked | Why |
|---|---|---|
| Shell (Windows) | MSYS2 UCRT64 login shell (`MSYSTEM=UCRT64 bash -lc`); the script does this | Git Bash breaks the gcc temporary folder and the libstdc++ link |
| Python for cocotb | a virtual environment on the MSYS2 Python (same C runtime as GHDL and Verilator) | the Windows python.org interpreter cannot be loaded by the MSYS2 simulators |
| cocotb version newer than the Python it declares | install with `COCOTB_IGNORE_PYTHON_REQUIRES=1` and record it in the report | cocotb 2.0.1 states 3.13 as maximum; 3.14 worked for the full run |
| Verilator VPI on Windows | compile the cocotb VPI sources (`share/lib/vpi/*.cpp` of the cocotb source distribution, same version) into the executable | cocotb ships no `libcocotbvpi_verilator` on Windows; a DLL cannot leave `vpi_*` unresolved |
| Signal visibility | a `.vlt` file with `public_flat_rw -module "<top>" -var "*"` (`vlt` subcommand) | a `/*verilator public*/` metacomment on `logic a, b, c;` reaches only the last name |
| Clock | generated inside the test top on both sides (`always #5 clk = ~clk;` and a VHDL clock process) | lets the bench run without its own clock coroutine; check what the bench expects (for SislabH264: `H264_VCS_FLOW=1`) |
| GHDL generics | `-gNAME=VALUE` at run time (lowercase g; the `run --generic` option) | GHDL rejects `-G` |
| Verilator parameters | `-GNAME=VALUE` at build time (`build --param`); one executable per configuration | parameters are compiled in |

Disk and time (SislabH264, 192 modules): one Verilator build about 10 minutes and 320 MB of
objects; delete the objects after the build if disk is short (the executable alone runs).

## 2. Build and run

```sh
python scripts/vlsit_cocotb_verilator.py doctor --python <venv python> --cocotb-src <src>/cocotb
python scripts/vlsit_cocotb_verilator.py vlt --top tb_top --out tb_public.vlt
python scripts/vlsit_cocotb_verilator.py build --top tb_top --build build_a \
    --python <venv python> --cocotb-src <src>/cocotb -F filelists/top.f \
    --src tb_public.vlt --src tb_top.sv --vflag=--timescale --vflag=1ns/1ps [--param P=V]
python scripts/vlsit_cocotb_verilator.py run --sim verilator --exe build_a/Vtop.exe \
    --top tb_top --module test_x --run-dir run_vl --python <venv python> \
    --pythonpath <release>/cocotb --filter <test regex> [--env NAME=VALUE]
python scripts/vlsit_cocotb_verilator.py run --sim ghdl --exe <ghdl elaborated exe> \
    --top tb_top_vhdl --module test_x --run-dir run_gh ... [--generic NAME=VALUE]
```

The GHDL executable is elaborated from the baseline library (`vlsit_ghdl_baseline.py build`)
plus the VHDL test top; use the same baseline variant as the top-level diffsim and label the
result with it (V2S-057).

Order: run the shortest bench test (a register smoke test) on both simulators first; it exposes
the sampling and visibility problems in seconds. Then the long tests, in the background.

## 3. Sampling adapter (test bench only)

A bench written for an event simulator often reads outputs in the same `RisingEdge` callback in
which it drives inputs, and expects the value from before the edge. Verilator returns the
value after the edge, so handshakes are missed and the test hangs. Fix it in the SV test top,
never in the RTL (V2S-043):

```systemverilog
// DUT outputs go to w_* nets; the bench sees copies held from the falling edge.
always @(negedge clk) begin
  s_awready <= w_s_awready;
  s_rdata   <= w_s_rdata;
  s_rvalid  <= w_s_rvalid;
  o_irq_tb  <= w_o_irq;
end
```

Copy only the outputs the bench samples (handshake, read data, interrupts). The copy is stable
over the rising edge and equal to the pre-edge value. Record it in the report as a test bench
adaptation.

## 4. Unknown values in reads

GHDL returns `U`/`X` bits through VPI where the SV returns 0 or 1. When a bench converts a read
to an integer it fails on such bits. Inspect which register and bit is unknown before changing
anything: an unreset debug path in the source is a *source* finding. If the value is only
logged, a wrapper test module may read the unknown bits as 0 and log a warning (SislabH264:
five debug registers, `DBG_DF` bits 12..8). Keep every functional read unchanged, and list the
wrapper in the report.

## 5. Errors met and their fixes

| Symptom | Cause | Fix |
|---|---|---|
| `undefined reference to vpi_*` when linking a VPI DLL | Windows DLLs cannot leave symbols open | compile the VPI sources into the executable (`build`) |
| `undefined reference to __imp_vpi_*` | header declares the functions as DLL imports | `-DPLI_DLLISPEC=` |
| bad entry symbol, `-export_dynamic` | Verilator default link flags for ELF | `make ... CFG_LDFLAGS_DYNAMIC=` |
| duplicate or missing C++ constructor symbols | gcc constructor cloning across objects | `-fno-declone-ctor-dtor` |
| `Cannot create temporary file in C:\Windows` | TMP not set in the shell | set TMP/TEMP/TMPDIR to a build subfolder |
| `BADVLTPRAGMA` | a comment line starting with the word "Verilator" | reword the comment |
| executable exits 127, no output | `C:/...` entry in PATH splits at the colon | put library folders in PATH in `/c/...` form |
| `cannot load VPI module` (GHDL) | `libghdlvpi.dll` not in PATH | add `ucrt64/lib` to PATH |
| `No module named <test>` | MSYS path in PYTHONPATH for a Windows-style loader | give PYTHONPATH in `C:/...` form, `;`-separated |
| `contains no child object <sig>` | signal not public | `.vlt` file of section 1 |
| test hangs at the first handshake on Verilator only | post-edge sampling | adapter of section 3 |
| `ValueError` on a register read on GHDL only | `U` bits in the read value | section 4 |
| internal probe signal not found on GHDL | GHDL VPI does not expose that object | use the bench mode that does not probe internals (SislabH264: VCS flow) and report the reduced scope |
