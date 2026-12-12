# <IP name> - Bug Report

| Item | Value |
|---|---|
| Document | `sim/docs/bug_report.md` |
| IP | <IP name, top module, RTL baseline (commit or hash)> |
| Version | <incremented at every update> |
| Date | <YYYY-MM-DD> |
| Status | <Analysis for engineering decision. No row is decided until an engineer fills the Engineer Confirmation column.> |
| Author | <name, or AI agent and model version (R-117)> |
| Companion documents | <`sim/docs/00_plan/dv_spec.md`, `sim/docs/verification_report.md`, run records> |

**How to read this report.** This is the only list of defects of the IP (R-310): every defect found by a test, a checker, a review or a tool run is here, and the design verification specification and the verification report refer to it by bug ID. Each bug has one table (R-311). The analysis columns are filled by the author; the last four rows (`Engineer Confirmation`, `Engineer`, `Date`, `Resolution`) are filled only by the engineer who decides (R-312). The author writes `Pending` and leaves the other three empty.

Allowed `Engineer Confirmation` values: `Pending` (author), `Fix RTL`, `Update document`, `Ignore (waive)`, `Need more info`.

Allowed `Classification` values: `RTL defect`, `Specification defect`, `Specification ambiguity`, `Testbench defect`, `Tool or flow issue`, `Not a defect`.

Allowed `Status` values: `Open`, `Fixed - awaiting regression`, `Closed`.

---

## 1. Index

| Bug ID | Title | Severity | Classification | Proposed action | Engineer Confirmation | Status |
|---|---|---|---|---|---|---|
| BUG-001 | <short title> | <Critical / High / Medium / Low> | <classification> | <Fix RTL / Update document / Ignore (waive) / Need more info> | Pending | Open |

## 2. Summary

| Item | Count |
|---|---|
| Bugs | 1 |
| Critical | 0 |
| High | 0 |
| Medium | 0 |
| Low | 0 |
| Pending confirmation | 1 |
| Engineer confirmed | 0 |
| Closed | 0 |

---

## 3. Bugs

### BUG-001 <short title>

| Field | Value |
|---|---|
| ID | BUG-001 |
| Title | <one line> |
| Level | <unit / block / system / review / tool> |
| Found by | <test, checker, assertion ID, review item or tool> |
| Testcase | <t_... and configuration> |
| Seed | <seed, or "not random"> |
| Log | <`sim/runs/RUN_ID/run.log:line` of the first failure> |
| Reproduction | <exact command> |
| Symptom | <what was observed, with the time and the signal or register> |
| Expected | <what the specification or the standard requires, with its section or clause> |
| Root-cause analysis | <the chain from the stimulus to the wrong output, traced to `file:line` of the RTL, the testbench, the specification or the tool> |
| Evidence | <waveform file, signals and time window; probe, assertion or scoreboard message> |
| Classification | <RTL defect / Specification defect / Specification ambiguity / Testbench defect / Tool or flow issue / Not a defect> |
| Confidence | <FACT (shown by a run, a trace or the code) / INFERENCE (reasoned, not yet shown)> |
| Severity | <Critical / High / Medium / Low, with the impact on the system> |
| Proposed action | <Fix RTL / Update document / Ignore (waive) / Need more info: the change proposed, the files, and the test that will fail before and pass after> |
| Conclusion | <one or two sentences: what is wrong, where, and what the author recommends> |
| Engineer Confirmation | Pending |
| Engineer |  |
| Date |  |
| Resolution |  |
| Status | Open |

---

## 4. Closing rules

- `Fix RTL`: the bug closes when the Resolution names the commit and the run IDs of the test failing before and passing after the fix (R-311, R-312).
- `Update document`: the bug closes when the Resolution names the document and its new revision.
- `Ignore (waive)`: the bug closes when the Resolution names the waiver ID with its reason, risk and the condition that would reopen it (R-115).
- `Need more info`: the bug stays open; the Resolution states the question and to whom it was asked.
