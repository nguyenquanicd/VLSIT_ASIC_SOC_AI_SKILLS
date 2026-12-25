# vlsit-readme-update

**EN** — Writes or updates the README of an Application-Specific Integrated Circuit (ASIC) intellectual property (IP) block, a System on Chip (SoC), software or a tool. Every README gets the same numbered sections and a linked contents list, in English and Vietnamese. Parameters, folders and documents are read from the repository, and each test or coverage number links its report. Content of the old README that fits no section is dropped, after the list was shown to you. The README is replaced only after your approval.

**VI** — Viết hoặc cập nhật README cho IP, SoC, phần mềm hoặc tool. Mọi README có cùng các mục đánh số và mục lục có link, song ngữ Anh và Việt. Tham số, thư mục và tài liệu được đọc từ repo; mỗi con số test hoặc coverage đều có link tới báo cáo. Nội dung cũ không thuộc mục nào sẽ bị bỏ, sau khi danh sách đã được đưa cho bạn xem. README chỉ được thay khi bạn duyệt.

## Sections / Các mục

| Type / Loại | Sections / Các mục |
|---|---|
| IP | Contents, Overview, Features, Parameters, Block diagram, Directory structure, Verification status, Documents, Author and revision |
| SoC | IP sections plus IP and subsystem list, Memory map, Clock and reset / Các mục của IP, thêm danh sách IP và subsystem, bản đồ bộ nhớ, clock và reset |
| Tool, software | Logo and name, Contents, Overview, Version and documents, Features, Tool structure, Install, Quick start, Development status, Examples, Author |

## Use / Cách dùng

Claude Code: `/vlsit-readme-update`; Codex: `$vlsit-readme-update`; DeepSeek Harness: `/vlsit-readme-update`; or ask naturally. / Hoặc yêu cầu bằng lời, ví dụ:

- "Cập nhật README cho IP 017_QSPI_Controller" / "Update the README of this IP"
- "Kiểm tra README của tool này có đúng chuẩn không" / "Check the README of this tool"

## Script

| Command / Lệnh | Function / Chức năng |
|---|---|
| `vlsit_readme_update.py scan ROOT` | List the facts of the repository / Liệt kê dữ liệu có trong repo |
| `vlsit_readme_update.py new --type ip --name NAME --root ROOT --out FILE` | Write a draft with contents, parameters, folders and documents filled / Tạo bản nháp đã điền mục lục, tham số, thư mục và tài liệu |
| `vlsit_readme_update.py check FILE --type ip --root ROOT --old README.md` | Check sections, links, parameters, folders and evidence; list dropped content / Kiểm mục, link, tham số, thư mục, bằng chứng; liệt kê nội dung bị bỏ |

Requires Python 3.8 or later; no other package. / Cần Python 3.8 trở lên, không cần gói khác.
