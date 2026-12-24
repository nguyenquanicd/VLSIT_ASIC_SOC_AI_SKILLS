# VLSIT Lint Review / Review lint RTL theo phase

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp; là đầu vào chỉ đọc của skill. |
| Lint | Static rule check of RTL source | Kiểm tra tĩnh RTL theo bộ rule; lint sạch không chứng minh chức năng đúng. |
| CSV | Comma-Separated Values | Định dạng của ledger `lint_violations.csv`. |
| HAL | HDL Analysis and Lint | Tên tool lint của Cadence; giữ nguyên là tên sản phẩm. |

<!-- VLSIT_TERMINOLOGY_END -->
**EN** — Runs the lint tool the user supplies, scans the run logs for setup problems (missing files, black boxes, license, message limits), parses the violation report, reads the RTL behind each violation and writes, per violation group, a verdict, an explanation with `file:line` evidence, at least two handling options with their risk and a recommendation. The skill never edits the RTL, the filelist or the waivers: the designer decides and fixes. Each RTL revision is a phase. When the designer submits revised RTL, the phase closes, lint runs again in a new phase, and the report counts the fixed, remaining, new and reopened violations.

**VI** — Chạy tool lint do user cung cấp, quét log tìm lỗi setup (thiếu file, black box, license, giới hạn số message), parse report violation, đọc RTL tại từng violation và viết cho mỗi nhóm violation: nhận định, giải thích kèm bằng chứng `file:line`, ít nhất hai tùy chọn xử lý kèm rủi ro, và khuyến nghị. Skill không bao giờ sửa RTL, filelist hay waiver: designer quyết định và tự sửa. Mỗi bản RTL là một phase. Khi designer nộp RTL đã sửa, phase cũ đóng, lint chạy lại trong phase mới và report thống kê số violation đã fix, còn lại, mới và tái xuất hiện.

## Inputs and outputs / Đầu vào và đầu ra

- **Required / Bắt buộc:** the lint tool path or a full lint command, the RTL as a filelist or a folder, the top module, the output folder. / Đường dẫn tool lint hoặc lệnh lint đầy đủ, RTL (filelist hoặc thư mục), top module, thư mục output.
- **Command / Lệnh chạy:** a full command from the user runs exactly as given; when only the tool is given, the skill builds the command (and a Tcl file for SpyGlass or VC SpyGlass) and runs it after the user approves. / Lệnh đầy đủ của user được chạy nguyên văn; nếu chỉ có tool, skill tự dựng lệnh (và file Tcl cho SpyGlass, VC SpyGlass) và chỉ chạy sau khi user duyệt.
- **Tools / Tool hỗ trợ:** SpyGlass Lint, VC SpyGlass, Verilator, Verible, Questa, Cadence HAL, and any other tool through a generic regex or CSV parser. The Verilator parser was tested on a real Verilator 5.053 run; the other parsers were built from the documented formats and tested on fixtures, so confirm their first real report against the tool's own summary. / Parser Verilator đã test với Verilator 5.053 chạy thật; các parser còn lại viết theo định dạng tài liệu và test bằng fixture, báo cáo thật đầu tiên cần đối chiếu với tổng số của tool.
- **Output / Đầu ra:** `lint_review_report.md` (overview with the violation count per phase, then one frozen section per phase whose findings register lets the designer confirm each group with name and date; the AI writes `Pending`), `lint_violations.csv` (one row per violation, one status column per phase), `lint_state.json`, and `phase_NN/` with the command, logs and parsed data. / Báo cáo theo phase (bảng findings register để designer xác nhận từng nhóm, AI ghi `Pending`), ledger CSV, file trạng thái và thư mục bằng chứng của từng phase.

## Division of work / Phân vai

**EN** — Scripts do everything with one right answer: running, log classification, parsing, fingerprinting, matching violations across phases, counting, grouping, RTL excerpts, report tables and the final check. The model does the judgement: what a log problem means, the root cause, the verdict, the options, the recommendation and the questions to the designer.

**VI** — Script làm mọi việc có một đáp án đúng: chạy tool, phân loại log, parse, gán dấu vân tay, đối chiếu violation giữa các phase, thống kê, nhóm, trích RTL, sinh bảng trong report và kiểm tra cuối. Model làm phần cần đánh giá: ý nghĩa của lỗi log, nguyên nhân gốc, nhận định, các tùy chọn, khuyến nghị và câu hỏi cho designer.

## Use / Cách gọi

Claude Code: `/vlsit-lint-review`; Codex: `$vlsit-lint-review`; or ask: *"Run lint on this RTL with Verilator and review the violations."* After the designer fixes the RTL: *"The RTL is updated, run the next lint phase."* / Hoặc yêu cầu: *"Chạy lint RTL này bằng Verilator và phân tích violation."* Sau khi designer sửa RTL: *"RTL đã sửa, chạy phase lint tiếp theo."*

Read [SKILL.md](SKILL.md) for the workflow and [rule.md](rule.md) for the mandatory rules (R-001 to R-024). Run `tests/vlsit_test_lint.py` after changing a script. / Đọc [SKILL.md](SKILL.md) để xem quy trình và [rule.md](rule.md) để xem các rule bắt buộc. Chạy `tests/vlsit_test_lint.py` sau khi sửa script.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_lint_review.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_lint_review.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
