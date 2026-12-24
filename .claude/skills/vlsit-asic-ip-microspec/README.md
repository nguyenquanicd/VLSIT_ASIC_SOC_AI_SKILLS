# vlsit-asic-ip-microspec

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| IP | Intellectual Property (hardware IP) | Khối thiết kế hoặc tài sản verification tái sử dụng; không nhầm Internet Protocol trong mạng. |
| CSR | Control and Status Register | Thanh ghi điều khiển và trạng thái, thường được phần mềm truy cập. |
| VCD | Value Change Dump | Định dạng waveform số; cần nêu phạm vi và cửa sổ thời gian. |
| ASIC | Application-Specific Integrated Circuit | Vi mạch cho ứng dụng cụ thể; mức sẵn sàng ASIC cần evidence thực tế. |
| FSM | Finite-State Machine | Máy trạng thái hữu hạn; coverage trạng thái chưa đủ kiểm hành vi. |
| APB | Advanced Peripheral Bus | Bus ngoại vi AMBA; cần nêu phiên bản APB. |

<!-- VLSIT_TERMINOLOGY_END -->
**EN** — Interviews the designer and writes an ASIC IP micro-architecture specification in the VLSIT template. It grounds protocol behavior in the selected standard revision, records requirements and real applications, creates a CSR workbook (including the version register at offset `0x0`), maps ports and interfaces, generates draw.io block and FSM diagrams from structured specifications, and produces user-approved WaveDrom waveforms. The editable source is Markdown; DOCX/PDF are optional derived outputs. It does not write RTL. Remainder or wrap-around behavior is specified with its bounds and a bounded implementation, never as `%` (ARI-05 of the bundled RTL rule file).

**VI** — Phỏng vấn designer và viết đặc tả vi kiến trúc ASIC IP theo template VLSIT. Skill đối chiếu hành vi giao thức với đúng phiên bản tiêu chuẩn, ghi requirement và ứng dụng thực tế, tạo CSR workbook (bao gồm version register tại offset `0x0`), mô tả port/interface, sinh sơ đồ khối và FSM draw.io từ dữ liệu có cấu trúc, và tạo waveform WaveDrom đã được người dùng duyệt. Nguồn chỉnh sửa chính là Markdown; DOCX/PDF là đầu ra tuỳ chọn. Skill không viết RTL. Hành vi chia lấy dư hoặc quay vòng được đặc tả kèm giới hạn và cách hiện thực có giới hạn, không dùng `%` (ARI-05 của file rule RTL đi kèm).

## Input / Đầu vào

**EN** — A design idea or draft specification, intended function, protocols and revisions, configurations, performance targets, CSR needs, clock/reset domains, and the selected output directory. Protocol documents, existing RTL, reference IP and requirement tables are optional inputs.

**VI** — Ý tưởng hoặc bản nháp đặc tả, chức năng, giao thức và phiên bản, cấu hình, mục tiêu hiệu năng, nhu cầu CSR, clock/reset domain và thư mục output. Tài liệu giao thức, RTL có sẵn, IP tham chiếu và bảng requirement là đầu vào tuỳ chọn.

## Output / Đầu ra

- `VLSIT_<DESIGN_FUNCTION>_HDS/` — the specification folder: the TOP file `VLSIT_<DESIGN_FUNCTION>_HDS.md` (full template) and one `modules/M<NN>_<module>.md` per module written for the IP / thư mục đặc tả: file TOP `VLSIT_<DESIGN_FUNCTION>_HDS.md` (đủ mẫu) và mỗi module viết cho IP có một file `modules/M<NN>_<module>.md`.
- CSR workbook when the IP has software-visible registers; offset `0x0` is the read-only version register / CSR workbook nếu IP có register phần mềm nhìn thấy được; offset `0x0` là version register chỉ đọc.
- Figure sources plus SVGs: draw.io block/FSM diagrams and JSON specs, WaveJSON waveform sources / file nguồn hình và SVG: sơ đồ draw.io block/FSM kèm JSON, waveform WaveJSON.
- The block diagram draw.io source has two tabs: `BLOCK_DIAGRAM` for the diagram only and `BLOCK_INFORMATION` for block functions, interfaces and the symbol legend. The specification embeds only the diagram tab / File draw.io sơ đồ khối có hai tab: `BLOCK_DIAGRAM` chỉ chứa sơ đồ và `BLOCK_INFORMATION` chứa chức năng block, interface và chú giải ký hiệu. Đặc tả chỉ nhúng hình từ tab sơ đồ.
- Optional DOCX and/or PDF exports selected by the user / xuất DOCX/PDF tuỳ chọn theo lựa chọn của người dùng.

