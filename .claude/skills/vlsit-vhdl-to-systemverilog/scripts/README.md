# Scripts index

Python 3, standard library only (exception: `vlsit_analyze_excel.py` needs `openpyxl`, an approved optional package listed in `vlsit_approved_packages.txt`). Before running a helper, locate Python with `vlsit_find_python.ps1` (Windows) or `vlsit_find_python.sh` (Linux/macOS); use its printed path. If absent, ask before installation.

Register every script here (rule V2S-091). Scripts must obey `rule.md` (V2S-092).

| Script | Purpose | Status |
|---|---|---|
| `vlsit_find_python.ps1`, `vlsit_find_python.sh` | Locate working Python 3 on Windows or Linux/macOS and print its executable path. | Available; not re-tested in this review |
| `vlsit_create_rule_matrix.py` | Create an unassessed evidence matrix (`rule_compliance.json`) from `reference/VLSIT_RTL_Design_Rule.md` and record its SHA-256. A document inventory, not a compliance checker. | Tested: 159 NOT_RUN entries created from the bundled rule, SHA-256 recorded |
| `vlsit_analyze_excel.py` | Read-only analyzer for .xlsx/.xlsm/.xltx/.xltm/.xls/.xlsb/.csv: sheet summary, `--range`, `--search`, `--cells` dump, JSON output (V2S-097). Needs `openpyxl`. Maintained in this skill folder; keep the Codex and Claude copies synchronized. | Tested: openpyxl 3.x installed; workbook summary of a representative workbook (13 sheets) OK |
| `vlsit_ghdl_baseline.py` | `scan`: list clock copies (`x_clk <= clk`) that race in VHDL simulation; `build`: analyze the GHDL baseline library, optional `--subst` files with reasons and `--alias-clocks`, and write `baseline_manifest.json` (V2S-057). | Tested on SislabH264 2.5.4 (198 files): scan found the 9 known copies and 1 inverted clock; aliased build equal to the hand-made variant |
| `vlsit_vhdl_range_scan.py` | `scan`: list range-constrained integer signals driven by concurrent assignments (delta-cycle bound-failure candidates, HIGH when arithmetic); `unrange`: write a copy of one file with those ranges removed and print both SHA-256 for the baseline manifest. | Tested on SislabH264 2.5.4 (199 files): 6 candidates, 3 HIGH, including `scratch_read_index` that stopped GHDL; `unrange` copy differs in that one line only and was the S1 baseline; unknown signal returns 1 |
| `vlsit_cocotb_verilator.py` | Release cocotb bench on Verilator and GHDL: `doctor` (tools), `vlt` (public signals), `build` (Verilator executable with the cocotb VPI linked in on Windows, `-G` parameters), `run` (environment, GHDL `-g` generics, `RESULT tests/failures/errors` from results.xml). Writes the exact `build.sh`/`run.sh` it executes. | Tested on Windows/MSYS2 UCRT64, cocotb 2.0.1: SislabH264 wrapper build PASS (10 min), smoke test PASS on Verilator and GHDL; `vlt` output equal to the hand-written file. Linux branch untested |
| `vlsit_diffsim.py` | GHDL vs Verilator differential simulation from a JSON spec: random stimuli, glue logic, qualified outputs, settle cycles, configuration-assert check, activity criteria (NOT_RUN when unmet), internal probe window with earliest-difference report. | Tested: SislabH264 unit spec PASS, activity NOT_RUN path, top-level wrapper (100,000 cycles, script-built aliased baseline) PASS with activity met |
| `vlsit_regress.py` | Run all specs of a folder in parallel, delete scratch files, write a sorted summary and a grouped markdown table. | Tested: SislabH264 TQ group, 16 specs PASS, grouped table, scratch cleanup (1.9 MB left) |
| `vlsit_vcd_trace.py` | `sample`: per-cycle VCD values or changes in a window; `diff`: earliest difference between a GHDL VCD and the SV probe table. | Tested through the `probe` key of the wrapper diffsim: 401-cycle window equal, injected difference found at the right cycle; `sample --changes` checked |
| `vlsit_sv_instance.py` | Generate an aligned named instance from a child header and a connection table or rename rules; fails on unmapped inputs and unknown names. | Tested on `m_h264_trace` (map, rules, parameter, error paths) |
| `vlsit_sv_port_align.py` | Align ANSI port declarations to the FIL-05 column layout; `--check` reports only. | Tested: `--check` on 192 SislabH264 files, 0 misaligned |
| `vlsit_rule_evidence.py` | Fill `rule_compliance.json` from the rule checker report, its coverage list and Verilator lint logs; NOT_RUN entries get a reason. | Tested on SislabH264: 71 PASS, 0 FAIL, 123 NOT_RUN with reasons |
| `vlsit_deliverable_check.py` | Gate 2 completeness check (V2S-053): deliverables, placeholders, manifest coverage, headers, diffsim coverage, rule matrix, file lists, review IDs, glossary. Read-only. | Tested on SislabH264: found the missing file lists, report, unassessed matrix and 8 review items without ID |

The cocotb tools need a cocotb virtual environment and, on Windows, the cocotb source distribution of the same version (`reference/vlsit_cocotb_verilator.md`). Diffsim tools: GHDL and Verilator, found through `VLSIT_GHDL` / `VLSIT_VERILATOR` or `PATH`; on Windows an MSYS2 UCRT64 installation (`VLSIT_MSYS2`) is used for the Verilator build. Without them the scripts print NOT_RUN (V2S-051).

## Adding a script

Create it when a deterministic step recurs (V2S-090), for example a VHDL design-unit inventory or a source-hash manifest. Include a header docstring, English messages, no overwriting of inputs, and no writes outside approved paths. Test on a real input, then add a row above.
