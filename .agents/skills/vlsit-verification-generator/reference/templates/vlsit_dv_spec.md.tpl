# <IP name> - Design Verification Specification

| Item | Value |
|---|---|
| Document | <file name of this document> |
| IP | <IP name, top module, folder> |
| Version | <0.1 for the design issue; incremented at every issue> |
| Issue | <design (gate G1) / as-built (after a regression)> |
| Date | <YYYY-MM-DD> |
| Status | <Draft for engineering review. No part of this document is a sign-off.> |
| Author | <name, or AI agent and model version (R-117)> |
| Companion documents | <machine-readable companions only: vplan.csv, testlist, run records, the bug report of this step; every older narrative document is listed in 1.6> |
| Diagram source | <editable draw.io source of every figure, e.g. figures/dv_env.drawio> |

**How to read this document.** <State the evidence rule: every number was read from a named file on a named date; file references use `path:line` relative to the IP root; where no file shows a fact, the document says "unknown", "not measured" or "not implemented". Map the sections: which describe the environment and the method, which give the inventory and the results, which list the gaps. State that no RTL or test file was changed to write the document.>

Written from this template (R-248) and the guide `reference/vlsit_dv_spec_guide.md` (R-290 to R-305). This is the only narrative document of the verification environment (R-297): defects live in `bug_report.md` and are referred to here by their bug IDs. The design issue is written after the verification plan is approved (G0) and before any environment code, and is approved at gate G1; the as-built issue updates sections 9 to 13 after a regression (R-295). Keep it consistent with `verification_plan.md` section 5 and with `vplan.csv`.

---

## 1. Introduction

### 1.1 Purpose

<What this document lets a verification engineer who has not seen the code review: the environment, its components, how a test is written, how the environment ensures that a passing test means a correct DUT, the tests and their results, and the coverage status.>

### 1.2 Scope

In scope:

- <the RTL: filelist, top module, the build options and parameters covered>
- <the verification assets: models, unit benches, block benches, system environment, qualification benches>
- <the results included, with the date range>

Out of scope (each with the reason and where the gap is recorded):

- <for example formal verification, gate-level simulation, power-aware simulation, X-propagation - reason - section 12.2>

### 1.3 References

| Key | Document |
|---|---|
| <STD> | <standard, revision and part> |
| <HDS> | <design specification path; the sections that hold the requirements and the verification chapter> |
| <PLAN> | <verification plan path and revision> |

### 1.4 Abbreviations

| Term | Meaning |
|---|---|
| <DUT> | <Design under test: one instance of the top module> |

### 1.5 DUT boundary (R-298)

| Item | Value | Source |
|---|---|---|
| <Top module and parameters> | <module name, parameter values of each configuration> | <`rtl/...sv:line`> |
| <Inside the DUT> | <submodules verified as part of the DUT> | <filelist> |
| <Modelled by the environment> | <PHY, memory, host, interconnect models that replace real blocks> | <...> |
| <Clocks and resets at the boundary> | <names, frequencies, reset polarity and release order> | <...> |

### 1.6 Superseded documents (R-297)

| Earlier document | What it held | Replaced by section |
|---|---|---|
| <path of an earlier test plan, result note, coverage plan or defect list, or "None"> | <...> | <section of this document, or `bug_report.md`> |

---

## 2. Verification strategy

### 2.1 Goals

<Numbered goals, each checkable: what must be true of the DUT, judged by which kind of oracle. Example: "Every frame a DUT puts on the wire follows the standard coding and timing, judged by a checker that never reads a DUT signal.">

1. <goal>
2. <goal>

### 2.2 Levels

| Level | Scope | Location | Simulator or tool | Oracle |
|---|---|---|---|---|
| <0 Models> | <independent models written from the standard and the specification> | <path> | <tool> | <self-tests, reference vectors> |
| <Qualification> | <the oracles themselves, without any DUT> | <path> | <tool> | <model vectors, deliberate faults, mutants> |
| <1 Unit / 2 Block / 3 System> | <...> | <path> | <tool> | <...> |

### 2.3 Principles

- **Independent oracles.** <Which checkers are written from the standard or the specification only and share no code with the RTL; how a shared package is qualified before it is trusted.>
- **The tools judge, not the author.** <A run passes only on the machine-checked conditions of section 8.4; no result is entered by hand.>
- **Fail before, pass after.** <A bug fix is accepted with a test that detects the old RTL (section 8.6).>
- **Evidence is kept.** <What each run folder keeps.>
- **Time and resource budget.** <Maximum build plus run time per test, RAM and disk limits (R-277, R-279).>

