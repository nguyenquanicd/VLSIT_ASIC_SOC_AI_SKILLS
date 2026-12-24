# VLSIT RTL Bug Fix / Sửa bug RTL

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| RTL | Register-Transfer Level | Mã phần cứng tổng hợp được; là đối tượng được sửa. |
| FSM | Finite-State Machine | Máy trạng thái, ví dụ trình tự reset hoặc handshake. |
| SVA | SystemVerilog Assertion | Thuộc tính trong đặc tả, đánh số theo ID. |
| Fail-before / pass-after | Same testcase, configuration and seed failing on the old RTL and passing on the fixed RTL | Cùng testcase, cấu hình và seed: fail trên RTL cũ, pass trên RTL đã sửa. |

**EN** — Fixes one RTL bug that the engineer confirmed as `Fix RTL` in the project's bug report. The skill reproduces the failure on the unmodified RTL, traces the root cause with a cross-reference of every related signal in each parameter branch, checks every clause of the cited requirement, and sweeps sibling modules for the same defect. It presents a fix plan with the side effects and waits for approval, changes the RTL minimally, keeps every RTL copy in sync, compares lint against the baseline, and verifies with at most five testcase IDs, including a fail-before/pass-after pair. It then updates the specification, the README and the bug report, asks before committing on branch `fix/<bug-id>` (no push), and closes the bug only when the scripted closing check passes.

**VI** — Sửa một bug RTL đã được kỹ sư xác nhận `Fix RTL` trong bug report của dự án. Skill tái hiện lỗi trên RTL chưa sửa, truy nguyên nhân gốc bằng bảng tham chiếu chéo mọi tín hiệu liên quan ở từng nhánh tham số, đối chiếu từng câu của requirement và rà các module anh em tìm lỗi tương tự. Skill trình kế hoạch sửa kèm tác dụng phụ và chờ duyệt, sửa RTL tối thiểu, đồng bộ mọi bản sao RTL, so sánh lint với bản gốc, và kiểm chứng bằng tối đa năm testcase ID, trong đó có cặp fail-before/pass-after. Sau đó skill cập nhật spec, README và bug report, hỏi trước khi commit lên nhánh `fix/<bug-id>` (không push), và chỉ đóng bug khi bước kiểm tra điều kiện đóng bằng script đạt.

## Inputs and outputs / Đầu vào và đầu ra

- **Required / Bắt buộc:** the bug report and the bug ID, the RTL folder, the simulation and lint commands (from the bug's Reproduction field, the project README or the user). / Bug report và mã bug, thư mục RTL, lệnh mô phỏng và lint (lấy từ mục Reproduction, README dự án hoặc do user cung cấp).
- **Output / Đầu ra:** fixed RTL and synchronized copies, updated specification, README and bug report, and `<IP root>/bug_fix/<BUG-ID>/` with `fix_plan.md`, `runs.json` and the tool outputs. / RTL đã sửa và các bản sao đồng bộ, spec, README và bug report đã cập nhật, và thư mục làm việc chứa kế hoạch sửa, ledger và kết quả các lệnh.

## Scripts / Script

`scripts/vlsit_rtl_bug_fix.py` (Python 3.8+, standard library only / chỉ dùng thư viện chuẩn):

| Action | EN | VI |
|---|---|---|
| `intake` | Read one bug and gate on `Fix RTL` (exit 4 otherwise) | Đọc một bug, chặn nếu quyết định không phải `Fix RTL` |
| `xref` | Declarations, assignments, reads and connections of each signal, with parameter branches | Nơi khai báo, gán, đọc, nối của từng tín hiệu và các nhánh tham số |
| `similar` | Regex search outside comments across RTL files | Tìm pattern ngoài comment trên các file RTL |
| `sync` | Compare an RTL file with its copies by SHA-256 | So hash giữa file RTL và các bản sao |
| `lint-diff` | New and fixed lint warnings against the baseline | Cảnh báo lint mới và đã hết so với bản gốc |
| `runs add`, `runs check` | Testcase ledger: at most five testcase IDs, fail-before/pass-after pair | Ledger testcase: tối đa năm ID, cặp fail-before/pass-after |
| `close-check` | Closing rules: decision, commit hash, ledger run IDs, index status | Điều kiện đóng bug |

Self-test / Tự kiểm tra: `python scripts/vlsit_test_rtl_bug_fix.py`.

## Invoke / Cách gọi

Ask in plain words, for example "fix BUG-002 in bug_report/vlsit_demo_verification.md", or call the skill by its name `vlsit-rtl-bug-fix` with the tool's skill command. / Yêu cầu bằng lời, ví dụ "sửa BUG-002 trong bug_report/vlsit_demo_verification.md", hoặc gọi skill theo tên `vlsit-rtl-bug-fix` bằng lệnh gọi skill của tool.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_bug_fix.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_bug_fix.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
