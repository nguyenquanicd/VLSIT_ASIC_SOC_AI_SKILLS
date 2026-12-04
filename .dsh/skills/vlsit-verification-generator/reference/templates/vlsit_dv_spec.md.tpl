# Design verification specification: <artifact>

Written from this template (R-248) after the verification plan is approved (G0) and before any environment code. It proposes the environment options (R-249), records the user's choice, and specifies the selected environment so that it is reusable and a new testcase is quick to write (R-287). Approved at gate G1. Keep it consistent with `verification_plan.md` section 5 and with `vplan.csv`.

## 1. Identification and approval

| Item | Value |
|---|---|
| DUT and configuration | <name, version, parameter set> |
| Specification | <document, revision, hash> |
| Verification plan | <path, revision, G0 date> |
| Level | <component / VIP / block / SoC> |
| Author | <name, or AI agent and model version (R-117)> |
| Selected option | <A / B / C / user's own idea - section 3.4> |
| G1 approver and date | <name, date> |

## 2. Verification goals that drive the environment

| Goal | Value | Source |
|---|---|---|
| DUT interfaces and protocols | <port groups, protocol and revision, role> | <REQ-... / clause> |
| Reference model | <C / C++ / Python / SV, existing or new, coupling (vectors, stream, DPI)> | <REQ-...> |
| Vertical reuse | <block env reused inside SoC env? passive mode needed?> | <project> |
| Horizontal reuse | <other IPs or projects that share these agents, sequences or models> | <project> |
| Configurations to cover | <parameter sets, modes> | <plan section 2.1> |
| Expected number of testcases | <from the test plan> | <plan section 6.1> |
| Tools and licenses available | <simulator, UVM library, formal, coverage, Python> | <tools.yaml> |
| Schedule and team skill | <weeks; UVM / SV / Python experience> | <user> |

## 3. Environment options (R-249)

Propose at least two options that fit the goals above. Typical families (adapt, do not copy blindly):

- **UVM layered environment** - agents (driver, monitor, sequencer) per interface, register model, virtual sequencer, scoreboard against the model, factory and configuration database.
- **Lightweight SystemVerilog class or module BFM** - task-based BFMs, passive monitors, scoreboard and model through DPI or vectors, no UVM library.
- **Python (cocotb) testbench** - coroutine drivers and monitors, the Python model called directly, simulator through its Python interface.
- **Formal-heavy with a thin simulation harness** - properties for the control logic, a small directed simulation for data paths.

### 3.1 Option summaries

For each option: one block diagram (text or draw.io), the methodology in three to five lines, what is reused, and how a new testcase is written.

#### Option A: <name>

```text
<block diagram of option A>
```

- Methodology: <...>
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

| Criterion | Option A | Option B | Option C |
|---|---|---|---|
| Reuse across tests (environment unchanged per test) | | | |
| Vertical reuse (block to SoC, passive monitors) | | | |
| Horizontal reuse (other IPs, projects) | | | |
| Effort to write one new testcase (lines, hours) | | | |
| Effort to build the environment (person-weeks) | | | |
| Simulation speed | | | |
| Constrained-random and coverage support | | | |
| Reference model integration | | | |
| Debug and waveform visibility | | | |
| Tools and licenses needed | | | |
| Team learning curve | | | |
| Main risk | | | |
| Fit for this DUT | | | |

### 3.3 Recommendation

<Option X>, because <the two or three criteria that decide it for this DUT>. At most one option is recommended.

### 3.4 User's choice

Options: A, B, C, or "Other - your own idea". Record the answer verbatim:

| Decision | Value |
|---|---|
| Chosen option | <...> |
| User's reason or own idea (verbatim) | <...> |
| Date and person | <...> |

## 4. Selected environment architecture (R-248)

### 4.1 Block diagram

Draw the selected environment in layers, with the direction of every connection: test layer, scenario library, environment and configuration, agents or BFMs, DUT, monitors, reference model, scoreboards, assertions, coverage. Keep the editable source (`sim/docs/00_plan/dv_env_block_diagram.drawio`, or Mermaid in this file).

```text
 test (extends base_test)  ->  scenario library (virtual sequences / scenario API)
                                        |
 env_config (knobs) -> env -> [agent_<if>: sequencer/driver/monitor] -> DUT -> [monitor_<if>]
                                        |                                    |
                     reference model <- input monitors        scoreboard <- output monitors
                     assertions bound to DUT interfaces       coverage collectors fed by monitors
```