## Software sequences / Trình tự sử dụng IP

**EN** — Section 11.2 covers initialization, interrupt service, direct memory access (DMA), and at least five supported operating modes. Each sequence has a numbered subsection under 11.2. Applicable sequences include scope, prerequisites, limitations and a separate step table. See the [Digital Signature IP software sequence example](reference/examples/vlsit_digital_signature_software_sequences.md). Unsupported functions and approved mode-count shortfalls are recorded explicitly.

**VI** — Mục 11.2 mô tả trình tự khởi tạo, xử lý ngắt, truy cập bộ nhớ trực tiếp (DMA) và tối thiểu 5 chế độ sử dụng được hỗ trợ. Mỗi trình tự có một mục con riêng trong 11.2. Mỗi trình tự áp dụng có bảng riêng, ghi số bước, tên bước, giao diện, thanh ghi cần thao tác và mục đích của từng bước, cùng phạm vi, điều kiện và giới hạn sử dụng. Ghi rõ chức năng không hỗ trợ và lý do đã được duyệt nếu IP có ít hơn 5 chế độ.

## Functional safety / An toàn chức năng

**EN** - When the IP has an Automotive Safety Integrity Level (ASIL), the skill runs [`vlsit-functional-safety-analysis`](../vlsit-functional-safety-analysis/README.md) on the drafted architecture, stores the result in `safety/` beside the specification and links it into section 18: metrics of each configuration, mechanisms with their requirements, assumptions of use and recommendations. If that skill is not installed, the bundled copy of its method and scripts in `reference/safety_fallback/` does the same. `check` fails when the analysis is missing, out of date or not traced to section 3.

**VI** - Khi IP có yêu cầu ASIL, skill chạy `vlsit-functional-safety-analysis` trên kiến trúc vừa soạn, lưu kết quả vào thư mục `safety/` cạnh HDS và link vào mục 18: chỉ số của từng cấu hình, cơ chế an toàn kèm yêu cầu, giả định sử dụng và đề xuất. Nếu máy không có skill đó, bản sao phương pháp và script trong `reference/safety_fallback/` làm việc tương đương. Lệnh `check` báo lỗi khi phân tích bị thiếu, đã cũ hoặc chưa được truy vết về mục 3.

## Requirements / Yêu cầu

**EN** — Python 3.8 or later. Most scripts use the standard library. `openpyxl` is needed for CSR workbooks; PyMuPDF, Pandoc or Typst are optional for selected import/export paths. Every diagram is draw.io, drawn by the bundled scripts. The skill asks before installing packages or tools. Network access is used for reference research or downloads the user approves.

**VI** — Python 3.8 trở lên. Phần lớn script dùng thư viện chuẩn. CSR workbook cần `openpyxl`; PyMuPDF, Pandoc hoặc Typst chỉ cần cho các nhánh nhập/xuất được chọn. Mọi sơ đồ đều là draw.io do script đi kèm vẽ. Skill hỏi trước khi cài package/công cụ. Mạng chỉ dùng để nghiên cứu tham chiếu hoặc tải nội dung đã được người dùng đồng ý.

## Use / Cách dùng

Claude Code: `/vlsit-asic-ip-microspec`; Codex: `$vlsit-asic-ip-microspec`; DeepSeek Harness: `/vlsit-asic-ip-microspec`; or describe the task naturally. / Claude Code: `/vlsit-asic-ip-microspec`; Codex: `$vlsit-asic-ip-microspec`; DeepSeek Harness: `/vlsit-asic-ip-microspec`; hoặc mô tả yêu cầu bằng ngôn ngữ tự nhiên.

## Frequency and logic-depth targets / Mục tiêu tần số và độ sâu logic

**EN** — Section 13.1 records, for every clock domain, the target frequency and the maximum combinational depth per register-to-register stage (in FO4, the delay of an inverter driving four copies of itself), with the input and output logic budget and the technology basis. The skill asks for these targets and explains why: the depth target is what lets the architecture decide early where to pipeline, so the RTL does not grow large combinational paths (wide ripple adders, long priority chains, deep muxes) that later miss timing and force a redesign. When the user does not know the frequency or the library, the skill proposes an FO4 target derived from usable time = period − (clock-to-Q + setup + uncertainty) and records it as an assumption. Section 13.2 lists the deepest paths with their estimated depth and the decision (meets, pipeline, precompute, split, faster structure, or multicycle with its timing exception) and the latency impact (R-079, R-080; checked by `vlsit_spec_tool.py check`).

