# vlsit-ip-impl-review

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
| FSM | Finite-State Machine | Máy trạng thái hữu hạn; coverage trạng thái chưa đủ kiểm hành vi. |
| APB | Advanced Peripheral Bus | Bus ngoại vi AMBA; cần nêu phiên bản APB. |
| SoC | System on Chip | Hệ thống tích hợp trên chip; CPU/accelerator độc lập có thể vẫn là DUT cấp block. |

<!-- VLSIT_TERMINOLOGY_END -->
## Overview

**EN** — Reviews an ASIC IP implementation against its specification: inventories the RTL and the
specification, cross-checks the port, parameter and behaviour contract, reads every verification,
lint, CDC, RDC, SDC and synthesis artefact, and reports a scored, bilingual (EN/VI) review with a
requirement-to-RTL-to-test consistency matrix and a verdict.

**VI** — Đánh giá phần triển khai RTL của một IP ASIC so với đặc tả: kiểm kê RTL và đặc tả,
đối chiếu contract port, parameter và hành vi, đọc mọi artefact verification, lint, CDC, RDC, SDC
và synthesis, xuất báo cáo song ngữ (EN/VI) có chấm điểm, ma trận nhất quán
requirement→RTL→test và kết luận.

## Item-by-item review and potential bugs / Review từng mục và bug tiềm tàng

**EN** — The review is split into numbered items (`RI-NN`), one per function, FSM, interface, CSR group, counter, reset and parameter range, covering every requirement of the consistency matrix. For each item the skill opens every RTL construct involved (always blocks, assigns, instances), cites it as `<file>.sv:<line>`, and writes a step-by-step analysis of what the code does at reset, in the normal flow, under back-pressure, with simultaneous events, at boundary values and on error paths, derived from the code and compared with the specification. It then hunts potential bugs by category: FSM, handshake, counters and wrap, width and sign, FIFO, CSR races, reset, clock crossing, combinational logic, parameters and error handling. The final report `vlsit_impl_<date>.md` has a "Review items" section and a "Potential bugs" section; each potential bug (`PB-NN`) states its RTL location, trigger, behaviour, expected behaviour, impact, severity, `FACT` or `INFERENCE`, and the test, assertion or formal property that would confirm it (R-030 to R-033, checked by `vlsit_review_report.py check`). See [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md).

**VI** — Review được chia thành các mục đánh số (`RI-NN`): mỗi chức năng, FSM, interface, nhóm CSR, counter, reset và dải parameter là một mục, phủ mọi requirement của consistency matrix. Với từng mục, skill mở mọi đoạn RTL liên quan (always block, assign, instance), dẫn `<file>.sv:<line>`, và viết phân tích từng bước code làm gì khi reset, trong luồng bình thường, khi back-pressure, khi có sự kiện đồng thời, ở giá trị biên và trên đường lỗi, rút ra từ chính code rồi so với đặc tả. Sau đó skill tìm bug tiềm tàng theo nhóm: FSM, handshake, counter và tràn, độ rộng và dấu, FIFO, race CSR, reset, clock crossing, logic tổ hợp, parameter và xử lý lỗi. Báo cáo cuối `vlsit_impl_<date>.md` có mục "Review items" và mục "Potential bugs"; mỗi bug tiềm tàng (`PB-NN`) nêu vị trí RTL, kịch bản kích hoạt, hành vi, hành vi đúng, ảnh hưởng, mức độ, `FACT` hay `INFERENCE`, và test, assertion hoặc formal property để xác nhận (R-030 đến R-033, kiểm bằng `vlsit_review_report.py check`).

## Engineer confirmation / Xác nhận của kỹ sư

**EN** — Every report carries one findings register with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, one row per finding and potential bug. The AI writes `Pending` and never fills the last three columns; the engineer decides each row with `Fix RTL`, `Update document`, `Waive` or `Need more info` and fills the name, the `YYYY-MM-DD` date and the resolution. The checkers fail a missing row and a decided row without a name or date, and with `--require-confirmation` at sign-off they fail every row still `Pending` (R-034).

**VI** — Mỗi báo cáo có một bảng findings register với các cột `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` và `Resolution`, mỗi phát hiện và bug tiềm tàng một dòng. AI ghi `Pending` và không bao giờ điền ba cột cuối; kỹ sư quyết định từng dòng bằng `Fix RTL`, `Update document`, `Waive` hoặc `Need more info` và điền tên, ngày `YYYY-MM-DD` và cách xử lý. Script kiểm tra báo lỗi khi thiếu dòng hoặc dòng đã quyết định mà thiếu tên hay ngày, và với `--require-confirmation` khi sign-off thì báo lỗi mọi dòng còn `Pending` (R-034).

## Requirement

**EN** — Python 3.8 or later, standard library only. Optional Verilator, slang, Yosys or Icarus
Verilog for the additional tests the user approves.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn. Tuỳ chọn Verilator, slang, Yosys hoặc
Icarus Verilog cho các kiểm tra bổ sung được người dùng duyệt.

## Input Skill

**EN** — The specification Markdown, the RTL source set with its file list, the verification
source set, and any lint, CDC, RDC, SDC and synthesis logs.

**VI** — Đặc tả Markdown, bộ RTL kèm file list, bộ verification, và các log lint, CDC, RDC, SDC,
synthesis hiện có.

## Output Skill

**EN** — `REVIEW_<IP>_IMPL.md`, `findings.json`, `inventory.json`, `rtl_inventory.json`,
`artifacts.json`, `matrix.csv` and `run_report.md`.

**VI** — `REVIEW_<IP>_IMPL.md`, `findings.json`, `inventory.json`, `rtl_inventory.json`,
`artifacts.json`, `matrix.csv` và `run_report.md`.

## Example

**EN** — Run `vlsit_rtl_inventory.py` and `vlsit_crosscheck.py` on the APB4-to-TL-UL bridge:
the cross-check of its 32 ports and 6 parameters reports zero mismatches.

**VI** — Chạy `vlsit_rtl_inventory.py` và `vlsit_crosscheck.py` trên cầu APB4 sang TL-UL: đối
chiếu 32 port và 6 parameter cho 0 điểm lệch.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_impl_review.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_impl_review.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
