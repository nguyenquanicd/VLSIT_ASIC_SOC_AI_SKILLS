# Lint analysis guide

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-016 to R-020, R-024). Read it at step 8, before writing the analysis of a group.

## Who does what

| Work | Done by | Why |
|---|---|---|
| Locate the tool, build the command, run it, record the run | `vlsit_lint_run.py` | One right answer; must be reproducible |
| Classify log lines (blocking, degrading, info) | `vlsit_lint_log_scan.py` | Pattern matching over thousands of lines |
| Read the report into normalized records, fingerprint them | `vlsit_lint_parse.py` | One parser per tool, identical every time |
| Fingerprint the RTL, open and close phases | `vlsit_lint_phase.py open` | A hash decides whether the designer changed the RTL |
| Match violations across phases, count, group, ledger | `vlsit_lint_phase.py track` | Counting by reading drifts |
| RTL excerpts around violations | `vlsit_lint_phase.py excerpts` | Exact lines, no paraphrase |
| Report tables and FILL markers | `vlsit_lint_phase.py skeleton` | Tables must equal the data |
| Consistency and completeness check, freeze | `vlsit_lint_check.py check` | Proves the report before delivery |
| What a log problem means for the counts | model | Needs judgement of the tool setup |
| Merge groups with one root cause | model, applied by `regroup` | Needs reading of the code |
| Verdict, explanation, evidence, options, recommendation, risk | model | Needs design judgement |
| Questions to the designer | model | Needs knowledge of what is unknown |

## Verdicts

| Verdict | Meaning | Typical options |
|---|---|---|
| `real-bug` | The code does not do what the design needs (truncation that loses data, a multiple driver, an undriven output, a combinational loop) | fix RTL; there is no safe waiver |
| `mismatch-risk` | Simulation and synthesis can disagree (incomplete sensitivity, latch inference, blocking assignment in sequential logic, `casex`, X assignment that synthesis optimizes, missing default) | Fix RTL. COM-07 latch and confirmed COM-12/P35 bounds violations cannot be waived. Other findings require an equivalence or gate-level argument for any waiver. |
| `intent-ok` | The structure is intended and safe (an unused bit of a standard bus, a deliberate constant tie-off, a documented width extension) | waive with reason and condition; or make the intent explicit in RTL |
| `style` | Coding or naming convention only (a VLSIT RTL rule, a STARC naming rule); no functional effect | fix RTL when convenient; waive or tune the ruleset if the project does not enforce it |
| `setup-or-false-positive` | Caused by the lint setup, not the code (a missing define, a wrong top, a black box, a rule that does not apply to this design style) | fix the setup or the ruleset; rerun |
| `needs-designer-input` | The verdict depends on intent that the specification or the RTL does not state | ask in section `.6`, with the readings as options |

## Option catalogue

Give at least two options per group. Each states what changes, the effect and the risk.

- **Fix RTL** - a short code sketch of the change (never applied by the skill), the VLSIT rule it satisfies, and what to re-verify (simulation, CDC, synthesis).
- **Waive** - why the structure is safe, the condition under which the waiver stays valid (for example "while `PARA_W` stays 8"), and the waiver text in the syntax of the tool (`waive -rule ... -file ... -line ...` for SpyGlass, `/* verilator lint_off RULE */` for Verilator, and so on).
- **Change the lint setup** - the ruleset, define, parameter, top or filelist change, and why the current setup is wrong for this design.
- **Defer with recorded risk** - only for `style` or `intent-ok`, with the risk stated.

## Findings register and the designer decision

Section `.5` of each phase opens with the findings register (rule R-024): one row per group with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`. The skill fills `Proposed verdict` with the verdict and the recommended option and leaves `Engineer Confirmation` at `Pending`. The designer records which option was taken:

| Option taken by the designer | `Engineer Confirmation` | `Resolution` |
|---|---|---|
| Fix RTL | `Fix RTL` | commit or RTL revision |
| Change the lint setup | `Fix lint setup` | the ruleset, define, top or filelist change |
| Waive, or defer with recorded risk | `Waive` | the waiver text or the deferral record |
| None yet; the question of section `.6` is open | `Need more info` | the question |

A decided row needs the designer name and a `YYYY-MM-DD` date. The four designer columns are left out of the frozen hash, so a decision can be written after the phase was checked or closed. `vlsit_lint_check.py check --require-confirmation` fails while any row of any phase is `Pending`; run it at lint sign-off.

## Common rule families

The rule names differ per tool; the families are the same.

| Family | Examples of rule names | Usual verdict | VLSIT RTL rules |
|---|---|---|---|
| Width mismatch, truncation, extension | SpyGlass W164a/W164b/W116, Verilator WIDTHTRUNC/WIDTHEXPAND | `real-bug` when data is lost; else `style` | ARI-01, ARI-02, ARI-03 |
| Latch inference, incomplete assignment | SpyGlass W415/LatchInferred, Verilator LATCH | `mismatch-risk` or `real-bug` | COM-02, COM-07 |
| Incomplete case, missing default | Verilator CASEINCOMPLETE, SpyGlass W69 | `mismatch-risk` | COM-03, COM-04 |
| Multiple drivers | SpyGlass W123/MultiDriven, Verilator MULTIDRIVEN | `real-bug` | COM-01, SEQ-01 |
| Undriven, unused, unconnected | SpyGlass W528/W240/W287, Verilator UNDRIVEN/UNUSED/PINMISSING | `real-bug` for an undriven used signal or output; `intent-ok` or `style` for an unused one | TYP-06, HIE-03, P30 |
| Combinational loop | SpyGlass CombLoop, Verilator UNOPTFLAT | `real-bug` (UNOPTFLAT can be a false loop through bits; check the bits) | COM-05 |
| Blocking or nonblocking misuse | Verilator BLKSEQ/COMBDLY, SpyGlass W336 | `mismatch-risk` | SEQ-01, COM-01 |
| Sensitivity list | SpyGlass W122/W456 | `mismatch-risk` | COM-01 (use `always_comb`) |
| Clock and reset usage | SpyGlass clock/reset rules, Verilator SYNCASYNCNET | `real-bug` or `needs-designer-input` | RST-01, CLK-01 to CLK-04 |
| Out-of-range index | Verilator SELRANGE, SpyGlass W498 | `real-bug` unless the index is provably in range | ARI-01 |
| Implicit net, undeclared identifier | Verilator IMPLICIT, SpyGlass W121 | `real-bug` | TYP-03 |
| Naming and style | STARC, Verible rules | `style` | NAM-*, PRT-*, CMT-* |

## Writing an analysis block

1. Read the excerpt; open the file when the cause is outside the excerpt (a declaration, a parameter).
2. Decide the verdict from the code, not from the tool message.
3. Explanation: what the rule detects, why this code triggers it, and the hardware consequence (the gate-level structure, the simulation-synthesis difference, the data lost).
4. RTL evidence: `file:line` and what the code does there.
5. Options, recommendation with the reason, and the risk if left unresolved.
6. When one group holds several root causes, split the explanation per root cause; when several groups share one cause, merge them with `regroup` before the skeleton.

## Closure assessment of the previous phase

Compare the fixed, remaining, new and reopened counts with the recommendations of the previous phase. A new violation in a modified file is a likely regression of the fix; name it. A reopened violation means a fix was reverted or a waiver was dropped.
