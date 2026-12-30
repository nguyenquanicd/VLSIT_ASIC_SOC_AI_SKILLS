# vlsit-verification-generator

<!-- VLSIT_TERMINOLOGY_START -->
**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| BFM | Bus Functional Model | Mô hình hành vi giao tiếp bus, thường phát hoặc phản hồi giao dịch; không tự đồng nghĩa VIP đã qualification. |
| VIP | Verification Intellectual Property (Verification IP) | Bộ thành phần verification tái sử dụng theo phạm vi công bố; phải nêu rõ kiểm tra, coverage và qualification. |
| VPI | Verilog Procedural Interface | API truy cập đối tượng/callback của simulator; không phải VIP. |
| DPI | Direct Programming Interface | Giao diện gọi hàm giữa SystemVerilog và ngôn ngữ ngoài, thường C/C++; không đồng nghĩa VPI. |
| DUT | Design Under Test | Thiết kế và cấu hình cụ thể đang được kiểm chứng. |
| RTL | Register-Transfer Level | Mức mô tả phần cứng bằng thanh ghi và logic tổ hợp. |
| IP | Intellectual Property (hardware IP) | Khối thiết kế hoặc tài sản verification tái sử dụng; không nhầm Internet Protocol trong mạng. |
| UVM | Universal Verification Methodology | Phương pháp/thư viện verification tái sử dụng; BFM hoặc testbench không bắt buộc dùng UVM. |
| ASIC | Application-Specific Integrated Circuit | Vi mạch cho ứng dụng cụ thể; mức sẵn sàng ASIC cần evidence thực tế. |
| SoC | System on Chip | Hệ thống tích hợp trên chip; CPU/accelerator độc lập có thể vẫn là DUT cấp block. |

**EN:** BFM is a bus model; VIP is verification IP; VPI and DPI are simulator programming interfaces. They are not interchangeable.

**VI:** BFM là mô hình giao tiếp bus; VIP là thành phần verification; VPI/DPI là giao diện lập trình của simulator. Không dùng thay thế các tên này.

<!-- VLSIT_TERMINOLOGY_END -->
**EN:** Plans and executes scoped RTL verification for components, VIPs, blocks and systems, including large IP without a dedicated VIP. Uses lightweight BFMs and independent C, C++ or Python reference models. Reconciles requirements and assesses measured closure; human sign-off remains separate.

**VI:** Lập kế hoạch và thực hiện verification RTL cho component, VIP, block và hệ thống, kể cả IP lớn không có VIP chuyên dụng. Dùng BFM gọn và model tham chiếu độc lập C, C++ hoặc Python. Kiểm đủ requirement và đánh giá closure từ evidence đo được; sign-off là quyết định riêng.

## Functions / Chức năng

