# SVA style guide

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

<!-- VLSIT_TOC_START -->
**Contents**

- [The file form that runs: a wrapper](#the-file-form-that-runs-a-wrapper)
- [One property per behavior](#one-property-per-behavior)
- [Timing words of a specification](#timing-words-of-a-specification)
- [Reset and start state](#reset-and-start-state)
- [Bounded Event Mask checks: one cycle](#bounded-event-mask-checks-one-cycle)
- [Asynchronous reset and several clocks](#asynchronous-reset-and-several-clocks)
- [Assumptions](#assumptions)
- [Cover](#cover)
- [Reference models](#reference-models)
- [Compile before showing the SVA](#compile-before-showing-the-sva)
- [Forms that Q3AFORMAL rejects](#forms-that-q3aformal-rejects)
- [Names, comments and layout](#names-comments-and-layout)
- [Standard-derived properties](#standard-derived-properties)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-014, R-015, R-022 to R-027, R-040, R-042, R-044, R-046, R-047). All examples use the released baseline profile of Q3AFORMAL ([vlsit_tool_profile_q3aformal.md](vlsit_tool_profile_q3aformal.md)).

## The file form that runs: a wrapper

Write the reference models and properties in a new module that instantiates the design, and make that module the top of the tool project (R-047). `vlsit_formal_sva.py scaffold` writes the skeleton from the port table of the specification:

```sh
<python> "<skill folder>/scripts/vlsit_formal_sva.py" scaffold --facts spec_facts.json --design t --out t_formal.sv
```

This is the only form that every Q3AFORMAL profile reads, four-state and liveness included; the RTL stays untouched, and a port that the RTL names differently is mapped in the instance (`.rtl_name(spec_name)`). The labels are used as they are (the inventory column `instance` stays empty). A complete example, which compiles in the released profile:

```systemverilog
// REQ locators in the comments; the instance connects the specified port names.
module t_formal (
  input  logic       i_clk,
  input  logic       i_rst_n,
  input  logic       i_req,
  input  logic [3:0] i_data,
  input  logic       i_valid,
  input  logic       i_pop,
  output logic       o_ready,
  output logic       o_ack,
  output logic       o_busy,
  output logic [3:0] o_cnt,
  output logic       o_empty
);

  t u_dut (
    .i_clk(i_clk), .i_rst_n(i_rst_n), .i_req(i_req), .i_data(i_data), .i_valid(i_valid), .i_pop(i_pop),
    .o_ready(o_ready), .o_ack(o_ack), .o_busy(o_busy), .o_cnt(o_cnt), .o_empty(o_empty)
  );

  // REQ-FIFO-002, section 5.3: entries that were accepted and not popped
  logic [3:0] m_count;
  always_ff @(posedge i_clk)
    if (!i_rst_n) m_count <= 4'd0;
    else m_count <= m_count + {3'd0, i_valid && o_ready} - {3'd0, i_pop && !o_empty};

  // standard hold rule of the input handshake
  am_valid_hold: assume property (@(posedge i_clk)
      i_rst_n && i_valid && !o_ready |=> !i_rst_n || (i_valid && i_data == $past(i_data)));

  // F-FUNC-001, REQ-FUNC-001, section 5.2: a request is acknowledged on the next cycle with its data
  as_func_001: assert property (@(posedge i_clk)
      i_rst_n && i_req && !o_busy
      |=> !i_rst_n || (o_ack && o_cnt == $past(i_data) && o_busy));
  c_func_001: cover property (@(posedge i_clk) i_rst_n && i_req && !o_busy ##1 i_rst_n && o_ack);

  // F-FIFO-001, REQ-FIFO-002
  as_empty: assert property (@(posedge i_clk) i_rst_n |-> o_empty == (m_count == 4'd0));
  c_empty: cover property (@(posedge i_clk) i_rst_n && o_empty ##1 i_rst_n && !o_empty);

endmodule
```

Use another form only for a reason, and compile it the same way:

| Form | When | Limit |
|---|---|---|
| bound monitor: `bind t m u_mon(...)`, inventory `instance` = `u_mon` | the start state needs `initial` on a register of the design (a manifest `initial` cannot name a register inside an instance), for example in the sampled-value profile, which rejects `reset` | rejected by the four-state and liveness commands |
| standalone `<port>` statements | a few properties on the design ports with no model | rejected by the four-state and liveness commands; no `disable iff` |

## One property per behavior

A specified behavior is usually a chain: a trigger, some timing steps and several effects. Write the whole chain as one property, so the proof also checks the relations between the effects.

Small (avoid): three properties that each check one signal after the same trigger.

```systemverilog
as_ack:  assert property (@(posedge i_clk) i_rst_n && i_req |=> o_ack);
as_data: assert property (@(posedge i_clk) i_rst_n && i_req |=> o_cnt == $past(i_data));
as_busy: assert property (@(posedge i_clk) i_rst_n && i_req |=> !o_busy);
```

Integrated (use): the trigger, the response timing and every checked effect in one chain.

```systemverilog
// F-FUNC-001, REQ-FUNC-001, REQ-FUNC-002: a request is acknowledged on the next cycle with its data, and
// the block returns to idle one cycle later. Specification section 5.2.
as_func_001: assert property (@(posedge i_clk)
    i_rst_n && i_req && !o_busy
    |=> o_ack && o_cnt == $past(i_data) && o_busy
    ##1 !o_busy || !i_rst_n);
```

Chain as much as the profile accepts: `##N` for each timing step, `[*m:n]` for a bounded wait, `|=>` for each hand-over, and every checked output in the consequent. Stop and split only for a reason of R-024: a sequence that exceeds the 4096 paths of the tool, a different clock or reset scope, the separation of assert, assume and cover, or an obligation that the specification states as its own requirement or clause and that needs its own verdict (for example a protocol rule next to the data rule of the same transfer). Write the reason in the `split_reason` column of the inventory.

The lint warns `SMALL` when an assertion refers to fewer than four signals (`--min-terms`). A short property is allowed when the behavior really is that short, for example a reset value; say so in the plan.

## Timing words of a specification

| The specification says | Write | Common mistake |
|---|---|---|
| in the same cycle, combinationally | `a \|-> b` | `\|=>` hides a missing same-cycle path |
| in the next cycle, registered | `a \|=> b` | `\|-> b` fails a correct register by one cycle |
| N cycles later | `a \|-> ##N b` | counting the trigger cycle twice |
| within N cycles | `a \|-> ##[1:N] b` | an unbounded wait, which the profile does not accept |
| the value of the trigger cycle | `b == $past(d)` one cycle after the trigger (`$past(d, N)` after N) | comparing with the current `d` |
| holds until accepted | `valid && !ready \|=> !rst_n \|\| (valid && payload == $past(payload))` | a fixed repetition count that the specification never gave |
| when the signal rises | `s && !$past(s)` in the antecedent (`$rose(s)` with a profile of O-01) | `$rose(s)` in the consequent of a level trigger, which fails when `s` was already high |

Where the words do not fix the cycle, ask (R-004) instead of choosing the reading that passes.

## Reset and start state

`disable iff` is forbidden in the released profile; the Event Mask profile accepts it only inside a module (O-12). A start-state directive in the project (`reset ... cycles N`, `initial STATE VALUE`; see the tool profile document) defines only where the runs begin (R-044); the reset input stays free afterwards. So gate with explicit conditions: `i_rst_n &&` at the start of the antecedent and `!i_rst_n ||` before the effects that a reset may cancel (R-022). A property that checks the reset behavior itself starts with `!i_rst_n`.

## Bounded Event Mask checks: one cycle

`dev-check-events` leaves a multi-cycle check open at its bound: `a |=> b`, `a |-> ##1 b` and even `a ##1 c |-> b` end `BOUNDED_INCOMPLETE`, and a multi-cycle `assume` spoils every property of the run (R-049). Move the history into a register reset like the design:

```systemverilog
logic ref_ack_q;
always_ff @(posedge i_clk or negedge i_rst_n) begin
  if (!i_rst_n) ref_ack_q <= 1'b0;
  else          ref_ack_q <= o_req && i_ack;
end
as_drop: assert property (@(posedge i_clk) disable iff (!i_rst_n) ref_ack_q |-> !o_req);
```

Do not use `$past` for this after an asynchronous reset: its history is not cleared by the reset, so `$past(a) |-> y` fails at the first edge after release on a correct flop. `prove --engine bmc` (one clock) and `dev-prove-events` accept the multi-cycle forms. Covers may span cycles.

An APB-like requester is written the same way: a register holds "the access phase is due" and one-cycle assumptions tie `psel`, `penable` and the stable signals to it.

## Asynchronous reset and several clocks

In the Event Mask profile an `assume` on a reset is read only at clock edges, so the reset can still pulse between two edges and no manifest line forbids it (`input_domain` rejects an asynchronous reset). Reset every reference model asynchronously with the reset of the logic it watches, and say so in the plan (R-050). A design that releases its reset through a synchronizer ignores traffic for some edges after release: count them in a model and assume no traffic until then, citing the specification.

## Assumptions

`assume property` describes the environment, never the design output. Read an output only in the antecedent, for example the hold rule of a valid/ready input: `valid && !ready |=> !rst_n || (valid && payload == $past(payload))`. Give each assumption its source locator in a comment and in the plan.

## Cover

Pair every assertion with a cover of its trigger (R-015), with the same `plan_id`: `c_func_001: cover property (@(posedge clk) i_rst_n && i_req && !o_busy ##1 o_ack);`. A cover that is unreachable, missing or not found within the bound means the pass does not count (R-039).

| Cover | Shows | Example |
|---|---|---|
| trigger | the antecedent can occur | `i_rst_n && i_req && !o_busy` |
| completion | the whole behavior happens | `i_rst_n && i_req && !o_busy ##1 o_ack ##1 !o_busy` |
| corner | a limit the specification names is reached | `i_rst_n && o_cnt == PARA_DEPTH` |
| sequence of cases | back to back, wrap, error then recovery | `o_err ##[1:4] o_ack && !o_err` |

Write what happens, never a condition that is also true when nothing happens (R-040): `a |-> b` and `!a || b` are reached while `a` is false (the lint reports `COVER-SHAPE`). A cover of inputs only shows that the stimulus is allowed, so each behavior also needs a cover that reads an output or a model (`INPUT-ONLY`). "This must never happen" is an assertion, not a cover.

## Reference models

Some rules need a memory: an outstanding count, the data accepted first, an expected sequence number. Add a small model in the wrapper that reads only ports, parameters and other models (R-042), reset it like the design, and name its specification locator in the plan, as `m_count` does in the example above. A parameter used by a model or a property is declared as a parameter of the wrapper and passed to the instance.

## Compile before showing the SVA

The lint reads text; it does not know widths or types. Only the tool says whether a property compiles, so compile every group before the approval (R-046):

```sh
<python> "<skill folder>/scripts/vlsit_formal_sva.py" compile --exe <tool> --facts spec_facts.json --design t --sva t_formal.sv --inventory inventory.csv --out-dir <new folder>
```

One rejected property stops the whole file from loading, so fix the first diagnostic (it gives file, line and column) and compile again.

## Forms that Q3AFORMAL rejects

Probed on commit 011ca5e (released baseline unless said otherwise).

| Do not write | Write |
|---|---|
| `a \|-> b \|-> c` | `a && b \|-> c` |
| `1 \|-> x` | `1'b1 \|-> x` |
| `vec \|-> x` (a vector as a condition) | `vec != 4'd0 \|-> x` |
| `\|vec`, `&vec` | `vec != 4'd0`, `vec == 4'hF`, or `Q3A-P0-R0.10` |
| `data[idx]` with a signal as index; a shift by a signal | one term per index: `idx == 2'd0 && data[0] \|\| idx == 2'd1 && data[1]`, or `Q3A-P0-R0.10` |
| `$past(d)[0]`, `$past(d, 0)` | `$past(d[0])`, `d` |
| `8'(x)`, `int'(x)` | `{4'd0, x}`, or `Q3A-P0-R0.10` |
| `$rose(s)` in the baseline | `s && !$past(s)`, or a profile of O-01 |
| `##[1:70] a ##[1:70] b` (more than 4096 paths) | a counter in a reference model |
| a property inside `generate` | one property per index |
| `logic m [4];` in a model | one register per entry, or a packed `logic [3:0][7:0] m` with `Q3A-P0-R0.10` |
| `logic m = 1'b0;` | set `m` in the reset branch |
| local variables, `endproperty : name`, `.*` | a model register, `endproperty`, named connections |
| a temporal assumption with `engine=sweep` | `engine=bmc` |
| `\|=>` or `##` in an assertion or assumption of a bounded `events` row | a one-cycle check on a reference register |

## Names, comments and layout

- Labels: `as_<behavior>`, `am_<environment rule>`, `c_<behavior>`, unique in the whole project (R-026).
- Comment above each property: plan ID, requirement IDs, specification locator, standard clause if any.
- Signals: the specification's port names, as the ports of the wrapper (R-027); one clock per property (R-025).
- Delay and repetition bounds: literals or parameters of the design (`PARA_*`), never a signal.
- Write ordinary operators; do not use macros to hide a forbidden construct.

## Standard-derived properties

Cite the standard in the comment (`IHI 0024D, section 3.1.2`) and put the same clause in the inventory (R-010). Write the rule as the standard states it for the roles the design takes: for an APB completer, the checked rule is what the completer must do, and the rule for the requester becomes an assumption.