### 4.2 Layers

| Layer | Contents | Changes when a new test is added? |
|---|---|---|
| Test | One file per test, derived from the base test; selects a scenario and configuration | Yes - only this layer |
| Scenario library | Reusable scenarios that combine functions (R-246, R-247) | Only when a new reusable scenario is needed |
| Environment | Agents, model, scoreboards, assertions, coverage, configuration | No |
| Interface and DUT wrapper | Interfaces, bind files, clock and reset generators | No |

### 4.3 Components

| Component | Kind | Responsibility (one, R-108) | Reuse class | Source (VIP and version, or new) | Configurable by |
|---|---|---|---|---|---|
| <name> | <agent / BFM / monitor / model / scoreboard / assertion module / coverage / sequencer> | <one sentence> | <reused / new reusable / DUT-specific> | <...> | <config fields> |

### 4.4 Configuration

| Field | Type and range | Default | Purpose |
|---|---|---|---|
| <knob> | <...> | <...> | <which component reads it> |

### 4.5 Checking and coverage

Scoreboards against the independent model, assertions bound to the interfaces, end-of-test checks and coverage collectors, all always on (R-241). Name each checker and the requirement it covers; the full list stays in the plan document section 5.3.

## 5. Methodology

- Stimulus layering: <transaction -> sequence -> scenario / virtual sequence>.
- Directed, constrained-random and fault-injection mix: <...> (R-251, R-253).
- Reference model coupling: <offline vectors / transaction stream / DPI call> and its speed.
- Formal share: <obligations proven formally, plan section 7>.
- Clocks, resets and reset in the middle of traffic: <...>.
- End of test: <objections / drain time / watchdog timeout> (R-127).
- Error injection hooks: <callbacks or knobs, never `force` on the DUT (R-258)>.

## 6. Reuse design (R-287)

| Mechanism | How it is used here |
|---|---|
| Parameterized interfaces and agents | <...> |
| Configuration object (no hard-coded values in tests) | <...> |
| Scenario API / sequence library | <...> |
| Overrides or callbacks for variants and error injection | <...> |
| Passive mode for vertical reuse | <...> |
| Generators for repetitive files (R-276) | <...> |

Reuse targets: a new testcase changes only the test layer; <N> lines or fewer for a typical combined test; environment files unchanged across the whole testlist. A test that needs an environment change is recorded below, and the change goes into the reusable layer, never into the test.

| Test | Environment change needed | Reason | Moved into |
|---|---|---|---|
| <t_...> | <...> | <...> | <scenario / config / component> |

## 7. How to write a testcase

### 7.1 Scenario API

| Scenario or call | Arguments | Functions it exercises | Checkers that watch it |
|---|---|---|---|
| <scn_write_burst(addr, len, ...)> | <...> | <FN-...> | <chk_...> |

### 7.2 Template

Every testcase source starts with the header of `vlsit_testcase_header.md.tpl` (R-281) and lists at least five checkpoints (R-286).

```systemverilog
<base-test-derived template: header, configuration, scenario calls, no environment code>
```

### 7.3 Worked example

A combined test from the functional verification matrix (R-246), written with the scenario API only:

```systemverilog
<t_... combining FN-a, FN-b, FN-c in N lines>
```

### 7.4 Checklist for a new testcase

1. Pick the row of the functional verification matrix; the widest combined test first.
2. Copy the template; fill the header, functions, interaction and checkpoints.
3. Compose existing scenarios; add a scenario to the library only if none fits.
4. Add the test to the testlist in matrix order; run it with every checker on.

## 8. Directory layout

The selected environment inside `sim/` (see `vlsit_sim_workspace.md`):

```text
sim/env/bfm/ monitors/ scoreboards/ assertions/ coverage/ configs/   environment layer (unchanged per test)
sim/env/sequences/                                                  scenario library (reusable)
sim/tests/                                                          one file per test, base test, template
sim/docs/00_plan/dv_spec.md                                         this document and its diagrams
```

## 9. Risks and open questions

| Item | Risk or question | Options | Owner |
|---|---|---|---|
| <...> | <...> | <...> | <...> |