| EN | VI |
|---|---|
| Choose level from the DUT boundary; a standalone CPU or accelerator can be a block. | Chọn cấp theo ranh giới DUT; CPU/accelerator độc lập có thể được verify ở cấp block. |
| Detect missing and unknown requirements/protocol clauses against an approved inventory. | Phát hiện requirement/clause bị bỏ sót hoặc ngoài phạm vi đã duyệt. |
| Build a local BFM, passive monitor, independent scoreboard, assertions and coverage. UVM is optional. | Tạo BFM, monitor thụ động, scoreboard độc lập, assertion và coverage; UVM là tùy chọn. |
| Always require a self-written verification model derived from the standard or the specification; two designs that only talk to each other are rejected. | Luôn bắt buộc có verification model tự viết theo chuẩn hoặc spec để đối chứng với RTL; không chấp nhận môi trường chỉ có hai design giao tiếp với nhau. |
| Search first for the official simulation model of every external device (flash, RAM, camera sensor, PHY) and integrate it unmodified as the peer of the DUT, with its license recorded and the user's agreement before a download; the self-written model still monitors and judges. | Ưu tiên tìm model mô phỏng chính thức của hãng cho mọi thiết bị ngoài (flash, RAM, camera, PHY) và tích hợp nguyên bản làm đối tác của DUT, có ghi nhận giấy phép và chỉ tải khi người dùng đồng ý; model tự viết vẫn giám sát và đánh giá. |
| Analyse differences between model and RTL; when the specification does not decide, both stay unchanged and the user chooses to fix the RTL or the model. | Phân tích sai khác giữa model và RTL; nếu spec không đủ để kết luận thì giữ nguyên cả hai và để user chọn sửa RTL hay model. |
| Couple C/C++/Python models through offline vectors, transaction streams or available simulator bindings. | Ghép model C/C++/Python bằng vector offline, transaction stream hoặc binding simulator có sẵn. |
| Apply CPU, PCIe/UCIe, bus/NoC, NPU/TPU/VPU and codec profiles to the supported architecture. | Dùng profile theo kiến trúc và tính năng thực tế được hỗ trợ. |
| Follow one ordered strategy: failure-mode list, method per obligation (formal first for bounded control logic), qualified oracles before stimulus, all checkers on in every test, no oracle change without triage. | Theo một trình tự thống nhất: liệt kê failure mode, chọn phương pháp cho từng obligation (formal trước cho logic điều khiển có không gian trạng thái nhỏ), qualify oracle trước khi viết stimulus, bật mọi checker trong mọi test, không sửa oracle khi chưa triage. |
| Write a readable plan document (environment summary, test plan, coverage model, closure criteria) consistent with the CSV vplan. | Viết plan dạng tài liệu (tóm tắt môi trường, test plan, coverage model, tiêu chí closure) nhất quán với vplan CSV. |
| Before any environment code, write a Design Verification Specification (`dv_spec.md`): at least two environment options (for example UVM layered, lightweight SV BFM, cocotb, formal-heavy) compared on reuse, effort per new testcase, speed, tools and risk, for the user to choose (R-249); then the selected environment's block diagram, methodology, reuse design and how to write a testcase with a scenario API, template and worked example (R-248). The environment must be reusable: a new test only composes library scenarios and never edits the environment (R-287). Approved at gate G1. The document is written for a human engineer to approve, following [reference/vlsit_dv_spec_guide.md](reference/vlsit_dv_spec_guide.md) and the as-built [CAN FD example](reference/examples/vlsit_can_fd_dv_spec_example.md): document control and an evidence rule (`path:line` for every fact, "unknown" or "not measured" where no file shows it), scope, goals, levels and a method allocation table, block diagrams, a file map and one description per component with its limitations, a test-writing guide with rules and a review checklist, and how correctness is ensured (each oracle with what it cannot detect, oracle qualification, pass rule, residual risk) (R-290 to R-294). At least two figures are mandatory, the environment and the testbench structure (hierarchy from the top module to the test layer), plus an internal diagram for each complex component; every figure uses the real names from the code, labels each connection, marks active and passive blocks and has a legend (R-296). After each regression an as-built issue adds the test inventory, results, coverage status, inconsistencies, gaps and recommendations (R-295). `scripts/vlsit_dv_spec_check.py` checks both issues. | Trước khi viết code môi trường, tạo Design Verification Specification (`dv_spec.md`): ít nhất hai phương án môi trường (ví dụ UVM nhiều lớp, BFM SystemVerilog gọn, cocotb, thiên về formal) so sánh về tái sử dụng, công sức viết một testcase mới, tốc độ, tool và rủi ro để user chọn (R-249); sau đó mô tả môi trường đã chọn: sơ đồ khối, phương pháp, thiết kế tái sử dụng và cách viết testcase bằng scenario API, template và ví dụ mẫu (R-248). Môi trường phải tái sử dụng cao: test mới chỉ ghép các scenario có sẵn, không sửa môi trường (R-287). Duyệt ở gate G1. Tài liệu viết để kỹ sư duyệt, theo [hướng dẫn](reference/vlsit_dv_spec_guide.md) và [ví dụ CAN FD](reference/examples/vlsit_can_fd_dv_spec_example.md): bảng kiểm soát tài liệu và quy tắc bằng chứng (mọi số liệu dẫn `path:line`, ghi "unknown" hoặc "not measured" khi không có file chứng minh), phạm vi, mục tiêu, các level và bảng phân bổ phương pháp, sơ đồ khối, file map và mô tả từng component kèm giới hạn, hướng dẫn viết test kèm quy tắc và checklist review, và cách đảm bảo tính đúng (mỗi oracle nêu rõ điều không phát hiện được, qualification oracle, pass rule, rủi ro còn lại) (R-290 đến R-294). Bắt buộc tối thiểu hai sơ đồ: môi trường và cấu trúc testbench (phân cấp từ top module tới lớp test), cùng sơ đồ bên trong cho component phức tạp; mọi sơ đồ dùng đúng tên trong code, ghi tên trên mỗi đường nối, phân biệt khối active/passive và có chú giải (R-296). Sau mỗi regression phát hành bản as-built có danh sách test, kết quả, trạng thái coverage, điểm mâu thuẫn, lỗ hổng và khuyến nghị (R-295). `scripts/vlsit_dv_spec_check.py` kiểm cả hai bản. |
| `dv_spec.md` is the one narrative document of the environment (R-297); earlier scattered test plans, result notes, coverage plans and defect sections are folded in and listed as superseded. It also gives the DUT boundary and every interface with its signals (R-298), an independent build flow from its own filelists with one command per configuration and no scratch path (R-299), the testcase structure with reusable sequences, a replayable seed and self-checking (R-300), bind-able reusable checkers with hit counting where an unexercised checker is a failure or a gap (R-301), the scoreboard and reference model with end-of-test checks (R-302), the coverage strategy with targets, merge, waivers and fast-closure tactics (R-303), the regression tiers and the RTL, netlist and metastability branches (R-304), and requirement-to-check traceability generated from the vplan (R-305). | `dv_spec.md` là tài liệu mô tả duy nhất của môi trường (R-297); các test plan, ghi chú kết quả, coverage plan và mục lỗi rời rạc trước đó được gộp vào và liệt kê là đã thay thế. Tài liệu nêu ranh giới DUT và mọi interface kèm tín hiệu (R-298), luồng build độc lập từ filelist riêng, một lệnh cho mỗi cấu hình, không dùng đường dẫn scratch (R-299), cấu trúc testcase với sequence tái sử dụng, seed phát lại được và tự kiểm tra (R-300), checker/SVA bind được, tái sử dụng, có đếm số lần kích hoạt và checker không được kích hoạt bị coi là lỗi hoặc lỗ hổng (R-301), scoreboard và reference model có kiểm tra cuối test (R-302), chiến lược coverage với mục tiêu, merge, waiver và cách đóng nhanh (R-303), các tầng regression và nhánh RTL, netlist, metastability (R-304), và truy vết yêu cầu tới check sinh từ vplan (R-305). |
| Every defect goes to one bug report, `bug_report/vlsit_<ip>_verification.md`, with one table per bug: reproduction (test, seed, log line), symptom, root cause at `file:line`, evidence, classification, proposed action and conclusion (R-310, R-311), and the columns `Engineer Confirmation` (`Pending` from the AI; `Fix RTL`, `Update document`, `Waive` or `Need more info` from the engineer), Engineer, Date and Resolution (R-312). `scripts/vlsit_bug_report.py` checks it; `--require-confirmation` at sign-off. | Mọi lỗi ghi vào một bug report duy nhất `bug_report/vlsit_<ip>_verification.md`, mỗi bug một bảng: cách tái hiện (test, seed, dòng log), triệu chứng, nguyên nhân gốc tại `file:line`, bằng chứng, phân loại, hành động đề xuất và kết luận (R-310, R-311), cùng các cột `Engineer Confirmation` (AI ghi `Pending`; kỹ sư chọn `Fix RTL`, `Update document`, `Waive` hoặc `Need more info`), Engineer, Date và Resolution (R-312). `scripts/vlsit_bug_report.py` kiểm tra; dùng `--require-confirmation` khi sign-off. |
| Report each test with its purpose, status and cause, a failure analysis by category, a coverage summary by feature and review columns for an engineer or an independent AI agent. | Báo cáo từng test với mục đích, trạng thái và nguyên nhân, phân tích lỗi theo loại, bảng tổng hợp coverage theo tính năng và cột review cho engineer hoặc một AI agent độc lập. |
| Record a functional verification matrix (which features and functions each test combines, which functions are only tested alone) ordered by defect risk, with wider combinations first at the same risk priority, in the verification plan and the report (R-246); describe every combined test with its functions and interaction (R-247). | Ghi functional verification matrix (mỗi test combine những feature/function nào, function nào mới chỉ có test đơn lẻ) trong verification plan và report, ưu tiên test theo rủi ro lỗi, dùng số function kết hợp để xếp hạng khi ngang mức (R-246); mô tả rõ từng combined test: combine function nào và kiểm tương tác gì (R-247). |
| Select scenarios by coverage gain, runtime and fault-detection diversity; retain bug regressions. | Chọn scenario theo coverage tăng thêm, thời gian và khả năng phát hiện lỗi; giữ test cho bug cũ. |
| Audit testcase quality and fault detection independently from simulation status; require reachable checkpoints and qualified checker activity. | Đánh giá chất lượng và khả năng bắt lỗi độc lập với trạng thái mô phỏng; yêu cầu checkpoint được tới và checker đã qualification phải hoạt động. |
| Require a structured software/transaction-flow header for every testcase, separate waveforms for the ten highest-priority tests (or all if fewer), and per-test human-engineer review. | Yêu cầu header mô tả software/transaction flow cho từng testcase, waveform riêng cho 10 test ưu tiên cao nhất (hoặc tất cả nếu ít hơn) và kỹ sư review từng testcase. |
| Write one `coverage/coverage_report.md` for the final regression, with calculation method, raw and adjusted coverage, uncovered-point audit, approved exclusions and a table of related files and their purposes. Record the engineer's decision at G5. | Viết một `coverage/coverage_report.md` cho regression cuối, gồm cách tính, coverage trước và sau exclusion, audit, exclusion đã duyệt và bảng file liên quan kèm mục đích. Ghi quyết định của kỹ sư tại G5. |
| Check every obligation/configuration, metric target, property activity, baseline hash and waiver. | Kiểm từng nghĩa vụ/cấu hình, mục tiêu coverage, hoạt động property, hash baseline và waiver. |
| Bound simulation concurrency by measured RAM; use scoped waveform capture, monitor disk headroom and losslessly compress large evidence without deleting retained runs. | Giới hạn số job theo peak RAM đo được; capture waveform có chọn lọc, theo dõi dung lượng và nén lossless evidence lớn mà không xóa run đã lưu. |

