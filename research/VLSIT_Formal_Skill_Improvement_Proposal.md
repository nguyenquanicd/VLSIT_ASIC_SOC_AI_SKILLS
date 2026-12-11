# Đề xuất cải tiến `vlsit-formal-verification`

Ngày: 2026-12-08. Trạng thái: **đã thực hiện toàn bộ ngày 2026-12-09, chưa commit** (xem mục 8). Mục 1 đến 7 giữ nguyên nội dung đề xuất ban đầu.

## 1. Nguồn và cách kiểm chứng

| Nguồn | Phiên bản | Vai trò |
|---|---|---|
| [Stork1323/FV_skill](https://github.com/Stork1323/FV_skill) (`formal-sva`) | commit `b8b8e6d` | Nguồn rút rule và ý tưởng |
| [nguyenquanicd/Q3AFORMAL](https://github.com/nguyenquanicd/Q3AFORMAL) | `main`, commit `011ca5e` | Kiểm chứng bằng tool thật |
| `vlsit-formal-verification` | repo này | Đối tượng cần sửa |

Cách kiểm chứng:

- Build `011ca5e` từ mã nguồn (g++ 16.2.0, `-O2`, đủ 5 development profile). Đây **không phải** gói R17 Preview đã đóng gói.
- Chạy lại probe của skill: SVA 118/119 khớp (1 lệch, xem P0-4); RTL 484/484 khớp.
- Thử nghiệm trên một counter 0..9 có reset đồng bộ, cộng các mutant của nó.
- Script của FV_skill **không được chạy**; chỉ đọc.

FV_skill **không có file LICENSE**. Chỉ nên lấy ý tưởng rồi tự viết lại, không copy code hay văn bản.

## 2. P0: sai kết luận hoặc profile đã cũ

### P0-1. Proof rỗng đang được báo là `PROVEN`

Bằng chứng:

- Assertion cố tình viết sai, với trigger `o_cnt == 12` không bao giờ xảy ra: tool trả `PROVEN`, cover đi kèm trả `UNREACHABLE`.
- `vlsit_formal_report.py generate` với đúng hai trạng thái đó ghi `REQ-1 | PROVEN`, mục "Not run, inconclusive and excluded" để trống. `inventory check` PASS.
- Nguyên nhân: `vlsit_formal_report.py:43` coi cover `UNREACHABLE` là đạt.

R-015 bắt buộc phải có cover, nhưng không rule nào nói cover không đạt thì kết quả assertion mất giá trị.

Đề xuất:

- **R-039 (mới):** MUST NOT report a passing assertion as evidence unless its paired cover is `COVERED` in the same configuration, reset policy, assumptions and bound.
- Report: thêm verdict `VACUOUS` (cover `UNREACHABLE`) và `ACTIVATION UNCHECKED` (cover không tìm thấy, lỗi hoặc không chạy). Cả hai chặn kết luận đạt.
- `inventory check` / `report check`: báo lỗi khi gặp hai trường hợp trên.
- Cover được phép `UNREACHABLE` có chủ ý (chứng minh một tình huống bị cấm) phải ghi lý do trong `notes`.
- Phần FV_skill gợi ý: `VACUOUS_PASS` và cover kích hoạt ([rules/50-review.md](https://github.com/Stork1323/FV_skill/blob/b8b8e6d/rules/50-review.md)).

### P0-2. Thiếu reset trong manifest làm kết quả sai theo cả hai chiều

| Thử nghiệm (property đã gate `i_rst_n &&`) | Không có `reset ... cycles 2` | Có `reset ... cycles 2` |
|---|---|---|
| `o_cnt <= 9` (đúng) | `FAIL` (false failure) | `PROVEN` |
| cover `o_cnt == 12` (không thể xảy ra) | `COVERED` (che mất vacuity) | `UNREACHABLE` |

R-022 hiện cho phép chỉ dùng điều kiện reset trong property **hoặc** reset sequence của manifest. Điều kiện trong property không ràng buộc trạng thái đầu.

Đề xuất sửa R-022: khi DUT có state, manifest MUST khai báo `reset ... cycles N` (Event Mask: `initial_reset` hoặc reset theo domain), hoặc `initial` cho từng state; điều kiện reset trong property là phần bổ sung, không thay thế. `vlsit_formal_run.py run` từ chối hoặc cảnh báo khi manifest không có dòng nào, và report ghi `reset_initial_policy` mà tool trả về.

Riêng nhánh Event Mask tôi **chưa** thử trường hợp thiếu reset.

### P0-3. Approval chỉ khóa file plan

`vlsit_formal_run.py:281` và `:296` chỉ băm file plan. SVA, inventory (engine, bound), manifest `.q3a` và RTL đổi sau khi duyệt thì `run` vẫn chấp nhận. Việc này cũng làm R-032 (không âm thầm đổi property fail) khó kiểm.

Đề xuất sửa R-028: approval gồm SHA-256 của plan, SVA và inventory (trừ cột `status`, `evidence`); `run` từ chối nếu lệch. Manifest và RTL chưa có lúc duyệt thì ghi digest vào `results.json` (xem P2-1). Ý tưởng tương ứng của FV_skill: approval theo digest của SVA, approval cũ bị loại.

### P0-4. Profile Event Mask đã cũ

Commit `011ca5e` thêm sequence composition cho Event Mask. Kết quả thử trên build:

| Operator trong Event Mask | `dev-check-events` | `dev-prove-events` |
|---|---|---|
| `or`, `and`, `intersect`, `first_match` | chấp nhận | chấp nhận (`PROVEN`) |
| `throughout`, `within` | `REJECTED` | `REJECTED` |

Câu "Event Mask rejects the sequence operators of O-03" trong `vlsit_tool_profile_q3aformal.md` nay sai. Cần sửa: tách O-03 trong file JSON và Markdown, đổi probe `and in Event Mask` sang `accept`, thêm 5 probe cho các operator còn lại, cập nhật dòng "Tested with the tool". USER_GUIDE chỉ nói tới `dev-check-events`; việc `dev-prove-events` cũng nhận là kết quả tôi đo được, nên ghi rõ như vậy.

## 3. P1: tăng chất lượng review

### P1-1. Rule về chất lượng cover

Bằng chứng: cover `!(o_cnt == 12) || o_cnt == 3` trả `COVERED` dù không cho thấy gì; `vlsit_sva_lint.py` PASS.

Đề xuất **R-040**: cover viết dạng hội (`a && b`), đọc output hoặc spec model; không dùng `|->`, không dùng `!a || b`, không chỉ đọc input. Lint thêm `COVER_SHAPE` và `COVER_INPUT_ONLY`. Style guide thêm danh mục cover lấy từ spec: kịch bản chính, biên (empty, full, max, wrap), từng transition, back-to-back, cross.

### P1-2. Bound phải đủ sâu, có căn cứ từ spec

Bằng chứng: assertion sai tại `o_cnt == 8` cho `BOUNDED_PASS` với `--frames 4` (cover `BOUNDED_COVER_MISS`), và `BOUNDED_FAIL` với `--frames 20`.

Đề xuất sửa R-016: mỗi dòng bounded có `required_depth` và lý do lấy từ spec (một vòng counter, fill rồi drain FIFO, một vòng handshake). Inventory thêm hai cột. `bound < required_depth` hoặc cover chưa đạt trong bound thì verdict là `BOUND SHORT`.

### P1-3. Đo độ mạnh của bộ SVA bằng mutation

Bằng chứng: bộ property `{o_cnt <= 9}` vẫn `PROVEN` trên hai mutant (counter đứng yên; wrap ở 5). Chỉ cover `o_wrap` phát hiện (`UNREACHABLE`), và theo P0-1 report vẫn ghi `PROVEN`.

Đề xuất bước tùy chọn sau khi chạy, **R-041**: tạo mutant trên **bản sao** RTL (không đụng bản gốc, đúng R-033), chạy các assertion đã pass, liệt kê mutant sống sót như property còn thiếu hoặc mutant tương đương. Mutation score không phải bằng chứng verification. Script mới `vlsit_formal_mutate.py`, chỉ thư viện chuẩn, tự viết. Cần approval vì chạy trên thiết kế.

### P1-4. Spec model (thanh ghi tham chiếu) cho FIFO, counter, thứ tự dữ liệu

Skill hiện không hướng dẫn viết model. Bằng chứng trên build:

- Model counter trong wrapper top và trong monitor `bind`: invariant `PROVEN`, và bắt được mutant wrap-ở-5 đã lọt lưới (`FAIL`).
- Property trong monitor `bind` phải gọi bằng tên có instance (`u_model.as_model`); tên trần bị `SETUP_ERROR`.
- `vlsit_formal_inventory.py check` đòi label bắt đầu bằng `as_`/`c_`, nên tên có instance bị từ chối: **pipeline hiện tại không chạy được monitor bind**. A-08 cũng chưa có probe nào.

Đề xuất: **R-042** (model mã hóa rule của spec, không chép logic RTL, phù hợp R-003); thêm mục trong style guide; cho phép label `<instance>.as_...` hoặc thêm cột `instance`; thêm probe cho A-08.

### P1-5. Kỷ luật assumption

Đề xuất bổ sung R-014: assumption là giả định về khối lân cận, nên khi khối đó nằm trong thiết kế thì cùng rule phải được assert trên nó (assume-guarantee); cấu hình bị thu hẹp để dễ chứng minh phải ghi rõ phần không được kiểm.

Về assumption mâu thuẫn: tool đã tự trả `INCONSISTENT_MODEL_OR_ASSUMPTIONS` (đã thử). Skill đang gộp thành `ERROR`; nên tách thành lớp riêng và nêu trong report. Assumption quá chặt nhưng không mâu thuẫn chỉ lộ qua cover, tức P0-1.

## 4. P2: truy vết và hướng dẫn

| ID | Đề xuất | Căn cứ |
|---|---|---|
| P2-1 | `results.json` lưu `build_id`, `semantic_profile`, `source_set_sha256`, `project_manifest_sha256`, `reset_initial_policy` | Tool đã trả các trường này trong `run_configuration`; script chỉ giữ `assumptions` |
| P2-2 | Style guide thêm bảng dịch "yêu cầu theo cycle → SVA" và bẫy thường gặp: `$rose` trong consequent sau trigger dạng level; "giữ đến khi được nhận" không dùng số cycle cố định; registered so với combinational | FV_skill `rules/30-sva.md`; là ngữ nghĩa SVA, tôi chưa chạy riêng trên tool |
| P2-3 | Finding của spec review thêm `owner` (spec, rtl, engineer) và lý do không formalize được (CDC metastability, liveness, physical, cần model) | FV_skill `prompts/analyze.md` |
| P2-4 | Lint cảnh báo hai property trùng nghĩa trên cùng clock và reset | FV_skill; chỉ nên làm mức so sánh text đã chuẩn hóa |
| P2-5 | Regression baseline: kết quả yếu đi so với lần trước thì báo | FV_skill `rules/70-regression.md`; làm sau P0, P1 |

## 5. Không nên lấy

| Nội dung | Lý do |
|---|---|
| "Q3AFORMAL không khởi động được từ reset", kèm assumption reset đơn điệu và model chỉ đạt `BMC_PASS` | Đã lỗi thời với `011ca5e`: manifest `reset` cho `PROVEN` cả invariant lẫn spec model |
| Contract JSON thay cho viết SVA và khoảng 30 nghìn dòng Python | Quá nặng so với cấu trúc skill VLSIT; mất khả năng review SVA trực tiếp |
| Hook chặn AI ghi file approval | Chỉ chạy trên Claude Code, skill còn mirror cho Codex và DSH; P0-3 giải quyết phần quan trọng hơn |
| Lỗi `` `default_nettype `` trong `q3aformal_tool_issues_1204.md` (issue report, không thuộc FV_skill) | Không tái hiện trên `011ca5e` với thiết kế một file |

`initial begin ... $fatal` trong cùng issue report vẫn bị từ chối (`ELABORATION_ERROR`); scanner của skill đã chặn bằng T-45, chỉ nên sửa mô tả T-45 cho đúng trường hợp này.

## 6. Điểm cần bạn quyết định

**R-023 (một property dài cho mỗi hành vi)** ngược với FV_skill (mỗi nghĩa vụ có thể fail độc lập là một property). Property dài kiểm được quan hệ giữa các tín hiệu nhưng khi fail khó biết mệnh đề nào sai, và một cover trigger không nói gì về từng nhánh. Tôi đề nghị giữ R-023, thêm lý do tách hợp lệ vào R-024: "nghĩa vụ fail độc lập, cần verdict riêng".

## 7. Thứ tự thực hiện

1. P0-1, P0-2, P0-4: sửa nhỏ, chặn kết luận sai ngay.
2. P0-3, P2-1: khóa và truy vết.
3. P1-1, P1-2, P1-4, P1-5.
4. P1-3 (script mới), rồi các mục P2 còn lại.

Mỗi đợt cần cập nhật `rule.md`, `SKILL.md`, reference, script, test, hai README và ba bản mirror (`.claude`, `.agents`, `.dsh`).

## 8. Kết quả thực hiện (2026-12-09)

| Đề xuất | Thực hiện |
|---|---|
| P0-1, P1-1 | R-039, R-040; verdict `VACUOUS`, `ACTIVATION UNCHECKED`; lint `COVER-SHAPE`, `INPUT-ONLY` |
| P0-2 | R-044; `run` từ chối project không khai báo trạng thái bắt đầu |
| P0-3 | R-028; approval khóa plan, file property và inventory |
| P0-4 | O-03, O-22, 127 probe trên build `011ca5e` |
| P1-2 | R-043; cột `required_depth`, `depth_reason`; verdict `BOUND SHORT` |
| P1-3 | R-041; `vlsit_formal_mutate.py`, chạy đối chứng trên bản sao chưa cài lỗi trước |
| P1-4, P1-5 | R-042, R-014, R-016; cột `instance` cho monitor bind |
| P2-1 đến P2-5 | run record, bảng timing, owner và lớp lý do, lint `DUPLICATE`, R-045 và `report compare` |
| Mục 6 | Giữ R-023, thêm lý do tách vào R-024 |

Phát hiện thêm khi thực hiện:

- Chế độ four-state không có trạng thái bắt đầu dùng được, nên pass ở chế độ này được ghi `ACTIVATION UNCHECKED`. Chế độ này cũng từ chối assertion standalone và `bind`.
- Liveness chưa được probe trạng thái bắt đầu.
- Build kiểm chứng là build từ mã nguồn `011ca5e`, không phải gói phát hành.

## 9. Kiểm tra sâu khả năng compile (2026-12-09)

Chạy khoảng 240 dạng SVA qua cả lint và Q3AFORMAL (build `011ca5e`): lint cũ cho qua hơn 40 dạng mà tool từ chối. Đã bổ sung:

- R-046 và `vlsit_formal_sva.py compile`: tool compile từng property trên stub sinh từ bảng port của spec; `approve` đòi hồ sơ compile; `run` nạp thử thiết kế thật trước khi proof.
- R-047 và `scaffold`: property viết trong wrapper, dạng duy nhất mọi profile đều đọc được.
- Lint: sửa regex `$isunknown` (không bao giờ khớp) và reduction ngay sau clock; thêm F-19 đến F-26, O-23, O-24.
- Còn 3 loại lint không bắt được vì cần độ rộng tín hiệu (chọn bit bằng biến, vector làm điều kiện, quá 4096 đường); bước compile chặn.
