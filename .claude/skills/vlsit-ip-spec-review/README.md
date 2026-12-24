# vlsit-ip-spec-review

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| IP | Intellectual Property (hardware IP) | Khối thiết kế hoặc tài sản verification tái sử dụng; không nhầm Internet Protocol trong mạng. |
| CSR | Control and Status Register | Thanh ghi điều khiển và trạng thái, thường được phần mềm truy cập. |
| SDC | Synopsys Design Constraints (timing context) | Trong timing là định dạng ràng buộc Synopsys Design Constraints; trong độ tin cậy có thể là Silent Data Corruption. |
| CDC | Clock-Domain Crossing | Truyền tín hiệu giữa miền clock; cần phân tích cấu trúc và giả định timing. |
| RDC | Reset-Domain Crossing | Tương tác qua miền reset; khác với CDC. |
| ASIC | Application-Specific Integrated Circuit | Vi mạch cho ứng dụng cụ thể; mức sẵn sàng ASIC cần evidence thực tế. |
| APB | Advanced Peripheral Bus | Bus ngoại vi AMBA; cần nêu phiên bản APB. |
| SoC | System on Chip | Hệ thống tích hợp trên chip; CPU/accelerator độc lập có thể vẫn là DUT cấp block. |

<!-- VLSIT_TERMINOLOGY_END -->
## Overview

**EN** — Reviews one ASIC IP design specification before integration or tapeout: checks the
stated application, features, functions, interfaces, clocking, feasibility, performance and
verification quality against its standards and commercial practice, and reports a scored,
bilingual (EN/VI) Markdown review with numbered, located findings and a verdict.

**VI** — Đánh giá một đặc tả thiết kế IP ASIC trước khi tích hợp hoặc tapeout: kiểm tra ứng
dụng, tính năng, chức năng, giao diện, clocking, tính khả thi, hiệu năng và chất lượng
verification so với chuẩn và thực tiễn thương mại, xuất báo cáo Markdown song ngữ (EN/VI) có
chấm điểm, các finding có số và vị trí, kèm kết luận.

## Item-by-item review and potential bugs / Review từng mục và bug tiềm tàng

**EN** — The review is split into numbered items (`RI-NN`), one per function, FSM, interface, CSR group, counter, reset, parameter range and performance target. For each item the skill walks step by step through the behaviour the specification defines (reset, normal flow, back-pressure, simultaneous events, boundary values, error paths), names every step the specification leaves undecided, and hunts the defects that would become RTL bugs: missing cases, contradictions, ambiguity, deadlock, width and range, ordering, CSR races, timing feasibility and standard compliance. The final report `vlsit_spec_<date>.md` has a "Review items" section and a "Potential bugs" section; each potential bug (`PB-NN`) states its trigger, the behaviour the specification allows, the expected behaviour, impact, severity, `FACT` or `INFERENCE`, and the question or test that would confirm it (R-023 to R-026, checked by `vlsit_review_report.py check`). See [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md).

**VI** — Review được chia thành các mục đánh số (`RI-NN`): mỗi chức năng, FSM, interface, nhóm CSR, counter, reset, dải parameter và mục tiêu hiệu năng là một mục. Với từng mục, skill đi từng bước qua hành vi mà đặc tả định nghĩa (reset, luồng bình thường, back-pressure, sự kiện đồng thời, giá trị biên, đường lỗi), chỉ ra mọi bước đặc tả chưa quyết định, và tìm các lỗi đặc tả sẽ thành bug RTL: thiếu trường hợp, mâu thuẫn, mơ hồ, deadlock, độ rộng và dải giá trị, thứ tự, race CSR, khả thi timing và tuân thủ chuẩn. Báo cáo cuối `vlsit_spec_<date>.md` có mục "Review items" và mục "Potential bugs"; mỗi bug tiềm tàng (`PB-NN`) nêu kịch bản kích hoạt, hành vi đặc tả cho phép, hành vi đúng, ảnh hưởng, mức độ, `FACT` hay `INFERENCE`, và câu hỏi hoặc test để xác nhận (R-023 đến R-026, kiểm bằng `vlsit_review_report.py check`).

## Engineer confirmation / Xác nhận của kỹ sư

**EN** — Every report carries one findings register with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, one row per finding and potential bug. The AI writes `Pending` and never fills the last three columns; the engineer decides each row with `Update specification`, `Fix RTL`, `Waive` or `Need more info` and fills the name, the `YYYY-MM-DD` date and the resolution. The checkers fail a missing row and a decided row without a name or date, and with `--require-confirmation` at sign-off they fail every row still `Pending` (R-027).

**VI** — Mỗi báo cáo có một bảng findings register với các cột `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` và `Resolution`, mỗi phát hiện và bug tiềm tàng một dòng. AI ghi `Pending` và không bao giờ điền ba cột cuối; kỹ sư quyết định từng dòng bằng `Update specification`, `Fix RTL`, `Waive` hoặc `Need more info` và điền tên, ngày `YYYY-MM-DD` và cách xử lý. Script kiểm tra báo lỗi khi thiếu dòng hoặc dòng đã quyết định mà thiếu tên hay ngày, và với `--require-confirmation` khi sign-off thì báo lỗi mọi dòng còn `Pending` (R-027).

## Requirement

**EN** — Python 3.8 or later, standard library only. Optional web search for the commercial
comparison and optional Yosys with a Liberty file for a mapped area number; nothing is installed
without the user's agreement.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn. Tuỳ chọn tìm kiếm web để so sánh thương
mại và Yosys với file Liberty để ước lượng diện tích; không cài gì khi chưa được đồng ý.

## Input Skill

**EN** — The specification file or folder the user names, with its figures, waveforms, research
notes and any companion artefacts.

**VI** — File hoặc thư mục đặc tả do người dùng chỉ định, kèm figure, waveform, ghi chú nghiên
cứu và các artefact đi kèm.

## Output Skill

**EN** — `REVIEW_<IP>.md` (bilingual, scored), `inventory.json`, `scorecard.json`, `findings.json`
and `run_report.md`.

**VI** — `REVIEW_<IP>.md` (song ngữ, có điểm), `inventory.json`, `scorecard.json`,
`findings.json` và `run_report.md`.

## Example

**EN** — Run `scripts/vlsit_spec_inventory.py` on the APB4-to-TL-UL bridge specification, then
`vlsit_scorecard.py` and `vlsit_report_check.py` on the filled review.

**VI** — Chạy `scripts/vlsit_spec_inventory.py` trên đặc tả cầu APB4 sang TL-UL, rồi
`vlsit_scorecard.py` và `vlsit_report_check.py` trên bản đánh giá đã điền.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_spec_review.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_spec_review.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