**EN** — Prioritize tests that can expose real bugs at boundaries and in feature interactions. Coverage-driven tests need a specification-derived failure mode, an active checker or assertion, and a named functional bin or activation point with run evidence. Unchecked hits are exploratory and do not count toward verification closure.

**VI** — Ưu tiên test có khả năng phát hiện bug thật ở điều kiện biên và tương tác giữa các chức năng. Test bổ sung coverage phải có giả thuyết lỗi theo đặc tả, checker hoặc assertion thực sự chạy, và functional bin hoặc điểm kích hoạt có bằng chứng. Hit chưa được kiểm chỉ dùng để thăm dò.

## Testcase quality and engineer review / Chất lượng testcase và kỹ sư review

**EN:** Every testcase source starts with a completed header stating its purpose, requirements, configuration, detailed software-visible flow (or a justified protocol-only `N/A`), stimulus, expected outcomes, named checkpoints, checker/oracle, targeted defect and replay command. Assess whether the case actually reaches its checkpoints and detects faults; a zero exit code, `PASS` string, code coverage or inactive assertion is not enough. Produce one run-bound waveform for each of the ten highest-risk tests, or for every test when there are fewer than ten. A named hardware verification engineer must inspect every testcase source and result and every waveform artifact produced for the campaign. Until the engineer records a disposition, the review remains pending.

