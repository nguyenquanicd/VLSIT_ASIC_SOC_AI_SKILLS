# VLSIT SoC Integration Review / Review tích hợp SoC

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| IP | Intellectual Property (hardware IP) | Khối thiết kế hoặc tài sản verification tái sử dụng; không nhầm Internet Protocol trong mạng. |
| HAS | Hardware Architecture Specification | Đặc tả kiến trúc phần cứng dùng cho review tích hợp SoC. |
| APB | Advanced Peripheral Bus | Bus ngoại vi AMBA; cần nêu phiên bản APB. |
| AXI | Advanced eXtensible Interface | Họ giao diện AMBA; phải phân biệt AXI, AXI-Lite và AXI-Stream cùng phiên bản. |
| SoC | System on Chip | Hệ thống tích hợp trên chip; CPU/accelerator độc lập có thể vẫn là DUT cấp block. |

<!-- VLSIT_TERMINOLOGY_END -->
**EN** — Reviews SoC top-level integration from the hardware architecture specification (HAS) through the RTL hierarchy and every connection. It checks address, IO, interrupt, and bus structure; source/destination function and fanout; protocol roles; floating or tied-off signals; pulse capture; and destination limits.

**VI** — Review tích hợp SoC từ hardware architecture specification (HAS) tới hierarchy RTL và từng kết nối. Skill kiểm tra địa chỉ, IO, interrupt, cấu trúc bus; chức năng nguồn/đích và fanout; vai trò protocol; tín hiệu treo hoặc tie-off; khả năng bắt pulse và giới hạn phía nhận.

## Inputs and outputs / Đầu vào và đầu ra

- **Required / Bắt buộc:** HAS and RTL source directory. / HAS và thư mục RTL.
- **Optional / Tùy chọn:** IP specifications, protocol standards, and waiver file. / Đặc tả IP, tiêu chuẩn protocol và file waiver.
- **Output / Đầu ra:** dated bilingual `vlsit_soc_<date>.md` report with evidence and severity, verdict, and an RTL change with rationale for each fixable finding, plus a findings register where the engineer confirms each finding (`Engineer Confirmation`, `Engineer`, `Date`, `Resolution`; the AI writes `Pending`). / Báo cáo song ngữ theo ngày, có evidence, severity, verdict và thay đổi RTL kèm lý do, kèm bảng findings register để kỹ sư xác nhận từng finding (AI ghi `Pending`).

## Use / Cách gọi

Claude Code: `/vlsit-soc-review`; Codex: `$vlsit-soc-review`; or ask: *"Review this SoC integration against its HAS."* / Claude Code: `/vlsit-soc-review`; Codex: `$vlsit-soc-review`; hoặc yêu cầu review tích hợp SoC theo HAS.

Read [SKILL.md](SKILL.md) for the gated workflow and [rule.md](rule.md) for mandatory checks. / Đọc [SKILL.md](SKILL.md) để xem quy trình gate và [rule.md](rule.md) để xem yêu cầu bắt buộc.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_soc_review.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_soc_review.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
