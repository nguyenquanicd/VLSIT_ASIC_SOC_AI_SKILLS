# Q3AFORMAL SVA keyword profile

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Bounded Model Checking (BMC); Property Directed Reachability (PDR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

<!-- VLSIT_TOC_START -->
**Contents**

- [Where the profile comes from](#where-the-profile-comes-from)
- [The three groups](#the-three-groups)
- [The opt-in profile Q3A-P0-R0.10](#the-opt-in-profile-q3a-p0-r010)
- [Incremental bounded model checking (bmc-sweep)](#incremental-bounded-model-checking-bmc-sweep)
- [Startup reset fix and frame counting](#startup-reset-fix-and-frame-counting)
- [Manifest directives that replace property workarounds](#manifest-directives-that-replace-property-workarounds)
- [Reset without `disable iff`](#reset-without-disable-iff)
- [Results and statuses of the tool](#results-and-statuses-of-the-tool)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-017 to R-022). The machine-readable profile is [vlsit_tool_profile_q3aformal.json](vlsit_tool_profile_q3aformal.json); `scripts/vlsit_sva_lint.py` reads it. This page explains it.

## Where the profile comes from

| Item | Value |
|---|---|
| Tool | Q3AFORMAL, `https://github.com/nguyenquanicd/Q3AFORMAL` (Apache License 2.0) |
| Documents | `q3aformal/prototype/corpus/conformance-matrix.csv`, `q3aformal/specs/003-phase1-block-mvp/plan.md`, `q3aformal/specs/005-phase3-profile-expansion/*`, `q3aformal/USER_GUIDE.md`, `q3aformal/docs/Q3AFORMAL_REVIEW_AND_OPTIMIZATION.md` (repository commit e66405a; R17 Preview, R151 and the latest source build) |
| Released baseline profile | `Q3A-P0-R0.9.1`: two-valued data, one positive-edge clock, finite sequences. `option profile Q3A-P0-R0.10` is an opt-in two-state product profile that adds arithmetic and bit-vector operators with the same commands (`prove`, `bmc-sweep`) and no build flag |
| Tested with the tool | Yes: 72 probes (`reference/vlsit_tool_probes_q3aformal.json`) matched on the latest source build `d479a763...428c2` (commit e66405a plus local changes, all development profiles) on 2026-12-03. The R151 development build matched the first 61; the R17 Preview build matched 59 of those (it lacks O-11 and O-13). Q3A-P0-R0.10 was also accepted by R17 and R151 |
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
| A-05 | `[*N]`, `[*m:n]` | Positive exact and bounded repetition, 1 <= m <= n; at most 10000 lowered terms |
| A-06 | `$past(e)`, `$past(e, N)` | N a positive constant; no gating or clock argument |
| A-07 | named property without formal arguments | Explicit clock, referenced by its bare name |
| A-08 | `bind` of an input-only monitor, `$root.<top>.<signal>` | Standalone SVA files |
| A-09 | packed logic expressions | `+ - & \| ^ ~ ! && \|\| == != < <= > >= ?:`, concatenation, constant selects, constant-distance `<<` `>>`, parameters. **Not** reductions, `>>>`, `<<<`, casts, `* / % **`, `=== !==` (opt-in, see below; corrected 2026-12-03 after the probes) |
| A-10 | `$clog2(constant)`, `$signed`, `$unsigned` | Tool-verified |

### OPT-IN (development profiles; R-019)

| ID | Keyword | Profile | Build flag | Command |
|---|---|---|---|---|
| O-01 | `$rose $fell $stable $changed` | `Q3A-SAMPLED-VALUE-DEVELOPMENT` | `-EnableDevelopmentSampledValues` | `prove` |
| O-02 | `$onehot $onehot0 $countones` | `Q3A-SAMPLED-VALUE-DEVELOPMENT` | same | `prove` |
| O-03 | `and or intersect throughout within first_match` | `Q3A-FOUR-STATE-DEVELOPMENT` | `-EnableDevelopmentFourState` | `dev-prove-four-state` |
| O-04 | named `sequence` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-05 | `s_eventually` after `\|->` or `\|=>` | `Q3A-LIVENESS-DEVELOPMENT` | `-EnableDevelopmentLiveness` | `dev-check-liveness` |
| O-06 | `'x`, `'z` literals, `==?`, `!=?` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-07 | `/`, `%` | `Q3A-P0-R0.10` or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-08 | `*` | `Q3A-P0-R0.10` or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-09 | `===`, `!==` | `Q3A-P0-R0.10` (two-state) or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-10 | `$isunknown` | `Q3A-FOUR-STATE-DEVELOPMENT` | same | `dev-prove-four-state` |
| O-11 | several clocks, one clock per property | `Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT` | `-EnableDevelopmentEventMask` | `dev-check-events`, `dev-prove-events` |
| O-12 | `disable iff`, only for a property inside a module (inline or a bound checker module) | `Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT` | same | `dev-check-events`, `dev-prove-events` |
| O-13 | `negedge` as the one common edge of the design and the properties | `Q3A-FOUR-STATE-DEVELOPMENT` | `-EnableDevelopmentFourState` | `dev-prove-four-state` |
| O-14 | `**` (integral power) | `Q3A-P0-R0.10` | none | `prove` |
| O-15 | `>>>`, `<<<` | `Q3A-P0-R0.10` or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |
| O-16 | unary reductions `&v ~&v \|v ~\|v ^v ~^v` | `Q3A-P0-R0.10`, Event Mask or four-state | none for R0.10 | `prove`, `dev-*-events` or `dev-prove-four-state` |
| O-17 | size casts `N'(e)`, `$bits(s)'(e)` (the `$bits` form only inside a module) | `Q3A-P0-R0.10` or `Q3A-FOUR-STATE-DEVELOPMENT` | none for R0.10 | `prove` or `dev-prove-four-state` |

O-11 and O-13 need the R151 development build: the R17 Preview build rejected both probes on 2026-12-02 (59 of the 61 probes matched on R17). Run the probes on the user's build before planning with them (R-019, R-020).

The Event Mask profile (R151) adds several clock domains and asynchronous reset: each property samples on its own clock, the RTL may use `always_ff @(posedge clk or negedge rst_n)`, the manifest declares `initial_reset` or a per-domain `reset ... clock DOMAIN` sequence, and `disable iff` is accepted for a property written inside a module, as in the tool's AXI2TLUL `axi2tlul_sva_eventmask.sv`. The probes showed that the same `disable iff` in a standalone `$root` property file is rejected, and that a falling-edge clock is rejected in this profile. Its properties are checked with `dev-check-events` (bounded, `--frames N`) and `dev-prove-events` (unbounded) and revalidated with `dev-verify-events` and `dev-verify-event-proof`.

The four-state, liveness and Event Mask profiles are checked by their own commands, not by `prove`: a project that opts in to them cannot be proven with the PDR or BMC engines of the baseline command. Plan those properties as a separate group with their own configuration (R-016), and keep the inline-property form that those commands read (the property inside the top module). The probes confirmed that `prove` accepts the sampled-value keywords and rejects the four-state and liveness ones with the message `... requires a four-state development command` or `s_eventually requires dev-check-liveness`.

### FORBIDDEN (R-018)

`accept_on`/`reject_on`, and `disable iff` outside O-12; goto repetition `[->`; nonconsecutive repetition `[=`; unbounded repetition or delay (`[*]`, `[+]`, `$`); zero-count or zero-minimum repetition; `negedge` clocks outside O-13; event lists and qualifiers (`or`, `iff`, a comma in the clock event); a second clock outside O-11; a mixture of rising and falling edges; local variables; a property with formal arguments; `until`, `s_until`, `always`, `nexttime`, `eventually`, `strong`, `weak`, `implies`, `not`; property-level `if` and `case`; `.triggered` and `.matched`; immediate assertions, `cover sequence`, `restrict`, `expect`; action blocks (`else $error`); clocking blocks, `checker`, `let`; `->` and `<->`; real numbers and `**`.

### UNLISTED (R-020)

Any other keyword, operator or system function, for example `$sampled`, `$isunknown` without the four-state profile, `$countbits` or `$stable` with a gated argument. It is forbidden until the tool's documentation or a probe confirms it and the user approves the promotion; the promotion adds a row to the profile with its source and date.

## The opt-in profile Q3A-P0-R0.10

`Q3A-P0-R0.10` is a two-state product profile, not a development build: the line `option profile Q3A-P0-R0.10` in a version 2 manifest is enough, and the same commands (`prove`, `verify-pdr`, `bmc-sweep`) run it. It adds multiplication, division and remainder (a zero divisor gives an unconstrained result), integral power, two-state case equality, arithmetic shifts, unary reductions and size casts. A `$bits(signal)'(expr)` cast needs module or package scope, so it cannot appear in a standalone `$root` property file. Prefer it to the four-state profile when a property only needs these operators: it keeps PDR proofs and the baseline result statuses. The RTL rule ARI-05 of the VLSIT RTL rules still forbids `%` in synthesizable RTL; the SVA of this skill may use `%` only under this profile, as a checker expression.

## Incremental bounded model checking (bmc-sweep)

`bmc-sweep PROJECT --property NAME --frames N [--bundle-dir DIR] [--timeout-ms N] [--memory-mib N]` checks one assertion or cover at every depth from 0 to N transitions, reusing the encoded frames, in `Q3A-P0-R0.9.1` or `Q3A-P0-R0.10`. It prints one JSON object per line; the last line is the result. Exit 0 means a replayed `BOUNDED_FAIL` or `COVERED`; exit 1 a bounded-only result (`BOUNDED_PASS`, `BOUNDED_COVER_MISS`) or an interrupted run. Temporal assumptions need `prove --engine bmc` instead. Only the latest source build has this command (it is not yet in a tagged release); `vlsit_formal_run.py run --engine sweep` uses it.

## Startup reset fix and frame counting

`--frames N` means N transitions and N+1 sampled frames. A fix after R151 (commit ffdbaef) corrected startup-reset witnesses (manifest `reset ... cycles N`) and the verification of bounded bundles; regenerate startup-reset bundles produced by R151 or earlier with a build that contains it. `--version` of current source builds also reports `pdr_invariant_schema` (3) next to `proof_artifact_schema` (2); record both in the report.

## Manifest directives that replace property workarounds

The released profile now accepts, in a version 2 manifest:

| Directive | Effect |
|---|---|
| `reset SIGNAL active_low\|active_high cycles N` | Every proof starts from the states reached after N reset edges (1 to 32); properties start sampling after the sequence |
| `initial STATE_SIGNAL VALUE` | Constrains a sequential state at frame zero for BMC, induction and PDR; it does not imply a reset |
| `source_root "DIR"` | Lets sources outside the manifest folder be used, from declared roots only |

A declared reset sequence removes the start-up part of the reset problem; a reset asserted later is still a free input, so a property that must hold across a later reset still needs the explicit conditions below or an assumption that the plan justifies (R-014, R-022).

## Reset without `disable iff`

Write the reset into the property (R-022). The AXI2TLUL example of the tool repository uses the form:

```systemverilog
as_x: assert property (@(posedge $root.top.i_clk)
    $root.top.i_rst_n && <trigger> |=> !$root.top.i_rst_n || (<effects>));
```

The leading `i_rst_n` stops the check from starting during reset, and `!i_rst_n ||` in the consequent releases it when reset is asserted before the consequent completes. State in the plan which reset values the profile samples (the tool models the synchronous reset in each transition; the RTL initial state is unconstrained and the history of `$past` starts invalid).

## Results and statuses of the tool

`prove` writes JSON on standard output. Exit code 0 is conclusive, 1 incomplete, 2 invalid input or an unsupported construct, 3 an engine or evidence error. Statuses seen: `PROVEN`, `COVERED`, `UNREACHABLE`, `BOUNDED_PASS`, `FAIL` (PDR counterexample), `BOUNDED_FAIL`, `BOUNDED_COVER_MISS`, `UNKNOWN`, `TIMEOUT`, `RESOURCE_LIMIT`, `UNSUPPORTED`, `SETUP_ERROR`, `ELABORATION_ERROR`; the four-state command reports `BOUNDED_PASS` and `COUNTEREXAMPLE`, the liveness command `NO_VIOLATION`; the Event Mask commands report `BOUNDED_COMPLETE`, `BOUNDED_INCOMPLETE`, `COVERED`, `INCONCLUSIVE` or `REJECTED`. Equivalence and composition commands, which this skill does not use, report `EQUIVALENT`, `NOT_EQUIVALENT` and `UNPROVEN`. `vlsit_formal_run.py` maps them to the report classes `PROVEN`, `COVERED`, `UNREACHABLE`, `BOUNDED_PASS`, `NO_VIOLATION`, `FAILED`, `COVER_NOT_FOUND`, `INCONCLUSIVE`, `ERROR` and keeps the raw status next to the class.