**VI:** Mỗi source testcase phải có header hoàn chỉnh: mục đích, requirement, cấu hình, software flow chi tiết (hoặc ghi rõ `N/A` cho test chỉ kiểm protocol và nêu lý do), stimulus, kết quả mong đợi, checkpoint, checker/oracle, lỗi mục tiêu và lệnh chạy lại. Phải đánh giá test có thực sự tới checkpoint và bắt được lỗi không; mã thoát 0, chuỗi `PASS`, code coverage hoặc assertion không hoạt động không đủ. Tạo waveform gắn với run cho 10 test rủi ro cao nhất, hoặc mọi test nếu tổng số ít hơn 10. Kỹ sư verification phần cứng phải kiểm tra source và kết quả của từng testcase cùng mọi waveform được tạo cho campaign. Khi kỹ sư chưa ghi kết luận, trạng thái review vẫn là pending.

**EN:** A confirmed false PASS, vacuous result, fabricated evidence or falsely claimed engineer review is dishonest/misleading AI verification behavior and an integrity failure; place the campaign on `INTEGRITY_HOLD`. Acknowledge plainly that the previous claim was false. Retract affected PASS/coverage/closure claims, preserve the original evidence, identify the cause, and rerun affected cases from a clean source-bound run. Do not silently repair the report or describe the false claim as a minor issue. Do not infer deliberate intent without evidence.

