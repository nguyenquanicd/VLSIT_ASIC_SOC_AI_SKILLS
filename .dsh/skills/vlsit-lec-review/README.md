# VLSIT LEC Review / Review equivalence check

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| LEC | Logical Equivalence Checking | Kiểm tương đương logic dưới mapping và giả định cụ thể. |

<!-- VLSIT_TERMINOLOGY_END -->
**EN** — Reviews a logic-equivalence run from its setup script, logs, RTL, and netlist. It examines compare-point configuration, constants, black boxes, and `dont_verify` risks; explains tool messages; and traces the first failing compare points to a proven cone and root cause.

**VI** — Review một lần chạy logic-equivalence dựa trên setup script, log, RTL và netlist. Skill kiểm tra cấu hình compare point, constant, black box và rủi ro `dont_verify`; giải thích thông báo công cụ; truy vết các compare point lỗi đầu tiên tới cone và nguyên nhân gốc.

## Inputs and outputs / Đầu vào và đầu ra

- **Required / Bắt buộc:** Setup script, one or more run logs, RTL, and netlist. / Setup script, ít nhất một log, RTL và netlist.
- **Optional / Tùy chọn:** SVF or guidance, library and black-box list, waiver, and specification. / SVF hoặc hướng dẫn, library và danh sách black box, waiver và specification.
- **Output / Đầu ra:** dated bilingual `vlsit_lec_<date>.md` report with severity, verdict, configuration risks, log causes, and traced failing cones. / Báo cáo song ngữ theo ngày, có severity, verdict, rủi ro cấu hình, nguyên nhân log và cone được truy vết.

## Engineer confirmation / Xác nhận của kỹ sư

**EN** — Every report carries one findings register with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, one row per configuration risk, traced fail and other finding. The AI writes `Pending` and never fills the last three columns; the engineer decides each row with `Fix setup`, `Fix RTL`, `Waive` or `Need more info` and fills the name, the `YYYY-MM-DD` date and the resolution. The checkers fail a missing row and a decided row without a name or date, and with `--require-confirmation` at sign-off they fail every row still `Pending` (R-041).

**VI** — Mỗi báo cáo có một bảng findings register với các cột `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` và `Resolution`, mỗi rủi ro cấu hình, điểm FAIL đã truy vết và phát hiện khác một dòng. AI ghi `Pending` và không bao giờ điền ba cột cuối; kỹ sư quyết định từng dòng bằng `Fix setup`, `Fix RTL`, `Waive` hoặc `Need more info` và điền tên, ngày `YYYY-MM-DD` và cách xử lý. Script kiểm tra báo lỗi khi thiếu dòng hoặc dòng đã quyết định mà thiếu tên hay ngày, và với `--require-confirmation` khi sign-off thì báo lỗi mọi dòng còn `Pending` (R-041).

## Use / Cách gọi

Claude Code: `/vlsit-lec-review`; Codex: `$vlsit-lec-review`; or ask: *"Review this Formality/Conformal equivalence run."* / Claude Code: `/vlsit-lec-review`; Codex: `$vlsit-lec-review`; hoặc yêu cầu review một lần chạy Formality/Conformal.

Read [SKILL.md](SKILL.md) for the gated workflow and [rule.md](rule.md) for mandatory checks. / Đọc [SKILL.md](SKILL.md) để xem quy trình gate và [rule.md](rule.md) để xem yêu cầu bắt buộc.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_lec_review.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_lec_review.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