### 2.4 Method allocation

| Feature group (specification) | Unit level | Block / system level | Reference model | Monitor or assertion checks | Status of the method |
|---|---|---|---|---|---|
| <feature group> | <tests or "-"> | <tests or "-"> | <model case or "-"> | <check IDs or "-"> | <Planned / Measured / Runs, fails / Not measured / Not implemented> |

### 2.5 Goals that drive the environment

| Goal | Value | Source |
|---|---|---|
| DUT interfaces and protocols | <port groups, protocol and revision, role> | <REQ-... / clause> |
| Reference model | <C / C++ / Python / SV, existing or new, coupling (vectors, stream, DPI)> | <REQ-...> |
| Vertical reuse | <block environment reused inside the SoC environment? passive mode needed?> | <project> |
| Horizontal reuse | <other IPs or projects that share these agents, scenarios or models> | <project> |
| Configurations to cover | <parameter sets, modes> | <plan section 2.1> |
| Expected number of testcases | <from the test plan> | <plan section 6.1> |
| Tools and licenses available | <simulator, UVM library, formal, coverage, Python> | <tools.yaml> |
| Schedule and team skill | <weeks; UVM / SV / Python experience> | <user> |

### 2.6 Traceability (R-305)

Generated from `vplan.csv` and the run records with:

```powershell
<python> "<skill folder>/scripts/vlsit_verify_plan.py" export <vplan.csv>
```

| Requirement | Testcases | Checks (assertion IDs, scoreboard, check calls) | Coverage bins | Latest result |
|---|---|---|---|---|
| <REQ-...> | <t_...> | <A_..., SB_..., C1-Cn> | <cg_...::bin> | <not run / pass / fail - run ID> |

Requirements without a test, a check or a bin: <list, or "none">.

---

## 3. Environment options and the user's choice (R-249)

Propose at least two options that fit section 2.5. Typical families (adapt, do not copy blindly): a UVM layered environment; a lightweight SystemVerilog class or module BFM environment; a Python (cocotb) testbench; a formal-heavy flow with a thin simulation harness.

### 3.1 Option summaries

#### Option A: <name>

```text
<block diagram of option A>
```

- Methodology: <three to five lines>
- Reused: <VIPs, models, agents from earlier projects>
- New testcase: <what the engineer writes, typical lines of code, example call>

#### Option B: <name>

```text
<block diagram of option B>
```

- Methodology: <...>
- Reused: <...>
- New testcase: <...>

### 3.2 Comparison

| Criterion | Option A | Option B |
|---|---|---|
| Reuse across tests (environment unchanged per test) | <...> | <...> |
| Vertical reuse (block to SoC, passive monitors) | <...> | <...> |
| Horizontal reuse (other IPs, projects) | <...> | <...> |
| Effort to write one new testcase (lines, hours) | <...> | <...> |
| Effort to build the environment (person-weeks) | <...> | <...> |
| Simulation speed | <...> | <...> |
| Constrained-random and coverage support | <...> | <...> |
| Reference model integration | <...> | <...> |
| Debug and waveform visibility | <...> | <...> |
| Tools and licenses needed | <...> | <...> |
| Team learning curve | <...> | <...> |
| Main risk | <...> | <...> |
| Fit for this DUT | <...> | <...> |

### 3.3 Recommendation

<Option X>, because <the two or three criteria that decide it for this DUT>. At most one option is recommended.

### 3.4 User's choice

| Decision | Value |
|---|---|
| Chosen option | <A / B / Other - the user's own idea> |
| User's reason or own idea (verbatim) | <...> |
| Date and person | <...> |

---

## 4. Environment architecture

### 4.1 Block diagrams (R-292, R-296)

Two figures are mandatory: the environment (Figure 1) and the testbench structure (Figure 2). Add the levels-and-oracles view and the verdict flow when there are several levels or checkers, and an internal diagram in section 5 for every complex component. Every figure has an editable source listed in "Diagram source", a number and a caption that says what it shows, and every figure follows these content rules:

