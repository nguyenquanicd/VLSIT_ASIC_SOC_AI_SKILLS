# Report template

`LEC_REVIEW_<design>.md`, five sections in this order (rule R-029), each written in
English and then in Vietnamese with the same tables and numbers (rule R-005).

```markdown
# LEC review of <design> / Đánh giá LEC cho <design>

## 1. Environment / Môi trường

| Item | Value | Status |
|---|---|---|
| Tool and version | | |
| Setup script | `<path>` (SHA-256) | |
| SVF or guidance | present/absent | |
| Library list | present/absent | |
| Netlist format | gate-level .v | |
| Synthesis steps covered | retiming, clock gating, ... | covered/not covered |
| Unmatched cells | `<n>` | |
| Black boxes | `<n>` | |
| Verdict | adequate / conditional / insufficient | |

### 1.1 Tiếng Việt

(Nhận định môi trường, lý do và các risk id quyết định kết luận.)

## 2. Configuration risks / Rủi ro cấu hình

| Id | Risk | Command | Line | Objects | Hides | Severity |
|---|---|---|---|---|---|---|

### 2.1 Tiếng Việt

(Giải thích từng rủi ro, đặc biệt set_dont_verify và hằng số.)

## 3. Logs / Log

| File | Errors | Warnings | Failing | Passing | Unverified | Unmapped |
|---|---|---|---|---|---|---|

| Id | Severity | Message | Cause | Fix | Evidence |
|---|---|---|---|---|---|

### 3.1 Tiếng Việt

(Nguyên nhân và cách khắc phục từng lỗi/cảnh báo.)

## 4. Five failing points / Năm điểm FAIL

### 4.1 `F-01` - `<compare point>`

| Item | Value |
|---|---|
| Reference point | `<ref>` |
| Implementation point | `<impl>` |
| Cone nodes (RTL / netlist) | `<n>` / `<n>` |
| Method | structure, truth table (inputs `<n>`) |
| Status | different |
| Root cause | missing logic / extra logic / different function / constant / mapping / black box / unknown |
| Figure | `![cone](svg/F-01_cone.svg)` |

Trace table:

| Step | Side | From | To | File:line |
|---|---|---|---|---|

### 4.2 Tiếng Việt

(Mô tả trace và chứng minh, kết luận nguyên nhân.)

(... 4.2 to 4.5 for F-02 to F-05 ...)

Still open: `<n>` failing points.

## 5. Summary and actions / Tổng hợp và hành động

| Severity | Count | Items |
|---|---|---|

| Action | Owner | Blocks sign-off |
|---|---|---|

Findings register (rule R-041): one row per configuration risk, traced fail and other
finding. The reviewer writes `Pending`; only the engineer decides.

| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |
|---|---|---|---|---|---|---|---|---|
| C-00 | Critical | dont_verify on `<object>` | `run.tcl:<line>` | fix | Pending |  |  |  |
| F-01 | High | `<compare point>` differs | `run.log:<line>` | fix | Pending |  |  |  |

### 5.1 Tiếng Việt

(Kết luận và thứ tự hành động.)
```

## Writing rules

- one sentence per table cell;
- every finding has a severity and an evidence line;
- the five traced fails are exactly five (rule R-024), and the remaining count is stated;
- the summary counts equal the tables and `lec_data.json` (rule R-031).
- the findings register lists every configuration risk (`C-NN`), every traced fail
  (`F-NN`) and every entry of the `findings` list of `lec_data.json` (rule R-041).

## Findings register fields

| Column | Filled by | Content |
|---|---|---|
| ID | reviewer | `C-NN`, `F-NN` or the finding ID of `lec_data.json` |
| Severity | reviewer | `Critical`, `High`, `Medium` or `Low` |
| Title | reviewer | one line |
| Evidence | reviewer | `file:line` of the setup script, the log, the RTL or the netlist |
| Proposed verdict | reviewer | `fix`, `waive` or `none` |
| Engineer Confirmation | engineer | `Pending` (written by the reviewer) until decided, then `Fix setup`, `Fix RTL`, `Waive` or `Need more info` |
| Engineer | engineer | the name of the person who decided; empty while `Pending` |
| Date | engineer | the decision date as `YYYY-MM-DD`; empty while `Pending` |
| Resolution | engineer | the commit, setup revision or waiver ID that closes the row; for `Need more info`, the question |

The reviewer, human or AI, never fills Engineer, Date or Resolution. `vlsit_lec_check.py`
and `vlsit_review_report.py check` fail a missing row, a value outside the set and a
decided row without a name or an ISO date; at sign-off run both with
`--require-confirmation`, which also fails every row still `Pending`.
