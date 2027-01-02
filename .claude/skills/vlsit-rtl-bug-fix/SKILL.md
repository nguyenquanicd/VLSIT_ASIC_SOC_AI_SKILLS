---
name: vlsit-rtl-bug-fix
description: Fix one confirmed RTL bug from a bug report - reproduce it, analyze the RTL and the full requirement, sweep for similar bugs, apply a minimal approved fix, check lint, verify with at most five testcases with a fail-before/pass-after pair, update the specification, README and bug report, and confirm the bug. Use when the user asks to fix a bug, close a bug or act on a Fix RTL decision.
compatibility: Windows PowerShell 5.1 or POSIX sh on Linux or macOS. Python 3.8 or later, standard library only. Uses the project's own simulator and lint tool (for example Verilator) and git. No network access and no installation.
---

# RTL bug fix

Fixes one Register-Transfer Level (RTL) bug that an engineer has confirmed as `Fix RTL` in the project's bug report. The skill reproduces the failure, traces the root cause and every related signal, checks the whole requirement and similar code for the same defect, changes the RTL minimally after the user approves the plan, then proves the fix with lint and at most five focused testcases before it updates the documents and closes the bug. It does not run a large regression, does not decide a bug's classification on its own, and does not push.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

Terms used here: finite-state machine (FSM), SystemVerilog Assertion (SVA), device under test (DUT). The [guide](reference/vlsit_bugfix_guide.md) has the glossary.

<!-- VLSIT_CHECKLIST_START -->
Apply ARI-06, COM-07 and COM-12/P35 even with a custom project rule file. Reject `===`, `!==`, `==?` and `!=?` in synthesizable code. Use sized binary comparison or an explicit mask. Inspect every read and write for the full vector or array bounds, including each dimension and each indexed slice. Require a guard or a proven bound for runtime indexes. Elaborate and lint the approved configuration matrix with every legal option and synthesis branch represented. Treat latch and confirmed out-of-range findings as errors, with no waiver. Keep per-configuration evidence.

## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python and the project tools
- [ ] 3. Intake the bug (rules: R-003)
- [ ] 4. Reproduce on the unmodified RTL (rules: R-004, R-005)
- [ ] 5. Analyze the RTL deeply (rules: R-006)
- [ ] 6. Check the whole requirement (rules: R-007)
- [ ] 7. Sweep for similar bugs (rules: R-008, R-018)
- [ ] 8. Write the fix plan and stop for approval (rules: R-009)
- [ ] 9. Fix the RTL (rules: R-010)
- [ ] 10. Lint (rules: R-012)
- [ ] 11. Verify with at most five testcases (rules: R-014, R-013)
- [ ] 12. Update the documents, commit after asking, close (rules: R-015, R-016, R-017, R-018)
- [ ] 13. Verify against the rules and report (rules: R-001 to R-018, R-001)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

Work folder: `<IP root>/bug_fix/<BUG-ID>/`, called `<work>` below. Keep the ledger, the tool outputs and the fix plan there.

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python and the project tools

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS; each prints the path of a working Python (`<python>`) or reports it missing. Run an installer only with approval. Then find the simulation and lint commands: the bug's Reproduction field, the project README or the run scripts. Ask the user when none of them gives a command; never guess one.

### 3. Intake the bug

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" intake <bug report> --bug <BUG-ID>
```

Exit 0 means `Fix RTL` and continue. Exit 4 means another decision: stop the RTL steps and report (R-003). Exit 1 lists missing fields: ask the user for them. Read [reference/vlsit_bug_report_format.md](reference/vlsit_bug_report_format.md) when the report format is unfamiliar.

### 4. Reproduce on the unmodified RTL

Run the bug's testcase with its configuration and seed, and record it:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" runs add --ledger <work>/runs.json --test <T> --config <C> --seed <S> --rtl before --result FAIL --run-id <id>
```

Also save the baseline lint log of the unmodified RTL in every parameter branch (`<work>/lint_before_<branch>.log`). If the test passes, stop: check the reference model, the stimulus and the specification, and propose a reclassification to the user (R-004, R-005).

### 5. Analyze the RTL deeply

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" xref <rtl folder> --signal <sig> [--signal <sig2> ...]
```

Cross-reference the signals of the symptom and every signal the fix may touch. From the output, trace the cause to `file:line`: drivers, readers, the FSM states, reset values and every parameter branch (R-006). Follow the analysis checklist in the [guide](reference/vlsit_bugfix_guide.md).

### 6. Check the whole requirement

Read every clause of each requirement the bug cites, and the assertions and waveforms that refer to it. Record each clause as covered by the reported scenario, a newly found case, or out of scope (R-007).

### 7. Sweep for similar bugs

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" similar <rtl folder> --pattern "<regex>"
```