- every block carries the module, class or file name used in the code, the same name as in the file map (4.3) and section 5, and every component of section 5 appears in at least one figure;
- every connection carries the interface or signal group it stands for and an arrow for its direction;
- active blocks (drive the DUT) and passive blocks (only observe) are drawn differently, and a checker that reads a signal inside the DUT is marked;
- the DUT boundary is drawn, and every DUT instance is shown with its configuration;
- a legend explains every symbol, line style and colour.

![Figure 1 - <environment>](<figures/...svg>)

*Figure 1 - Environment: <the DUT instances, agents or BFMs, reference model, bus or interconnect models, monitors, scoreboards, assertions and coverage, with the direction of every connection; active and passive blocks; legend>.*

![Figure 2 - <testbench structure>](<figures/...svg>)

*Figure 2 - Testbench structure: <the hierarchy from the top module (tb_top or the test module) down: clock and reset generators, interfaces, DUT wrapper and DUT instances, bind files, environment instance, and where the test layer plugs in (base test, test file, include); legend>.*

![Figure 3 - <verification levels and oracles>](<figures/...svg>)

*Figure 3 - <the oracle of each level and how it is qualified>.*

![Figure 4 - <verdict flow>](<figures/...svg>)

*Figure 4 - <how a run and a suite get their verdict>.*

<Then describe in prose what one test instantiates, the clocks and resets (their frequencies and offsets, and why they differ on purpose), and which optional environment parts a test includes.>

### 4.2 Layers

| Layer | Contents | Changes when a new test is added? |
|---|---|---|
| Test | One file per test, derived from the base test or template; selects a scenario and a configuration | Yes - only this layer |
| Scenario library | Reusable scenarios that combine functions (R-246, R-247) | Only when a new reusable scenario is needed |
| Environment | Agents or BFMs, model, monitors, scoreboards, assertions, coverage, configuration | No |
| Interface and DUT wrapper | Interfaces, bind files, clock and reset generators | No |

### 4.3 File map

| File | Lines | Role |
|---|---|---|
| <path> | <n> | <one sentence> |

Make or run targets: <list them with one line each>.

### 4.4 Configuration

| Field, macro or define | Type and range | Default | Where it is set | Effect |
|---|---|---|---|---|
| <knob> | <...> | <...> | <test file / build entry / plusarg> | <which component reads it and what changes> |

### 4.5 Directory layout

```text
<the environment inside sim/ (see vlsit_sim_workspace.md): environment layer, scenario library, tests, docs>
```

### 4.6 Interfaces and signals (R-298)

One row per signal group between the environment and the DUT and between environment components.

| Interface | Signals (name[width]) | Direction (from the DUT) | Clock | Reset | Protocol and revision | Driven by | Observed by |
|---|---|---|---|---|---|---|---|
| <if_name> | <i_valid, i_data[31:0], o_ready> | <in, in, out> | <clk_a> | <rst_a_n, active low> | <protocol, revision> | <driver or BFM> | <monitor, checker, scoreboard> |

### 4.7 Build flow (R-299)

The environment builds from its own filelists, with every path relative to `<root variable, for example SIM_ROOT>`, and never reads a scratch, temporary or personal folder or another project's build output.

| Configuration | Filelist(s) | Simulator | Command (from a clean checkout) | Output folder |
|---|---|---|---|---|
| <cfg name> | <sim/env/filelist_cfg.f> | <simulator and version> | <make -C sim TEST=t_smoke CFG=cfg> | <sim/runs/RUN_ID/> |

Prerequisites: <tools, licences, environment variables and how to set them; nothing else is needed>.

---

## 5. Component description

One subsection per component, in the order of the file map. Each lists the purpose, the interface, the behaviour and the limitations that the component itself has.

### 5.1 <component name>: <role>

`<path>`

**Purpose.** <one responsibility (R-108)>

**Parameters and defines.** <name (default) - meaning - `path:line`>

**Ports or interface.** <...>

**Clocks and reset.** <periods, gating, reset release times>

**Behaviour.** <what it does, step by step, with the source lines>

**API (tasks, functions, knobs).**

| Call or knob | What it does |
|---|---|
| <name(args)> | <effect, timeout, what it checks> |

**Internal diagram.** <for a complex component (several stages, queues or state machines): a figure with its internal blocks and data flow, following the content rules of 4.1; otherwise "Not needed" and the reason>

**Observations that are not checks.** <printed watches or counters, and whether the pass rule reads them>

