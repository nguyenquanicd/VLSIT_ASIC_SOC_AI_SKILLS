# Bug-fix guide

Guidance only; the mandatory requirements are in [rule.md](../rule.md).

## Glossary

| Term | Meaning here |
|---|---|
| RTL | Register-Transfer Level: the synthesizable hardware source being fixed |
| FSM | Finite-state machine; a reset or handshake sequence is usually one |
| SVA | SystemVerilog Assertion; a property the specification lists by ID |
| DUT | Device under test: the RTL instance inside the testbench |
| Oracle | The independent reference model that produces the expected values |
| Fail-before / pass-after | The same testcase, configuration and seed failing on the old RTL and passing on the fixed RTL |
| Parameter branch | One value of a parameter that changes the logic (a `generate` or `if (PARA_...)` branch), for example a retiming option |
| Ledger | `runs.json`: every simulation run of this fix with its RTL side and result |

## Analysis checklist (steps 5 to 7)

1. **Symptom to signal.** From the first mismatch (row, time, flag), name the output that is wrong and the cycle it is wrong in.
2. **Backward trace.** Run `xref` on that output, then on each driver it lists, until you reach a flop or an input whose value is wrong. That line is the root cause.
3. **Every branch.** Look at the parameter-branch lines `xref` prints. A fix that is right with retiming off can be one cycle off with it on.
4. **Who else reads it.** Every `read` and `connect` row of a touched signal is a place the fix can change behavior. Ask what each reader sees in the cycle that changes.
5. **The model may be wrong.** Compare the oracle, the specification text, the assertion and the waveform figures. If the RTL matches the figures and the requirement text, but the oracle follows one ambiguous phrase, the defect is in the document or the oracle (propose a reclassification).
6. **Whole requirement.** Split the cited requirement into clauses. For "a request that arrives while a sequence is running", ask in which states it can arrive, not only in the state of the report.
7. **Similar pattern.** Search the sibling FSM on the other clock side, other instances of the same module, and other code that samples a level where an event is meant.

## Side-effect patterns to check in the plan

| Change | What can break | Question to answer |
|---|---|---|
| Delay a status flag by one edge | A block that uses the flag lets one transaction through | Is the blocking term covered in the new extra cycle? |
| Keep a pending request and return to the idle state first | The idle state opens a one-cycle window | Can a write or read be accepted in that cycle, and is that allowed? |
| Add a flop | Reset value, clear condition, every state that must clear it | Is it cleared by the hardware reset and in the idle state? |
| Sample a level instead of an edge | A held level is counted once or many times | Which one does the requirement mean? |
| Change a next-state condition | An unreachable state, or a state reached twice | Does every state still have an exit? |
| Change a pointer or counter width | Wrap at an odd depth, truncation warnings | Does lint report a width change? |

When the answer is a behavior choice, stop and ask the user (R-009).

## Choosing the five testcases

1. The bug's own testcase (fail-before, then pass-after).
2. The testcase that owns the requirement clause newly found in step 6, extended with stimulus when it cannot reach the case.
3. The nearest neighbor testcases of the touched logic: the normal path of the same FSM, and the testcase of the side effect named in the plan.
4. A testcase that exercises the other parameter branch or the other memory option, when the configurations of the first ones do not.

Run each testcase on every configuration the touched logic depends on; configurations do not count against the budget, testcase IDs do. Prefer the shortest deterministic seed already in the bug report.

## Fix plan template

```markdown
# Fix plan - <BUG-ID>

| Item | Value |
|---|---|
| Root cause | <file:line and one sentence> |
| Requirement clauses | <clause - covered / newly found / out of scope> |
| Similar-bug sweep | <hit - included / new bug BUG-NNN / not a defect, reason> |
| Change | <signals and blocks, minimal> |
| Side effects | <effect - risk - mitigation> |
| Behavior choices for the engineer | <choice - options> |
| Documents | <specification clauses, README, bug report> |
| Stimulus / oracle / coverage | <changes, or none> |
| Testcases (<= 5) | <ID - configurations - why> |
| Files to change | <list> |
```

## Lessons behind the rules

- A pulse that starts and ends inside a waiting state is lost if the idle state samples only the current level. The fix kept the request in a flop.
- A second request can arrive in earlier states too, once the first request has been released. Reading the whole requirement found it.
- A status flag decoded from the next state changes at the same edge as the FSM. An assertion phrase "one cycle behind the state" contradicted the requirement and the figures, so the oracle and the document were fixed, not the RTL.
- A stale simulation copy of the RTL makes a fix look verified when it was not compiled; `sync` catches it.
