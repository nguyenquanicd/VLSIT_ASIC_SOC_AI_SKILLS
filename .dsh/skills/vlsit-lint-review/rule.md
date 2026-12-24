# Rules: vlsit-lint-review

Authority: this file is the highest-priority source for the skill. Every rule is mandatory, and `SKILL.md` defines the workflow that satisfies it. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| A. Foundations | R-001 .. R-005 | 5 |
| B. Running the tool | R-006 .. R-010 | 5 |
| C. Phases | R-011 .. R-013 | 3 |
| D. Analysis | R-014 .. R-021 | 8 |
| E. Delivery | R-022 .. R-024 | 3 |
| Bug report | R-025 | 1 |
<!-- VLSIT_RULE_MAP_END -->

## A. Foundations

### R-001 Report only verified results
MUST report a count, a run result or a check as done only when a script output or a file read in the current run confirms it, and mark everything else `not run` or `not verified` with the reason.
- Why: the designer fixes RTL on the strength of the report, and an unverified claim sends the fix in the wrong direction.
- Check: manual - every number and status in the report traces to a script output or a file in the phase folder.

### R-002 Never modify the RTL
MUST NOT edit, create, rename or delete any RTL file, filelist, include file, waiver file or lint setup file of the user, even when asked to apply a fix; fixes are written only as options in the report, and a request to apply them is referred to the designer or to the skill `vlsit-rtl-generator`.
- Why: the designer owns the RTL, and the review is only trustworthy when the reviewed revision is exactly the one the designer submitted.
- Check: `vlsit_lint_check.py check` - the RTL fingerprint equals the one recorded when the phase opened.

### R-003 Questions carry options
MUST ask every question with two or more options, each with what it means and its advantages and disadvantages, at most one marked as recommended with the reason, and an open choice where the user can write their own idea.
- Why: a bare question makes the designer invent the answer format and hides the trade-off.
- Check: manual - every question in the conversation and in section `.6` of the report follows that format.

### R-004 Ask instead of guessing
MUST stop and ask when a fact needed for a verdict is missing (the design intent of a signal, a parameter value, the clock or reset scheme, whether a module is intentionally a black box), instead of assuming it.
- Why: a guessed intent turns a real bug into an approved waiver.
- Check: manual - every verdict `needs-designer-input` has a matching question in section `.6`.

### R-005 English deliverables
MUST write the report and the ledger in scientific and engineering English, expand each abbreviation on first use, and answer the user in the language they use.
- Why: one language keeps the review readable by every team that receives it.
- Check: manual - the report has no mixed-language prose.

## B. Running the tool

### R-006 Required inputs
MUST obtain, before the first run, the lint tool (its path or a full command), the RTL as a filelist or a folder, the top module and the output folder, and ask for whichever is missing.
- Why: without a fingerprintable RTL set the phases cannot be compared, and without the top the tool lints the wrong design.
- Check: `vlsit_lint_phase.py init` succeeded and `lint_state.json` lists the RTL source.

### R-007 A full command runs verbatim
MUST run a full lint command supplied by the user exactly as given, without rebuilding, reordering or extending it, and record it with source `verbatim`.
- Why: the user's command carries the project setup (ruleset, waivers, defines), and a rebuilt command lints a different configuration.
- Check: `phase_NN/run.json` has source `verbatim` and its command equals the user's text.

### R-008 A built command is approved before it runs
MUST build the command with `vlsit_lint_run.py build-cmd` when the user gives only the tool, show the command and any generated Tcl file to the user, and run it only after the user approves it.
- Why: the built command uses a generic ruleset that may differ from the project sign-off setup.
- Check: manual - the approval is in the conversation before `run.json` was written with source `built`.

### R-009 Record the run
MUST record for each phase the tool and its version, the parser and the evidence it was built from, the command and its source, the working folder, the exit code, the run time and the RTL fingerprint.
- Why: a count is reproducible only with its setup, and a changed setup explains a changed count.
- Check: manual - section `.1` of the phase has every item.

### R-010 Logs before violations
MUST scan every run log with `vlsit_lint_log_scan.py` before the violations are analysed; a BLOCKING line makes the counts of the phase invalid and is reported first with its fix, and every BLOCKING or DEGRADING line is assessed in section `.2`.
- Why: a missing file, a black box or a message limit silently removes violations, so a clean report can be an empty run.
- Check: `vlsit_lint_check.py check` - a log assessment exists when the scan was not CLEAN.

## C. Phases

### R-011 One phase per RTL revision
MUST open a new phase only when the RTL fingerprint changed since the previous phase (the designer submitted revised RTL) or when the user gives a recorded setup-change reason, close the previous phase at that moment, and leave every closed phase section unchanged.
- Why: each phase is the record of one revision; editing it afterwards rewrites the history the trend is built on.
- Check: `vlsit_lint_check.py check` - every closed section hash equals its frozen hash; `vlsit_lint_phase.py open` refuses an unchanged RTL.

### R-012 Match violations by fingerprint
MUST match a violation across phases by its fingerprint (tool, rule, file name, object and message template) and not by its line number, and classify it as new, remaining, reopened or fixed.
- Why: a fix above a violation moves its line number, and line matching would count it as fixed and new at once.
- Check: `vlsit_lint_phase.py track` assigns the status; the ledger has one status column per phase.