**Limitations.** <what it does not model or check, as the file states it>

---

## 6. Methodology and reuse design

### 6.1 Methodology

- Stimulus layering: <transaction -> sequence -> scenario>.
- Directed, constrained-random and fault-injection mix: <...> (R-251, R-253).
- Reference model coupling: <offline vectors / transaction stream / DPI call> and its speed.
- Formal share: <obligations proven formally, plan section 7>.
- Clocks, resets and reset in the middle of traffic: <...>.
- End of test: <objections / drain time / watchdog timeout> (R-127).
- Error injection hooks: <documented top-level injectors, callbacks or knobs; any unavoidable internal override needs prior user approval and an isolated run excluded from coverage closure (R-258)>.

### 6.2 Reuse design (R-287)

| Mechanism | How it is used here |
|---|---|
| Parameterized interfaces and agents | <...> |
| Configuration object or macros (no hard-coded values in tests) | <...> |
| Scenario API or sequence library | <...> |
| Overrides, callbacks or injectors for variants and error injection | <...> |
| Passive mode for vertical reuse | <...> |
| Generators for repetitive files (R-276) | <...> |

Reuse targets: a new testcase changes only the test layer; <N> lines or fewer for a typical combined test; environment files unchanged across the testlist.

| Test | Environment change needed | Reason | Moved into |
|---|---|---|---|
| <t_... or "none"> | <...> | <...> | <scenario / config / component> |

### 6.3 Coverage strategy (R-303)

| Metric | Kind | Target | Measured by | Merged over |
|---|---|---|---|---|
| <line, branch, condition, toggle, FSM> | <code> | <percent> | <simulator option> | <every configuration and seed> |
| <cg_name> | <functional covergroup, bins from the vplan> | <percent of bins> | <...> | <...> |
| <assertion cover> | <every assertion antecedent reached> | <100 percent or listed gaps> | <...> | <...> |
| <requirement coverage> | <requirements with a passing check> | <100 percent> | <vlsit_verify_plan.py> | <...> |

- Merge: <tool command that merges the databases of all configurations and seeds, and where the merged database is kept>.
- Exclusions and waivers: <who approves an exclusion, the file that records it, the fields (R-205, R-257)>.
- Fast closure: <test grading and ranking, coverage-directed random, formal proof of unreachable bins, which redundant tests leave the fast tier>.

### 6.4 Regression and branches (R-304)

| Tier | Tests | Seeds per test | Time budget | When it runs |
|---|---|---|---|---|
| <smoke> | <list or selector> | <1, fixed> | <minutes> | <every change> |
| <nightly / full> | <...> | <N random> | <hours> | <...> |

| Branch | Applies? | Command | Seeds | Defects it can expose |
|---|---|---|---|---|
| RTL | <yes> | <command> | <...> | <functional defects> |
| Netlist (synthesized or gate level) | <yes / no - reason> | <command> | <...> | <synthesis and simulation mismatch, missing reset, X from uninitialized flops> |
| Metastability (randomized synchronizer delay) | <yes / no - reason> | <command or define> | <own seeds> | <clock-domain crossings that fail when a synchronizer resolves late> |
| <X-propagation / low power / other> | <yes / no - reason> | <...> | <...> | <...> |

---

## 7. How to write a test

### 7.1 File template

<One file per test, its naming rule, and the header that the review uses as the test contract (R-281, R-286). Give a complete template:>

```systemverilog
// Testcase  : <name> (<scenario IDs>)
// Purpose   : <what behaviour is checked and why it matters>
// Priority  : <high / medium / low, with the defect it would let through>
// Config    : <instances, options, rates, clocks>
// Flow      : <A ..., B ..., C ... (the software-visible sequence of each case)>
// Checks    : <C1 ..., C2 ... (one line per checkpoint, each mapped to a check call)>
// Oracle    : <standard clause and specification section that give the expected values>
// Defect    : <the RTL defect the test is designed to detect>
// Replay    : <exact command>
// Waveform  : <not captured / file name and window>
<test body: configuration, scenario calls, one check call per checkpoint, verdict line, watchdog>
```

### 7.2 Build-time configuration

| Macro, define or plusarg | Where | Effect |
|---|---|---|
| <name> | <test file / build entry / command line> | <...> |

### 7.3 Environment API

| Call | Purpose |
|---|---|
| <check(cond, what)> | <verdict bookkeeping: counts a check and prints the failure with the expected value> |
| <scenario or helper> | <...> |

