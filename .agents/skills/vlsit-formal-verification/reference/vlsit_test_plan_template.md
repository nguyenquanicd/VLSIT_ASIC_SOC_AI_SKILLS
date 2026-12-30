# Formal test plan template

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Bounded Model Checking (BMC); Property Directed Reachability (PDR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-012 to R-016, R-035 to R-038, R-042 to R-044). Copy the outline below into `<output>/<design>_formal_test_plan.md`, fill every section and remove every `<...>` placeholder; `vlsit_formal_inventory.py check-plan` rejects a plan that lacks a section or keeps a placeholder. The worked example of the tool repository, `example/verification/FORMAL_VERIFICATION_TEST_PLAN.md` in `https://github.com/nguyenquanicd/Q3AFORMAL`, has the same shape.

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

Link the R-052 configuration matrix and record its legal parameter options and specification
locators. For each configuration, identify the applicable basic checks and activation covers,
the project and profile groups, and the planned inventory and result paths. Document the
configuration restrictions and combinations required by the specification.

| Config | Parameter values | Start state of the runs (`reset ... cycles N`, `initial`, or none and why) | Why this size | Not checked in this size |
Small enough to prove, large enough to show the behavior (for example the slot count, the data width, the ID width); name what the narrowed values leave unchecked (R-016). A profile without a start-state directive is a limit to state here (R-044).

Reference models (R-042), or "none":
| Model (instance, signal) | What it remembers | Specification locator | Driven from |

Tool profile (R-038): the `vlsit_formal_rtl_profile.py` command, the profile it names and the constructs that limit the choice; or "no RTL supplied".

Loaded project (R-048): the `load` result, and every difference from the user's file list, or "no RTL supplied":
| Difference (added file, define, parameter, edited copy) | Reason | Why the behavior is unchanged |

## 6. Environment assumptions
| Assumption | Source (specification or standard locator) | Why it is legal | Constrains | Guaranteed by |
In an Event Mask run also state that an asynchronous reset can pulse between clock edges (R-050).
Only design inputs; outputs are read only in the antecedent (R-014). "Guaranteed by": the assertion on the block that drives the input when it is part of the supplied design, else why the driver is outside it.

## 7. Property plan
| Plan ID | Requirement | Review finding | Behavior (one sentence) | Property | Source | Clause | Config | Engine | Bound or unbounded | Required depth and reason | Claim | Split reason |
One property per behavior, as long as the profile accepts (R-023). A bounded assertion needs the depth that its behavior needs, from the specification (R-043): for example reset cycles + the longest latency + the entries to fill a queue.

Requirements without a property, one row each (R-013):
| Requirement | Reason class | Reason | Confirmed by the user on |
Reason classes: `cdc_metastability`, `liveness_unbounded`, `physical` (timing, power, area), `structural` (checked by lint or synthesis), `needs_model` (a model too large for the profile), `out_of_scope`.

## 8. Cover plan
| Cover | Pairs with | What it shows |
A cover states something that happens (R-040). An assertion that cannot have one records `cover_na=<reason>` (R-015).

## 9. Proof strategy
Engine per group, bounds, timeouts, resource limits, the order of the runs, how a bounded result is reported.

## 10. Acceptance criteria
What the user needs to call the verification done: for example every requirement PROVEN or reasoned, every cover COVERED.

## 11. Open questions
| ID | Question | Options offered | User's answer | Decision |

## 12. Approval record
Approved by <name> on <YYYY-MM-DD>, plan SHA-256 <hash>. (Written after the user approves, R-028.)
```
