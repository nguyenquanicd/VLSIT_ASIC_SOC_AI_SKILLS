# Bug report format

Guidance only; the mandatory requirements are in [rule.md](../rule.md).

The skill reads one step report, `bug_report/vlsit_<ip>_<step>.md`, written by any VLSIT review, verification or RTL skill. [vlsit_bug_report_standard.md](vlsit_bug_report_standard.md) owns the format; this file lists what the bug fix reads and writes. An older single `bug_report.md` with the same tables can still be read.

## Structure

- Header table: Document, IP, Version, Date, Status, Author.
- `## 1. Index`: one row per bug with the columns Bug ID, Title, Severity, Classification, Proposed action, Engineer Confirmation, Status. `close-check` compares the last column with the bug table.
- `## 2. Summary`: counts per severity, pending, confirmed and closed.
- `## 3. Bugs`: one `### BUG-NNN <title>` heading and one `| Field | Value |` table per bug.
- `## 4. Closing rules`.

## Fields `intake` requires

ID, Title, Testcase, Seed, Reproduction, Symptom, Expected, Root-cause analysis, Classification, Proposed action, Engineer Confirmation, Status. `intake` also prints every `file:line` of the Root-cause analysis.

## Decisions

| Engineer Confirmation | What this skill does |
|---|---|
| `Fix RTL` | The whole workflow |
| `Update document` | No RTL edit; the documents may be fixed in a separate task |
| `Waive` (older spelling `Ignore (waive)`) | Nothing; the waiver closes the bug |
| `Fix SDC`, `Fix setup` | No RTL edit; the constraint or setup owner makes the change |
| `Need more info` | Nothing; answer the open question first |
| `Pending` | Nothing; the engineer has not decided |

Allowed Classification values: `RTL defect`, `Specification defect`, `Specification ambiguity`, `Constraint defect`, `Testbench defect`, `Tool or flow issue`, `Not a defect`. Allowed Status values: `Open`, `Fixed - awaiting regression`, `Closed`.

## What the fix writes

| Field | Content |
|---|---|
| Evidence | The fail-before and pass-after run IDs and any other run of the ledger, with results |
| Resolution | The files changed, the commit hash, the branch, and anything left open |
| Status | `Closed` only after `close-check` passes; otherwise `Fixed - awaiting regression` or `Open` |
| Index row, summary counts, Version, Date | Kept consistent with the bug tables |

New bugs found by the similar-bug sweep go to `bug_report/vlsit_<ip>_bug_fix.md`, each in its own table with `Engineer Confirmation` = `Pending` and `Status` = `Open`.

## Closing rule for `Fix RTL`

The Resolution names the commit and the run IDs of the test failing before and passing after the fix. `close-check` verifies this against the ledger.