**VI:** Nếu xác nhận PASS giả, test rỗng, evidence bị tạo giả hoặc khai báo sai rằng kỹ sư đã review, phải xem đây là hành vi xác minh gian dối/sai lệch của AI và lỗi integrity; chuyển campaign sang `INTEGRITY_HOLD`. AI phải thừa nhận rõ kết luận trước đó là sai. Thu hồi các kết luận PASS/coverage/closure bị ảnh hưởng, giữ evidence gốc, tìm nguyên nhân và chạy lại các case liên quan từ run mới gắn với source. Không được âm thầm sửa report hoặc xem đây là lỗi nhỏ; không kết luận AI cố ý gian dối nếu chưa có bằng chứng về ý định.

**EN** — Write the test plan and testcases using the approved specification and its incorporated clauses only. Each testcase must implement at least five distinct functional checkpoints or assertions with traceable requirements and recorded outcomes.

**VI** — Chỉ dùng đặc tả đã duyệt và các điều khoản chuẩn mà đặc tả viện dẫn để lập test plan và viết testcase. Mỗi testcase phải thực thi ít nhất 5 checkpoint hoặc assertion chức năng riêng biệt, có mã yêu cầu và kết quả cho từng điểm kiểm tra.

## Inputs and outputs / Đầu vào và đầu ra

**EN:** Supply RTL directory/top/filelist, specification and requirement IDs, applicable standard revisions, supported configurations and available tools. Provide existing VIP/model sources when available. The skill asks about missing behavior rather than inventing expected results. Outputs include the vplan, model/coverage contracts, project-specific environment, testlist, raw evidence, normalized observations, gap/waiver records and one verification report.

**VI:** Cung cấp thư mục RTL/top/filelist, specification và requirement ID, revision chuẩn, cấu hình và tool hiện có. Cung cấp VIP/model có sẵn nếu có. Skill hỏi khi thiếu hành vi, không tự tạo giá trị kỳ vọng. Đầu ra gồm vplan, model/coverage contract, môi trường cho dự án, testlist, evidence gốc, observations chuẩn hóa, gap/waiver và một verification report.

## Usage options / Các cách sử dụng

1. **Manual / Thủ công:** Open `SKILL.md` and ask the assistant to follow the complete skill folder. / Mở `SKILL.md` và yêu cầu assistant thực hiện theo toàn bộ thư mục skill.
2. **Repository discovery / Nhận diện trong repo:** Open this repository and invoke `vlsit-verification-generator` by name. Its `.agents/skills`, `.claude/skills` and `.dsh/skills` copies are synchronized. / Mở repo và gọi tên skill; các cây discovery chứa cùng một bản.
3. **Project installation / Cài cho dự án:** Copy the complete folder into the project's matching assistant skill directory, keeping scripts and references. / Chép cả thư mục vào cây skill của dự án, giữ đầy đủ script và reference.
4. **User installation / Cài cho user:** Copy the complete folder to the configured user skill directory, such as `~/.codex/skills`, `~/.claude/skills` or `~/.dsh/skills` where supported. Refresh discovery or reopen the session when needed. / Chép cả thư mục vào cây skill user được hỗ trợ; làm mới hoặc mở lại phiên khi cần.

