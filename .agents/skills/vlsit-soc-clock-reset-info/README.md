# vlsit-soc-clock-reset-info

**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| SoC | System-on-Chip | Chip gồm nhiều physical block ghép ở TOP. |
| CRM | Clock and Reset Manager | Khối tạo clock và reset cho một physical block. |
| PLL | Phase-Locked Loop | Bộ nhân tần số tạo clock từ oscillator. |
| Fmax | Maximum frequency | Tần số lớn nhất mà một clock phải đạt, kèm lý do. |
| RTL | Register-Transfer Level | Mã thiết kế mà skill đọc để lấy cổng clock và reset. |

## Overview

**EN** — Collects every clock and reset that the CRM of each physical block must generate, from IP specifications, RTL and architecture decisions, and writes one Excel workbook: a README and a Summary sheet, a PLL plan, one sheet per block (clock table with Fmax and its reason, reset table, computed clock relationship matrix, interface bandwidth of high-performance blocks), the reset sequence, open issues and sources. Every row carries a status (Spec, RTL, Decision, Proposal or TBD) and its evidence. It does not design the CRM RTL or write timing constraints.

**VI** — Thu thập mọi clock và reset mà CRM của từng physical block phải tạo, từ đặc tả IP, RTL và các quyết định kiến trúc, rồi xuất một workbook Excel: sheet README và Summary, kế hoạch PLL, mỗi block một sheet (bảng clock có Fmax và lý do, bảng reset, ma trận quan hệ clock tính tự động, băng thông giao tiếp của block hiệu năng cao), trình tự reset, các vấn đề mở và nguồn. Mỗi dòng có trạng thái (Spec, RTL, Decision, Proposal hoặc TBD) và bằng chứng. Skill không thiết kế RTL của CRM và không viết ràng buộc timing.

## Requirement

**EN** — Python 3.8 or later, standard library only. openpyxl is optional (`--writer auto|openpyxl|stdlib`). PowerShell 5.1 or POSIX sh only to locate or install Python.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn. openpyxl là tùy chọn (`--writer auto|openpyxl|stdlib`). PowerShell 5.1 hoặc POSIX sh chỉ dùng để tìm hoặc cài Python.

## Input Skill

**EN** — IP specifications, RTL of the IPs (optional), the architecture decisions (block list, PLLs, oscillator) and your answers to the questions the assistant asks.

**VI** — Đặc tả IP, RTL của các IP (nếu có), các quyết định kiến trúc (danh sách block, PLL, oscillator) và câu trả lời của bạn cho câu hỏi trợ lý đặt ra.

## Output Skill

**EN** — A JSON data file (format in [reference/vlsit_data_schema.md](reference/vlsit_data_schema.md)) and the workbook built from it, checked with `vlsit_clock_reset_check.py`.

**VI** — File dữ liệu JSON (định dạng ở [reference/vlsit_data_schema.md](reference/vlsit_data_schema.md)) và workbook sinh ra từ đó, đã kiểm tra bằng `vlsit_clock_reset_check.py`.

## How to use

**EN** — Ask in plain words, for example "make the clock and reset information of my SoC" or "list every clock each CRM must generate"; the assistant picks the skill from its description. You can also invoke it by name with your tool's skill command. The worked example is [reference/vlsit_example_soc.json](reference/vlsit_example_soc.json).

**VI** — Yêu cầu bằng lời thường, ví dụ "làm clock reset information cho SoC" hoặc "liệt kê mọi clock mà từng CRM phải tạo"; trợ lý tự chọn skill theo mô tả. Cũng có thể gọi theo tên bằng lệnh skill của công cụ. Ví dụ đầy đủ ở [reference/vlsit_example_soc.json](reference/vlsit_example_soc.json).
