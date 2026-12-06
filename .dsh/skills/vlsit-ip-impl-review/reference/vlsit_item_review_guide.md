# Item-by-item RTL review and potential-bug hunt

Read this file at step 7b. It explains how to split the review into items, how to analyse the
RTL behaviour of each item and where potential bugs hide. Rules R-030 to R-033 are the authority.

## 1. Build the review item list

One review item (`RI-NN`) is one point a reviewer can answer with `pass`, `issue` or
`not-assessable`. Derive the items from the specification, not from a generic list (R-006):

| Source in the specification | Typical items |
|---|---|
| Each feature (FEAT-) and function | one item per function, for example "write with partial strobe" |
| Each FSM | state encoding and reset state, every transition, illegal-state recovery |
| Each interface | handshake, back-pressure, ordering, error response, idle values |
| Each CSR group | access type, reset value, side effects (W1C, RC), reserved bits |
| Each counter, FIFO and pointer | width, wrap, full and empty, overflow and underflow |
| Clock and reset | reset values, reset release, every crossing |
| Each parameter | the minimum, maximum and default value of every legal range |
| Error handling | every error source, its report and its recovery |

Every requirement of the consistency matrix belongs to at least one item. Write the item list
before the analysis, so a missing area is visible.

## 2. Analyse the RTL behaviour of an item

For each item, open every RTL construct involved: the `always_ff` and `always_comb` blocks, the
`assign` statements, the instances and the signals they drive, following each signal back to its
registers and forward to the ports. Record them in the `RTL:` field as `<file>.sv:<line>-<line>`.

Then write the `Behaviour:` field as a step-by-step account of what the code does, with the cycle
or the condition of each step. Cover, where they apply:

1. Reset: the value of every register of the item and the first cycle after reset release.
2. The normal flow, cycle by cycle, from the trigger to the result.
3. Back-pressure: the ready or valid signal held low for one cycle and for many cycles.
4. Simultaneous events: two requests, a request and an error, a request and a reset, a write and
   a read of the same register in the same cycle.
5. Boundary values: zero, one, the maximum, the wrap point, every parameter extreme.
6. Error and abort paths: what the item does, and what state it returns to.

Compare that account with the `Expected:` behaviour of the specification or the standard. The
behaviour must be derived from the code; a description copied from the specification is not an
analysis.

## 3. Where potential bugs hide

Work through the categories that apply to the item. Each defect found becomes a `PB-NN` with
its trigger, behaviour, expected behaviour, impact, severity, confidence and the test that would
confirm it (R-032).

| Category | What to look for |
|---|---|
| FSM | unreachable or dead-end states, a missing default, a transition that ignores a condition, an illegal encoding with no recovery, two transitions true at once |
| Handshake | valid dropped before ready, data changed while valid waits, ready depending combinationally on valid, a response taken twice or lost |
| Counters and pointers | wrap at the maximum, an off-by-one compare, the increment and the clear in the same cycle, width too small for the largest parameter |
| Width and sign | truncation on assignment, sign extension of a signed operand, a shift beyond the width, an unsized constant |
| FIFO and buffers | write when full, read when empty, the almost-full threshold, simultaneous read and write at the boundary |
| CSR | a write lost during a hardware update, W1C and set in the same cycle, reserved bits that are writable, a side effect on a read |
| Reset | a register without a reset whose value is used before it is written, an asynchronous reset released without a synchroniser, a partial reset that leaves another block inconsistent |
| Clock crossing | a multi-bit signal crossing without a gray code or handshake, a pulse narrower than the destination clock |
| Combinational logic | a latch, a loop, a path deeper than the target of the specification, an X propagated from an uninitialised register |
| Parameters | a value inside the legal range that breaks a width, an index or a generate branch |
| Error handling | an error that is not reported, an error that hangs the bus, a recovery that leaves a stale state |

`scripts/vlsit_rtl_deep_check.py` finds some of these structurally (latch, missing default,
blocking assignment in `always_ff`, multiple drivers, reset without a synchroniser); its output is
an input to the analysis, not a substitute for it.

## 4. Label the confidence

- `FACT`: the defect is shown by the code itself with a concrete trigger, by a simulation trace or
  by a tool log.
- `INFERENCE`: the defect is reasoned from the code but not yet shown; the `Confirm:` field names
  the directed test, assertion or formal property that would show it, and the test can be run in
  step 9 after the user approves (R-024).

## 5. Write it in the report

The final report `vlsit_impl_<YYYY-MM-DD>.md` holds, in order: the summary with the item and
potential-bug counts, section 2 "Review items" (one `### RI-NN` per item), section 3 "Potential
bugs" (one `### PB-NN` per bug, or the statement "No potential bug found" with the reason),
section 4 "Findings", section 5 "Actions" and section 6 "Limits". `vlsit_review_report.py check`
fails a report whose item has no RTL location, a behaviour analysis shorter than 150 characters,
an issue without a related PB or F ID, or a potential bug that no item refers to.
