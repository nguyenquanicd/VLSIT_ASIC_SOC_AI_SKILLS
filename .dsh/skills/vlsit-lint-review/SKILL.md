---
name: vlsit-lint-review
description: Run an RTL lint tool supplied by the user, parse its violation report and logs, analyse every violation against the RTL and explain it with handling options in a phased report without editing the RTL; after the designer fixes the RTL, re-run lint, close the phase and count the violations per phase. Use when the user asks for a lint run, lint review or lint sign-off.
compatibility: Python 3.8 or later using the standard library only, on Windows or Linux. Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python. The lint tool and its license are supplied by the user; no network access is needed.
---

# Lint review

This skill runs a Register-Transfer Level (RTL) lint tool that the user supplies, checks the run logs, parses the violations, reads the RTL behind each one and writes a report with a verdict, an explanation and handling options per violation group. It never edits the RTL: the designer decides and makes the fix. Each lint run on one RTL revision is a phase; when the designer submits revised RTL, the skill closes the phase, runs lint again in a new phase and counts what was fixed, what remains and what is new.

Reply to the user in the language they use; write the report in English.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the inputs (rules: R-006, R-003, R-004)
- [ ] 4. Open the phase (rules: R-011)
- [ ] 5. Run lint (rules: R-007, R-008)
- [ ] 6. Scan the logs (rules: R-010)
- [ ] 7. Parse and track (rules: R-021, R-012, R-013)
- [ ] 8. Group, read the RTL, write the skeleton (rules: R-017, R-014, R-024)
- [ ] 9. Analyse every group (rules: R-015, R-019, R-016, R-018, R-024, R-002)
- [ ] 10. Check and freeze the phase (rules: R-022, R-024)
- [ ] 10b. Publish the bugs and update the overall report (rules: R-025)
- [ ] 11. Hand the phase to the designer (rules: R-023, R-024)
- [ ] 12. Verify against the rules (rules: R-002, R-010, R-011, R-013 to R-016, R-024)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory. Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) for the terms.

### 2. Find Python

