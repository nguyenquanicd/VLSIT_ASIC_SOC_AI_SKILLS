# Formal verification report template

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); SystemVerilog Assertions (SVA). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-030 to R-033, R-039, R-041, R-043 to R-045). `scripts/vlsit_formal_report.py generate` writes sections 1 to 8 from the inventory and the tool results; the assistant fills the marked holes, and `check` accepts the report only when no hole is left.

| Section | Content | Filled by |
|---|---|---|
| 1. Summary | tool, run date, plan, count of properties by status, run record | script |
| 2. Results per property | plan ID, property, kind, status, raw tool status, exit code, evidence path | script |
| 3. Verdict per requirement | one of the verdict words below | script |
| 4. Compliance with the standards | verdict per standard clause, or the limitation that excludes it | script and assistant |
| 5. Failures and counterexamples | per failed property: the trace read step by step, the cause class, the action for the user | assistant |
| 6. Assumptions used | assumptions the tool reported for the runs | script |
| 7. Not run, inconclusive and excluded | every property without a conclusive result, with its reason | script and assistant |
| 8. Limits of this report | bounds, configuration, assumptions, link to the campaign coverage report and related-files table | script and assistant |

In section 8, link `coverage/coverage_report.md` and add a related-files table
with the actual path and purpose of each artifact.

| File or path | Purpose |
|---|---|
| <coverage_report.md link> | Calculation, raw and adjusted coverage, reachability and exclusions |
| <formal plan and approved inventory links> | Requirement traceability and approved scope |
| <results.json, logs and evidence links> | Tool verdicts and counterexamples |
| <project, approval and compile/load records links> | Replay configuration and validity evidence |

## Verdict words

| Verdict | Meaning |
|---|---|
| `PROVEN` | every assertion proven and its activation covers reached |
| `BOUNDED (not proven)` | every assertion passed up to a bound that reaches the required depth, covers reached |
| `FAILED` | an assertion failed |
| `INCONSISTENT ASSUMPTIONS` | the assumptions admit no execution, so nothing was checked |
| `VACUOUS` | a paired cover is unreachable (R-039) |
| `ACTIVATION UNCHECKED` | a paired cover is missing, not reached, reached beyond the bound or reached from any state (R-039, R-044) |
| `BOUND SHORT` | the bound is below the required depth (R-043) |
| `REACHED`, `NOT REACHABLE` | a requirement that has covers only |
| `INCONCLUSIVE`, `NOT_RUN` | no conclusive result |

Only the first two are passes. `report check --inventory` recomputes the verdicts, so a verdict edited by hand is found.

## Comparison and mutation

- When an earlier result file exists, add the output of `vlsit_formal_report.py compare` to section 8 and explain each weaker, missing or changed property; otherwise write that there is no earlier result (R-045).
- When the mutation check was run, give its counts and surviving mutants in their own section, apart from the verdicts. It measures what the properties would not notice and is not evidence that the design is correct (R-041).

## Cause classes of a failed property (R-031)

| Class | Meaning | Typical sign |
|---|---|---|
| `DESIGN_BUG_SUSPECTED` | the trace shows behavior that contradicts the cited specification locator | the effects differ from the specification after a legal trigger |
| `SPECIFICATION_AMBIGUITY` | two readings of the specification both fit the trace | the property followed one reading, the design the other |
| `ASSUMPTION_GAP` | the trace uses an input that the real environment cannot produce | an input pattern the standard forbids |
| `PROPERTY_ERROR` | the property does not say what the specification says | wrong delay, wrong polarity, missing reset gate |
| `TOOL_LIMIT` | the result comes from a limit (timeout, resource, unsupported feature) | status `TIMEOUT`, `RESOURCE_LIMIT`, `UNSUPPORTED` |

A cause class is a hypothesis for the user to decide on; the skill does not change the design or the specification (R-033) and does not weaken the property to remove the failure (R-032).

## How to read a counterexample

Open the bundle path of the failed property (`bundles/<property>/`): the `trace` folder holds the signal values per frame; the tool's `gui` and `debug` commands show the waveform. In the report list the inputs at each frame up to the violation, the property clause that failed, and the specification locator. Keep the reading to what the trace shows.
