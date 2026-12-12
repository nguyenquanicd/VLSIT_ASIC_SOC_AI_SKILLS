# Report template

The skeleton of `REVIEW_<IP>.md`. Copy it, then replace the prompts. Every chapter carries an
English block first and a Vietnamese block second (R-013); technical terms stay in English inside
the Vietnamese text.

```markdown
# Specification review — <IP name> / Đánh giá đặc tả — <IP name>

| Field / Trường | Value / Giá trị |
|---|---|
| IP | <ip_name> |
| Specification reviewed | <path> |
| Revision and date | <version, date> |
| Reviewer | <name> |
| Review date | <YYYY-MM-DD> |
| Verdict / Kết luận | Ready / Conditional / Not ready |

## 1. Executive summary / Tóm tắt điều hành

**EN.** Five to eight sentences: what the IP is, what the review found, the verdict and why, the
three actions that matter most.

**VI.** Năm đến tám câu: IP là gì, phát hiện chính, kết luận và lý do, ba việc cần làm trước.

### 1.1 Top findings / Phát hiện quan trọng nhất

| ID | Severity | Area | Finding (EN) | Phát hiện (VI) | Locator |
|---|---|---|---|---|---|
| F-001 | Blocker | ... | ... | ... | §x.y |

### 1.2 Findings register / Sổ xác nhận phát hiện

**EN.** One row per finding and per potential bug (rule R-034). The reviewer fills the first five columns and writes
`Pending`; the engineer replaces it with `Fix RTL`, `Update document`, `Waive` or `Need more info` and fills Engineer, Date and Resolution.

**VI.** Mỗi phát hiện và mỗi bug tiềm tàng một dòng. Người review điền năm cột đầu và ghi `Pending`; kỹ sư thay bằng
quyết định của mình và điền Engineer, Date và Resolution.

| ID | Severity | Title | Evidence | Proposed verdict | Engineer Confirmation | Engineer | Date | Resolution |
|---|---|---|---|---|---|---|---|---|
| F-001 | Blocker | ... | §x.y | fix | Pending |  |  |  |

## 2. Scorecard / Bảng điểm

Table rendered by `scripts/vlsit_scorecard.py`. Follow it with two or three sentences that explain
the two lowest scores.

## 3. Application fit / Phù hợp ứng dụng

**EN.** What the IP is for, the neighbouring blocks, the workload, the included and excluded list;
whether the design serves that application.

**VI.** ...

**Findings**

| ID | Severity | Locator | Statement (EN) | Phát hiện (VI) | Action |
|---|---|---|---|---|---|
| F-00x | Major | §1.1 | ... | ... | ... |

## 4. Features / Tính năng
## 5. Functions and cycle behaviour / Chức năng và hành vi theo chu kỳ
## 6. Interfaces and protocol / Giao diện và giao thức
## 7. Clock, reset and CDC / Clock, reset và CDC
## 8. Parameters and data / Tham số và biểu diễn dữ liệu
## 9. ASIC feasibility / Khả thi ASIC
## 10. SDC and timing / SDC và timing
## 11. Area and power / Diện tích và công suất
## 12. Performance and throughput / Hiệu năng và thông lượng
## 13. Software and application ease / Dễ lập trình và ứng dụng
## 14. DFT / DFT
## 15. Security and RAS / An toàn và độ tin cậy
## 16. Verification quality / Chất lượng kiểm chứng
## 17. Documentation and traceability / Tài liệu và truy vết
## 18. Integration effort and bring-up / Công sức tích hợp và bring-up
## 19. Market position / Vị thế thị trường
## 20. Actions / Hành động

| Priority | Action | Owner | Evidence |
|---|---|---|---|
| P0 | ... | RTL / spec / SoC | F-001 |

## 21. Consistency matrix / Ma trận nhất quán

**EN.** One row per requirement, from `matrix.csv` (schema in
[vlsit_findings_schema.md](vlsit_findings_schema.md)): requirement, the RTL module and
`file:line`, the test or property, and the status. A row whose status is not `match` points to its
finding ID.

**VI.** Mỗi yêu cầu một dòng, lấy từ `matrix.csv`: yêu cầu, module RTL và `file:line`, test hoặc
property, và trạng thái. Dòng có trạng thái khác `match` phải trỏ tới mã phát hiện tương ứng.

| Requirement | RTL module | RTL location | Test or property | Status | Finding |
|---|---|---|---|---|---|
| REQ-FUNC-001 | m_apb_if; m_tlul_if | rtl/m_apb_tlul_bridge.sv:112 | TEST-002; SVA-008 | match | - |

## 22. Evidence appendix / Phụ lục bằng chứng

- Files reviewed and their hashes.
- Requirement list extracted by session report (from `inventory.json`).
- Open items (`TBD`, `OI`) with age.
- What could not be assessed and why.
```

## Rules for the writer

1. A finding is one row in one chapter; the same finding never appears twice.
2. Statement column: start with `FACT` or `INFERENCE`, then the claim, then the locator.
3. The Vietnamese column translates the claim, not the term: `handshake` stays `handshake`.
4. A chapter with no finding still gets its English and Vietnamese paragraph and a score of 5 or
   the score the scorecard gives it; an empty chapter is a defect of the review.
5. The appendix must list what was not assessed. A silent gap reads as a pass.

## Findings register fields

Every report carries one findings register (rule R-034, gate policy section 8): one row per
finding (`F-NNN`) and potential bug (`PB-NN`) of the report. `vlsit_report_check.py` and `vlsit_review_report.py check` fail a missing row, a value
outside the set and a decided row without a name or an ISO date; at sign-off run both with
`--require-confirmation`, which also fails every row still `Pending`.

| Column | Filled by | Content |
|---|---|---|
| ID | reviewer | the finding ID as written in the chapter |
| Severity | reviewer | the severity of the finding |
| Title | reviewer | one line |
| Evidence | reviewer | the locator: section, `file:line`, log line or report row |
| Proposed verdict | reviewer | `fix`, `waive` or `none` |
| Engineer Confirmation | engineer | `Pending` (written by the reviewer) until decided, then `Fix RTL`, `Update document`, `Waive` or `Need more info` |
| Engineer | engineer | the name of the person who decided; empty while `Pending` |
| Date | engineer | the decision date as `YYYY-MM-DD`; empty while `Pending` |
| Resolution | engineer | the commit, document revision or waiver ID that closes the row; for `Need more info`, the question |

The reviewer, human or AI, never fills Engineer, Date or Resolution.
