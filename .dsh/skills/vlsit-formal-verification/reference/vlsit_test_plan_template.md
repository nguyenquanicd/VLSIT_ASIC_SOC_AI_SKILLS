# Formal test plan template

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Bounded Model Checking (BMC); Property Directed Reachability (PDR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-012, R-013, R-016, R-035 to R-037). Copy the outline below into `<output>/<design>_formal_test_plan.md`, fill every section and remove every `<...>` placeholder; `vlsit_formal_inventory.py check-plan` rejects a plan that lacks a section or keeps a placeholder. The worked example of the tool repository, `example/verification/FORMAL_VERIFICATION_TEST_PLAN.md` in `https://github.com/nguyenquanicd/Q3AFORMAL`, has the same shape.

```markdown
# Formal test plan: <design>

## 1. Summary
Design, specification (file, revision), tool and profile, number of properties by kind, what the plan proves
and what it does not.

## 2. Specification facts
### 2.1 Interfaces and ports        (from `vlsit_formal_spec.py extract`; every row with its locator)
### 2.2 Clocks, resets, parameters
### 2.3 Requirements                (ID, behavior, locator)
### 2.4 Stated limitations          (excluded items with locators, R-006)

## 3. Specification review
Link to the review report (`<design>_spec_review.md`): the findings by severity, each with its resolution,
the interim assumptions that the plan relies on (finding ID, assumption, where it is used), and the open
questions. No property rests on an open Blocker (R-037).

## 4. Standards and compliance matrix
| Standard | Revision | Specification locator of the claim | Document (provided or approved download) | Rule or clause | Property | Verdict plan |
A standard rule that a limitation excludes: `Not verified: limitation <locator>`.

## 5. Formal configuration
| Config | Parameter values | Reset policy (manifest `reset ... cycles N`, `initial`, or property conditions) | Why this size |
Small enough to prove, large enough to show the behavior (for example the slot count, the data width, the ID width).

Tool profile (R-038): the `vlsit_formal_rtl_profile.py` command, the profile it names and the constructs that limit the choice; or "no RTL supplied".

## 6. Environment assumptions
| Assumption | Source (specification or standard locator) | Why it is legal | Constrains |
Only design inputs; outputs are read only in the antecedent (R-014).

## 7. Property plan
| Plan ID | Requirement | Review finding | Behavior (one sentence) | Property | Source | Clause | Config | Engine | Bound or unbounded | Claim | Split reason |
One property per behavior, as long as the profile accepts (R-023).

## 8. Cover plan
| Cover | Pairs with | What it shows |

## 9. Proof strategy
Engine per group, bounds, timeouts, resource limits, the order of the runs, how a bounded result is reported.

## 10. Acceptance criteria
What the user needs to call the verification done: for example every requirement PROVEN or reasoned, every cover COVERED.

## 11. Open questions
| ID | Question | Options offered | User's answer | Decision |

## 12. Approval record
Approved by <name> on <YYYY-MM-DD>, plan SHA-256 <hash>. (Written after the user approves, R-028.)
```
