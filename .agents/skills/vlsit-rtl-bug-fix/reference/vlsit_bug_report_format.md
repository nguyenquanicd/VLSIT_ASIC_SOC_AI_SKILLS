# Bug report format

Guidance only; the mandatory requirements are in [rule.md](../rule.md).

The skill reads the unified bug report written by the `vlsit-rtl-generator` and `vlsit-verification-generator` skills, usually `sim/docs/bug_report.md`. That skill owns the template; this file lists what the bug fix reads and writes.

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
| `Ignore (waive)` | Nothing; the waiver closes the bug |
| `Need more info` | Nothing; answer the open question first |
| `Pending` | Nothing; the engineer has not decided |

Allowed Classification values: `RTL defect`, `Specification defect`, `Specification ambiguity`, `Testbench defect`, `Tool or flow issue`, `Not a defect`. Allowed Status values: `Open`, `Fixed - awaiting regression`, `Closed`.

## What the fix writes

| Field | Content |
|---|---|
| Evidence | The fail-before and pass-after run IDs and any other run of the ledger, with results |
| Resolution | The files changed, the commit hash, the branch, and anything left open |
| Status | `Closed` only after `close-check` passes; otherwise `Fixed - awaiting regression` or `Open` |
| Index row, summary counts, Version, Date | Kept consistent with the bug tables |

New bugs found by the similar-bug sweep get their own table with `Engineer Confirmation` = `Pending` and `Status` = `Open`.

## Closing rule for `Fix RTL`

The Resolution names the commit and the run IDs of the test failing before and passing after the fix. `close-check` verifies this against the ledger.