### 7.4 Rules for a test

<Numbered rules every test follows. At least: every expected value is checked with a check call (a printed value is not a check); expected values come from the standard or the specification, never from a DUT waveform; counts are checked when the number matters; every deliberate violation is declared and limited in time; hierarchical writes into the DUT are fault injection and are listed in the header; the time budget; how the test is registered in the testlist and in the specification; no debug copies in the regression.>

1. <rule>
2. <rule>
3. <rule>

### 7.5 Worked example

A combined test from the functional verification matrix (R-246), written with the environment API only:

```systemverilog
<t_... combining FN-a, FN-b, FN-c in N lines>
```

### 7.6 Running a test

```powershell
<command for one test>
```

```powershell
<command for the suite>
```

<What the runner prints, where the run folder is written, and the environment variables it reads.>

### 7.7 Review checklist for a new or changed test

| # | Question |
|---|---|
| 1 | Does the header state purpose, configuration, flow, checks, oracle, defect and replay command? |
| 2 | Does every header checkpoint have a check call with the expected value? |
| 3 | Are the expected values traceable to the standard or the specification, not to observed DUT behaviour? |
| 4 | Would the test fail if the targeted defect were present (run on the old RTL or a mutant)? |
| 5 | Are allowances and declared exceptions limited to the deliberate part and justified? |
| 6 | Are hierarchical DUT writes listed and necessary? |
| 7 | Does the run log show every checker summary with zero failures and a meaningful number of checked items? |
| 8 | Is the run inside the time budget and registered in the testlist with its specification row? |

### 7.8 Testcase structure, randomization and self-checking (R-300)

- Structure: <base test and the phases every test follows: configure, reset, run scenarios, drain, end-of-test checks, verdict>.
- Reusable sequences and tasks: <library file, the main sequences or tasks with their parameters>.
- Randomization and seeds: <constraint classes or random calls; every random value derives from one seed that the log prints as `SEED=N` and the run command accepts>.
- Replay a seed: <exact command that reruns one test with a given seed>.
- Self-checking: <every expected value is compared during the run by a checker, scoreboard or check call; no test passes by comparing a log or a waveform afterwards>.

---

## 8. How correctness is ensured

### 8.1 Oracles

| Oracle | Source of the expected behaviour | What it reads | What it detects | What it cannot detect |
|---|---|---|---|---|
| <test checks> | <specification register map, flows, standard clauses named in the header> | <DUT registers, memories> | <...> | <anything the author did not check> |
| <monitor / scoreboard / assertions / reference model> | <...> | <...> | <...> | <...> |

### 8.2 Qualification of the oracles

| Oracle part | Qualification (without the DUT where possible) | Result and date |
|---|---|---|
| <encoder / decoder / monitor / scoreboard / model> | <reference vectors, known-bad inputs, deliberate faults, mutants> | <PASS with counts, or "not run"> |

### 8.3 Allowance rule

<How a test that violates the protocol on purpose declares it, which checker findings are excused and for how long, and that excused findings are counted and never disappear. Write "No allowance mechanism" when there is none.>

### 8.4 Pass rule

<The machine-checked conditions of a passing run, with the script and line that implement them (for example exit code 0; "TB PASS: N checks, 0 errors" with N > 0; no failure line anywhere in the log; every checker summary with zero failures). How a suite passes.>

### 8.5 Evidence and reproducibility

<What each run folder keeps: commands, input hashes, tool versions, logs, receipt, waveform. Known limits of the records.>

### 8.6 Fail-before / pass-after for bug fixes

<How a fix is shown to be detected: the test fails on the RTL before the fix and passes after it; the evidence levels used (mutation or fix-undone, before/after measurement, first-run failure only, static only).>

### 8.7 Residual risk of the method

- <what no oracle detects, what the reference model does not model, what is not measured>

### 8.8 Assertions and checkers (R-301)

| Checker (file) | Protocol or interface | Bind target | Parameters | Assertion IDs | Requirements | Reset and disable | Hit count method |
|---|---|---|---|---|---|---|---|
| <chk_name (sim/env/chk_name.sv)> | <protocol> | <bind dut_module chk_name u_chk (...)> | <widths, depths> | <A_..._001..> | <REQ-...> | <disable iff (!rst_n)> | <cover property per assertion, summary printed at end of test> |

