# Safety in the ASIC implementation flow, from RTL to production

<!-- VLSIT_TOC_START -->
**Contents**

- [1. RTL design](#1-rtl-design)
- [2. Verification before silicon](#2-verification-before-silicon)
- [3. Synthesis](#3-synthesis)
- [4. Test insertion](#4-test-insertion)
- [5. Placement, routing, sign-off](#5-placement-routing-sign-off)
- [6. Production and silicon](#6-production-and-silicon)
- [7. Confidence in the tools](#7-confidence-in-the-tools)
- [Which skill gives the evidence](#which-skill-gives-the-evidence)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md). Hardware metrics cover random faults. This file covers the other half: design errors, and safety hardware that the implementation tools remove or weaken. The topics follow ISO 26262-11:2018, 4.9, 4.12, 5.1.9 (Table 31) and 5.1.12 to 5.1.13, in our own words; read the wording in the user's own copy. Text marked *practice* is engineering experience and not from the standard.

The key in the first column is the `activity` in `systematic` (R-041). An IP supplier who delivers RTL cannot do the later phases: enter them as `open` with the integrator or the physical design team as owner, and repeat them in `responsibilities`.

## 1. RTL design

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `requirements` | link each safety requirement to RTL and to a test | traceability table without gaps |
| `robust_design` | modular structure; synchronous logic, asynchronous logic only with a reason; inputs from another clock synchronised; defined state after reset; no latches, no combinational loops (*practice*: house rule) | design review with the list of all asynchronous parts |
| `coding` | one written coding standard, checked by a tool | rule checker report without open violations |
| `lint` | run on the final RTL and with the final parameters | report; every remaining message explained |
| `cdc`, `rdc` | list all crossings, prove the synchroniser and the handshake | reviewed report for each configuration |
| `reuse` | third-party macros and cells: use a validated version, follow every constraint of the supplier, keep known errata | version list, errata check, supplier's integration checklist |

## 2. Verification before silicon

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `verification` | plan from the requirements; block level, then top level; assertions; formal proof for small control logic, arbiters and checkers; every mechanism tested with and without an error | regression report and requirement matrix |
| `coverage` | set targets before the run: statement, branch, condition, toggle, state machine and functional coverage | coverage report; every hole explained |

Derive tests from requirements, interfaces, limit values, combinations of functions, conditions that could disturb both sides of a redundancy, protocol standards and process, voltage and temperature corners.

## 3. Synthesis

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `constraints` | review constraints and exceptions; static timing in all modes and corners; more margin when the process is new (the standard names less than three years of use) | constraint review, timing report without violations |
| `equivalence` | RTL against netlist after synthesis | report without unproven or ignored points |
| `configuration` | scripted flow; versions of tools, libraries, scripts, constraints and RTL recorded, so that the result can be produced again | build record with versions and checksums |

**Keep the safety hardware** (R-043, *practice*). Synthesis sees redundancy as waste:

| Structure | Risk | Protection |
|---|---|---|
| lockstep copy | equal registers merged, logic shared through the boundary | keep hierarchy, no boundary optimisation, no register merging; delay between the copies |
| majority voter, duplicated flops | copies merged | `dont_touch` or size-only cells |
| state coding with illegal states | recoded, or illegal states treated as don't care | state extraction off for this register; no `x` assignment in the default branch |
| checker whose output is constant without faults | removed as constant or unreachable | no constant assumption on error signals; check that the cells exist |
| parity or ECC generator next to its checker | generator and checker simplified against each other | register or hierarchy boundary between them |
| shadow registers | merged with the original | store the inverse and keep the hierarchy |

Equivalence checking does **not** find a merged copy, because the function without a fault is the same. Count the cells: the netlist has to contain the flops of both copies, every comparator and every alarm flop. Repeat a small fault injection in the netlist.

## 4. Test insertion

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `dft` | testable structure, scan and memory test; set the fault models and the target coverage; test logic locked in operation | pattern generation report with coverage for each fault model; test that no input leaves the functional mode by accident |
| `netlist` | after test insertion and again after layout: equivalence, static timing or simulation with delays, clock crossings on the netlist in functional and test mode | one report for each step |

*Practice*: do not put both lockstep copies on one scan enable buffer or one test clock gate without an entry in `dfa`; give the untested faults of the safety mechanisms their own list.

## 5. Placement, routing, sign-off

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `layout` | separate the redundant parts: distance, separate clock branches and reset buffers, no shared cells; memory columns interleaved as assumed in the FMEDA | placement picture and a check of the shared nets |
| `power` | static and dynamic voltage drop, electromigration, crosstalk and noise | sign-off reports with the workload that was used |
| `physical` | design rule check, layout against schematic, antenna rules | clean reports; every waiver explained |

Clock tree synthesis and optimisation after routing can again merge or clone cells, so the count of section 3 is repeated on the final netlist. Then update block sizes in the model and run the FMEDA again.

## 6. Production and silicon

| Activity | What to do | Evidence for `done` |
|---|---|---|
| `production` | manufacturing test applied to every device with known coverage of the safety related parts; screening of early failures (burn-in, voltage stress); controlled process under a quality system | test coverage of the safety parts, screening plan, control plan |
| `silicon` | on samples: function and electrical limits over corners, reaction to each error injection, behaviour at falling supply (defined state or alarm, otherwise an Assumption of Use), lifetime and environmental qualification | characterisation and qualification reports |

A production test finds manufacturing faults. It gives no coverage in the FMEDA for faults that appear in operation.

## 7. Confidence in the tools

`tools` follows ISO 26262-8. For each tool ask two questions:

1. Can an error of the tool put a fault into the design, or hide one?
2. Would a later step find this error?

| Tool | Possible error | Step that finds it |
|---|---|---|
| synthesis, layout optimisation | wrong or missing logic | equivalence check, cell count, netlist simulation |
| lint, CDC, coverage | a problem is not reported | review, a second method, a design with known errors |
| simulator | wrong result | second simulator, netlist simulation, silicon |
| FMEDA scripts and workbook | wrong metric | independent calculation: workbook formulas against the script |
| code or register generators | wrong RTL or header | verification of the generated result |

When the answer to the second question is no, the tool needs qualification or a second method. Evidence is the list of tools with version, use, possible error, detection and result.

## Which skill gives the evidence

| Activity | Skill, when installed |
|---|---|
| `coding`, `lint` | `vlsit-lint-review`, `vlsit-rtl-generator` (rule checker) |
| `cdc`, `rdc` | `vlsit-cdc-review`, `vlsit-rdc-review` |
| `verification`, `coverage` | `vlsit-verification-generator`, `vlsit-formal-verification` |
| `constraints` | `vlsit-sdc-timing-review` |
| `equivalence`, `netlist` | `vlsit-lec-review` for equivalence, `vlsit-sdc-timing-review` for timing |
| `requirements`, `robust_design` | `vlsit-ip-impl-review` |
| `reuse`, `dft`, `layout`, `power`, `physical`, `production`, `silicon`, `configuration`, `tools` | none: ask the user for the report |