## Example / Ví dụ

```text
Use vlsit-verification-generator to verify the supplied NoC RTL without a dedicated
VIP. Treat the router as a block DUT. Use a small SystemVerilog BFM and an independent
Python routing model. Cover routing, arbitration, backpressure, credit conservation,
reset and error recovery for the approved configurations. Retain bug regressions
and report measured gaps under the agreed runtime budget.
```

**EN:** A CPU can use an independent architectural C/C++ model; an accelerator can use a Python tensor model; a codec can use a reviewed C reference implementation. Models predict functional results while separate monitors/assertions check protocol and timing.

**VI:** CPU có thể dùng model kiến trúc C/C++ độc lập; accelerator dùng model tensor Python; codec dùng implementation tham chiếu C đã review. Model dự đoán chức năng, còn monitor/assertion kiểm protocol và timing.

## Checks and limits / Kiểm tra và giới hạn

Run from the skill folder / Chạy từ thư mục skill:

```sh
python scripts/vlsit_verify_plan.py check vplan.csv --spec-index requirements.txt
python scripts/vlsit_verify_plan.py matrix vplan.csv --output functional_matrix.md
python scripts/vlsit_verify_plan.py stats vplan.csv --spec-index requirements.txt
python scripts/vlsit_verify_closure.py --vplan vplan.csv --spec-index requirements.txt --contract closure_contract.json --observations closure_observations.json
python scripts/vlsit_verify_selftest.py
```

**EN:** Python 3.8+ standard library is sufficient for the checkers. Simulation/formal engines, C/C++ compilers and model libraries must be available before use; installation needs authorization. This package provides workflows/contracts/checkers, not full protocol VIPs, complete CPU/codec models or universal vendor-report parsers. Project-specific adapters or reviewed manual extraction must link actual measurements to raw evidence. Self-tests exercise checker logic, not DUT verification; automated evidence checks cannot replace the required engineer review or prove exhaustive correctness.

**VI:** Checker dùng Python 3.8+ và thư viện chuẩn. Simulator/formal, C/C++ compiler và thư viện model phải có sẵn; cài đặt cần được cho phép. Skill cung cấp workflow/contract/checker, không đóng gói VIP/model hoàn chỉnh hay parser chung cho mọi tool. Adapter hoặc bản trích xuất được review phải liên kết số liệu thật với evidence gốc. Self-test chỉ kiểm logic checker; kiểm tra evidence tự động không thay thế kỹ sư review hoặc chứng minh tính đúng toàn diện.

**EN:** Plan validation, artifact validation, measured closure and human sign-off are distinct verdicts. Missing tools, unsupported features and unmeasured coverage stay visible. Simulation coverage does not establish exhaustive correctness.

**VI:** Plan validation, artifact validation, measured closure và human sign-off là các kết luận riêng. Phải báo tool thiếu, tính năng chưa hỗ trợ và coverage chưa đo. Coverage simulation không chứng minh tính đúng cho mọi trạng thái.

References / Tài liệu: [workflow](SKILL.md), [rules](rule.md), [large-IP guide](reference/vlsit_large_ip_verification.md), [closure schema](reference/vlsit_closure_contract.md).


## Schema v2 hardening / Gia cố schema v2

**EN:** Closure now checks live build inputs, actual compile/configuration identity,
qualified producer receipts against raw logs, model/scoreboard qualification and
comparison counts, complete scenario matrices, consistent assertion counters and
coverage as a union of approved bin IDs. Default exit 0 means MET without waivers;
MET_WITH_WAIVERS returns 3. Use `--output closure_result.json` for CI and an explicit
`--allow-waivers` only when the project policy permits conditional closure.

**VI:** Closure kiểm hash source thực tế và đầu vào compile/cấu hình, đối chiếu
receipt của producer đã qualification với log gốc, kiểm model/scoreboard và số
phép so sánh, ma trận scenario, counter assertion và coverage tính bằng hợp bin.
Mã 0 mặc định chỉ dành cho MET không waiver; MET_WITH_WAIVERS trả mã 3. Dùng
`--output closure_result.json` trong CI; chỉ dùng `--allow-waivers` khi chính sách
cho phép kết quả có điều kiện.

