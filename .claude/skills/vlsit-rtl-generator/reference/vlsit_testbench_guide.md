# Simulation testbench guide

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Design Under Test (DUT); Finite-State Machine (FSM). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

<!-- VLSIT_TOC_START -->
**Contents**

- [1. What the testbench is derived from (R-023)](#1-what-the-testbench-is-derived-from-r-023)
- [2. Parts of the testbench](#2-parts-of-the-testbench)
- [2a. Layout](#2a-layout)
- [3. Protocol assertions (R-024, R-025)](#3-protocol-assertions-r-024-r-025)
- [4. How strong is the testbench](#4-how-strong-is-the-testbench)
- [5. When a simulation check or assertion fails (R-026)](#5-when-a-simulation-check-or-assertion-fails-r-026)
- [6. Waveform evidence of the specification plan (R-033, R-088 to R-091)](#6-waveform-evidence-of-the-specification-plan-r-033-r-088-to-r-091)
- [7. Both branches of a design with a clock-domain crossing (R-034, R-092 to R-094)](#7-both-branches-of-a-design-with-a-clock-domain-crossing-r-034-r-092-to-r-094)
- [8. Report](#8-report)
- [9. One design verification specification and one bug report (R-105, R-106)](#9-one-design-verification-specification-and-one-bug-report-r-105-r-106)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-010, R-022 to R-026, R-033 to R-034, R-048 and R-088 to R-098). Read this before planning or authoring the simulation testbench that accompanies RTL delivery.

## 1. What the testbench is derived from (R-023)

The order of authority is:

1. The specification of the design: requirements (REQ-IDs), the cycle-level behavior, the port list, the parameters, the test plan and the assertion list of its verification section.
2. The standard of every protocol on the ports (APB, AXI, TL-UL, ...): the clause that defines a signal rule, a transfer, a response or an error. Take the text from the converted standard of the project (for example the `md_doc` folder of the specification skill), not from memory.
Use only the approved specification and its incorporated clauses during authoring. The specification owner supplies missing port facts. Move to a separate phase for RTL integration or diagnosis.

Why: a test copied from the RTL agrees with the RTL even when the RTL is wrong. Write each check from the specification first, then run it on the RTL.

Every check, expected value and assertion carries the requirement ID or the protocol clause it comes from (in its name or in a comment). When the specification is silent or ambiguous about a behavior, ask the designer (R-005) instead of reading the answer from the RTL.

## 2. Parts of the testbench

| Part | Content |
|---|---|
| Stimulus models | One model per interface, written from the protocol: a requester for a completer port, a device or memory for a host port. They can inject the cases of the test plan: wait states, back pressure, error responses, orphan or wrong responses, back-to-back traffic, reset in the middle of a transfer. |
| Reference model / scoreboard | Expected completion, response and data computed from the specification, not from the RTL. |
| Monitors and protocol assertions | See section 3. |
| Directed tests | One group per requirement or test-plan entry of the specification. |
| Constrained-random test | Random traffic with a seed (`+SEED`) and a length (`+N`), checked by the same scoreboard and assertions. |
| Result | A table of the assertions, a one-line PASS or FAIL, and a non-zero exit status on failure (`$fatal`). |

Build a matrix with primary function, requirement, testcase ID, interacting functions, interaction check ID and execution evidence. Select at least ten distinct integrated scenarios, prioritizing high-risk interactions and new observations. A configuration, transfer, backpressure and completion sequence is useful when the specification defines how each step changes the next and the test checks that effect. Add focused cases where a distinct result or easier fault isolation warrants one.

Place this header at the top of each testcase source in the language's comment syntax:

| Header field | Required content |
|---|---|
| Test ID, priority and objective | Scenario, target defect and risk rationale |
| Specification trace and setup | Revision, requirement IDs, configuration, initial state |
| Software or transaction sequence | Ordered initialization, operations, completion and recovery as applicable |
| Verification method | Monitors, independent oracle, observable interaction and expected result |
| Check inventory | At least five check IDs with specification references, triggers, expectations, checker IDs, deadlines and failure conditions |
| Replay and evidence | Exact command, seed, run result and waveform references |

Reuse a small harness with shared drivers, monitors and expectations derived from the specification. Keep each scenario independently runnable with a clean initial state, bounded waits and per-check outcomes.

Before finalizing the plan, ask whether code coverage is wanted and which supported metric to measure (R-047). A line/statement example counts whether a specified function's RTL statements execute; a branch example counts both outcomes of a decision; a toggle example counts signal transitions; an FSM metric counts states or transitions. The installed simulator determines which metrics are available. Do not compare percentages from different metrics.

## 2a. Layout

Keep the testbench and the assertions in their own folder beside the design files, for example `verification/` next to `rtl/`, never in the design file set or in `filelist.f` (R-010, R-022). The rule check of the skill (`vlsit_rtl_check.py`) and the lint run on the design folder only, because the design rules do not apply to verification code. A Makefile that runs the rule check, the lint and the simulation, and a folder for their logs and reports (for example `sanity/`), make the run repeatable.

The folder also holds the evidence folder `waveforms_sim` (section 7) and the logs of both simulation branches of a crossing (section 8); for example `verification/waveforms_sim/` and `verification/logs/`.

## 3. Protocol assertions (R-024, R-025)

Write at least 20 assertions on the rules of each standard protocol the design has on a port, plus the assertions that relate two interfaces when the design converts between them (completion reflects response, illegal request gives no downstream request, a legal request becomes the matching downstream request). Typical groups:

- **Phases and handshakes:** a signal that is only legal with another one, a phase that lasts one cycle, a request that holds until it is accepted, a completion that lasts one cycle.
- **Stability:** address, control and data unchanged while a transfer is stalled.
- **Validity:** signals not X when the protocol says they must be valid, at the moment the protocol says so.
- **Encoding:** legal opcodes, sizes, masks, alignment, parameter fields, response codes.
- **Responses:** a response needs a request, has the opcode, size and identifier that the request calls for, and the error and data rules of the standard.
- **Reset:** the outputs the specification fixes while the reset is asserted.
- **Bounded progress:** a transfer ends within a limit that the testbench models guarantee (no hang).

Rules for the assertions:

- Name each one with the standard and the clause (for example `APB-04 ... (IHI0024D 3.1, 4.1)`) or with the requirement ID.
- Count how many times the antecedent was true (hits) and how many times the consequent failed (fails), and print the table at the end.
- The run fails when an enabled assertion fails or a required assertion has no hit. Plan which scenarios exercise each applicable protocol assertion and record scenario-inapplicable assertions with reasons. Keep every required assertion in the plan until the stimulus exercises it.
- A rule that binds the other side (the requester or the device) checks that the testbench stimulus is legal. When a test breaks such a rule on purpose (for example an orphan response, or a read driven with a non-zero strobe), mask exactly that assertion for exactly that cycle with an input of the assertion module, and say so in its header.
- Sample at the active clock edge before the flip-flops update, like a concurrent assertion. If the simulator has no concurrent assertions, write them as clocked checks:

```systemverilog
task chk;
  input integer id;
  input ante;     // antecedent: the assertion is active
  input cons;     // consequent: what must hold
  begin
    if (ante === 1'b1) begin
      hit[id] = hit[id] + 1;
      if (cons !== 1'b1) begin
        bad[id] = bad[id] + 1;
        $display("ASSERT FAIL @%0t: %0s", $time, nm[id]);
      end
    end
  end
endtask
```

## 4. How strong is the testbench

Pair each testcase baseline with a plausible injected fault or qualified known-bad observation under R-096. Record the expected detecting check before the negative run, then record the actual mismatch, run IDs and verdict. Keep survived or invalid injections visible. Save a distinct scoped simulator waveform per testcase.

Keep a review ledger with testcase ID, source hash, run ID, waveform path and hash, checker outcomes, fault result, reviewer, date, findings and disposition. The engineer opens the waveform and compares each relevant checkpoint to the specification. Keep human review pending until performed. Preserve originals and open an integrity incident under R-098 if evidence shows false PASS, fabrication, or that an ineffective testcase was presented as effective.

## 5. When a simulation check or assertion fails (R-026)

Do not change the RTL or the test just to make the failure disappear. First decide where the fault is:

1. Read the clause of the specification or standard that the failing check comes from.
2. Read the RTL that drives the signals involved.
3. Read the test: the stimulus, the expected value, the assertion and its masks.
4. Trace the cycles around the failure.

When the cause is clear from this (for example the RTL breaks a named requirement, or the test breaks a named clause), fix it, say what you changed and why, and repeat the run. When the cause is **not** clear, stop and give the user the analysis below, then wait for the decision (R-026):

| Item | Content |
|---|---|
| Failure | Test and check or assertion name, simulation time, seed, the signal values and the cycle trace around it. |
| Specification says | The requirement ID or protocol clause, quoted, with the file and section. |
| RTL does | The file and lines that produce the observed behavior, and what they do in these cycles. |
| Test does | The stimulus, the expected value and the assertion, with the file and lines, and how the expected value was derived. |
| Candidates | A. the RTL is wrong, B. the test is wrong, C. the specification is silent or contradictory: the evidence for and against each one. |
| Impact | What each candidate means for the design and for the other tests. |
| Options | What the designer can decide (fix the RTL, fix the test, clarify the specification), with the change each one needs. A recommendation may be given and is marked as such. |

The designer decides; then make exactly that change. Write the analysis as a bug in the unified bug report of section 9 (R-106): the table above maps onto its Symptom, Expected, Root-cause analysis, Evidence, Classification and Proposed action rows, and the designer's decision goes into `Engineer Confirmation` with the name, the date and the resolution.

## 6. Waveform evidence of the specification plan (R-033, R-088 to R-091)

The specification lists its key waveforms in the plan of section 10.3 (WF-001, WF-002, ...), each with a figure and a WaveJSON source. The testbench reproduces the same scenarios, and the waveforms that the simulation produces are kept in one folder so that the designer can put the simulated and the specified waveform side by side.

1. **Scenario per waveform.** For each row of the plan write a directed test (or a window of a directed test) that makes the scenario of the row, with the stimulus of the specification, not read from the RTL. Name the test with the waveform ID.
2. **Dump.** Dump the signals of the figure (the ports named in the figure, and, for the evidence only, internal signals that the figure shows, taken by hierarchical name) to a VCD file whose stem is the stem of the specification figure: figure `waveforms/apbcdc_wf001_write_no_wait.svg` gives `waveforms_sim/apbcdc_wf001_write_no_wait.vcd`. Use one dump per scenario (`$dumpfile` set by the test, or one run per scenario) so that the file holds only that scenario.
3. **Render.** Convert the window of the figure to WaveJSON and to SVG with the same stem (`.json`, `.svg`), for example with the skill `vlsit-wavedrom-waveform` (VCD window to WaveJSON) and `vlsit_waveform_svg.py` of the skill `vlsit-asic-ip-microspec`. Use the same clock rows, the same signal names and the same slot grid as the specification figure, so the rows line up.
4. **Index.** Write `waveforms_sim/waveform_compare.md` with one row per plan waveform:

| Waveform ID | Specification figure | Simulated waveform | Result | Note |
|---|---|---|---|---|
| WF-001 | waveforms/apbcdc_wf001_write_no_wait.svg | waveforms_sim/apbcdc_wf001_write_no_wait.svg | MATCH | Same edges and values |
| WF-004 | waveforms/apbcdc_wf004_read_error.svg | waveforms_sim/apbcdc_wf004_read_error.svg | DIFFERENT | PSLVERR rises one cycle later than the figure; analysis under R-026, decision of the designer: figure to be corrected |

   The result is MATCH (the cycles, the edges and the values agree with the figure), DIFFERENT (with the reason and the decision) or NOT-SIMULATED (with the reason). A waveform of the specification that the designer declined in the plan is not listed.
5. **Check.** `vlsit_sim_evidence.py check <spec.md> waveforms_sim` prints one ERROR for each plan waveform without dump, WaveJSON or index row, and one WARN for each port signal of the specification figure that the simulated waveform lacks. A DIFFERENT row is a finding for section 5 of this guide: the cause is the RTL, the test or the specification, and only the designer decides.

The waveforms of the specification may themselves come from a prototype; the evidence of the delivered RTL replaces that statement only when the comparison says MATCH.

## 7. Both branches of a design with a clock-domain crossing (R-034, R-092 to R-094)

A design with a crossing has a synchronizer wrapper that holds two branches (rules R-027, R-086 to R-089): the branch with `VLSIT_SYNTHESIS` instantiates the library cells and is the netlist that is built; the other branch is a simulation model of the same chain with a random extra latency of a few cycles (the metastability model), controlled by plusargs for the seed and for enabling the model. The testbench shall pass in both and use the branch labels required by R-093.

1. **Detect.** `vlsit_sim_evidence.py plan <spec.md>` says whether section 7.2 of the specification lists crossings. A synchronizer wrapper in the RTL also makes the rule apply.
2. **Synthesis branch.** Compile the design, the wrapper, the cell models and the testbench with the flow macro defined (for example `iverilog -DVLSIT_SYNTHESIS`, or `+define+VLSIT_SYNTHESIS`). The latency is deterministic; this run is the one whose waveforms are compared with the specification (section 6 of this guide).
3. **Simulation branch.** Compile without the macro and run the same testbench with at least three seeds (the plusargs named in the specification, for example `+AFIFO_MSYNC_SEED=<n>`), the model enabled. The latency changes from run to run, so a check that depends on a fixed latency shall accept the range that the specification states (for example the latency bound of a requirement), not one value.
4. **Log line.** The testbench prints at the start of every run the line that tells the branch, for example:

```systemverilog
initial begin
`ifdef VLSIT_SYNTHESIS
  $display("SIM-BRANCH: synthesis");
`else
  if (!$value$plusargs("AFIFO_MSYNC_SEED=%d", seed)) seed = 1;
  $display("SIM-BRANCH: metastable seed=%0d", seed);
`endif
end
```

   and, as before (R-025), the last line `assertion failures: 0, assertions never exercised: 0`. Keep each log in the logs folder under a name that carries the branch and the seed.
5. **Check.** `vlsit_sim_evidence.py cdc <logs folder>` fails when there is no log of the synthesis branch, when fewer than three different seeds pass in the simulation branch, or when a log lacks the pass line. `vlsit_sim_evidence.py check <spec.md> waveforms_sim --logs <logs folder>` does both checks.
6. **Missing model.** If the wrapper has no simulation branch with random latency, do not skip the branch: report it as a gap and ask the designer (R-005) whether the wrapper shall get the model.
7. **Metastable-run waveforms.** The evidence folder of section 6 holds the synthesis-branch waveforms. A dump of a metastable run is welcome as a second set (for example with the suffix `_seed3`) but is not compared with the figure, because the latency differs by design.

## 8. Report

State which standards and which requirements the testbench was derived from, the number of assertions and the table of their hits, the functional traceability matrix, distinct integrated scenario count, per-check results, fault qualification and engineer review status, the seeds, the result of `vlsit_sim_evidence.py` for the waveform evidence and, for a crossing, the runs of both branches, the number of injected bugs caught, every failure with its bug ID and the engineer decision from `bug_report/vlsit_<ip>_rtl_generation.md`, the results of `vlsit_dv_spec_check.py` and `vlsit_bug_report.py`, and what was not verified. When code coverage is requested, report its status, selected metric, measured baseline and final covered/coverable counts, target, DUT scope and exclusions, simulator/version, uncovered points, and whether the target was met. Use `not_requested`, `not_supported`, `baseline_only`, `target_met`, or `target_unmet` where applicable; distinguish code coverage from functional/requirement coverage and mutation score.

## 9. One design verification specification and one bug report (R-105, R-106)

The testbench is described in one file, `<verification folder>/dv_spec.md`, from `templates/vlsit_dv_spec.md.tpl`. A small testbench fills every section and writes "Not applicable" with the reason where a section does not fit (for example a single environment option, no reference model beyond the scoreboard). The sections that matter most for reuse and fast bug detection:

| Section | What it must say for this testbench |
|---|---|
| 1.5, 4.6 DUT boundary and interfaces | Top module and parameters; every port group with its signals, widths, directions, clock and reset, and the stimulus model, monitor and assertion module on it |
| 4.1 Diagrams | The environment and the testbench structure as draw.io with SVG exports, real module names, labelled connections, active and passive blocks, legend |
| 4.7 Build flow | The testbench filelist inside the verification folder, paths relative to it, one Makefile or script target per configuration, no scratch or personal path |
| 7, 7.8 Testcases | The header of section 2, the shared tasks a test calls, `+SEED` printed and replayable, every expected value checked during the run |
| 8.8 Assertions and checkers | One bind-able assertion module per protocol (section 3), the hit table, and the R-025 rule that an unexercised required assertion fails the run |
| 8.9 Scoreboard | What it compares, the matching rule and the end-of-test check that nothing is left unmatched |
| 6.3 Coverage | The metric agreed under R-047, its target, the merge over configurations and the waiver policy |
| 6.4 Regression | The test list, seeds and the RTL, `VLSIT_SYNTHESIS` and metastability branches of section 7 |
| 2.6 Traceability | Requirement to testcase to check ID to result, from the functional matrix of section 2 |

Every defect goes to `bug_report/vlsit_<ip>_rtl_generation.md` below the IP root ([vlsit_bug_report_standard.md](vlsit_bug_report_standard.md)): one table per bug and an index row. The AI writes `Pending` in `Engineer Confirmation`; the designer chooses `Fix RTL`, `Update document`, `Waive` or `Need more info` and fills Engineer, Date and Resolution. Check both files:

```powershell
<python> "<skill folder>/scripts/vlsit_dv_spec_check.py" <verification folder>/dv_spec.md --issue as-built
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_rtl_generation.md
```