### R-013 Statistics after every phase
MUST produce, with the scripts and never by hand, the counts of each phase by severity, the new, remaining, reopened and fixed counts against the previous phase, the counts by rule and by file, the closure counts of the previous phase and the overview table of all phases, and the report, the ledger and the state must agree.
- Why: the statistics are how the designer and the project measure progress, and a hand count drifts from the data.
- Check: `vlsit_lint_check.py check` - statistics, ledger and overview agree.

## D. Analysis

### R-014 Every violation belongs to one group
MUST place every violation of the phase in exactly one group shown in the report, merging groups that share one root cause with `vlsit_lint_phase.py regroup` before the skeleton is written.
- Why: an ungrouped violation is never analysed, and a violation in two groups is counted twice.
- Check: `vlsit_lint_check.py check` - group coverage.

### R-015 No placeholder left
MUST replace every `FILL` marker of the phase section before the phase is checked.
- Why: a placeholder in a delivered report reads as an unfinished review.
- Check: `vlsit_lint_check.py check` - zero FILL markers.

### R-016 Complete analysis of every group
MUST give every group a verdict from the fixed set (`real-bug`, `mismatch-risk`, `intent-ok`, `style`, `setup-or-false-positive`, `needs-designer-input`), an explanation of what the rule detects and why this code triggers it, RTL evidence with file:line, at least two handling options each with its effect and risk, one recommended option with the reason, and the risk if the group is left unresolved.
- Why: the designer decides the fix, so the report must lay out the choices, not just the message of the tool.
- Check: `vlsit_lint_check.py check` - group analysis complete.

### R-017 Read the RTL before judging
MUST read the RTL around each analysed violation (from `phase_NN/excerpts.md` or the file) before giving a verdict, and cite the rule of `reference/VLSIT_RTL_Design_Rule.md` that applies when one does.
- Why: the tool message names a symptom; only the code shows whether it is a bug, an intended structure or a tool artefact.
- Check: manual - every RTL evidence line quotes a location that exists in the RTL of the phase.

### R-018 Waivers are proposals only
MUST write a waiver only as an option in the report, stating why the structure is safe, the condition under which the waiver stays valid and the exact waiver text for the tool, without writing or changing any waiver file.
- Why: a waiver hides the violation from every later run, so it needs the designer's decision and a stated condition.
- Check: manual - no waiver file changed; every waiver option has its reason, condition and text.

### R-019 Most severe first
MUST analyse every group, without skipping any, in order of severity (fatal, error, warning, info) and size; when the user limits the depth, the shallow groups still get a verdict and options and the limit is stated in the report.
- Why: an error left for later can stop synthesis, while a large style group can wait.
- Check: manual - section `.5` follows the script order and every group is present.

### R-020 Scripts do the mechanical work
MUST use the scripts for parsing, fingerprinting, matching, counting, grouping, extracting RTL excerpts, writing the skeleton and checking, and keep the model's work for judgement: log assessment, verdicts, explanations, options, recommendations and questions.
- Why: a model that counts or matches by reading makes silent errors, and a script cannot judge design intent.
- Check: manual - every table of the phase section was generated by `vlsit_lint_phase.py`.

### R-021 Parser evidence and count reconciliation
MUST state which parser read the report and what evidence it was built from, compare the parsed total with the tool's own summary when the log prints one, and explain any difference; a report that no parser recognizes is read through `--tool generic` with a configuration agreed with the user.
- Why: a parser built from documentation can miss a line format of a new tool version.
- Check: manual - section `.1` names the parser, and section `.2` reconciles the totals when a summary exists.

## E. Delivery

### R-022 Checked before delivery
MUST run `vlsit_lint_check.py check` until the result is PASS before the phase is reported to the user, which freezes the phase section.
- Why: the check is what proves the counts agree and the analysis is complete.
- Check: `lint_state.json` marks the phase as checked.

### R-023 Hand the phase to the designer
MUST end each phase by telling the user the report path, the counts and the trend, the groups to fix first, the open questions, and that the next phase starts when the designer submits revised RTL.
- Why: the designer needs to know what to do next and that the review continues from the same report.
- Check: manual - the final message of the phase has these items.

### R-024 Engineer confirmation of every group
MUST put every violation group of a phase in the findings register table of section `.5` with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, write `Pending` in `Engineer Confirmation` and leave `Engineer`, `Date` and `Resolution` for the named designer, who replaces `Pending` with `Fix RTL`, `Fix lint setup`, `Waive` or `Need more info`; a decided row without the designer name or a `YYYY-MM-DD` date is invalid, and sign-off requires no `Pending` row in any phase.
- Why: the handling options are proposals, and only a named and dated designer decision records which option was taken and by whom.
- Check: `vlsit_lint_check.py check` reports a group missing from the register or a decided row without name or date, and `--require-confirmation` fails every `Pending` row at sign-off.

## Bug report

### R-025 Bug report of the step and overall bug report
MUST record every finding that needs a change or an answer in `bug_report/vlsit_<ip>_lint_review.md` below the IP root before the run is declared complete, in the format of `reference/vlsit_bug_report_standard.md`, or state there that no bug was found, and then update `spec/VLSIT_<IP>_BUG_REPORT.md` with `vlsit_bug_report.py summary`.
- Why: a bug that stays inside one report is missed when bugs are fixed and closed, and the overall report is the only place that shows the history of all steps.
- Check: `vlsit_bug_report.py check` with `--source <review report>` and `vlsit_bug_report.py summary` print `RESULT: PASS`.