**EN:** Schema v1 closure inputs must be migrated using the linked schema guide and
v2 templates. Review/qualification records are auditable trust inputs, not digital
signatures. The checker verifies binding/consistency; independent model correctness,
complete specification extraction and actual vendor-tool result interpretation still
require review and qualified producers. Synthetic self-tests are not DUT evidence.

**VI:** Phải chuyển dữ liệu closure schema v1 sang v2 theo hướng dẫn và template.
Record review/qualification là đầu vào tin cậy để audit, không phải chữ ký số.
Checker xác minh liên kết và tính nhất quán; vẫn cần review tính đúng của model,
độ đầy đủ khi tách specification và producer diễn giải kết quả tool. Self-test
mô phỏng dữ liệu không phải bằng chứng verification DUT.


## Basic configuration tests / Test cơ bản theo cấu hình

**EN** — Inventory every legal parameter option from the approved specification. Run checked basic behavior for all options before the extended regression. Report basic status and coverage per configuration.

**VI** — Lấy danh sách mọi option hợp lệ từ đặc tả đã duyệt. Chạy test chức năng cơ bản có kiểm tra đúng sai cho toàn bộ option trước regression mở rộng. Báo trạng thái basic và coverage riêng theo từng cấu hình.

## Retained simulation workspace / Lưu môi trường simulation

**EN:** Every new simulation project uses a separate sim/ directory outside the
original RTL tree. Preserve docs, environment/BFMs, testbench, DUT baseline,
C/C++/Python models, tests/vectors, scripts, exact commands/environment records,
all run logs and immutable input snapshots. Keep failed runs too; no automatic
cleanup removes environments/testbenches after reporting.

**VI:** Mỗi dự án simulation mới dùng thư mục sim/ riêng ngoài cây RTL gốc. Giữ
đủ docs, environment/BFM, testbench, DUT baseline, model C/C++/Python, test/vector,
script, lệnh/biến môi trường thực tế, log và snapshot đầu vào. Giữ cả run lỗi;
không tự xóa môi trường/testbench sau khi báo cáo.

**EN:** sim/README.md must give detailed prerequisites, tool versions, variable
purpose/value/source, working directories, setup/compile/run/coverage/replay
commands, expected artifacts and actual limitations. Record secret variable names
and provisioning instructions without secret values. A cold replay is successful
only after actual execution from retained inputs; otherwise record not_run.

**VI:** sim/README.md phải có điều kiện cần, phiên bản tool, mục đích/giá trị/nguồn
biến, thư mục làm việc, lệnh setup/compile/run/coverage/replay, đầu ra mong đợi và
giới hạn thực tế. Với secret chỉ ghi tên biến và cách cấp, không ghi giá trị.
Chỉ báo chạy lại thành công sau khi thực sự chạy từ đầu vào đã lưu; nếu chưa chạy
thì ghi not_run cùng lý do.

See [workspace structure and retention rules](reference/vlsit_sim_workspace.md).
**EN:** Schema 2 inventories root build files and merged coverage, uses a reviewed
build/runtime dependency export, and checks every cataloged run/snapshot. Missing
history blocks validation and resealing, including --force. Back up the entire sim
package and its catalog. Schema 1 migration preserves its original evidence.

**VI:** Schema 2 lưu cả build file ở root và coverage tổng hợp, yêu cầu export
build/runtime dependency có review, kiểm mọi run/snapshot trong catalog. Mất lịch
sử sẽ chặn check và seal, kể cả --force. Sao lưu toàn bộ sim cùng catalog; giữ
nguyên evidence gốc khi chuyển từ schema 1.

**EN:** init/seal/check do not execute simulation. execute launches the retained
project runner with isolated variables; replay performs a new build/simulation and
compares exact normalized cases/observables and measured tool versions with a
registered original run. A handwritten cold_replay=pass is rejected. Zero exit
without completed, checked cases cannot pass. Success covers only the declared
replay scope, not complete IP correctness or coverage closure.

