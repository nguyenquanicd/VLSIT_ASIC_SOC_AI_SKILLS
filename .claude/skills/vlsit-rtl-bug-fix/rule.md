# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other. "The script" below means `scripts/vlsit_rtl_bug_fix.py`.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Gate | R-003 .. R-004 | 2 |
| Analysis | R-005 .. R-008 | 4 |
| Change | R-009 .. R-011 | 3 |
| Verification | R-012 .. R-014 | 3 |
| Closing | R-015 .. R-018 | 4 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or closed only when a command or an inspection in the current run confirmed it, and list every check that was skipped or could not run.
- Why: the engineer closes the bug on the strength of the report, and an unverified claim ships a defect.
- Check: manual - every claim in the final report points to a command output, a run ID or a file that was read.

### R-002 Protect existing files
MUST ask the user before overwriting or deleting a file other than the RTL, specification, README, bug report, stimulus, oracle and coverage files that the approved fix plan names.
- Why: the user may have hand edits or unrelated work in progress, and a silent overwrite destroys it.
- Check: manual - every changed file is in the approved plan or has a recorded yes from the user.

## Gate

### R-003 Engineer decision gate
MUST NOT edit the RTL for a bug unless its `Engineer Confirmation` is `Fix RTL`.
- Why: the engineer owns the decision; a bug classified as a document, testbench or waiver issue must not change silicon behavior.
- Check: `intake` returns 0; exit 4 stops the RTL steps.

### R-004 Reclassification needs approval
MUST present a proposed change of classification or decision with its evidence and write it into the bug report only after the user approves it.
- Why: analysis can show that the reference model or the specification is wrong instead of the RTL, but the engineer still decides.
- Check: manual - a changed classification or decision in the bug report follows an approval message.

## Analysis

### R-005 Reproduce before fixing
MUST run the bug's own testcase on the unmodified RTL and see it fail before editing the RTL, and stop and report when it does not fail.
- Why: a bug that does not reproduce may be a reference-model or stimulus error, and a fix without a failing test proves nothing.
- Check: the ledger holds a `before` run with result FAIL; `runs check` reports a pair.

### R-006 Root cause with a cross-reference
MUST name the root cause at `file:line` and list every declaration, assignment, read and connection of each signal the fix touches, in every parameter branch, before writing the fix plan.
- Why: a fix that misses a second driver, a reader in another block or a generate branch creates a new bug.
- Check: `xref` output for each touched signal is in the working notes; the plan cites `file:line`.

### R-007 Whole requirement in scope
MUST check every clause of each requirement cited by the bug, not only the reported scenario, and record each clause as covered, newly found or out of scope.
- Why: the reported scenario is one instance; the second-pulse case of a reset handshake was found only by reading the whole requirement.
- Check: manual - the fix plan lists each clause with its verdict.

### R-008 Similar-bug sweep
MUST search sibling modules and related logic for the same defect pattern with `similar`, and record each hit as included in this fix (with approval) or as a new bug entry with `Engineer Confirmation` = `Pending`.
- Why: the same coding pattern usually repeats, and a hit left unrecorded is a known defect that nobody tracks.
- Check: `similar` output is in the working notes; every hit has a recorded outcome.

## Change

### R-009 Approved fix plan
MUST present the fix plan - minimal change, touched signals, side effects with their risk, specification impact and the testcases to run - and receive the user's approval before editing the RTL, stopping again whenever a behavior choice appears later.
- Why: side effects such as an extra open cycle or a changed flag edge are design decisions that belong to the engineer.
- Check: manual - an approval message precedes the first RTL edit.

### R-010 Minimal compliant change
MUST limit the RTL change to the approved plan and keep the project's RTL coding rules, without unrelated reformatting or refactoring.
- Why: unrelated edits hide the fix in the diff and can introduce new behavior.
- Check: manual - every hunk of the RTL diff maps to an item of the plan.

### R-011 Copies in sync
MUST bring every copy of a changed RTL file (for example a simulation snapshot) to the same content and confirm it with `sync`.
- Why: a simulation that compiles a stale copy verifies the old RTL and reports a false pass.
- Check: `sync` returns 0 for every changed RTL file.

## Verification

### R-012 No new lint warning
MUST lint the fixed RTL in every parameter branch the bug touches and compare it with the baseline lint of the unmodified RTL, leaving no new warning.
- Why: a new width, latch or unused-signal warning is often the first sign of a new bug.
- Check: `lint-diff` returns 0 for each branch.

### R-013 Testcase budget
MUST run at most five testcase IDs for one bug, each on the configurations the bug touches and recorded with `runs add`, never as a large regression.
- Why: a focused set gives a fast, explainable verdict; a broad regression belongs to a separate sign-off.
- Check: `runs check` reports at most 5 testcases; `runs add` returns 4 for a sixth.

### R-014 Fail-before and pass-after pair
MUST show the same testcase, configuration and seed failing on the old RTL and passing on the fixed RTL, and show that new stimulus written for the fix fails on the old RTL.
- Why: only a pair proves that the fix, and not a changed test, removed the failure.
- Check: `runs check` returns 0 with at least one pair and no failing after-fix run.

## Closing

### R-015 Documentation follows the fix
MUST update the specification clauses the fix touches, the README when it describes the changed behavior, and the bug report's Evidence, Resolution and Status.
- Why: a fix that the specification does not describe becomes a defect report against the next reviewer.
- Check: manual - the diff contains each document named in the plan; `close-check` reads the bug report.

### R-016 Ask before committing
MUST ask the user before committing, because unrelated local work may be present, and after approval commit only the files of this fix on a branch `fix/<bug-id>` without pushing.
- Why: committing someone's unfinished local work, or pushing, cannot be undone quietly.
- Check: manual - an approval precedes the commit; `git show --stat` lists only plan files; no push was run.

### R-017 Close only on the closing rules
MUST mark a bug Closed only when `close-check` passes: decision `Fix RTL`, a commit hash in the Resolution, the run IDs of a ledger pair in the Resolution or Evidence, and the same Status in the index and the bug table.
- Why: the closing rules make a closed bug reproducible and traceable to the change that fixed it.
- Check: `close-check` returns 0.

### R-018 Overall bug report after the fix
MUST record a new bug of the similar-bug sweep in `bug_report/vlsit_<ip>_bug_fix.md` in the format of `reference/vlsit_bug_report_standard.md`, keep the fixed bug in the step report that holds it, and update `spec/VLSIT_<IP>_BUG_REPORT.md` with `vlsit_bug_report.py summary --step bug_fix` after every change of a bug.
- Why: the overall report shows which bugs are fixed and closed, and it is wrong as soon as a fix is recorded only in one step report.
- Check: `vlsit_bug_report.py summary` prints `RESULT: PASS`, and its history has the status change of the bug.
