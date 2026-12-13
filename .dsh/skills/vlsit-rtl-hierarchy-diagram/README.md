# VLSIT RTL Hierarchy Diagram

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| FSM | Finite-State Machine | Máy trạng thái hữu hạn; coverage trạng thái chưa đủ kiểm hành vi. |
| APB | Advanced Peripheral Bus | Bus ngoại vi AMBA; cần nêu phiên bản APB. |
| AXI | Advanced eXtensible Interface | Họ giao diện AMBA; phải phân biệt AXI, AXI-Lite và AXI-Stream cùng phiên bản. |

<!-- VLSIT_TERMINOLOGY_END -->
## Purpose / Mục đích

Trace an existing RTL design from its top module through submodules and document the implemented behavior in a Markdown IP specification with editable diagrams and waveforms.

Lần theo thiết kế RTL hiện có từ module top tới các module con và viết đặc tả IP Markdown theo hành vi đã triển khai, kèm sơ đồ chỉnh sửa được và waveform.

## Functions / Chức năng

- Map module instances and parent-child relationships by hierarchy depth. / Liệt kê instance và quan hệ cha-con theo từng cấp hierarchy.
- Trace important interfaces and functional paths such as AXI/APB, handshakes, interrupts, and data/control links. / Lần theo interface và đường chức năng như AXI/APB, handshake, interrupt, data/control.
- Deliver one two-tab draw.io file: `BLOCK_DIAGRAM` contains the hierarchy diagram only; `BLOCK_INFORMATION` contains the block-function table, interface table and symbol/connector legend. Use black-and-white styling and 18 pt text. / Bàn giao một file draw.io có hai tab: `BLOCK_DIAGRAM` chỉ chứa sơ đồ phân cấp; `BLOCK_INFORMATION` chứa bảng chức năng block, bảng interface và chú giải ký hiệu/đường nối. Dùng hai màu đen trắng và chữ 18 pt.
- Use only the bundled VLSIT library for blocks, logic symbols, text, and connectors; check their provenance before delivery. / Chỉ dùng thư viện VLSIT đi kèm cho block, ký hiệu logic, chữ và đường nối; kiểm nguồn gốc ký hiệu trước khi bàn giao.

## Required symbol library / Thư viện ký hiệu bắt buộc

[assets/VLSIT_DRAWIO_LIB_V1.drawio.xml](assets/VLSIT_DRAWIO_LIB_V1.drawio.xml) contains 39 templates and is the sole source of hierarchy diagram symbols. Module blocks use template 32, standalone text uses template 0, and connectors use template 1 with explicit waypoints.

[assets/VLSIT_DRAWIO_LIB_V1.drawio.xml](assets/VLSIT_DRAWIO_LIB_V1.drawio.xml) gồm 39 template và là nguồn ký hiệu duy nhất của sơ đồ phân cấp. Block module dùng template 32, chữ riêng dùng template 0 và đường nối dùng template 1 với các điểm định tuyến tường minh.

The library is preserved byte for byte. SHA-256: 15DFB183E267D2A94F8CAB316E01EB3D2E9D2F9C006DC816790A394F4123506C. Copy the entire skill folder, including assets, reference, and scripts, when installing.

Thư viện được giữ nguyên từng byte, có SHA-256 ở trên. Khi cài đặt, chép toàn bộ thư mục skill, gồm assets, reference và scripts.

See [vlsit_library_usage.md](reference/vlsit_library_usage.md) for template selection and cloning. Run the following from this skill folder; the checker validates symbol provenance and styling, not RTL correctness or visual quality.

Xem [vlsit_library_usage.md](reference/vlsit_library_usage.md) để chọn và sao chép template. Chạy lệnh dưới từ thư mục skill; công cụ kiểm nguồn gốc và style ký hiệu, không chứng minh RTL đúng hoặc sơ đồ dễ đọc.

    python scripts/vlsit_library_symbols.py validate --diagram <GENERATED_DRAWIO_FILE>

## Input and output / Đầu vào và đầu ra