**VI:** init/seal/check không chạy simulation. execute gọi runner đã lưu với biến
môi trường cách ly; replay thực sự build/simulate mới rồi đối chiếu case/observable
và phiên bản tool với run gốc đã đăng ký. Không nhận cold_replay=pass tự điền.
Exit code 0 nhưng thiếu kết quả hoàn tất và phép kiểm vẫn bị chặn. Kết quả chỉ
áp dụng cho phạm vi replay đã khai báo, không chứng minh toàn IP hay coverage closure.

```sh
python sim/scripts/vlsit_sim_workspace.py execute --root sim --baseline BASELINE_ID --run-id original_001
python sim/scripts/vlsit_sim_workspace.py replay --root sim --baseline BASELINE_ID --run-id replay_001 --reference-run original_001
```

**EN:** Configure the qualified vendor/model adapter first; no simulator or universal
parser is bundled. Package hashes and generated receipts remain auditable trust
records, not signatures. The self-tests execute a synthetic Python producer, not RTL.

**VI:** Cần cấu hình adapter tool/model đã qualification trước; không kèm simulator
hay parser chung cho mọi tool. Hash và receipt là record để audit, không phải chữ
ký số. Self-test thực thi producer Python giả lập, không verification RTL.


## Reusable testcase and environment generators / Script sinh tái sử dụng

**EN:** When creating an environment for reuse, retain generator script(s) for
approved testcase generation and applicable reusable environment components.
They consume reviewed requirements/scenario matrices and protocol/model contracts,
store generated tests and components under sim/, record input/output hashes and
commands in env/generation_manifest.json, and support clean-copy regeneration or
a reviewed diff. Protect existing output from silent overwrite. Generation success
does not qualify the resulting tests/components; review them before execution.

**VI:** Khi tạo môi trường để tái sử dụng, phải lưu script sinh testcase đã duyệt
và các component môi trường phù hợp. Script dùng requirements/scenario matrix cùng
protocol/model contract đã review; lưu test/component được sinh trong sim/, ghi hash
đầu vào/đầu ra và lệnh trong env/generation_manifest.json, hỗ trợ sinh lại trên bản
sao sạch hoặc review diff, và chặn ghi đè âm thầm. Sinh thành công không đồng nghĩa
test/component đã qualification; cần review trước khi chạy.

See [R-276 and generator workflow](reference/vlsit_sim_workspace.md).

## Resource-efficient runs / Tối ưu tài nguyên

**EN:** Review a per-campaign RAM/disk budget before simulation. Run one job by default and raise concurrency only with measured memory headroom. Avoid full-chip/full-duration waveforms unless a test or review needs them; use targeted windows and preserve a failed run before a targeted rerun. Record every run's resource metrics and capture status. Lossless compression is permitted only with a verified round-trip hash and updated catalog. Never remove retained environments, testbenches, runs or evidence to meet a storage limit.

**VI:** Review ngân sách RAM/ổ đĩa trước khi chạy. Mặc định chạy một job; chỉ tăng song song khi số đo chứng minh đủ RAM dự phòng. Không dump waveform toàn chip/toàn thời lượng nếu test hoặc review không cần; dùng phạm vi tín hiệu/thời gian cụ thể và giữ run lỗi trước khi chạy lại để debug. Ghi số liệu tài nguyên và trạng thái capture của từng run. Chỉ nén lossless khi đã xác minh hash giải nén và cập nhật catalog. Không xóa environment, testbench, run hay evidence đã lưu để đạt giới hạn dung lượng.

## Bug report / Báo cáo bug

**EN** — The bugs of this step go to `bug_report/vlsit_<ip>_verification.md` below the IP root, and `spec/VLSIT_<IP>_BUG_REPORT.md` lists the bugs of all steps with status, history and links. See [the standard](reference/vlsit_bug_report_standard.md).

**VI** — Bug của bước này ghi vào `bug_report/vlsit_<ip>_verification.md` dưới thư mục gốc của IP; `spec/VLSIT_<IP>_BUG_REPORT.md` tổng hợp bug của mọi bước kèm trạng thái, lịch sử và link. Xem [tài liệu chuẩn](reference/vlsit_bug_report_standard.md).
