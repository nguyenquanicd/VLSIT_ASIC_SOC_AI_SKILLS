# Differential simulation practice

Supporting reference for V2S-050 and V2S-056..058. It ranks below `rule.md`. The scripts are indexed in [../scripts/README.md](../scripts/README.md).

## Order of work

1. **Baseline library first.** Build the GHDL library with `vlsit_ghdl_baseline.py build`. Run `vlsit_ghdl_baseline.py scan` once at planning time and list every clock copy in `conversion_plan.md`. A plain copy (`x_clk <= clk`) races in VHDL simulation (see [vlsit_vhdl_semantics.md](vlsit_vhdl_semantics.md)). If one feeds registers that exchange data with registers on the source clock, plan a second "hardware-semantics" library built with `--alias-clocks`, and keep the unmodified library. Every substitution needs a reason; both are recorded in `baseline_manifest.json` (V2S-057).
2. **Unit diffsim per module** as soon as it is converted: one or more JSON specs per module and generic configuration, run with `vlsit_diffsim.py`. Keep specs in a project generator script (for example `verification/diffsim/make_specs.py`) so that the whole set can be regenerated.
3. **Rule check per subsystem.** Run the VLSIT rule checker on the whole `rtl/` tree after each subsystem, not only at the end. Fix ERRORs before the next subsystem, then rerun the subsystem's diffsims.
4. **Top-level diffsim early.** Build the wrapper diffsim as soon as two subsystems that exchange data are converted (V2S-056). Unit diffsims cannot see inter-module timing effects such as clock-copy races or reset synchronizer delays.
5. **Regression** with `vlsit_regress.py` (parallel jobs, scratch files deleted after each spec, grouped markdown table). Rerun the whole set after any shared-file change (packages, memory wrappers, reset controller).
6. **Deliverable check** with `vlsit_deliverable_check.py` before Gate 2.

## Spec patterns

| Need | Spec keys |
|---|---|
| Constant configuration inputs | `change_at_reset: true` (value changes only while reset is asserted) |
| Bursty handshakes | `hold: 0.7` keeps the previous value with that probability; `p1` biases 1 bits |
| Legal value set only | `choices` (with `elem_w` for packed arrays) |
| Output valid only with a strobe | `qual: <strobe>` on the data output |
| VHDL array or record port | `vhdl_parts` (element expressions, MSB first) |
| Inputs present only in SV (DFT, ties) | `sv_ties` |
| Register programming, protocol drivers | `vhdl_signals`/`vhdl_glue` and `sv_signals`/`sv_glue` with the same sequencer in both languages |
| Time-zero sample | `settle_cycles: 1` (state it in the report) |
| Evidence that the design worked | `activity` criteria; unmet gives NOT_RUN (V2S-056) |
| Earliest internal difference | `probe` window: writes `probe_diff.txt` |

### Register-programming glue for a top-level run

A top-level random run of a processor-programmed IP does nothing useful: the engine never starts, and 0 mismatches proves little. Drive the configuration interface with a small sequencer written twice, once as VHDL glue and once as SV glue, from the same table of (address, data) writes. Then let random traffic drive the memory-side handshakes. Rules learned on SislabH264:

- Reset the sequencer with the same synchronized reset that the design uses. If the design passes its reset through a synchronizer, writes issued during the synchronizer delay are lost and the engine never starts.
- Start the glue reset synchronizer at its inactive value, so that the first active reset cycle is an edge in both simulators.
- Define `activity` criteria for each run: interrupt rises, write-valid and read-valid cycles on every manager port. The status is NOT_RUN unless they are met.
- Wrong combinations of generics can stall both models identically, which looks like a PASS. Keep the source configuration asserts active (`config_assert_check`, on by default when assertions are disabled) and use `activity` to catch silent stalls.

### Tracing a mismatch

1. Read the first MISMATCH line: cycle and port.
2. Add a `probe` window of about 50 cycles before that cycle. List the signals that feed the port, from the output register back to its enables and FSM state. Use VHDL wave paths `/tb_diff/dut/u_x/sig` and SV hierarchical names `dut.u_x.w_sig`; give `enum_map` for VHDL enumerations.
3. Read `probe_diff.txt` and move the probe one level upstream until the first differing signal is a register whose inputs agree. That register is the defect location. If its inputs agree and only the capture time differs, suspect a VHDL delta effect.
4. `vlsit_vcd_trace.py sample <vcd> k0 k1 --changes --filter REGEX` prints only the changes in a window, for a quick look without a probe table.

## Parallel conversion with forks

A large design is converted fastest with one fork session per subsystem. Give each fork a brief with:

- the scope (VHDL files, entity list) and the subsystems it may not touch;
- the naming decisions already approved (prefixes, `LPARA_` placement, DFT ports, header author), and the shared files it must reuse unchanged (packages, memory wrappers, `rtl/misc`);
- its own output names: `logs/manifest_<subsystem>.json`, `verification/diffsim/specs_<subsystem>.py`, `logs/rtl_check_<subsystem>.log`, and its own regression summary file. Never a shared `summary.log`, because results of parallel forks overwrite each other;
- its definition of done: rule check 0 ERROR on its files, every module with a PASS diffsim or a stated parent coverage, and manifest entries with review item IDs.

The parent merges the manifests, reruns the full regression and the rule check on the whole tree, and owns the top level.

## Lint acceptance

Verilator `-Wall` on the whole design, in every supported bus or generic mode. Classify each warning:

| Class | Warnings | Acceptance |
|---|---|---|
| Must be zero | WIDTH*, LATCH, COMBDLY, MULTIDRIVEN, UNOPTFLAT on real loops, IMPLICIT, CASEINCOMPLETE without default, BLKSEQ | fix or redesign with approval |
| Allowed when traced to the source | UNUSEDSIGNAL, UNUSEDPARAM, PINCONNECTEMPTY (open outputs as in the source) | list counts in the report |
| Review | SYNCASYNCNET, CDC-like warnings, UNDRIVEN | one review item each, with source evidence |

Save the exact command, the file list and the log in `logs/`.

## Disk use

A full regression writes stimuli, VHDL traces and one Verilator build per spec: several gigabytes. `vlsit_regress.py` deletes them after each spec unless `--keep` is given. Keep `result.txt`, the logs and the generated testbenches, which reproduce a run from its spec and seed.
