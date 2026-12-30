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
**EN** — Plans formal verification of an ASIC IP from its design specification alone. It extracts the facts, reviews the specification in depth and writes a review report that asks for the missing information and a clearer specification (each finding states why it matters for the SVA and the risk if the specification is not updated), checks compliance with the industry standards the design follows (asking for the standard documents, or proposing a download, unless the specification states a limitation), writes the test plan and the SystemVerilog Assertions (SVA), and checks that every keyword belongs to the subset of the chosen formal tool (groups allowed, opt-in and forbidden; the Q3AFORMAL profile was verified with 156 SVA probes and 121 RTL probe designs on a source build of Q3AFORMAL commit 011ca5e, including the Event Mask profile for several clocks and `disable iff` and the two-state profile `Q3A-P0-R0.10` for arithmetic and bit-vector operators). A script also tells which tool profile the SystemVerilog constructs of existing RTL need, and can confirm it by loading the design in the tool. Each specified behavior becomes one long integrated property. After the user approves the plan, the property files and the inventory, it runs a formal tool the user supplies (Q3AFORMAL is suggested, with its GitHub link; download and install only with the user's permission) and writes a detailed report. It does not write or change the user's RTL.

**The SVA compiles** — The properties are written in a wrapper module around the design, the form that every Q3AFORMAL profile reads, and the tool itself compiles them against a stub made from the specification's port table before the user is asked to approve. Approval is refused for code that was not compiled. When RTL exists, the real project is also loaded before the approval (no property is checked), so a missing library file, simulation-only code or an omitted port is found while it can still go into the plan. Bounded Event Mask checks must fit in one cycle and run on the cone of influence to save memory; a failure comes with its waveform.

**What counts as a pass** — Every run starts from a declared reset or initial state. A passing assertion counts only when its paired cover is reached in the same setup, and a bounded pass only when the bound reaches the depth that the specification needs; otherwise the report says `VACUOUS`, `ACTIVATION UNCHECKED` or `BOUND SHORT`. Results keep the tool build, profile, source digests and start state, can be compared with an earlier run, and on request the strength of the properties is measured by injecting faults into copies of the RTL (a measure, not verification evidence). Four-state runs have no usable start state in Q3AFORMAL, so their passes are reported as `ACTIVATION UNCHECKED`.

**VI** — Lập kế hoạch formal verification cho ASIC IP chỉ từ design specification: trích xuất thông tin, review chuyên sâu spec và lập review report yêu cầu bổ sung thông tin và làm rõ spec (mỗi mục nêu lý do cần cho SVA và rủi ro nếu không cập nhật), kiểm tra tuân thủ chuẩn công nghiệp mà thiết kế theo (xin tài liệu chuẩn từ user, hoặc đề xuất tải, trừ khi spec nêu rõ limitation), viết test plan và SVA, và kiểm tra mọi keyword thuộc tập con của tool formal đã chọn (nhóm cho phép, opt-in và cấm; profile Q3AFORMAL đã được kiểm bằng 156 probe SVA và 121 thiết kế probe RTL trên bản build từ mã nguồn Q3AFORMAL commit 011ca5e, gồm profile Event Mask cho nhiều clock và `disable iff`, và profile hai trạng thái `Q3A-P0-R0.10` cho các phép toán số học và bit-vector). Một script còn cho biết cấu trúc SystemVerilog trong RTL có sẵn cần profile nào của tool, và có thể xác nhận bằng cách nạp thiết kế vào tool. Mỗi hành vi trong spec thành một property dài, tích hợp. Sau khi user duyệt plan, file property và inventory, skill chạy tool formal do user cung cấp (gợi ý Q3AFORMAL kèm link GitHub; chỉ tải và cài khi user đồng ý) và viết báo cáo chi tiết. Skill không viết hay sửa RTL của user.

**SVA phải compile được** — Property được viết trong một module wrapper bọc thiết kế (dạng mà mọi profile của Q3AFORMAL đều đọc được), và chính tool compile chúng trên một stub sinh từ bảng port của spec trước khi xin user duyệt. Không duyệt được SVA chưa compile. Khi có RTL, project thật cũng được nạp thử trước khi xin duyệt (không kiểm property nào), nên thiếu file thư viện, code chỉ dành cho mô phỏng hay cổng bị bỏ trống được phát hiện khi còn kịp ghi vào plan. Kiểm tra có giới hạn độ sâu ở Event Mask phải viết gọn trong một chu kỳ và chạy trên cone of influence để đỡ tốn bộ nhớ; property fail có kèm dạng sóng.

**Khi nào được tính là pass** — Mọi lần chạy bắt đầu từ trạng thái reset hoặc initial đã khai báo. Assertion pass chỉ được tính khi cover đi kèm đạt được trong cùng cấu hình chạy, và pass theo bound chỉ được tính khi bound đủ độ sâu mà spec yêu cầu; nếu không, báo cáo ghi `VACUOUS`, `ACTIVATION UNCHECKED` hoặc `BOUND SHORT`. Kết quả lưu build của tool, profile, digest nguồn và trạng thái bắt đầu, so sánh được với lần chạy trước, và khi user muốn thì đo độ mạnh của property bằng cách cài lỗi vào bản sao RTL (chỉ là số đo, không phải bằng chứng verify). Chế độ four-state của Q3AFORMAL không có trạng thái bắt đầu dùng được, nên pass ở chế độ này được ghi `ACTIVATION UNCHECKED`.

## Input / Đầu vào

**EN** — The design specification (Markdown, VLSIT template or equivalent), an output folder, and optionally the standard documents, a formal tool (a path or a link), a mapping table when the RTL names differ from the specification, and the RTL file list for the run.

**VI** — Design specification (Markdown, template VLSIT hoặc tương đương), thư mục output, và tuỳ chọn: tài liệu chuẩn, tool formal (đường dẫn hoặc link), bảng ánh xạ tên nếu RTL đặt tên khác spec, danh sách file RTL để chạy.

## Output / Đầu ra

- `<design>_spec_review.md` — specification review report: findings with reason, risk, request and suggested text / báo cáo review spec: mỗi mục có lý do, rủi ro, yêu cầu và đề xuất sửa spec.
- `<design>_formal_test_plan.md` — test plan with the compliance matrix and the approval record / test plan kèm ma trận tuân thủ và biên bản duyệt.
- `<design>_formal.sv` — the SVA, linted against the tool profile / SVA đã lint theo profile của tool.
- Property inventory CSV (requirement ↔ plan ID ↔ property ↔ standard clause ↔ status), exportable to the vplan of `vlsit-verification-generator` / bảng truy vết property, xuất được sang vplan.
- After the run: results folder (status, exit code, evidence, counterexample bundles) and `<design>_formal_report.md` / sau khi chạy: thư mục kết quả và báo cáo chi tiết.
- `coverage/coverage_report.md` — one report for calculation method, raw and adjusted coverage, reachability audit, approved exclusions and related files with their purposes / báo cáo thống nhất về cách tính, coverage trước và sau exclusion, audit và bảng file liên quan.
- On request: `mutation.md` and `mutation.json`, the faults that no property noticed / khi được yêu cầu: danh sách lỗi cài vào mà không property nào phát hiện.

**EN** — Prioritize properties that can expose real design defects in boundary, reset, timing and concurrent-event scenarios. Use a spec-linked assertion to judge the outcome and a cover to establish activation under the same setup. A cover-only probe is reachability information; closure requires an executed or proven correctness check with the agreed scope.

**VI** — Ưu tiên property có khả năng phát hiện bug thật ở điều kiện biên, reset, timing và sự kiện đồng thời. Dùng assertion theo đặc tả để kiểm kết quả và cover để chứng minh điều kiện kích hoạt đạt được trong cùng setup. Cover riêng lẻ cung cấp thông tin reachability và không được tính là bằng chứng kiểm đúng hành vi.

## Requirements / Yêu cầu

- Kiểm tra formal cho mọi option parameter hợp lệ theo spec (R-052). `vlsit_formal_config.py` kiểm tra ma trận trước khi duyệt và đối chiếu bằng chứng sau khi chạy, với kết quả và khoảng trống theo từng cấu hình.
- Run formal checks for every legal parameter option in the specification (R-052). `vlsit_formal_config.py` checks the plan and reports execution evidence and gaps per configuration.

**EN** — Python 3.8 or later, standard library only. A formal tool is needed only for the run step; the network only for a standard document or a tool that the user approved.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn. Chỉ cần tool formal ở bước chạy; chỉ cần mạng để tải tài liệu chuẩn hoặc tool mà user đã đồng ý.

## Use / Cách dùng

Claude Code: `/vlsit-formal-verification`; Codex: `$vlsit-formal-verification`; DeepSeek Harness: `/vlsit-formal-verification`; or describe the task naturally. / Claude Code: `/vlsit-formal-verification`; Codex: `$vlsit-formal-verification`; DeepSeek Harness: `/vlsit-formal-verification`; hoặc mô tả yêu cầu bằng ngôn ngữ tự nhiên.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_formal_verification.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_formal_verification.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