Search sibling modules (for example the FSM on the other clock side), shared logic and other instances of the coding pattern. Record each hit as part of this fix, a new `Pending` bug, or not a defect with the reason (R-008). A new bug goes to `bug_report/vlsit_<ip>_bug_fix.md`, created with `vlsit_bug_report.py init --step bug_fix` and extended with `add` (R-018); see [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md).

### 8. Write the fix plan and stop for approval

Write `<work>/fix_plan.md` from the template in the [guide](reference/vlsit_bugfix_guide.md): root cause, minimal change, touched signals, side effects with risk, specification and README impact, new stimulus or reference-model changes, the testcases (at most five) and configurations, and the files to change. Present it and wait for approval (R-009).

### 9. Fix the RTL

Change only what the plan names (R-010). Copy the result to every RTL copy and confirm:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" sync <rtl file> <copy> [<copy> ...]
```

### 10. Lint

Run the same lint command on the fixed RTL in every touched parameter branch and compare:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" lint-diff <work>/lint_before_<branch>.log <work>/lint_after_<branch>.log
```

Fix every `NEW` warning or explain it to the user before going on (R-012).

### 11. Verify with at most five testcases

Run the bug's testcase on the fixed RTL first, then the neighbor testcases of the plan. When the existing stimulus cannot reach a newly found case, add the stimulus, reference-model behavior and coverage bin, and show that it fails on the old RTL (R-014). Record every run with `runs add`; exit 4 means the budget is used (R-013). Finish with:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" runs check --ledger <work>/runs.json
```

### 12. Update the documents, commit after asking, close

Update the specification, the README when it describes the behavior, and the bug report: Evidence with the run IDs, Resolution, Status, the index row, the summary counts and the version (R-015). Ask the user before committing; when they agree, commit only the plan files on branch `fix/<bug-id>` and do not push (R-016). Write the commit hash into the Resolution, then:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_bug_fix.py" close-check <bug report> --bug <BUG-ID> --ledger <work>/runs.json
```

Mark the bug Closed only when it passes (R-017). Then rebuild the index and the counts of the step report and update the overall report `spec/VLSIT_<IP>_BUG_REPORT.md` (R-018), also when the bug stays open:

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <bug report>
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <bug report>
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step bug_fix --note "<BUG-ID>: <result>"
```

For an older report outside `bug_report/`, ask the user before moving its bugs to the new folder.

### 13. Verify against the rules and report

Check the result against every rule ID R-001 to R-018 in [rule.md](rule.md): run the checks that name a script and inspect the rest by hand. Report the root cause, the change, the similar-bug outcomes, the lint and ledger results, the documents changed, the commit, and plainly what was not run (R-001).

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_bugfix_guide.md](reference/vlsit_bugfix_guide.md) | Steps 5 to 11: analysis checklist, side-effect patterns, choosing the five testcases, fix plan template, glossary |
| [reference/vlsit_bug_report_format.md](reference/vlsit_bug_report_format.md) | Step 3 and step 12: fields of the bug report, decisions and closing rules |
| [reference/samples/vlsit_sample_bug_report.md](reference/samples/vlsit_sample_bug_report.md), [vlsit_sample_fsm.sv](reference/samples/vlsit_sample_fsm.sv), [vlsit_sample_lint_before.log](reference/samples/vlsit_sample_lint_before.log), [vlsit_sample_lint_after.log](reference/samples/vlsit_sample_lint_after.log) | Only to run or extend the self-test |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Steps 7 and 12: folder, file names, bug fields, decisions and the overall report |

## Scripts

Run them as `<python> "<skill folder>/scripts/<script>.py" <action>`. All are Python-only, standard library, no network.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_rtl_bug_fix.py` | Steps 3 to 12: `intake`, `runs add`, `xref`, `similar`, `sync`, `lint-diff`, `runs check`, `close-check`; exit 4 is a gate refusal |
| `scripts/vlsit_test_rtl_bug_fix.py` | After any change of the script or the samples; must end with OK |
| `scripts/vlsit_bug_report.py` | Steps 7 and 12: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

## Output

- The fixed RTL and its synchronized copies, the updated specification, README and bug report, and new stimulus, reference-model or coverage changes when the plan needs them.
- `<work>/runs.json` (testcase ledger), `<work>/fix_plan.md`, and the saved `xref`, `similar` and lint outputs.
- One commit on branch `fix/<bug-id>` after the user agrees; nothing is pushed.
- The final report to the user, in their language, as described in step 13.