Unexercised checkers: <an assertion or checker with zero hits over the regression fails the regression, or is listed with its reason in section 12.2; it never counts as a pass>.

### 8.9 Scoreboard and reference model (R-302)

| Scoreboard or model | Transactions compared | Expected side (source) | Actual side (sample point) | Matching rule | End-of-test check | Error count read by the pass rule |
|---|---|---|---|---|---|---|
| <sb_name> | <transaction type> | <independent model / prediction / table> | <monitor and interface> | <in order / out of order by key / associative> | <queues empty, every expected item matched> | <counter name> |

### 8.10 Independent verification model (R-320 to R-322)

One row for each DUT interface and each end-to-end function. The same data, with the source files, is in `model_register.json`. A row without a self-written model is not allowed, also when the peer is another design or a purchased VIP.

| Interface or function | Peer of the DUT | Verification model (file) | Derived from | Compared, sample point | Shares code with a design |
|---|---|---|---|---|---|
| <interface or end-to-end function> | <BFM / VIP / second design / none> | <MDL-01, models/...> | <standard clause or specification section> | <values and timing, monitor> | no |

Differences between model and RTL: <when the specification does not decide, both sides stay unchanged, the analysis is in `model_register.json`, and the named engineer chooses to fix the RTL, fix the model or clarify the specification>.

### 8.11 External device models (R-323 to R-325)

One row for each external device that the DUT connects to; the search record is in `model_register.json`. The device model is the peer of the DUT; the self-written model of 8.10 still judges the traffic. <When the DUT has no external device, replace the table with "No external device: reason".>

| External device (part number) | Model used (file or location) | Origin | Version, license, redistribution | Configuration, timing checks | Reason when not the official model |
|---|---|---|---|---|---|
| <NOR flash, part number> | <wrapper and model file> | <official / third party / self-written> | <revision; license; allowed or not> | <speed grade; on> | <sources searched and result, or "official"> |

---

## 9. Test inventory

<At the design issue: the planned tests from the test plan, with "Result" = "not run". At the as-built issue: the actual list.>

| Test (build options) | Scenario IDs | Purpose | Checks listed in the header | Requirements | Environment parts | Disturbance or injection | Waveform | Result and date |
|---|---|---|---|---|---|---|---|---|
| <t_...> | <...> | <...> | <C1-Cn or "no list"> | <REQ-... or "no row"> | <...> | <none / injector / DUT write> | <no / file> | <not run / pass, N checks / fail> |

---

## 10. Results

<At the design issue write "Not run: design issue." At the as-built issue fill the tables from the run records, never by hand.>

### 10.1 Summary

| Campaign | Date | Tests or rows | Pass | Fail | Not evidenced |
|---|---|---|---|---|---|
| <system regression> | <...> | <...> | <...> | <...> | <...> |

### 10.2 Failing tests

| Test | First failure line (`run.log:line`) | Checker | Triage status |
|---|---|---|---|
| <t_...> | <...> | <...> | <not triaged / root cause / bug ID in `bug_report.md`> |

---

## 11. Coverage and assertion status

| Kind | Status | Evidence |
|---|---|---|
| Code coverage | <measured with numbers / not measured> | <path or "no output exists"> |
| Functional coverage | <implemented and measured / not implemented> | <...> |
| Assertions | <number bound and active / not implemented> | <...> |
| Requirement coverage | <counted from the trace / not counted> | <...> |

---

## 12. Known gaps and inconsistencies

### 12.1 Inconsistencies between files

<Numbered list of every disagreement found between the specification, the plan, the test files and the results, each with both locations. Write "None found" with the files compared when there is none.>

1. <item>

### 12.2 Gaps of the method

| # | Gap | Effect |
|---|---|---|
| G1 | <...> | <what can go undetected because of it> |

---

## 13. Risks, open questions and recommendations

| Item | Risk, question or recommendation | Options | Owner |
|---|---|---|---|
| <...> | <...> | <...> | <...> |

Recommendations are ordered by the risk they remove.

---

## 14. Approval

| Issue | Version | Reviewer (name, role) | Date | Disposition | Comments |
|---|---|---|---|---|---|
| <design (G1) / as-built> | <...> | <...> | <...> | <approved / changes requested> | <...> |

---

## Appendix A - Reproduction

```powershell
<every command needed to rebuild the evidence of this document>
```
