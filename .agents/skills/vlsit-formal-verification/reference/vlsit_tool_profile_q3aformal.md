# Q3AFORMAL SVA keyword profile

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Bounded Model Checking (BMC); Property Directed Reachability (PDR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

<!-- VLSIT_TOC_START -->
**Contents**

- [Where the profile comes from](#where-the-profile-comes-from)
- [The three groups](#the-three-groups)
- [The opt-in profile Q3A-P0-R0.10](#the-opt-in-profile-q3a-p0-r010)
- [RTL constructs and profile selection](#rtl-constructs-and-profile-selection)
- [Incremental bounded model checking (bmc-sweep)](#incremental-bounded-model-checking-bmc-sweep)
- [Startup reset fix and frame counting](#startup-reset-fix-and-frame-counting)
- [Start state and manifest directives](#start-state-and-manifest-directives)
- [Event Mask behavior met on a real IP](#event-mask-behavior-met-on-a-real-ip)
- [Reset without `disable iff`](#reset-without-disable-iff)
- [Results and statuses of the tool](#results-and-statuses-of-the-tool)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-017 to R-022, R-044). The machine-readable profile is [vlsit_tool_profile_q3aformal.json](vlsit_tool_profile_q3aformal.json); `scripts/vlsit_sva_lint.py` (SVA keywords) and `scripts/vlsit_formal_rtl_profile.py` (RTL constructs) read it. This page explains it.

## Where the profile comes from

| Item | Value |
|---|---|
| Tool | Q3AFORMAL, `https://github.com/nguyenquanicd/Q3AFORMAL` (Apache License 2.0) |
| Documents | `q3aformal/prototype/corpus/conformance-matrix.csv`, `q3aformal/specs/003-phase1-block-mvp/plan.md`, `q3aformal/specs/005-phase3-profile-expansion/*`, `q3aformal/USER_GUIDE.md`, `q3aformal/docs/Q3AFORMAL_REVIEW_AND_OPTIMIZATION.md` (repository commits e66405a and 011ca5e) |
| Released baseline profile | `Q3A-P0-R0.9.1`: two-valued data, one positive-edge clock, finite sequences. `option profile Q3A-P0-R0.10` is an opt-in two-state product profile that adds arithmetic and bit-vector operators with the same commands (`prove`, `bmc-sweep`) and no build flag |
| Tested with the tool | Yes, on 2026-12-09: 156 SVA probes (`reference/vlsit_tool_probes_q3aformal.json`) and 121 RTL probe designs under four profiles (`reference/vlsit_tool_probes_rtl_q3aformal.json`, 484 runs) matched on a source build of commit 011ca5e (g++ 16.2.0, build `d5eeed3a...452d`, all five development profiles). This is a source build, not a released package. The R17 Preview package of commit 33f2e4a (`d55ec8c1...5384`) matched on 2026-12-07 but rejects O-03 in Event Mask. Earlier builds matched the smaller probe sets of their date |
| User confirmed | `pending`: the user confirms the profile once per project (R-019) |

Run the probes again for another build or version with `scripts/vlsit_formal_run.py probe` (workflow step 3), and always before relying on a row marked from the documents only; a mismatch means the profile row or the build is wrong, and the profile is corrected before any SVA is written (R-020).

## The three groups

### ALLOWED (released baseline profile)

| ID | Keyword or construct | Use |
|---|---|---|
| A-01 | `assert property`, `assume property`, `cover property` | Always labeled `as_`, `am_`, `c_` |
| A-02 | `@(posedge <clock>)` | One clock, the clock of the design registers |
| A-03 | `\|->`, `\|=>` | Overlapped and non-overlapped implication |
| A-04 | `##N`, `##[m:n]` | Constant delay and finite range; N, m, n are literals or parameters |
| A-05 | `[*N]`, `[*m:n]` | Positive exact and bounded repetition, 1 <= m <= n; the bounded checks reject ranges that expand to more than 4096 paths |
| A-06 | `$past(e)`, `$past(e, N)` | N a positive constant; no gating or clock argument |
| A-07 | named property without formal arguments | Explicit clock, referenced by its bare name |
| A-08 | `bind` of an input-only monitor, `$root.<top>.<signal>` | Standalone SVA files and reference models. A property inside a bound monitor is addressed as `<instance>.<label>` (inventory column `instance`); the bare label gives `SETUP_ERROR`. `dev-prove-four-state` rejects standalone assertions and binds, so its properties are written inside the top module (A-11) |
| A-09 | packed logic expressions | `+ - & \| ^ ~ ! && \|\| == != < <= > >= ?:`, concatenation, constant selects, constant-distance `<<` `>>`, parameters. **Not** reductions, `>>>`, `<<<`, casts, `* / % **`, `=== !==` (opt-in, see below; corrected 2026-12-03 after the probes) |
| A-10 | `$clog2(constant)`, `$signed`, `$unsigned` | Tool-verified |
| A-11 | wrapper module as the top, with the design instantiated inside | The standard form (R-047): read by every profile, the design untouched |

### OPT-IN (development profiles; R-019)

| ID | Keyword | Profile | Build flag | Command |
|---|---|---|---|---|
| O-01 | `$rose $fell $stable $changed` | `Q3A-SAMPLED-VALUE-DEVELOPMENT`, four-state or Event Mask | the flag of the profile | `prove`, `dev-prove-four-state` or `dev-*-events` |
| O-02 | `$onehot $onehot0 $countones` | `Q3A-SAMPLED-VALUE-DEVELOPMENT`, four-state or Event Mask | same | same |
| O-03 | `and or intersect first_match` | `Q3A-FOUR-STATE-DEVELOPMENT` or Event Mask (commit 011ca5e or later) | the flag of the profile | `dev-prove-four-state` or `dev-*-events` |
| O-04 | named `sequence` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-05 | `s_eventually` after `\|->` or `\|=>` | `Q3A-LIVENESS-DEVELOPMENT` | `-EnableDevelopmentLiveness` | `dev-check-liveness` |
| O-06 | `'x`, `'z` literals, `==?`, `!=?` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-07 | `/`, `%` | `Q3A-P0-R0.10` or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-08 | `*` | `Q3A-P0-R0.10`, four-state or Event Mask | none for R0.10 | `prove`, `dev-prove-four-state` or `dev-*-events` |
| O-09 | `===`, `!==` | `Q3A-P0-R0.10` (two-state) or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-10 | `$isunknown` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-11 | several clocks, one clock per property | `Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT` | `-EnableDevelopmentEventMask` | `dev-check-events`, `dev-prove-events` |
| O-12 | `disable iff`, only for a property inside a module (inline or a bound checker module) | `Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT` | same | `dev-check-events`, `dev-prove-events` |
| O-13 | `negedge` as the one common edge of the design and the properties | four-state or Event Mask | the flag of the profile | `dev-prove-four-state` or `dev-*-events` |
| O-14 | `**` (integral power) | `Q3A-P0-R0.10` | none | `prove` |
| O-15 | `>>>`, `<<<` | `Q3A-P0-R0.10`, four-state or Event Mask | none for R0.10 | `prove`, `dev-prove-four-state` or `dev-*-events` |
| O-16 | unary reductions `&v ~&v \|v ~\|v ^v ~^v` | `Q3A-P0-R0.10`, Event Mask or four-state | none for R0.10 | `prove`, `dev-*-events` or `dev-prove-four-state` |
| O-17 | size casts `N'(e)`, `$bits(s)'(e)` (the `$bits` form only inside a module) | `Q3A-P0-R0.10`, sampled-value, four-state or Event Mask | none for R0.10 | `prove`, `dev-prove-four-state` or `dev-*-events` |
| O-18 | action block `else $error(...)` with literal or `$time` arguments only; diagnostic, it changes no verdict | four-state or Event Mask | the flag of the profile | `dev-prove-four-state` or `dev-*-events` |
| O-19 | `inside` | four-state or Event Mask | same | same |
| O-20 | unsized based literal such as `'h3` | four-state or Event Mask | same | same |
| O-21 | indexed part select `[b +: w]`, `[b -: w]` | `Q3A-P0-R0.10`, four-state or Event Mask | none for R0.10 | `prove`, `dev-prove-four-state` or `dev-*-events` |
| O-22 | `throughout within` | `Q3A-FOUR-STATE-DEVELOPMENT` | `-EnableDevelopmentFourState` | `dev-prove-four-state` |
| O-23 | unpacked array in a reference model | four-state or Event Mask | the flag of the profile | `dev-prove-four-state` or `dev-*-events` |
| O-24 | a property inside a `generate` loop | four-state or Event Mask | same | same |

O-11 and O-13 were rejected by the earlier R17 Preview build `a0637da9...` (2026-12-02); the package of commit 33f2e4a accepts both. Run the probes on the user's build before planning with them (R-019, R-020). Two limits of the current build: Event Mask rejects `throughout` and `within` (O-22), and it accepts `/` and `%` in a property only with constant operands or an unsigned power-of-two divisor. Its unbounded proof (`dev-prove-events`) also rejects a sequence whose last sample lies more than 128 samples after the first.

The Event Mask profile adds several clock domains and asynchronous reset: each property samples on its own clock, the RTL may use `always_ff @(posedge clk or negedge rst_n)`, the manifest declares `initial_reset` or a per-domain `reset ... clock DOMAIN` sequence, and `disable iff` is accepted for a property written inside a module, as in the tool's AXI2TLUL `axi2tlul_sva_eventmask.sv`. The probes showed that the same `disable iff` in a standalone `$root` property file is rejected. A common falling edge is also accepted in this profile, with one clock or several (O-13). The build does not reject properties of mixed edges, so R-025 and the lint do. Its properties are checked with `dev-check-events` (bounded, `--frames N`) and `dev-prove-events` (unbounded) and revalidated with `dev-verify-events` and `dev-verify-event-proof`.

The four-state, liveness and Event Mask profiles are checked by their own commands, not by `prove`: a project that opts in to them cannot be proven with the PDR or BMC engines of the baseline command. Plan those properties as a separate group with their own configuration (R-016), and keep the inline-property form that those commands read (the property inside the top module). The probes confirmed that `prove` accepts the sampled-value keywords and rejects the four-state and liveness ones with the message `... requires a four-state development command` or `s_eventually requires dev-check-liveness`.

### FORBIDDEN (R-018)

`accept_on`/`reject_on`, and `disable iff` outside O-12; goto repetition `[->`; nonconsecutive repetition `[=`; unbounded repetition or delay (`[*]`, `[+]`, `$`); zero-count or zero-minimum repetition; `negedge` clocks outside O-13; event lists and qualifiers (`or`, `iff`, a comma in the clock event); a second clock outside O-11; a mixture of rising and falling edges; local variables; two implication operators in one property; `$past(e, 0)`; a select of a function result; an unsized `1` as a sequence term; `endproperty : name`; `.*`; a declaration initializer in a reference model; a property with formal arguments; `until`, `s_until`, `always`, `nexttime`, `eventually`, `strong`, `weak`, `implies`, `not`; property-level `if` and `case`; `.triggered` and `.matched`; immediate assertions, `cover sequence`, `restrict`, `expect`; action blocks other than `else $error` under O-18; clocking blocks, `checker`, `let`; `->` and `<->`; real numbers.

### UNLISTED (R-020)

Any other keyword, operator or system function, for example `$sampled`, `$isunknown` without the four-state profile, `$countbits` or `$stable` with a gated argument. It is forbidden until the tool's documentation or a probe confirms it and the user approves the promotion; the promotion adds a row to the profile with its source and date.

## The opt-in profile Q3A-P0-R0.10

`Q3A-P0-R0.10` is a two-state product profile, not a development build: the line `option profile Q3A-P0-R0.10` in a version 2 manifest is enough, and the same commands (`prove`, `verify-pdr`, `bmc-sweep`) run it. It adds multiplication, division and remainder (a zero divisor gives an unconstrained result), integral power, two-state case equality, arithmetic shifts, unary reductions and size casts. A `$bits(signal)'(expr)` cast needs module or package scope, so it cannot appear in a standalone `$root` property file. Prefer it to the four-state profile when a property only needs these operators: it keeps PDR proofs and the baseline result statuses. The RTL rule ARI-05 of the VLSIT RTL rules still forbids `%` in synthesizable RTL; the SVA of this skill may use `%` only under this profile, as a checker expression.

## RTL constructs and profile selection

The profile that can load the design limits the keywords the properties may use, so choose it from the RTL first:

```sh
<python> "<skill folder>/scripts/vlsit_formal_rtl_profile.py" <rtl files or folders>
<python> "<skill folder>/scripts/vlsit_formal_rtl_profile.py" <rtl> --exe <tool> --top <module> --clock <signal> --work <new folder>
```

The first form reads the RTL as text, lists each construct of the table below with its file and line, and names the profiles that accept all of them, in the order `Q3A-P0-R0.9.1`, `Q3A-P0-R0.10`, Event Mask, four-state. It does not evaluate `` `ifdef ``, macros or generate conditions. The second form also loads the design in the tool under each profile with an always-true property. The plan records the first form (R-038). The second form runs the tool, so use it only after the plan is approved (R-028), before the properties; if it names another profile, update the plan and ask for approval again. Exit codes: 0 a profile accepts the design, 1 none does, 2 bad input.

Give the whole design, including the cells and libraries outside the IP folder. The tool also needs every port of an instance connected (write an unused output as `.port()`), and a profile can reject a large function expansion; with `--exe` the script prints a hint for these three cases, which the scan does not detect.

| ID | RTL construct | R0.9.1 | R0.10 | Four-state | Event Mask |
|---|---|---|---|---|---|
| T-01 | packed typedef alias and multidimensional packed signal | yes | yes | yes | yes |
| T-02 | packed struct, also nested | yes | yes | yes | yes |
| T-03 | enum, also in a packed struct | yes | yes | yes | yes |
| T-04 | package: types, constants, functions, import | yes | yes | yes | yes |
| T-05 | function automatic with packed vectors | yes | yes | yes | yes |
| T-06 | task automatic with packed vectors | yes | yes | yes | yes |
| T-07 | for loop with static bounds, generate for and if | yes | yes | yes | yes |
| T-08 | case, casez, unique and priority | yes | yes | yes | yes |
| T-09 | assignment pattern '{...} in an assignment | - | yes | yes | yes |
| T-10 | cast: N'(e), type'(e), int'(e) | - | yes | yes | yes |
| T-11 | packed union with members of equal width | - | yes | yes | yes |
| T-12 | struct-typed module port | - | yes | yes | yes |
| T-13 | run-time bit, element or indexed part select | - | yes | yes | yes |
| T-14 | multiplication outside a parameter, a range or a loop header | - | yes | yes | yes |
| T-15 | run-time division or remainder by another divisor | - | yes | yes | - |
| T-16 | arithmetic shift >>> and <<< | - | yes | yes | yes |
| T-17 | unary reduction operator | - | yes | yes | yes |
| T-18 | function with a struct or enum argument or result | - | - | yes | yes |
| T-19 | task with a struct or enum argument | - | - | - | yes |
| T-20 | unpacked array | - | - | yes | yes |
| T-21 | int or integer variable | - | - | yes | yes |
| T-22 | casex | - | - | yes | yes |
| T-23 | generate case | - | - | yes | yes |
| T-24 | inside operator | - | - | yes | yes |
| T-25 | streaming {<<{}} and {>>{}} as a source | - | - | yes | yes |
| T-26 | unsized based literal; string literal in an expression | - | - | yes | yes |
| T-27 | initial with a static immediate assertion | - | - | yes | yes |
| T-28 | asynchronous reset in a sensitivity list | - | - | yes | yes |
| T-29 | falling-edge process | - | - | yes | yes |
| T-30 | foreach | - | - | - | yes |
| T-31 | break and continue | - | - | - | yes |
| T-32 | always_latch | - | - | - | yes |
| T-33 | more than one clock | - | - | - | yes |
| T-34 | $display in a design process | - | - | yes | - |
| T-35 | unpacked struct | - | - | - | - |
| T-36 | unpacked or tagged union | - | - | - | - |
| T-37 | interface and modport | - | - | - | - |
| T-38 | class | - | - | - | - |
| T-39 | real values | - | - | - | - |
| T-40 | while, do, repeat and forever loops | - | - | - | - |
| T-41 | case ... inside | - | - | - | - |
| T-42 | non-automatic or void function, non-automatic task | - | - | - | - |
| T-43 | enum methods and $cast | - | - | - | - |
| T-44 | variable declaration initializer (logic q = 1'b0;) | - | - | - | - |
| T-45 | initial block other than a static immediate assertion | - | - | - | - |
| T-46 | power `**` in a value expression or an override | - | yes | - | - |
| T-47 | X or Z literal used as a value | - | - | yes | - |
| T-48 | constant division or remainder outside a parameter, range or loop header | - | yes | yes | yes |
| T-49 | constant power `**` in a parameter, a range or a loop header | - | yes | yes | yes |
| T-50 | division or remainder of a signal by a power-of-two constant | - | yes | yes | yes |

Notes:

- T-01: A typedef inside a generate block needs four-state or Event Mask.
- T-08: unique and priority add no exclusivity check to the model.
- T-09: A localparam pattern is accepted by every profile.
- T-14: The baseline folds a constant `*` only in a parameter declaration, a declaration range and a procedural for header.
- T-15: Event Mask accepts only a constant power-of-two divisor with an unsigned dividend (T-50).
- T-20: Event Mask treats it as a memory: one element per write, at most 64 cells and 4096 bits, no whole-array copy and no element-wise driven array port; four-state accepts both.
- T-28: Four-state needs --assume-binary-async-reset.
- T-33: Found by different clock names; confirm that they are different clocks.
- T-34: Only a separate display-only always_ff @(negedge ...) block; the scan does not evaluate `ifdef.
- T-44: A wire initializer and a port default are accepted.
- T-45: An initial block that only checks parameters with `$fatal` is rejected too. Set the start state with the manifest directives.
- T-46: Applies to constant operands too. The scan also reports a `**` in a generate-if condition here, although four-state and Event Mask accept that position.
- T-47: Event Mask accepts it only in a case default that it proves unreachable.
- T-49: The baseline rejects `**` everywhere, also in `[2**AW-1:0]`.

A "yes" means that a small probe design with the construct was accepted and a negated property failed on it; it is not a qualification of the construct. Four-state results are bounded (`dev-prove-four-state`), and a design with an asynchronous reset needs `--assume-binary-async-reset` there.

## Incremental bounded model checking (bmc-sweep)

`bmc-sweep PROJECT --property NAME --frames N [--bundle-dir DIR] [--timeout-ms N] [--memory-mib N]` checks one assertion or cover at every depth from 0 to N transitions, reusing the encoded frames, in `Q3A-P0-R0.9.1` or `Q3A-P0-R0.10`. It prints one JSON object per line; the last line is the result. Exit 0 means a replayed `BOUNDED_FAIL` or `COVERED`; exit 1 a bounded-only result (`BOUNDED_PASS`, `BOUNDED_COVER_MISS`) or an interrupted run. Temporal assumptions need `prove --engine bmc` instead. Only the latest source build has this command (it is not yet in a tagged release); `vlsit_formal_run.py run --engine sweep` uses it.

## Startup reset fix and frame counting

`--frames N` means N transitions and N+1 sampled frames. A fix after R151 (commit ffdbaef) corrected startup-reset witnesses (manifest `reset ... cycles N`) and the verification of bounded bundles; regenerate startup-reset bundles produced by R151 or earlier with a build that contains it. `--version` of current source builds also reports `pdr_invariant_schema` (3) next to `proof_artifact_schema` (2); record both in the report.

## Start state and manifest directives

Without a start-state directive the tool begins in any state: in the probes a true property failed and a cover that the design can never reach was `COVERED`. Every run on a design with state declares one (R-044). Which directive a profile accepts was probed on commit 011ca5e:

| Profile | `reset S active_low\|active_high cycles N` | `initial STATE VALUE` | Other |
|---|---|---|---|
| baseline and `Q3A-P0-R0.10` | accepted (1 to 32 cycles) | accepted | - |
| sampled-value | rejected | accepted | - |
| Event Mask | rejected in this form | accepted | `reset S active_low cycles N clock DOMAIN` followed by `reset_step DOMAIN` lines (`DOMAIN:fall` for a falling edge); `initial_reset` only for an asynchronous reset |
| four-state | rejected | the line is read, but the design still starts in any state | no usable directive: covers of these runs are not activation evidence |
| liveness | not probed | not probed | confirm on the build before planning |

`source_root "DIR"` (baseline) lets sources outside the manifest folder be used, from declared roots only.

`initial` names a sequential signal of the top module only; it cannot name a register inside an instance. In the wrapper form use `reset`; when a design register must be set with `initial` (the sampled-value profile rejects `reset`), keep the design as the top and bind a monitor.

A declared start state removes only the start-up part of the reset problem; a reset asserted later is still a free input, so a property that must hold across a later reset still needs the explicit conditions below or an assumption that the plan justifies (R-014, R-022).

## Event Mask behavior met on a real IP

Found on an APB I2S controller with two clocks and checked again on small designs with the source build of commit 011ca5e. Confirm them on another build.

| Behavior | What to do |
|---|---|
| `dev-check-events` answers `BOUNDED_INCOMPLETE` for any assertion with `\|=>` or `##`; a multi-cycle assumption also gives `WITNESS_PENDING_ASSUMPTION` | one-cycle checks (R-049) |
| `--model cone` gave the same verdicts as the full model and ran a property in about one second with 57 MB where the full model had stopped at its memory budget; it does not rescue every large property | the runner's default |
| the memory budget is the lower of the configured limit and half of the free memory at the start, so other programs change the result | check free memory; rerun only the stopped rows |
| `dev-check-events` and `dev-prove-events` take `--timeout-ms` but no `--parameter` | `parameter NAME VALUE` in the project |
| an unbounded proof of a whole IP with FIFO memories may not finish | plan a bounded check with its depth reason |
| an asynchronous reset can pulse between clock edges despite an `assume` | R-050 |
| an instance that leaves an output port out is an elaboration error | `.port()` in a copy (R-048) |
| simulation-only code (a `string` argument of a function) is not read, even in an unused branch of the elaboration | `define` the synthesis macro and add the cell models |
| `--elaborate-project` refuses an Event Mask project | load it with `properties PROJECT --json` |
| `dev-export-event-vcd PROJECT --property P --evidence-dir DIR` prints the witness as VCD | the runner saves it for a failure |
| one APB-like cycle takes two global steps when both clocks are free | include it in `depth_reason` |

Two clocks with asynchronous resets start from lines such as these (reset held for two edges of each clock):

```text
reset i_rst_n_a active_low cycles 2 clock i_clk_a
reset i_rst_n_b active_low cycles 2 clock i_clk_b
reset_step i_clk_a i_clk_b
reset_step none
reset_step i_clk_a i_clk_b
```

## Reset without `disable iff`

Write the reset into the property (R-022). The AXI2TLUL example of the tool repository uses the form:

```systemverilog
as_x: assert property (@(posedge $root.top.i_clk)
    $root.top.i_rst_n && <trigger> |=> !$root.top.i_rst_n || (<effects>));
```

The leading `i_rst_n` stops the check from starting during reset, and `!i_rst_n ||` in the consequent releases it when reset is asserted before the consequent completes. State in the plan which reset values the profile samples (the tool models the synchronous reset in each transition; without a start-state directive the initial state is unconstrained, and the history of `$past` starts invalid).

## Results and statuses of the tool

`prove` writes JSON on standard output. Exit code 0 is conclusive, 1 incomplete, 2 invalid input or an unsupported construct, 3 an engine or evidence error. Statuses seen: `PROVEN`, `COVERED`, `UNREACHABLE`, `BOUNDED_PASS`, `FAIL` (PDR counterexample), `BOUNDED_FAIL`, `BOUNDED_COVER_MISS`, `UNKNOWN`, `TIMEOUT`, `RESOURCE_LIMIT`, `UNSUPPORTED`, `SETUP_ERROR`, `ELABORATION_ERROR`; the four-state command reports `BOUNDED_PASS` and `COUNTEREXAMPLE`, the liveness command `NO_VIOLATION`; contradictory assumptions give `INCONSISTENT_MODEL_OR_ASSUMPTIONS`; the Event Mask commands report `BOUNDED_COMPLETE`, `BOUNDED_INCOMPLETE`, `COVERED`, `WITNESS_PENDING_ASSUMPTION`, `INCONCLUSIVE` or `REJECTED`. Equivalence and composition commands, which this skill does not use, report `EQUIVALENT`, `NOT_EQUIVALENT` and `UNPROVEN`. `vlsit_formal_run.py` maps them to the report classes `PROVEN`, `COVERED`, `UNREACHABLE`, `BOUNDED_PASS`, `NO_VIOLATION`, `FAILED`, `COVER_NOT_FOUND`, `INCONSISTENT_ASSUMPTIONS`, `INCONCLUSIVE`, `ERROR` and keeps the raw status next to the class.
