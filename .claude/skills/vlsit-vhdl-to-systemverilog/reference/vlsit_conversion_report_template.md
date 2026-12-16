# Conversion report template

Copy the skeleton below into `conversion_report.md` (V2S-053, V2S-054) and replace every `@@NAME@@`. `vlsit_deliverable_check.py` fails while any `@@NAME@@` is left. Keep evidence categories separate, and report a status only with its evidence. Use NOT_RUN for every check that did not run.

```markdown
# @@DESIGN@@: VHDL to SystemVerilog conversion report

| Item | Value |
|---|---|
| Source release | @@SOURCE@@ (SHA-256 list in conversion_manifest.json) |
| Plan | conversion_plan.md version @@PLAN_VERSION@@, Gate 1 approved @@GATE1_DATE@@ |
| Output | @@OUTPUT_DIR@@ |
| Overall status | @@ACCEPTED_IN_SCOPE / DELIVERED_WITH_LIMITS / GENERATED_UNVERIFIED / BLOCKED@@ |

## Glossary

| Term | Meaning |
|---|---|
| Diffsim | Differential simulation: identical stimuli on the VHDL baseline and the SV candidate, every output bit compared every cycle |
| @@TERM@@ | @@MEANING@@ |

## 1. Result in one paragraph
@@SUMMARY@@ (what was converted, what was compared, what is not proven).

## 2. Conversion completeness
| Class | Design units | Notes |
|---|---:|---|
| Converted | @@N@@ | |
| Absorbed (packages, types) | @@N@@ | |
| Verification-only, excluded, blocked | @@N@@ | reasons |
Completeness = converted / in-scope units = @@X@@ / @@Y@@.

## 3. Behavioral differences and baseline adaptations
Approved redesigns (with decision IDs), baseline substitutions and clock aliases (from baseline_manifest.json), and the source defects that were kept.

## 4. Equivalence evidence
### 4.1 Unit differential simulation
@@REGRESSION_TABLE@@ (from vlsit_regress.py --table), seeds, cycles, configurations.
### 4.2 Top-level differential simulation
Configurations, cycles, compared bits, activity evidence (interrupts, bus transactions), excluded samples.
### 4.3 Formal equivalence
PASS / FAIL / NOT_RUN with tool and scope.

## 5. Rule compliance
Rule checker result (ERROR/WARN per rule ID), rule_compliance.json summary, lint result by class.

## 6. Synthesis, CDC, RDC, timing
Each with status and evidence; NOT_RUN when no tool ran.

## 7. Limits and NOT_RUN items
| Item | Status | Reason | Needed to close |
|---|---|---|---|

## 8. Review items and decisions for the user
| ID | Item | Proposed resolution | Decision |
|---|---|---|---|

## 9. Gate 2
Acceptance status and scope.
```
