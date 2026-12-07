# vlsit-formal-verification

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| SVA | SystemVerilog Assertions | Ngôn ngữ assertion; skill chỉ dùng tập con mà tool formal chấp nhận. |
| RTL | Register-Transfer Level | Mức mô tả phần cứng mà tool formal đọc. |
| IP | Intellectual Property (hardware IP) | Khối thiết kế tái sử dụng; không nhầm Internet Protocol. |
| BMC | Bounded Model Checking | Kiểm tra đến một độ sâu; kết quả pass chỉ đúng trong bound, không phải chứng minh. |
| PDR | Property Directed Reachability | Engine có thể chứng minh property cho mọi độ sâu. |

<!-- VLSIT_TERMINOLOGY_END -->
**EN** — Plans formal verification of an ASIC IP from its design specification alone. It extracts the facts, reviews the specification in depth and writes a review report that asks for the missing information and a clearer specification (each finding states why it matters for the SVA and the risk if the specification is not updated), checks compliance with the industry standards the design follows (asking for the standard documents, or proposing a download, unless the specification states a limitation), writes the test plan and the SystemVerilog Assertions (SVA), and checks that every keyword belongs to the subset of the chosen formal tool (groups allowed, opt-in and forbidden; the Q3AFORMAL profile was verified with 119 SVA probes and 121 RTL probe designs on the R17 Preview package of source commit 33f2e4a, including the Event Mask profile for several clocks and `disable iff` and the two-state profile `Q3A-P0-R0.10` for arithmetic and bit-vector operators). A script also tells which tool profile the SystemVerilog constructs of existing RTL need, and can confirm it by loading the design in the tool. Each specified behavior becomes one long integrated property. After the user approves the plan, it runs a formal tool the user supplies (Q3AFORMAL is suggested, with its GitHub link; download and install only with the user's permission) and writes a detailed report. It does not write or change RTL.

**VI** — Lập kế hoạch formal verification cho ASIC IP chỉ từ design specification: trích xuất thông tin, review chuyên sâu spec và lập review report yêu cầu bổ sung thông tin và làm rõ spec (mỗi mục nêu lý do cần cho SVA và rủi ro nếu không cập nhật), kiểm tra tuân thủ chuẩn công nghiệp mà thiết kế theo (xin tài liệu chuẩn từ user, hoặc đề xuất tải, trừ khi spec nêu rõ limitation), viết test plan và SVA, và kiểm tra mọi keyword thuộc tập con của tool formal đã chọn (nhóm cho phép, opt-in và cấm; profile Q3AFORMAL đã được kiểm bằng 119 probe SVA và 121 thiết kế probe RTL trên gói R17 Preview của commit nguồn 33f2e4a, gồm profile Event Mask cho nhiều clock và `disable iff`, và profile hai trạng thái `Q3A-P0-R0.10` cho các phép toán số học và bit-vector). Một script còn cho biết cấu trúc SystemVerilog trong RTL có sẵn cần profile nào của tool, và có thể xác nhận bằng cách nạp thiết kế vào tool. Mỗi hành vi trong spec thành một property dài, tích hợp. Sau khi user duyệt plan, skill chạy tool formal do user cung cấp (gợi ý Q3AFORMAL kèm link GitHub; chỉ tải và cài khi user đồng ý) và viết báo cáo chi tiết. Skill không viết hay sửa RTL.

## Input / Đầu vào

**EN** — The design specification (Markdown, VLSIT template or equivalent), an output folder, and optionally the standard documents, a formal tool (a path or a link), a mapping table when the RTL names differ from the specification, and the RTL file list for the run.

**VI** — Design specification (Markdown, template VLSIT hoặc tương đương), thư mục output, và tuỳ chọn: tài liệu chuẩn, tool formal (đường dẫn hoặc link), bảng ánh xạ tên nếu RTL đặt tên khác spec, danh sách file RTL để chạy.

## Output / Đầu ra

- `<design>_spec_review.md` — specification review report: findings with reason, risk, request and suggested text / báo cáo review spec: mỗi mục có lý do, rủi ro, yêu cầu và đề xuất sửa spec.
- `<design>_formal_test_plan.md` — test plan with the compliance matrix and the approval record / test plan kèm ma trận tuân thủ và biên bản duyệt.
- `<design>_formal.sv` — the SVA, linted against the tool profile / SVA đã lint theo profile của tool.
- Property inventory CSV (requirement ↔ plan ID ↔ property ↔ standard clause ↔ status), exportable to the vplan of `vlsit-verification-generator` / bảng truy vết property, xuất được sang vplan.
- After the run: results folder (status, exit code, evidence, counterexample bundles) and `<design>_formal_report.md` / sau khi chạy: thư mục kết quả và báo cáo chi tiết.

## Requirements / Yêu cầu

**EN** — Python 3.8 or later, standard library only. A formal tool is needed only for the run step; the network only for a standard document or a tool that the user approved.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn. Chỉ cần tool formal ở bước chạy; chỉ cần mạng để tải tài liệu chuẩn hoặc tool mà user đã đồng ý.

## Use / Cách dùng

Claude Code: `/vlsit-formal-verification`; Codex: `$vlsit-formal-verification`; DeepSeek Harness: `/vlsit-formal-verification`; or describe the task naturally. / Claude Code: `/vlsit-formal-verification`; Codex: `$vlsit-formal-verification`; DeepSeek Harness: `/vlsit-formal-verification`; hoặc mô tả yêu cầu bằng ngôn ngữ tự nhiên.