Provide the RTL source directory and the overview depth. The skill removes comments in temporary RTL copies and analyzes those copies. Original paths and line numbers remain usable as citations. The deliverables are `vlsit_rtl_hierarchy.drawio`, `vlsit_rtl_analysis.md`, `<top>_ip_spec.md` and figure sources. The chosen depth limits the overview diagram. The specification covers the reachable hierarchy unless the analysis scope is explicitly limited.

Cung cấp thư mục RTL và độ sâu của sơ đồ tổng quan. Skill xóa comment trên bản tạm rồi phân tích bản đó. Trích dẫn vẫn dùng đường dẫn và số dòng gốc. Đầu ra gồm `vlsit_rtl_hierarchy.drawio`, `vlsit_rtl_analysis.md`, `<top>_ip_spec.md` và nguồn của các hình. Đặc tả đi qua toàn bộ phân cấp từ top trong phạm vi phân tích.

Install the sibling [`vlsit-asic-ip-microspec`](../vlsit-asic-ip-microspec/README.md) in the same skill tree for the IP/module block diagram, FSM and WaveJSON rendering tools. / Cài thêm skill cùng thư mục để dùng công cụ vẽ block diagram IP/module, FSM và render WaveJSON.

The [snapshot launcher](reference/vlsit_snapshot_runtime.md) prefers Python and can use a matching Rust binary when Python is unavailable. Later analysis and drawing steps use Python. / Launcher tạo bản tạm ưu tiên Python và có thể dùng binary Rust đúng hệ điều hành, kiến trúc khi thiếu Python. Các bước phân tích và vẽ sau đó dùng Python.

## Use / Cách gọi

    Claude Code: /vlsit-rtl-hierarchy-diagram Document the RTL in <RTL_SOURCE_DIRECTORY> with overview depth 2.
    Codex: $vlsit-rtl-hierarchy-diagram Document the RTL in <RTL_SOURCE_DIRECTORY> with overview depth 2.
    DeepSeek Harness: /vlsit-rtl-hierarchy-diagram Document the RTL in <RTL_SOURCE_DIRECTORY> with overview depth 2.

Instructions: [SKILL.md](SKILL.md)

## Install / Cài đặt

Copy the entire skill folder. For project scope, use `<project>/.claude/skills/vlsit-rtl-hierarchy-diagram/` in Claude Code or `<project>/.agents/skills/vlsit-rtl-hierarchy-diagram/` in Codex, or `<project>/.dsh/skills/vlsit-rtl-hierarchy-diagram/` in DeepSeek Harness. For personal scope, use `~/.claude/skills/vlsit-rtl-hierarchy-diagram/` or `~/.agents/skills/vlsit-rtl-hierarchy-diagram/` (some Codex installs use `~/.codex/skills/vlsit-rtl-hierarchy-diagram/`), or `~/.dsh/skills/vlsit-rtl-hierarchy-diagram/` for DeepSeek Harness. / Chép toàn bộ thư mục skill. Với phạm vi project, dùng `<project>/.claude/skills/vlsit-rtl-hierarchy-diagram/` cho Claude Code hoặc `<project>/.agents/skills/vlsit-rtl-hierarchy-diagram/` cho Codex. Với phạm vi tài khoản, dùng `~/.claude/skills/vlsit-rtl-hierarchy-diagram/` hoặc `~/.agents/skills/vlsit-rtl-hierarchy-diagram/` (một số bản Codex dùng `~/.codex/skills/vlsit-rtl-hierarchy-diagram/`).

Windows PowerShell, one-session loading, and GitHub installation examples are in the [repository README](../../../README.md). / Ví dụ PowerShell trên Windows, nạp cho một phiên và cài từ GitHub nằm trong [README chung](../../../README.md).

## Language convention / Quy định ngôn ngữ

Skill instructions, technical references, code comments, plans, reports, diagram labels, and script outputs use precise scientific and engineering English. Only README files and explicitly designated user guidelines use bilingual English–Vietnamese content.

Nội dung skill, tài liệu tham khảo kỹ thuật, comment code, kế hoạch, báo cáo, nhãn sơ đồ và đầu ra script dùng tiếng Anh khoa học và kỹ thuật chuẩn. Chỉ README và tài liệu được xác định rõ là guideline cho người dùng sử dụng song ngữ Anh–Việt.
