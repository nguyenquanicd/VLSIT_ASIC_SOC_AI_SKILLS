# Design verification specification writing guide

<!-- VLSIT_TOC_START -->
**Contents**

- [1. Who reads it and what they must be able to do](#1-who-reads-it-and-what-they-must-be-able-to-do)
- [2. Two issues of one document](#2-two-issues-of-one-document)
- [3. The evidence rule (R-290)](#3-the-evidence-rule-r-290)
- [4. Section by section](#4-section-by-section)
- [5. Checklist for the human approver](#5-checklist-for-the-human-approver)
- [6. Check with the script](#6-check-with-the-script)
<!-- VLSIT_TOC_END -->

Read this file at step 5b and again at step 8b. It explains how to write each section of
`sim/docs/00_plan/dv_spec.md` from `templates/vlsit_dv_spec.md.tpl` so that a human verification
engineer can review and approve it. Rules R-248, R-249, R-287 and R-290 to R-305 are the authority.
It is the one narrative document of the environment (R-297); defects are written in the separate
bug report `bug_report/vlsit_<ip>_verification.md` (R-310 to R-312) and referred to here by bug ID.
A complete as-built example is [examples/vlsit_can_fd_dv_spec_example.md](examples/vlsit_can_fd_dv_spec_example.md)
(CAN FD controller, version 0.1 of 2026-12-04); the section numbers of the example are given in
brackets below.

## 1. Who reads it and what they must be able to do

The reader is a verification engineer who has not seen the code. After reading the document they
must be able to:

1. say what is verified, at which level, by which oracle, and what is not verified;
2. understand every environment component without opening its source;
3. write a new test that follows the rules, and review a test someone else wrote;
4. judge whether a passing test means a correct DUT, and where it does not;
5. reproduce every number in the document.

Every section serves one of these five needs. A section that serves none is cut.

## 2. Two issues of one document

| Issue | When | Sections filled | Gate |
|---|---|---|---|
| Design | After the plan (G0), before any environment code | 1 to 8, 13, 14; 9 lists the planned tests; 10 to 12 say "Not run: design issue" | G1 |
| As-built | After each regression that changes the picture | All sections; 9 to 13 from the run records | Engineering review (R-295) |

Each issue increments the version and keeps the previous issue in version control. The status line
always says the document is a draft for engineering review and not a sign-off; sign-off is recorded
in `signoff.md` (R-270).

## 3. The evidence rule (R-290)

These rules apply to every section; they are what makes the document reviewable.

- **Every number has a source.** Cite the file as `path:line` (or `path` for a whole file) relative
  to the IP root, and the date it was read. A count says how it was counted ("62 build entries:
  66 lines, 4 of them comments").
- **Say what you do not know.** Where no file shows a fact, write "unknown", "not measured" or "not
  implemented". Never fill a cell with a plausible value.
- **No result by hand.** Results come from run records (receipts, summaries, logs). A planned
  criterion is labelled as planned, never written so that it reads like a result.
- **Write what the code does, not what it should do.** A component is described from its source;
  where the source and the specification disagree, the disagreement goes to section 12.1.
- **Do not change the design or the tests to write the document.** Say so in "How to read this
  document".
- **Plain technical English, short sentences, one fact per bullet.** Tables for anything with more
  than three parallel items. Expand every abbreviation in section 1.4.

## 4. Section by section

### Document control and "How to read this document" [example: header]

- The control table names the document, the IP and top module, the version, the issue, the date,
  the status, the author, the companion documents and the editable source of every figure.
- "How to read this document" is one paragraph: the evidence rule of section 3 as it applies here,
  the path convention, a map of the sections, and the statement that nothing was changed.

### 1. Introduction [example: 1]

- **1.1 Purpose:** what the reader can review with this document (section 1 of this guide).
- **1.2 Scope:** in scope as bullets that name the RTL filelist and top, the build options, the
  verification assets and the date range of the results; out of scope as bullets, each with the
  reason and the section where the gap is recorded. "Not done" items belong here, not hidden.
- **1.3 References:** a key per document, with its revision and the sections used. Later text cites
  the key ("HDS 15.5", "ISO 7.3.2").
- **1.4 Abbreviations:** every abbreviation and ID prefix used in the document (REQ-, TEST-, DEC-).
- **1.5 DUT boundary (R-298):** the top module and the parameter values of each configuration, the
  submodules that are part of the DUT, the blocks the environment replaces with models, and the
  clocks and resets at the boundary with their release order.
- **1.6 Superseded documents (R-297):** when the IP already has verification documents written
  separately (a test plan narrative, result notes, a coverage plan, defect sections in a results
  file), fold their content into this document and list each file with the section that replaces
  it. Write "None" when there is none. Do not keep two current narratives of one environment.

### 2. Verification strategy [example: 2]

- **2.1 Goals:** numbered, each one checkable and naming the kind of oracle that judges it. A goal
  such as "verify the IP thoroughly" is not checkable and is rejected.
- **2.2 Levels:** one row per level (models, oracle qualification, unit, block, system, formal) with
  its scope, location, tool and oracle. A level that does not exist is not listed; it goes to 1.2.
- **2.3 Principles:** the few rules that make the results trustworthy: independent oracles, tools
  judge, fail-before/pass-after, evidence kept, time and resource budget. Each says how it is
  enforced, not only that it is intended.
- **2.4 Method allocation:** rows are the feature groups of the specification; columns are the
  levels and checkers; the last column is the status (Planned, Measured, Runs and fails, Not
  measured, Not implemented). The reviewer reads this table first to find untested features.
- **2.5 Goals that drive the environment:** interfaces, model, reuse, configurations, test count,
  tools, schedule and skills. Ask the user for any value the project does not state.

### 3. Environment options and the user's choice [R-249]

At least two options, each with a block diagram, methodology, reuse and how a new test is written;
the comparison table filled for every criterion; at most one recommendation with the deciding
criteria; and the user's choice and reason recorded verbatim with the date. The as-built issue
keeps this section unchanged as the record of the decision.

### 4. Environment architecture [example: 3]

- **4.1 Block diagrams (R-296):** the figures are what the reviewer reads first, so they must
  show the real structure, not generic boxes. Two figures are mandatory:

  | Figure | What it must show |
  |---|---|
  | Environment | Every DUT instance with its configuration inside a drawn DUT boundary; every agent or BFM, reference model, bus or interconnect model, monitor, scoreboard, assertion module and coverage collector; every connection with its interface or signal group and an arrow for its direction; which blocks drive (active) and which only observe (passive); which checker reads a signal inside the DUT |
  | Testbench structure | The hierarchy from the top module (`tb_top` or the test module) down: clock and reset generators with their values, interfaces, the DUT wrapper and DUT instances, bind files, the environment instance, and where the test layer plugs in (base test, test file, include) |
  | Levels and oracles (when there are several levels) | The oracle of each level and how it is qualified |
  | Verdict flow (when there are several checkers) | How the checkers, the runner and the suite reach pass or fail |
  | Internal diagram, in section 5 (for a complex component) | Its internal blocks, queues, state machines and data flow |

  Content rules for every figure:

  1. Each block carries the module, class or file name used in the code, the same name as in the
     file map and section 5; "Agent" or "Checker" alone is not a name.
  2. Each connection carries the interface or signal group it stands for and its direction.
  3. Active and passive blocks are drawn with different styles; a checker that reads a signal
     inside the DUT is marked, because it is not independent of the RTL.
  4. Every component of section 5 appears in at least one figure, and every block in a figure is
     described in section 5 or in the file map.
  5. A legend explains every symbol, line style and colour.
  6. The editable source is a `.drawio` file drawn with the VLSIT library (no Mermaid, LaTeX/TikZ,
     Graphviz, PlantUML or ASCII art), listed in the "Diagram source" row and kept next to the
     rendered SVG; regenerate the SVG after every edit.

  The prose below the figures says what one test instantiates, the clocks and resets with their
  values, and which differences between instances are deliberate (for example clock offsets or
  staggered reset release) and why. Figure 1 of the CAN FD example combines both mandatory views:
  the test layer and the included environment files, each node wrapper with its clocks, reset,
  APB driver tasks and RAM model, the DUT with its build defines, the bus model and the monitor.
  One figure may serve both rows when it shows everything both rows require and its caption names
  both ("Environment and testbench structure"); a figure for each is clearer for a large
  environment. The example has no legend; R-296 requires one.
- **4.2 Layers:** which layer changes when a test is added (only the test layer, R-287).
- **4.3 File map:** every environment file with its line count and one-sentence role, then the
  make or run targets.
- **4.4 Configuration:** every knob, macro, define and plusarg with its type, range, default,
  where it is set and its effect.
- **4.5 Directory layout:** the `sim/` tree.
- **4.6 Interfaces and signals (R-298):** one row per signal group between the environment and the
  DUT, and between environment components: every signal with its width, the direction seen from the
  DUT, the clock, the reset with its polarity, the protocol and revision, the component that drives
  it and the components that observe it. A wrong clock or reset on a checker compiles and passes;
  this table is where the reviewer catches it.
- **4.7 Build flow (R-299):** the environment must build alone. List per configuration the filelists
  inside `sim/`, the simulator, the one command that builds and runs a test from a clean checkout
  and the output folder. Every path is relative to one root variable. Never point into a scratch,
  temporary or personal folder, or into the build output of another project; the script rejects
  absolute and home paths in this table.

### 5. Component description [example: 4]

One subsection per component, in file-map order, with the fixed headings of the template: purpose,
parameters and defines, ports, clocks and reset, behaviour, API table, observations that are not
checks, limitations, and the internal diagram (a figure for a complex component, otherwise "Not
needed" with the reason). Cite the source lines of each fact. Two headings carry most of the review
value:

- **Observations that are not checks:** anything printed but not read by the pass rule (watches,
  counters). A reviewer must know that a printed difference does not fail the run.
- **Limitations:** what the component does not model or check (for example a recorder that loses
  frames after a short gap, a scoreboard that does not report missing frames).

### 6. Methodology and reuse design [R-287]

The stimulus layering, the directed, random and fault-injection mix, the model coupling, the formal
share, reset handling, end of test and error-injection hooks; then the reuse mechanisms and the
table of tests that needed an environment change and where the change went.

- **6.3 Coverage strategy (R-303):** written before the regression, so that the targets do not
  bend to the results. One row per metric with its target, how it is measured and what it is merged
  over (every configuration and seed). Then three bullets: the merge command and where the merged
  database lives; the exclusion and waiver policy (who approves, which file records it, R-205);
  the fast-closure tactics - grade and rank the tests and keep only the tests that add bins in the
  fast tier, steer the random constraints at the holes, prove unreachable bins formally instead of
  simulating longer.
- **6.4 Regression and branches (R-304):** a tier table (smoke, nightly, full) with tests, seeds per
  test, time budget and trigger; and a branch table with one row each for the RTL branch, the
  netlist branch (synthesized or gate level: synthesis and simulation mismatches, missing resets,
  X from uninitialized flops) and the metastability branch (randomized synchronizer delay with its
  own seeds: crossings that fail only when a synchronizer resolves late), plus X-propagation,
  low-power or other variants. A branch that does not apply stays in the table with "no" and the
  reason.

### 7. How to write a test [example: 5]

- **7.1 File template:** a complete, copyable file with the header fields of R-281 (purpose,
  priority, configuration, flow, checks, oracle, defect, replay, waveform), the include of the
  environment, the configuration, one check call per checkpoint, the verdict line and the watchdog.
  Say which existing tests do not follow the template.
- **7.2 Build-time configuration:** every macro or define a test may set, where and with what effect.
- **7.3 Environment API:** every call a test may use, with what it checks and its timeout.
- **7.4 Rules for a test:** numbered and specific to this environment (see the template list).
  Each rule says what goes wrong if it is broken.
- **7.5 Worked example:** a combined test from the functional verification matrix.
- **7.6 Running a test:** one command per code block, what the runner prints, where the run folder
  goes, the environment variables.
- **7.7 Review checklist:** the questions a reviewer answers for a new or changed test.
- **7.8 Testcase structure, randomization and self-checking (R-300):** the phases every test
  follows; the reusable sequence or task library a test composes; the seed policy (one seed per
  run, printed as `SEED=N` and accepted by the run command) and the command that replays a seed;
  and the self-checking rule (every expected value compared during the run, never by reading a log
  or waveform afterwards).

### 8. How correctness is ensured [example: 6]

This is the section the approver reads most carefully.

- **8.1 Oracles:** one row per oracle with five columns. The column "What it cannot detect" is
  mandatory and never empty: an oracle with no stated blind spot has not been analysed.
- **8.2 Qualification:** how each oracle was shown to work before it was trusted, preferably
  without the DUT: reference vectors, known-bad inputs, deliberate faults, mutants, with counts and
  dates ("77754 of 77754 flips detected", "10 of 10 mutants killed").
- **8.3 Allowance rule:** how deliberate protocol violations are declared, what is excused, for how
  long, and that excused findings are counted. State the consequence for review (a long allowance
  weakens a test).
- **8.4 Pass rule:** the exact machine-checked conditions with the script line that implements
  them, and how a suite passes.
- **8.5 Evidence and reproducibility:** what each run keeps and the known limits of the records.
- **8.6 Fail-before / pass-after:** the evidence levels used for bug fixes and their counts.
- **8.7 Residual risk:** what can still escape; one bullet per risk.
- **8.8 Assertions and checkers (R-301):** one checker module or interface per protocol or
  interface, parameterized and attached with `bind`, so it is reused in the block and SoC
  environments and on other IPs without touching the RTL. One row per checker with its bind target,
  parameters, assertion IDs, the requirements they judge, the reset and disable condition and how
  hits are counted (a `cover property` per assertion and a summary at the end of the test). State
  the rule for an assertion that never fired its antecedent in the regression: it fails the
  regression or is listed in 12.2 as a gap; it is never a pass.
- **8.9 Scoreboard and reference model (R-302):** one row per scoreboard or model: the transaction,
  the expected side and its source, the actual side and its sample point, the matching rule (in
  order, out of order by key, associative), the end-of-test check (queues empty, every expected item
  matched) and the error counter the pass rule reads.
- **8.10 Independent verification model (R-320 to R-322):** one row per DUT interface and end-to-end
  function with the self-written model that judges it, the clause it was derived from and the word
  "no" for shared code. A second design or a VIP as peer does not replace the model. Details are in
  [vlsit_independent_model.md](vlsit_independent_model.md).
- **8.11 External device models (R-323 to R-325):** one row per external device with its part number,
  the model used, where it came from, its version and license, and the reason when it is not the
  model of the manufacturer. Without an external device write "No external device:" and the reason.
  Details are in [vlsit_official_device_model.md](vlsit_official_device_model.md).

### 9. Test inventory [example: 7]

Explain every column first (what "Requirements", "Disturbance" and "Result" mean), then one row per
test or build. Say which tests are outside the regression and why. At the design issue the rows
are the planned tests with "not run".

### 10. Results [example: 8]

A summary per campaign with Pass, Fail and "Not evidenced" columns, counted from the run records;
then the failing tests with their first failure line (`run.log:line`), the checker that failed and
the triage status. A test without a stored log is "not evidenced", not "pass".

### 11. Coverage and assertion status [example: 9]

One row per kind (code, functional, assertions, requirement coverage) with the measured value or
the plain statement "not measured" or "not implemented" and the evidence of absence (for example
"no coverage database exists in the tree").

### 12. Known gaps and inconsistencies [example: 10]

- **12.1:** every disagreement found while writing the document, between the specification, the
  plan, the test files and the results, each with both locations. They are listed, not silently
  corrected.
- **12.2:** the gaps of the method, each with its effect (what can go undetected).

### 13. Risks, open questions and recommendations [example: 11]

Ordered by the risk they remove, each with the owner. A recommendation names a concrete action
("add a requested-but-missing check to the scoreboard"), not a wish.

### 14. Approval and Appendix A

The approval table records each issue, the reviewer, the date and the disposition. Appendix A lists
every command needed to rebuild the evidence, one per code block.

## 5. Checklist for the human approver

The approver answers each question with yes, no or not applicable, and records the answers with
the disposition in section 14.

| # | Question | Section |
|---|---|---|
| 1 | Is every in-scope feature group in the method allocation table, with a status? | 2.4 |
| 2 | Is everything out of scope listed with its reason? | 1.2 |
| 3 | Does every level have an oracle that is independent of the RTL? | 2.2, 8.1 |
| 4 | Does every oracle state what it cannot detect? | 8.1 |
| 5 | Was every oracle qualified with known-bad inputs or mutants before it was trusted? | 8.2 |
| 6 | Is the pass rule machine-checked, and does it read every checker? | 8.4 |
| 7 | Can a new engineer write a test from sections 7.1 to 7.4 alone? | 7 |
| 8 | Is every component limitation and every printed-but-unchecked observation stated? | 5 |
| 9 | Were the environment options compared and the user's choice recorded? | 3 |
| 10 | Does a new test change only the test layer? | 4.2, 6.2 |
| 11 | Does every number cite its source file, and are unknowns written as unknown? | all |
| 12 | Are the results counted from run records, with "not evidenced" kept apart from pass? | 10 |
| 13 | Is the coverage and assertion status stated plainly, including "not measured"? | 11 |
| 14 | Are the inconsistencies between files listed with both locations? | 12.1 |
| 15 | Are the recommendations ordered by risk, each with an owner? | 13 |
| 16 | Do the environment and testbench structure figures exist, with real names, labelled connections, active and passive blocks marked and a legend? | 4.1 |
| 17 | Does every component of section 5 appear in a figure, and every block of a figure in section 5 or the file map? | 4.1, 5 |
| 18 | Is this the only narrative document of the environment, with every earlier one listed as superseded? | 1.6 |
| 19 | Does every interface list its signals with width, direction, clock and reset? | 1.5, 4.6 |
| 20 | Can the environment be built from a clean checkout with the one command of each configuration, without any scratch or personal path? | 4.7 |
| 21 | Is every checker bind-able and reusable, with hit counting, and is an unexercised checker treated as a failure or a gap? | 8.8 |
| 22 | Does every scoreboard check at the end of the test that nothing is left unmatched? | 8.9 |
| 23 | Are the coverage targets, merge, waiver policy and closure tactics written before the results? | 6.3 |
| 24 | Do the netlist and metastability branches run, or is the reason they do not apply stated? | 6.4 |
| 25 | Does the traceability table come from the vplan, and is every requirement without a test, check or bin listed? | 2.6 |

| 26 | Does every interface and end-to-end function have a self-written model that shares no code with a design, and does the user decide the differences that the specification leaves open? | 8.10 |

## 6. Check with the script

```powershell
<python> "<skill folder>/scripts/vlsit_dv_spec_check.py" sim/docs/00_plan/dv_spec.md --issue design
```

```powershell
<python> "<skill folder>/scripts/vlsit_dv_spec_check.py" sim/docs/00_plan/dv_spec.md --issue as-built
```

The script checks the structure, the placeholders, the options and the recorded choice, the
environment and testbench structure figures with their legend, diagram source and component names, the oracle
table and its "cannot detect" column, the test template and the review checklist, and, for the
as-built issue, that the inventory, results, coverage and gaps sections are filled and that the
results cite their sources; the boundary and interface tables, the build flow without local
paths, the seed and self-checking policy, the checker, scoreboard, coverage, regression-branch and
traceability tables (R-297 to R-305). It cannot judge whether the content is true; that is the
approver's job with the checklist above.
