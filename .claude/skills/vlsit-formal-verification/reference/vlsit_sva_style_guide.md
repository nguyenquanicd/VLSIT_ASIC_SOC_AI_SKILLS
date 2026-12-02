# SVA style guide

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-014, R-015, R-022 to R-027). All examples use the released baseline profile of Q3AFORMAL ([vlsit_tool_profile_q3aformal.md](vlsit_tool_profile_q3aformal.md)).

## One property per behavior

A specified behavior is usually a chain: a trigger, some timing steps and several effects. Write the whole chain as one property, so the proof also checks the relations between the effects.

Small (avoid): three properties that each check one signal after the same trigger.

```systemverilog
as_ack:  assert property (@(posedge $root.t.i_clk) $root.t.i_rst_n && $root.t.i_req |=> $root.t.o_ack);
as_data: assert property (@(posedge $root.t.i_clk) $root.t.i_rst_n && $root.t.i_req |=> $root.t.o_cnt == $past($root.t.i_data));
as_busy: assert property (@(posedge $root.t.i_clk) $root.t.i_rst_n && $root.t.i_req |=> !$root.t.o_busy);
```

Integrated (use): the trigger, the response timing and every checked effect in one chain.

```systemverilog
// F-FUNC-001, REQ-FUNC-001, REQ-FUNC-002: a request is acknowledged on the next cycle with its data, and
// the block returns to idle one cycle later. Specification section 5.2.
as_func_001: assert property (@(posedge $root.t.i_clk)
    $root.t.i_rst_n && $root.t.i_req && !$root.t.o_busy
    |=> $root.t.o_ack && $root.t.o_cnt == $past($root.t.i_data) && $root.t.o_busy
    ##1 !$root.t.o_busy || !$root.t.i_rst_n);
```

Chain as much as the profile accepts: `##N` for each timing step, `[*m:n]` for a bounded wait, `|=>` for each hand-over, and every checked output in the consequent. Stop and split only for a reason of R-024: a sequence that exceeds the 10000 lowered terms of the tool, a different clock or reset scope, or the separation of assert, assume and cover. Write the reason in the `split_reason` column of the inventory.

The lint warns `SMALL` when an assertion refers to fewer than four signals (`--min-terms`). A short property is allowed when the behavior really is that short, for example a reset value; say so in the plan.

## Reset

`disable iff` is forbidden in the released profile; the Event Mask profile accepts it only inside a module (O-12). A manifest `reset ... cycles N` sequence takes care of the start-up reset. Otherwise gate with explicit conditions: `i_rst_n &&` at the start of the antecedent and `!i_rst_n ||` before the effects that a reset may cancel (R-022). A property that checks the reset behavior itself starts with `!i_rst_n`.

## Assumptions

`assume property` describes the environment, never the design output. Read an output only in the antecedent, for example the hold rule of a valid/ready input: `valid && !ready |=> !rst_n || (valid && payload == $past(payload))`. Give each assumption its source locator in a comment and in the plan.

## Cover

Pair every assertion with a cover of its trigger (R-015): `c_func_001: cover property (@(posedge clk) i_rst_n && i_req && !o_busy ##1 o_ack);`. A cover that is not found within the bound means the assertion may be vacuous: investigate before reporting a proof.

## Names, comments and layout

- Labels: `as_<behavior>`, `am_<environment rule>`, `c_<behavior>`, unique in the whole project (R-026).
- Comment above each property: plan ID, requirement IDs, specification locator, standard clause if any.
- Signals: the specification's port names through `$root.<top>.<port>` (R-027); one clock per property (R-025).
- Delay and repetition bounds: literals or parameters of the design (`PARA_*`), never a signal.
- Write ordinary operators; do not use macros to hide a forbidden construct.

## Standard-derived properties

Cite the standard in the comment (`IHI 0024D, section 3.1.2`) and put the same clause in the inventory (R-010). Write the rule as the standard states it for the roles the design takes: for an APB completer, the checked rule is what the completer must do, and the rule for the requester becomes an assumption.