Every script in `scripts/` is Python 3 and uses only the standard library. Locate a working Python before running any of them:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the full path of a working Python 3 (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not continue without Python and do not guess a path. Tell the user that Python 3 is needed and let them choose: install it themselves (python.org, or `vlsit_find_python.sh --options` for the command of each Linux family), or let you install it with `vlsit_find_python.ps1 -Install` (uses winget) or `vlsit_find_python.sh --install` (uses the system package manager). Run the install only after they agree, then run the locator again.

### 3. Collect the inputs

Decide whether this is a new review or the next phase of an existing one: if the output folder holds `lint_state.json`, run `vlsit_lint_phase.py status --out <out>` and follow its NEXT line.

For a new review, obtain (R-006): the lint tool path or the full lint command, the RTL as a filelist or a folder, the top module, the output folder, and any waiver or ruleset the project uses (read-only). Ask for what is missing with options (R-003); ask about design intent instead of guessing it (R-004). Then:

```powershell
<python> "<skill folder>/scripts/vlsit_lint_phase.py" init --out <out> --top <top> --filelist <files.f>
```

### 4. Open the phase

```powershell
<python> "<skill folder>/scripts/vlsit_lint_phase.py" open --out <out>
```

It fingerprints the RTL and creates `phase_NN/`. For a later phase it closes the previous one, and refuses when the RTL is unchanged or the previous phase was not checked (R-011). A rerun on the same RTL for a setup change needs `--reason "<what changed>"`, and the reason goes into the report.

### 5. Run lint

Apply ARI-06, COM-07 and COM-12/P35 even with a custom project rule file. Reject `===`, `!==`, `==?` and `!=?` in synthesizable code. Use sized binary comparison or an explicit mask. Inspect every read and write for the full vector or array bounds, including each dimension and each indexed slice. Require a guard or a proven bound for runtime indexes. Elaborate and lint the approved configuration matrix with every legal option and synthesis branch represented. Treat latch and confirmed out-of-range findings as errors, with no waiver. Keep per-configuration evidence.

- **Full command from the user** - run it exactly as given (R-007):
  `vlsit_lint_run.py run --phase-dir <out>/phase_NN --cmd "<command>" --cwd <run folder> --source verbatim`
- **Only the tool** - `vlsit_lint_run.py find-tool --tool <t>` (or `--exe <path>`), then `build-cmd --tool <t> --top <top> --filelist <f> --phase-dir <out>/phase_NN`. Show the command and any `run_lint.tcl` to the user and run it with `--cmd-file <out>/phase_NN/command.txt --source built` only after approval (R-008).
- **Report already produced by the user** - skip the run; the report records that the skill did not run the tool.

`run.json` lists the files the run created; the tool report is one of them, or `run.log` itself for log-based tools.

### 6. Scan the logs

```powershell
<python> "<skill folder>/scripts/vlsit_lint_log_scan.py" scan <out>/phase_NN/run.log [<tool log> ...] --exit-code <code> --out <out>/phase_NN/log_scan.json
```

Exit 4 means BLOCKING: the run did not analyse the design (R-010). Tell the user what failed and the setup fix, with options; after the fix, repeat step 5 with `--force` in the same phase. DEGRADING lines (black box, unresolved module, message limit) do not stop the review, but they must be assessed in section `.2`.

### 7. Parse and track

```powershell
<python> "<skill folder>/scripts/vlsit_lint_parse.py" parse <report> --tool auto --out <out>/phase_NN/violations.json
<python> "<skill folder>/scripts/vlsit_lint_phase.py" track --out <out>
```

When `auto` does not recognize the report, pass `--tool <name>`; for an unknown tool write a `generic` configuration with the user (read [reference/vlsit_lint_tool_formats.md](reference/vlsit_lint_tool_formats.md)). Compare the parsed total with the summary line of the tool log and explain any difference (R-021). `track` matches violations to earlier phases by fingerprint (R-012), writes the statistics and the ledger (R-013) and proposes groups by rule and file.

### 8. Group, read the RTL, write the skeleton

```powershell
<python> "<skill folder>/scripts/vlsit_lint_phase.py" excerpts --out <out>
<python> "<skill folder>/scripts/vlsit_lint_phase.py" regroup --out <out> --merge G03 G07 --title "<root cause>"
<python> "<skill folder>/scripts/vlsit_lint_phase.py" skeleton --out <out>
```

Read `phase_NN/excerpts.md` (R-017). Merge groups that share one root cause before the skeleton (R-014). `skeleton` appends the phase section with generated tables and `FILL` markers, and refreshes the overview table. Section `.5` opens with the findings register: one row per group with `Engineer Confirmation` set to `Pending` and empty `Engineer`, `Date` and `Resolution` cells (R-024).

### 9. Analyse every group

Read [reference/vlsit_lint_analysis_guide.md](reference/vlsit_lint_analysis_guide.md). Replace every `FILL` marker (R-015): the log assessment, the closure assessment of the previous phase, and for each group, in the script order (R-019), the verdict, explanation, RTL evidence with `file:line`, at least two options, the recommendation and the risk (R-016). Cite the rule of [reference/VLSIT_RTL_Design_Rule.md](reference/VLSIT_RTL_Design_Rule.md) that applies. Write waivers only as options (R-018), and put every open question with options in section `.6`. Fill the `Proposed verdict` cell of each register row with the verdict and the recommended option; never fill `Engineer Confirmation`, `Engineer`, `Date` or `Resolution` (R-024). Do not edit the other generated tables, and do not touch the RTL (R-002).

### 10. Check and freeze the phase

```powershell
<python> "<skill folder>/scripts/vlsit_lint_check.py" check --out <out>
```

Fix every FAIL and run it again until `RESULT: PASS` (R-022). PASS freezes the phase section; the next `open` refuses if the section changes afterwards, except the four designer columns of the findings register, which stay editable (R-024).

### 10b. Publish the bugs and update the overall report

Publish every register row that needs a change or an answer as a bug and cite it in `Source ID` with its phase, for example `lint_review_report.md#P02-G03` (R-025). Read [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md) for the folder, the names, the field mapping and the case where another step already recorded the bug. Ask for the IP root folder when it is not clear.

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" init --root <IP root> --ip <ip> --step lint_review
<python> "<skill folder>/scripts/vlsit_bug_report.py" add <IP root>/bug_report/vlsit_<ip>_lint_review.md --title "<title>"
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <IP root>/bug_report/vlsit_<ip>_lint_review.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_lint_review.md --source <lint_review_report.md>
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step lint_review
```

Run `add` once per bug and fill its table before `sync`. When nothing was found, run `init`, `check` and `summary` only. Fix every `ERROR`, and give the user the links of both reports.

### 11. Hand the phase to the designer

Tell the user (R-023): the report path, the counts of this phase and the trend, the groups to fix first, the open questions, and that the review continues when the designer submits revised RTL. Ask the designer to decide every register row (`Fix RTL`, `Fix lint setup`, `Waive`, `Need more info`) with their name and the date (R-024). When the designer returns with revised RTL, go back to step 4. At lint sign-off run `vlsit_lint_check.py check --out <out> --require-confirmation`, which fails while any row of any phase is still `Pending`.

### 12. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). The checks named in `vlsit_lint_check.py` cover R-002, R-010, R-011, R-013 to R-016 and R-024; inspect the rest by hand. Report which rules were verified and how, and say plainly what could not be verified (for example a parser that has not yet met a real report of that tool version).

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | Step 1: terms and result vocabulary |
| [reference/vlsit_lint_tool_formats.md](reference/vlsit_lint_tool_formats.md) | Steps 5 to 7: supported tools, the generic configuration, fingerprints, log classes |
| [reference/vlsit_lint_tools.json](reference/vlsit_lint_tools.json) | Step 5: command templates used by `build-cmd` |
| [reference/vlsit_lint_analysis_guide.md](reference/vlsit_lint_analysis_guide.md) | Step 9: who does what, verdicts, option catalogue, rule families |
| [reference/VLSIT_RTL_Design_Rule.md](reference/VLSIT_RTL_Design_Rule.md) | Step 9: the RTL coding rules cited in the analysis (verbatim copy of the canonical file) |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Step 10b: folder, file names, bug fields, decisions and the overall report |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>` (use `\` in the path on Windows).

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_lint_phase.py` | Steps 3, 4, 7 and 8: `init`, `status`, `open`, `track`, `regroup`, `excerpts`, `skeleton` |
| `scripts/vlsit_lint_run.py` | Step 5: `tools`, `find-tool`, `build-cmd`, `run` |
| `scripts/vlsit_lint_log_scan.py` | Step 6: `scan` |
| `scripts/vlsit_lint_parse.py` | Step 7: `formats`, `parse` |
| `scripts/vlsit_lint_check.py` | Step 10: `check` |
| `scripts/vlsit_bug_report.py` | Step 10b: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

`tests/vlsit_test_lint.py` runs a two-phase review on the fixtures in `tests/fixtures/`; run it after changing a script.

## Output

Everything is written in the output folder chosen by the user:

- `lint_review_report.md` - the report: an overview with the violation count per phase, then one frozen section per phase (run record, log analysis, statistics, closure of the previous phase, findings register and analysis by group, questions, phase status).
- `lint_violations.csv` - the ledger: one row per violation with its ID, rule, location, group and one status column per phase.
- `lint_state.json` - phases, RTL fingerprints and closure records.
- `phase_NN/` - command, `run.log`, `run.json`, `log_scan.json`, `violations.json`, `stats.json`, `groups.json`, `excerpts.md`.
