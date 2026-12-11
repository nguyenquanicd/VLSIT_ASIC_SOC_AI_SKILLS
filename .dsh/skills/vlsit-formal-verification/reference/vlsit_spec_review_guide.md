# Specification review guide

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Finite-State Machine (FSM); Control and Status Register (CSR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-035 to R-037). The review answers one question: can an engineer write an exact property from each sentence of this specification? Where the answer is no, the report tells the designer what to add, why, and what goes wrong if it stays as it is.

## How to review

1. Run `vlsit_spec_review.py scan <spec> --json scan.json`. It lists candidates by category (missing reset values, outputs with no rule, delays without a number, parameters without a range, standard claims without revision or role, vague words, unbounded wording, asynchronous behavior, error handling, vague limitations). It finds only what a pattern can see.
2. Read the whole specification against the checklist below. Add the findings that no pattern can find (a contradiction between sections, a missing state, an undefined priority) and drop the candidates that do not apply.
3. `vlsit_spec_review.py init --scan scan.json --out <design>_spec_review.md` writes the report skeleton; every `<<FILL ...>>` is replaced by facts of this design: the signal names, the property that is blocked, the wrong result that follows.
4. `vlsit_spec_review.py check <report>` rejects a finding without a field, with a reason or risk that is only a sentence, or with a hole left.
5. Give the report to the user, ask the questions with options (R-004), and, when the user answers or updates the specification, record the answer in the `Resolution` field (`ANSWERED`, `ASSUMPTION ACCEPTED`, `WITHDRAWN`) and run `extract` and `scan` again on the updated specification.

## Checklist

| Category | What the SVA needs | Typical gap |
|---|---|---|
| Clock and reset | One clock per interface and its edge; reset type, polarity and duration; the value of every output and register after reset; behavior while reset is asserted; the initial state | Reset values missing; asynchronous and synchronous reset mixed; two clocks without a rule for the crossing |
| Interface protocol | Handshake rules (what must hold while waiting), stability of payload, dependency between valid and ready, ordering, back-pressure, maximum wait | "The block accepts a request when ready" with no rule for what happens when ready is low |
| Cycle timing | Exact latency or a minimum and maximum, for every condition that changes it | "Responds after the request", "within a few cycles" |
| Data semantics | Width, signedness, encoding, reserved and illegal values, alignment, byte order, default values | A code table with unnamed reserved values |
| Parameters | Default, minimum, maximum, legal values, relations between parameters, the configuration(s) to prove | Width parameter without range; depth that must be a power of two but is not said |
| State and FSM | All states, all transitions with their conditions, outputs per state, recovery from illegal states | A state diagram without the conditions of the arcs |
| Errors | Detection condition, visible response, latency, stickiness, clearing, priority against normal traffic | "An error is reported" with no signal or timing |
| Concurrency | What happens when two events coincide, arbitration and tie-breaking, fairness bound | Simultaneous read and write with no priority |
| Registers | Access type, reset value, side effects of read and write, write-to-effect latency | A register with a description but no side effect statement |
| Address decode | Which address bits are decoded, whether unused upper bits alias a register or select nothing, misaligned and unmapped accesses | "The map uses the low 10 bits" with no rule for the other bits |
| Request and status outputs | The enable or idle condition of every request, status and handshake output, and the cycle in which it reacts | One section says high while a FIFO has room, another says low while the unit is stopped |
| Standards | Name, revision, role of the design, supported and unsupported optional features, deviations | "AMBA compliant" |
| Environment | The legal behavior of every input and the rules of the standard for the other side of the interface | Inputs named but never constrained |
| Limitations | Exactly which behavior is excluded, and what the design does when it receives it | "Limited support for bursts" |
| Requirements | Each requirement has an ID, one testable statement, no contradiction with another section, and every output is covered by at least one | Two sections give different latencies for the same path |
| Tool feasibility | Behavior that needs a keyword outside the tool profile (liveness, several clocks, asynchronous reset, four-valued logic) | "Never deadlocks" with no bound |

## What a good finding looks like

```markdown
### SR-004 [Blocker] Reset values: o_demo_cnt and o_demo_ack

- Category: Reset values
- Locator: section 6.2, port table rows o_demo_cnt and o_demo_ack
- Finding: the port table gives no reset or idle value for either output, and section 5 does not describe the first cycle after i_rst_n_demo is released.
- Why it matters for the SVA: REQ-FUNC-003 needs an assertion that both outputs equal their reset values one cycle after reset; as_func_001 uses $past(i_demo_data), and its first valid sample depends on whether o_demo_cnt starts at a known value.
- Risk if the specification is not updated: the assertion will be written against 4'h0 as a guess. If the designer intends 4'hF, a correct design fails a proof that was never agreed (false failure); if the guess is dropped, a wrong reset value reaches silicon, because no property checks it and the result still reads as proven.
- Information requested: the reset value of o_demo_cnt and o_demo_ack, whether the reset is synchronous, and whether the outputs are driven during reset.
- Owner: spec
- Suggested specification text: "After a reset the outputs o_demo_ack and o_demo_cnt are 1'b0 and 4'h0. The reset is synchronous to i_clk_demo and is held for at least two cycles."
- Interim handling: the plan assumes 1'b0 and 4'h0 and marks as_func_003 'ASSUMPTION ACCEPTED' only when the user agrees; until then no property depends on it.
- Resolution: OPEN
```

The reason names the property that is blocked; the risk states both ways it goes wrong (a false failure and a proof gap), in this design's terms. `Owner` says who can supply the information (R-036): `spec` (the specification must say it), `rtl` (the designer knows it, for example a signal mapping) or `engineer` (a verification decision of the user).

## Severity

| Severity | Meaning | Effect |
|---|---|---|
| Blocker | no exact property can be written, or a wrong one would be written silently | no property rests on it until answered or accepted (R-037) |
| Major | a property can be written, but only on a guess that changes the proof's meaning | the plan records the assumption and the user decides |
| Minor | wording or completeness that does not change a property but invites misreading | listed for the next specification revision |

## When the user does not answer

Do not stop the whole project for a Major or Minor finding: record the interim assumption in the finding and in the plan's open questions, write the property with a comment that names the finding, and show the assumption in the report. For a Blocker, ask once more with options; the user may accept an interim assumption explicitly, which sets the resolution to `ASSUMPTION ACCEPTED` with the date.