**VI** — Mục 13.1 ghi cho mỗi clock domain: tần số mục tiêu và độ sâu logic tổ hợp tối đa giữa hai thanh ghi (đơn vị FO4, trễ của một inverter kéo bốn inverter giống nó), ngân sách logic ở input/output và cơ sở công nghệ. Skill hỏi user các mục tiêu này và giải thích lý do: có mục tiêu độ sâu thì kiến trúc quyết định sớm chỗ cần pipeline, tránh RTL sinh ra mạch tổ hợp lớn (bộ cộng ripple rộng, chuỗi ưu tiên dài, mux nhiều tầng) rồi không đạt timing và phải thiết kế lại. Nếu user chưa biết tần số hay thư viện, skill đề xuất mục tiêu FO4 tính từ thời gian khả dụng = chu kỳ − (clock-to-Q + setup + uncertainty) và ghi thành giả định. Mục 13.2 liệt kê các đường sâu nhất kèm độ sâu ước lượng, quyết định (đạt, pipeline, tính trước, tách, cấu trúc nhanh hơn, hoặc multicycle kèm timing exception) và ảnh hưởng latency (R-079, R-080; kiểm bằng `vlsit_spec_tool.py check`).

## Module specifications / Đặc tả từng module

**EN** — The specification is a folder (R-081). The TOP file keeps the IP-level contract; every module of section 14.2 whose Source is `new` or `structural` gets its own shorter file from `reference/templates/VLSIT_Module_Specification_Template.md`, focused on features, functions, function blocks, a complete interface, parameters, FSMs, full waveforms, registers used, PPA, reset and errors (R-084). Before writing them, `vlsit_spec_tool.py modules` counts the modules and the skill tells the user how many module files and block diagrams it will write and which modules get none and why (R-082). Each module file has a block diagram in section 4.2: the logic written directly in the module's RTL is split into function blocks drawn with a dashed outline (label line 2 `(function)`, at most 10), child instances are drawn solid, and every block is connected and described (R-083). `check-module` checks each file.

**VI** — Đặc tả là một thư mục (R-081). File TOP giữ hợp đồng mức IP; mỗi module ở mục 14.2 có Source là `new` hoặc `structural` có file riêng ngắn hơn, theo mẫu `reference/templates/VLSIT_Module_Specification_Template.md`, tập trung vào feature, function, block function, interface đầy đủ, parameter, FSM, waveform đầy đủ, register dùng, PPA, reset và lỗi (R-084). Trước khi viết, `vlsit_spec_tool.py modules` đếm số module và skill thông báo cho user số file module và block diagram sẽ viết, module nào không có file và lý do (R-082). Mỗi file module có block diagram ở mục 4.2: logic viết trực tiếp trong RTL của module được tách thành các block function vẽ khung nét đứt (dòng 2 của nhãn là `(function)`, tối đa 10), instance module con vẽ khung nét liền, mọi block đều được nối và mô tả (R-083). `check-module` kiểm tra từng file.

**EN** — The IP top is structural (R-089): section 14.2 gives every function block an owning child module, and `vlsit_spec_tool.py check` reports logic assigned to the top (`--existing-rtl` turns this into a warning).

**VI** — TOP của IP chỉ để kết nối (R-089): mục 14.2 giao mỗi function block cho một module con, và `vlsit_spec_tool.py check` báo lỗi khi logic được giao cho TOP (dùng `--existing-rtl` thì chỉ cảnh báo).

## Diagram coverage / Phạm vi sơ đồ

**EN** — Section 10.1 covers every FSM with a checked diagram, its purpose, each state function and abstract transition events mapped to exact conditions. Every required block diagram, including detail views, connects each block to a distinct peer and describes the blocks and interfaces.

**VI** — Mục 10.1 có hình đã kiểm tra cho từng FSM, mô tả chức năng FSM, chức năng từng trạng thái và ánh xạ sự kiện chuyển trạng thái sang điều kiện chính xác. Ở mọi cấp sơ đồ khối được yêu cầu, mỗi khối phải nối với ít nhất một khối khác và có mô tả chức năng cùng giao diện kết nối.

## FSM draw.io example / Ví dụ FSM bằng draw.io

Open the editable [Moore transfer controller](reference/examples/vlsit_fsm_moore_transfer.drawio) example to see reset entry, hold loops and labeled transitions. / Mở ví dụ để xem đường vào do reset, vòng lặp giữ trạng thái và các điều kiện chuyển trạng thái. Tệp có thể chỉnh sửa trực tiếp trong draw.io.
