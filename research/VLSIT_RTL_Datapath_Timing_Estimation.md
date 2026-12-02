# Ước lượng timing data path ở mức RTL không cần synthesis — phân tích chuyên sâu

**Phiên bản:** 0.2 (bản phân tích để thảo luận; thêm Phần II) · **Ngày:** 2026-11-30 · **Trạng thái:** đề xuất, chưa có prototype, chưa có số đo.

Tài liệu này mô tả một phương pháp, đặt tên tạm là **PACE** (Physics-Aware Cone Envelope), để ước lượng độ sâu logic tổ hợp và slack của từng đường register-to-register trực tiếp từ mã SystemVerilog. Nó chọn phương án vi kiến trúc dùng ít tài nguyên nhất mà vẫn không vi phạm timing khi làm physical design (PD). Ba ràng buộc thiết kế:

1. **Không chạy synthesis, không dùng flow elaboration của công cụ synthesis.** Chỉ dùng **pyslang** (Python binding của trình biên dịch SystemVerilog *slang*) để đọc mã nguồn, rồi tự dựng mô hình.
2. **Toàn bộ một lần đánh giá chạy dưới 2 phút** cho một IP cỡ lớn, kể cả khám phá nhiều phương án.
3. **Hai chế độ công nghệ:**
   - **Chế độ A**: không có thư viện công nghệ. Ước lượng trên mô hình toán học chuẩn hoá, đơn vị τ và FO4.
   - **Chế độ B**: có thư viện công nghệ (Liberty, tuỳ chọn thêm LEF). Có hai lựa chọn ước lượng:
     - **B1**: hiệu chỉnh tham số mô hình từ thư viện.
     - **B2**: ánh xạ template ra cell thật và tra bảng NLDM.

Mọi con số trong ví dụ là **minh hoạ**, dùng tham số mặc định đặt ra để giải thích. Chúng không phải kết quả đo. Các mục tiêu độ chính xác ở mục 10 là giả thuyết cần kiểm chứng.

---

## Mục lục

1. Bài toán và vì sao cách hiện có chưa đủ
2. Tổng quan phương pháp PACE
3. Front-end: pyslang và mô hình trung gian (IR)
4. Mô hình toán học sáu tầng
5. Vòng lặp điểm bất động giữa timing, area và congestion
6. Kết hợp thống kê và xác suất không vi phạm
7. Chế độ A: không có thư viện công nghệ
8. Chế độ B: có thư viện công nghệ, hai lựa chọn B1 và B2
9. Phương án trade-off do thiết kế cung cấp và bài toán tối ưu
10. Độ chính xác: nguồn sai số, mục tiêu, kế hoạch kiểm chứng
11. Ngân sách thời gian chạy dưới 2 phút
12. Kiến trúc tool và lộ trình triển khai
13. Giới hạn và rủi ro
14. Ví dụ tính tay: bộ MAC 16×16 + 32
15. Tài liệu tham khảo
- Phụ lục A: bảng hạt nhân toán tử
- Phụ lục B: công thức thống kê
- Phụ lục C: lược đồ file phương án

**Phần II — Cấu trúc tool, mô hình toán và phương pháp từng bước, nguồn gốc ý tưởng**

16. Cấu trúc tool
17. S1 — Front-end pyslang → IR
18. S2 — Đồ thị timing và gom cụm
19. S3 — Thư viện hạt nhân toán tử (A, B1, B2)
20. S4 — Lan truyền arrival theo đại số max-plus
21. S5 — Chặn dưới tần số do vòng hồi tiếp
22. S6 — Logical effort theo đường và chèn buffer
23. S7 — Mô hình tài nguyên
24. S8 — Placement thô
25. S9 — Congestion: RUDY, luật Rent, chữ ký cấu trúc dây
26. S10 — Vòng điểm bất động
27. S11 — Thống kê, xác suất không vi phạm, hiệu chỉnh
28. S12 — Tối ưu phương án
29. S13 — Đánh giá tăng dần và cache
30. S14 — Báo cáo và giải thích
31. Bảng tổng hợp nguồn gốc (ĐÃ CÓ / ĐIỀU CHỈNH / MỚI)
32. Tham khảo bổ sung cho Phần II

---

## 1. Bài toán và vì sao cách hiện có chưa đủ

### 1.1 Câu hỏi cần trả lời trước PD

- Với tần số mục tiêu F (chu kỳ T), mỗi đường register-to-register của RTL có đi được trong một chu kỳ sau khi place và route không?
- Nếu không, nên đổi gì (thêm pipeline, đổi kiến trúc adder hay multiplier, nhân bản logic, đổi cách viết mux) để đạt F với **ít tài nguyên nhất** (area, số register) và **latency trong ngân sách** của spec?
- Mục tiêu F nào là **không thể đạt** chỉ bằng pipeline, vì có vòng hồi tiếp?

### 1.2 Các hướng đã công bố và điểm còn thiếu

| Hướng | Cách làm | Thiếu gì đối với bài toán này |
|---|---|---|
| Đếm số tầng logic ("logic depth") | Bit-blast rồi đếm tầng | Bỏ qua kiến trúc toán tử, fanout, dây, congestion; sai lớn ở data path số học |
| MasterRTL (bit-level SOG) | Chuyển HDL sang đồ thị toán tử đơn giản mức bit, ước lượng PPA | Bit-blast làm mất thông tin kiến trúc (adder, multiplier); cần huấn luyện ML |
| RTL-Timer (BOG + ML) | Dự đoán slack từng register; tác giả báo cáo R≈0.89 mức register | Chỉ cho ước lượng điểm, không có biên; cần huấn luyện lại theo từng thư viện công nghệ |
| Mô hình giải tích cũ (Nemani–Najm) | Delay từ mô tả hàm Boolean | Không có kiến trúc toán tử, không có vật lý |
| Pipelining tự động (synthesis-in-the-loop, MILP, PipeRTL) | Chèn pipeline để đạt F | Gọi synthesis trong vòng lặp (chậm) hoặc làm ở IR của HLS; không có xác suất không vi phạm |

PACE nhắm vào ba khoảng trống: biên có xác suất, xét congestion **trước** PD, và tối ưu tài nguyên trên các phương án mà thiết kế khai báo. Tất cả không cần synthesis, không cần ML huấn luyện lớn, và chạy trong vài chục giây.

---

## 2. Tổng quan phương pháp PACE

```
   SystemVerilog ──► pyslang (parse + semantic model, không synthesis)
                         │
                         ▼
            IR word-level: toán tử, độ rộng, register, fanout, hierarchy
                         │
        ┌────────────────┼──────────────────────────────────────────┐
        ▼                ▼                ▼               ▼          ▼
   M1 cấu trúc      M2 điện         M3 vị trí       M4 congestion  M6 tài nguyên
   (max-plus,       (logical        (quadratic      (RUDY, Rent,   (gate-equivalent,
    hạt nhân theo    effort,         placement       chữ ký dây)    register, buffer)
    kiến trúc)       buffer)         thô)                │
        └────────────────┴────────┬───────┴───────────────┘
                                  ▼
                   Vòng điểm bất động (2–3 lần lặp)
                                  ▼
                  M5 thống kê: μ, σ, max Clark, P(không vi phạm)
                                  ▼
          Tối ưu trên phương án thiết kế ──► Pareto F × latency × area
                                  ▼
            Báo cáo: slack từng endpoint, đường tới hạn trên dòng RTL,
            heatmap congestion, phương án area nhỏ nhất cho mỗi F
```

Bốn nguyên tắc:

1. **Giữ toán tử ở mức word.** `a + b` được giữ là một bộ cộng W bit có nhiều kiến trúc, không bị phân rã thành cổng. Kiến trúc là thứ quyết định delay, và synthesis sẽ chọn trong một tập kiến trúc biết trước.
2. **Đường bao thay cho con số.** Mỗi đường có khoảng `[D_min, D_max]` theo tập kiến trúc. `D_min` là kiến trúc nhanh nhất mà synthesis có thể chọn; `D_max` là kiến trúc tiết kiệm area nhất.
3. **Vật lý trước, thống kê sau.** Delay đến từ mô hình vật lý giải thích được. Thống kê chỉ hiệu chỉnh vài hệ số và đặt biên tin cậy.
4. **Tăng dần và có cache.** Đổi một phương án chỉ tính lại các cone bị ảnh hưởng.

---

## 3. Front-end: pyslang và mô hình trung gian (IR)

### 3.1 Dùng pyslang thế nào, và vì sao không phải là elaboration của synthesis

pyslang có hai mức dùng:

| Mức | Làm gì | Tốc độ |
|---|---|---|
| **Syntax** (`SyntaxTree`) | Parse thành cây cú pháp, không giải tham số | Nhanh nhất |
| **Semantic** (`Compilation`) | Giải tham số, generate, kiểu và độ rộng biểu thức, hierarchy, hằng số | Vẫn chỉ là phân tích ngôn ngữ, thường vài giây cho RTL lớn (cần đo) |

PACE dùng mức **semantic** của slang, vì độ rộng bit và tham số là bắt buộc cho mô hình. Đây không phải elaboration theo nghĩa của synthesis: không tạo netlist, không ánh xạ cell, không tối ưu logic. slang dừng ở cây biểu thức có kiểu. Khi muốn nhanh hơn nữa, ví dụ lúc sửa một file, có thể cache IR theo hash của file và chỉ biên dịch lại phần thay đổi.

> Ghi chú triển khai: tên API (ví dụ `pyslang.SyntaxTree.fromFile`, `pyslang.Compilation`, `addSyntaxTree`, `getRoot`, duyệt `InstanceSymbol`, `ProceduralBlockSymbol`, `ContinuousAssignSymbol`, biểu thức có `kind` và `type.bitWidth`) cần kiểm lại với phiên bản pyslang cài đặt khi làm prototype. Máy hiện tại chưa cài pyslang.

### 3.2 Những gì trích ra từ pyslang

| Thông tin | Nguồn trong slang | Dùng cho |
|---|---|---|
| Hierarchy, tham số đã giải | `topInstances`, `InstanceSymbol.body`, giá trị tham số | M3, M6, gom cụm |
| Register | `always_ff` có cạnh clock; phép gán non-blocking | Điểm cắt (cut) của đường timing |
| Logic tổ hợp | `assign`, `always_comb`, biểu thức bên phải của gán register | M1 |
| Toán tử và độ rộng | Cây biểu thức có kiểu: `+ - * << >> == < ?: & \| ^`, reduction, concatenation, select | M1, M6 |
| Điều khiển | `if/else` (chuỗi ưu tiên), `case` / `unique case` / `priority case` | Cây mux hoặc chuỗi ưu tiên |
| Vòng lặp | `for` với cận hằng | Mở vòng hoặc nhân số lần lặp |
| Hàm, task | Gọi hàm | Nội tuyến (inline) |
| Bộ nhớ | Mảng unpacked có địa chỉ động | Macro SRAM hoặc mảng flop, mux đọc |
| Fanout | Đếm tham chiếu tới mỗi tín hiệu | M2 |
| Clock, reset | Sự kiện trong `always_ff` | Tách miền clock; CDC đánh dấu ngoài phạm vi |

### 3.3 Nhận dạng toán tử và kiến trúc

| Mẫu RTL | Toán tử IR | Tập kiến trúc mô hình hoá |
|---|---|---|
| `a + b`, `a - b`, `a + 1` | add / sub / inc | ripple, carry-select, Brent-Kung, Sklansky, Kogge-Stone |
| `a * b` | mul | Booth radix-4 hoặc array, cây Wallace/Dadda + bộ cộng cuối |
| `Σ` nhiều số hạng, `a*b + c` | sum-of-products | gộp vào một cây carry-save (nếu synthesis có datapath extraction) hoặc chuỗi |
| `a == b`, `a != b` | eq | XOR + cây reduction |
| `a < b`, `a >= b` | cmp | tiền tố (prefix) như phép trừ |
| `a << s` với `s` là biến | barrel shifter | log₂W tầng mux |
| `a << 3` (hằng) | dây | delay 0, chỉ đổi vị trí bit |
| `sel ? a : b` | mux2 | cổng mux |
| `case` không ưu tiên | muxN | cây mux log₂N tầng, hoặc AND-OR theo one-hot |
| chuỗi `if / else if` | priority | chuỗi N tầng; cân bằng được nếu điều kiện loại trừ nhau |
| `\|v`, `&v`, `^v` | reduction | cây log₂W |
| `mem[addr]` | read port | mux log₂(depth) hoặc macro |

**Tham số về khả năng synthesis.** Một số công cụ synthesis tự gộp tổng các tích thành một cây carry-save và tự cân bằng biểu thức kết hợp. Đây là tham số `assume_datapath_merge` (bật hoặc tắt) và được báo rõ trong kết quả. Kết quả trên một công cụ có tính năng này sẽ khác công cụ không có.

### 3.4 Lược đồ IR (tóm tắt)

```json
{
  "modules": [{"name": "m_mac", "params": {"PARA_W": 16},
               "nodes": [{"id": 12, "op": "mul", "width": [16, 16, 32], "src": "m_mac.sv:41",
                          "inputs": [3, 4], "fanout": 1}],
               "registers": [{"name": "reg_acc", "width": 32, "d": 17, "clock": "i_clk"}],
               "instances": [{"name": "u_sub", "module": "m_sub", "conn": {}}]}],
  "assumptions": {"assume_datapath_merge": true}
}
```

---

## 4. Mô hình toán học sáu tầng

### 4.0 Đơn vị chung

- **τ**: đơn vị delay của logical effort, là delay của một inverter lý tưởng không có parasitic khi electrical effort bằng 1.
- **FO4** ≈ 5τ (inverter kéo 4 inverter giống nó: `d = g·h + p = 1·4 + 1`).
- **GE** (gate-equivalent): đơn vị area bằng một NAND2 kích thước nhỏ nhất.
- Độ dài trong chế độ A tính bằng √GE (cạnh của một ô NAND2).

### 4.1 M1 — Cấu trúc: đại số max-plus với profile arrival

**Profile arrival.** Mỗi tín hiệu W bit mang vector `a = (a_0, ..., a_{W−1})`, thời điểm bit i sẵn sàng. Để tính nhanh, vector được nén thành `S = O(log₂W)` mẫu tại các chỉ số bit cách đều theo log (0, 1, 2, 4, 8, ..., W−1), nội suy đơn điệu giữa các mẫu.

**Toán tử là ánh xạ max-plus.** Với toán tử `op` ở kiến trúc `k`:

```
out_i = max over j ∈ deps(i) of ( a_j ⊗ K_k(i, j) ),   trong đó ⊗ là phép cộng thường
```

Ma trận `K_k` là **hạt nhân delay**. Ghép hai toán tử nối tiếp là nhân ma trận trong đại số max-plus (`max` thay cho cộng, `+` thay cho nhân). Một số hạt nhân điển hình (đầy đủ ở Phụ lục A):

| Kiến trúc | Hạt nhân `K(i, j)` theo khoảng cách bit `d = i − j` |
|---|---|
| Ripple-carry adder | `t_pg + d·t_c + t_s` |
| Kogge-Stone, Sklansky | `t_pg + ⌈log₂(d+1)⌉·t_pre + t_s` |
| Brent-Kung | `t_pg + (2⌈log₂(d+1)⌉ − 1)·t_pre + t_s` (xấp xỉ) |
| Cây reduction (`==`, `\|v`) | `t_x + ⌈log₂W⌉·t_r`, giống nhau cho mọi bit |
| Barrel shifter | `⌈log₂W⌉·t_mux` |
| Cây Dadda (R hàng) | `t_pp + L(R)·t_fa`, với `L(R)` là số tầng Dadda để giảm R hàng còn 2 (dãy 2, 3, 4, 6, 9, 13, 19, 28, 42, 63, ...) |

Profile cho phép tính đúng hai trường hợp mà đếm tầng sai nhiều nhất:
- Đầu vào đến lệch nhau, ví dụ bit thấp của bộ cộng đến muộn.
- Chuỗi toán tử số học ghép nhau, ví dụ multiplier rồi adder, khi các bit đầu ra của tầng trước đã lệch nhau sẵn.

**Register là điểm cắt.** Tại đầu ra register, `a_i = t_clk→q`. Tại đầu vào register, yêu cầu `a_i ≤ T − t_setup − t_skew`.

**Đường bao kiến trúc.** Với mỗi toán tử có tập kiến trúc `A(op)`, M1 tính cả `D_min` (kiến trúc nhanh nhất) và `D_max` (kiến trúc nhỏ nhất). Tối ưu ở mục 9 chọn điểm giữa.

**Chặn dưới tần số theo vòng hồi tiếp.** Với đồ thị các cụm logic nối qua register, chu kỳ nhỏ nhất đạt được khi retiming bị chặn dưới bởi trị riêng max-plus (maximum cycle ratio):

```
T_loop = max over cycles C of ( Σ_{v∈C} d_v / Σ_{e∈C} r_e )
```

`d_v` là delay của cụm, `r_e` là số register trên cạnh. Nếu `T < T_loop + overhead`, thêm pipeline không giúp được (latency của vòng là cố định theo chức năng). Phải đổi kiến trúc: lookahead, tách Shannon, hoặc carry-save trong vòng. Tính `T_loop` bằng thuật toán Howard hoặc Karp, gần tuyến tính trên đồ thị thưa.

### 4.2 M2 — Điện: logical effort theo đường

M1 dùng delay mỗi tầng ở mức effort điển hình. M2 thay bằng delay của cả đường có sizing:

```
F = G · B · H         G = Π g_i (effort logic), B = Π b_i (branching = fanout), H = C_tải / C_vào
N_opt ≈ log₄ F        D = N · F^(1/N) + Σ p_i
```

- Fanout `b_i` lấy từ IR. Một bit kéo 64 đầu vào sẽ được thêm cây buffer.
- Nếu `F^(1/N)` vượt giới hạn kích thước cell (`ρ_max`, mặc định 6–8), thêm tầng buffer: N tăng, area buffer chuyển sang M6.
- Tải cuối cùng là chân D của flop cộng điện dung dây từ M3.

### 4.3 M3 — Vị trí: quadratic placement thô

- **Nút**: cụm toán tử (một toán tử word-level hoặc một nhóm logic nhỏ), có area từ M6. Mặc định ≤ 10⁴ nút.
- **Cạnh**: các net nối cụm, trọng số `w_ij` theo số bit, dùng mô hình net bound-to-bound.
- **IO**: cố định quanh viền die theo gợi ý floorplan, hoặc chia đều nếu không có gợi ý.
- **Giải**: `min Σ w_ij ‖x_i − x_j‖²`, tức hệ tuyến tính `L x = b_x` và `L y = b_y` với L là ma trận Laplacian thưa. Dùng conjugate gradient, khoảng 100–300 vòng.
- **Trải mật độ**: vài vòng cell-shifting để không ô lưới nào vượt utilization; giữ cụm của cùng một mô-đun gần nhau.

**Delay dây** từ độ dài HPWL `L`, với `r` và `c` là điện trở và điện dung dây mỗi đơn vị dài:
- dây ngắn (không repeater): Elmore `t ≈ R_drv·c·L + ½·r·c·L²`;
- dây dài (repeater tối ưu): `t ≈ L · 2·√(r·c·R₀·C₀)`, gần tuyến tính theo L, với `R₀, C₀` của inverter cơ sở.

### 4.4 M4 — Congestion: ba nguồn cộng lại

**(a) RUDY cho dây giữa các cụm.** Mỗi net n có hộp bao rộng w, cao h; mật độ dây rải đều:

```
ρ_n = (w + h) / (w · h)                 trên các ô lưới nằm trong hộp bao
Demand(g) = Σ_n ρ_n · overlap(n, g)     theo từng hướng (ngang / dọc)
U(g) = Demand(g) / Capacity(g)          Capacity = số track × chiều dài ô
```

**(b) Luật Rent cho dây bên trong cụm.** Mỗi mô-đun có số đầu nối `T = k · G^p`. Rent exponent `p` ước lượng ngay trên IR bằng chia đôi đệ quy (min-cut), đếm số đầu nối theo số GE và hồi quy log-log. Với p > 0.5, độ dài dây trung bình trong cụm tăng theo `G^(p − 0.5)`. Đóng góp này cộng vào Demand của các ô mà cụm chiếm.

**(c) Chữ ký cấu trúc nặng dây.** Đây là công thức giải tích cho những khối mà RUDY thô đánh giá thấp:

| Cấu trúc | Nhu cầu dây ước lượng | Lý do |
|---|---|---|
| Barrel shifter W bit | `Σ_{s=0}^{log₂W−1} W·2^s ≈ W²` (đơn vị pitch bit) | Tầng s kéo dây xa 2^s bit |
| Crossbar N×M, độ rộng W | `∝ (N + M) · W · cạnh_khối` | Mọi cổng vào đi qua mọi cổng ra |
| Mux N:1 rộng W | `∝ N · W` dây hội tụ về một điểm | Mật độ pin cao |
| Cây Kogge-Stone W bit | `∝ W · log₂W` dây, có dây dài W/2 | Đổi lấy độ sâu nhỏ |

**Tác động ngược lên timing và area.**

```
L' = L · (1 + κ · mean_{g∈bbox(n)} max(0, U(g) − u₀)^γ)      (detour)
u_cho_phép = u_max · (1 − β · overflow_toàn_cục)               (giảm utilization)
```

Mặc định `u₀ = 0.8`, `κ` và `γ` là tham số được hiệu chỉnh (mục 6.3). Utilization giảm thì die lớn hơn và dây dài hơn, nên đây cũng là đầu vào của vòng lặp ở mục 5.

### 4.5 M6 — Tài nguyên

```
Area_logic = Σ_op A_op(kiến_trúc, W)          (GE, Phụ lục A)
Area_reg   = Σ_register W · A_dff              (A_dff ≈ 4.5–6 GE)
Area_buf   = buffer từ M2 + repeater từ M3
Area_die   = (Area_logic + Area_reg + Area_buf) / u_cho_phép
```

Ví dụ diện tích theo kiến trúc cho bộ cộng W bit (xấp xỉ): ripple ≈ 7W GE, Brent-Kung ≈ 10W, Kogge-Stone ≈ 1.5·W·log₂W + 5W.

---

## 5. Vòng lặp điểm bất động giữa timing, area và congestion

Các tầng phụ thuộc lẫn nhau:

```
area (M6) ──► placement (M3) ──► dây, congestion (M4) ──► delay (M1+M2+dây)
   ▲                                                          │
   └──── chọn kiến trúc, thêm buffer, giảm utilization ◄──────┘
```

Thuật toán:

1. Khởi tạo kiến trúc nhỏ nhất, chưa có dây.
2. Lặp tối đa 3 lần:
   - Placement → độ dài dây và congestion → delay.
   - Với đường thiếu slack, nâng kiến trúc của toán tử có tỉ lệ (area tăng thêm / ps giảm) thấp nhất.
   - Cập nhật area, buffer, utilization.
3. Dừng khi tập kiến trúc không đổi hoặc thay đổi slack nhỏ hơn ngưỡng. Có hệ số giảm chấn để tránh dao động giữa hai kiến trúc.

Điểm khác biệt so với các công cụ dự đoán RTL đã biết: congestion **làm đổi lựa chọn kiến trúc**, ví dụ Kogge-Stone bị thay bằng Sklansky hay Brent-Kung trong vùng nghẽn, chứ không chỉ cộng một margin cố định.

---

## 6. Kết hợp thống kê và xác suất không vi phạm

### 6.1 Arrival là biến ngẫu nhiên

Tại mỗi endpoint e: `A_e ~ N(μ_e, σ_e²)`.

- `μ_e = θ₁·D_M1 + θ₂·D_M2 + θ₃·D_dây + θ₄·D_cong + θ₀`. Các θ mặc định bằng 1 (chế độ A) hoặc được hiệu chỉnh (mục 6.3).
- `σ_e² = Σ_k (s_k · D_k)²`, với `s_k` là sai số tương đối của từng thành phần, theo lớp toán tử.

### 6.2 Nhiều đường gần tới hạn: max Clark

Khi nhiều đường hội tụ về một endpoint, `A_e = max(A_1, ..., A_m)`. Max của các biến Gauss tính bằng xấp xỉ Clark (Phụ lục B), ghép từng cặp. Cách này bắt được hiệu ứng **bức tường đường tới hạn**: 50 đường đều sát 95% chu kỳ nguy hiểm hơn hẳn một đường ở 95%. Báo cáo ghi rõ số đường nằm trong khoảng kσ của đường tới hạn.

### 6.3 Xác suất và hiệu chỉnh

```
P_e   = 1 − Φ( (T − t_clk→q − t_setup − t_skew − μ_e) / σ_e )     xác suất vi phạm tại e
P_ok  ≥ Π_e (1 − P_e)                                             nếu các endpoint độc lập
P_ok  ≥ 1 − Σ_e P_e                                               cận bảo thủ (Boole) khi phụ thuộc
```

Hiệu chỉnh có hai lớp, đều tuỳ chọn:

1. **Bayesian ridge** trên đặc trưng `φ_e = [D_M1, D_M2, D_dây, D_cong, fanout_max, W, lớp toán tử]`. Chỉ vài chục hệ số; cho ra θ và σ có hậu nghiệm.
2. **Conformal theo lớp (Mondrian)** bọc ngoài: lấy phân vị `q_{1−α}` của tỉ lệ `D_thực / D_mô_hình` theo từng lớp toán tử. Biên `D_hi = q_{1−α} · μ_e` có độ phủ ≥ 1−α khi dữ liệu mới cùng phân phối với dữ liệu hiệu chỉnh.

**Dữ liệu hiệu chỉnh** là một *calibration kit*: 30–60 kernel RTL sinh tự động (bộ cộng, multiplier, cây mux, comparator, shifter, counter, crossbar) ở 2–3 độ rộng, chạy synthesis + P&R **một lần** cho mỗi công nghệ. Bước này offline, không tính vào giới hạn 2 phút. Có thể bổ sung các dự án cũ có kết quả post-route.

Không có dữ liệu hiệu chỉnh (chế độ A thuần), PACE vẫn chạy với θ = 1 và σ mặc định theo lớp. Kết quả khi đó là **xếp hạng và so sánh tương đối** giữa các phương án, không phải biên tuyệt đối.

---

## 7. Chế độ A: không có thư viện công nghệ

### 7.1 Tham số mặc định (đơn vị τ)

Delay mỗi tầng ở effort điển hình, dạng `d = g·h + p` với h ≈ 3 (minh hoạ, chỉnh được):

| Cổng / khối | g | p | d (τ) |
|---|---|---|---|
| INV | 1 | 1 | 4 |
| NAND2 | 4/3 | 2 | 6 |
| NOR2 | 5/3 | 2 | 7 |
| AOI21 (ô prefix) | ≈ 5/3 | ≈ 2.5 | 7 |
| MUX2 | ≈ 2 | ≈ 2 | 8 |
| XOR2 | ≈ 4 | ≈ 4 (nhánh) | 9 |
| Full adder: nhánh carry | — | — | 8 |
| Full adder: nhánh sum (ô 3:2 trong cây) | — | — | 18 |
| DFF: clk→q / setup | — | — | 15 / 10 |
| Skew + uncertainty | — | — | 10 |

### 7.2 Kết quả của chế độ A

- Delay mỗi đường tính bằng τ và FO4. Có thể quy ra ns khi người dùng nhập `FO4_ps` của corner.
- **Ngân sách logic mỗi tầng pipeline** = `T/FO4 − overhead`. Đây là cách so sánh quen thuộc: thiết kế hiệu năng cao thường có ít FO4 mỗi chu kỳ, thiết kế ASIC tiết kiệm năng lượng có nhiều hơn. Ngân sách cụ thể do người dùng đặt.
- Xếp hạng đường tới hạn, chặn dưới `T_loop`, Pareto của các phương án, heatmap congestion tương đối (đơn vị track chuẩn hoá theo √GE).

### 7.3 Dây và congestion khi không có công nghệ

- Dây tính theo √GE. Tham số không thứ nguyên `ω` là delay của một đoạn dây dài √GE so với τ. Mặc định theo lớp công nghệ (ω nhỏ ở node cũ, lớn hơn ở node mới), người dùng chỉnh được.
- Capacity mỗi ô = số track chuẩn hoá (mặc định ~ số lớp kim loại dùng cho tín hiệu × track mỗi √GE).
- **Hệ quả:** chế độ A đáng tin cậy cho **so sánh** giữa các phương án và **vị trí** điểm nóng. Con số ns tuyệt đối có sai số lớn hơn nhiều.

---

## 8. Chế độ B: có thư viện công nghệ — hai lựa chọn

Đầu vào: một file Liberty (`.lib`) của corner timing (ví dụ ss, điện áp thấp, nhiệt độ cao), tuỳ chọn thêm tech LEF để lấy pitch, số lớp, r và c của dây. Không có LEF thì r, c, pitch do người dùng nhập.

### 8.1 B1 — Hiệu chỉnh tham số từ thư viện (nhanh)

Đọc vài cell đại diện và **thay bộ tham số τ của chế độ A bằng tham số thật**:

1. **FO4 thật:** inverter X1 kéo tải `4·C_in(INV_X1)`. Tra bảng NLDM `cell_rise/cell_fall` với slew tự nhất quán (lặp: slew vào = slew ra của tầng trước). Lấy trung bình rise/fall → `FO4_ps`.
2. **g và p của từng cell** (NAND2, NOR2, AOI21, XOR2, MUX2, FA): đo delay ở 3–4 mức tải từ bảng, hồi quy tuyến tính `d = g·h + p` theo `h = C_tải / C_in`.
3. **Flop:** `clk→q` và `setup` từ bảng của DFF ở slew và tải điển hình.
4. **Area:** `A_NAND2_X1` → µm² mỗi GE; area thật của từng cell để hiệu chỉnh bảng GE của Phụ lục A.
5. **Dây:** r, c mỗi µm của lớp trung bình; pitch → capacity của mỗi ô lưới RUDY tính bằng track thật.

Rồi chạy **cùng mô hình toán** với đơn vị ps và µm.

- **Ưu điểm:** rất nhanh (đọc thư viện vài giây, có cache); một bộ tham số dùng cho mọi toán tử.
- **Hạn chế:** cell thật không theo đúng mô hình tuyến tính; slew và multi-Vt chưa được xét đầy đủ.

### 8.2 B2 — Ánh xạ template và tra NLDM (chính xác hơn)

Mỗi cặp (toán tử, kiến trúc) có một **bộ sinh template mức cell**:
- bộ cộng Kogge-Stone W bit sinh pg (AND2/XOR2) → các tầng AOI/OAI → XOR tổng;
- multiplier sinh bộ mã hoá Booth → mux chọn → cây FA/HA → bộ cộng cuối.

Với mỗi template:

1. **Sizing nhanh theo gain:** chọn kích thước X1/X2/X4... sao cho effort mỗi tầng gần 4, tối đa một lần duyệt ngược từ tải.
2. **STA mini trên template:** tra bảng NLDM với lan truyền slew và tải (fanout trong template cộng tải ngoài cộng dây ước lượng từ M3). Kết quả là hạt nhân `K(i, j)` thật cho bộ (W, tải, slew).
3. **Cache** theo (toán tử, kiến trúc, W, nhóm tải, nhóm slew). Một design lớn chỉ có vài chục đến vài trăm tổ hợp khác nhau, nên thời gian không tăng theo kích thước design.

Các tầng M2–M6 giữ nguyên, nhưng dùng hạt nhân của B2 thay cho công thức.

- **Ưu điểm:** xét đúng slew, kích thước cell và cấu trúc thật của kiến trúc; gần với kết quả synthesis hơn.
- **Hạn chế:** cần viết bộ sinh template cho từng kiến trúc; tốn hơn B1 nhưng vẫn nằm trong ngân sách nhờ cache.

### 8.3 So sánh hai lựa chọn

| Tiêu chí | B1 Hiệu chỉnh tham số | B2 Template + NLDM |
|---|---|---|
| Thời gian thêm | ~ vài giây | ~ 10–30 giây cho lần đầu, sau đó cache |
| Công sức triển khai | Thấp | Trung bình (bộ sinh template) |
| Slew, sizing | Xấp xỉ | Có |
| Độ chính xác kỳ vọng (giả thuyết) | Tốt cho xếp hạng; sai số tuyệt đối vừa phải | Tốt hơn ở data path số học |
| Khi nào dùng | Khám phá nhanh nhiều phương án | Chốt phương án và kiểm chứng margin |

Hai lựa chọn cũng dùng để **so sánh hai thư viện** (ví dụ cell chuẩn HVT và LVT, hoặc hai corner): chạy cùng IR với hai file Liberty và đặt hai bảng Pareto cạnh nhau.

---

## 9. Phương án trade-off do thiết kế cung cấp và bài toán tối ưu

### 9.1 Những gì thiết kế khai báo

Người thiết kế **không cần viết nhiều phiên bản RTL**. Chỉ cần khai báo tham số có thể thay đổi và ngân sách (Phụ lục C):

- số tầng pipeline của từng khối (`PARA_PIPE_*`), hoặc vị trí được phép đặt register;
- kiến trúc của toán tử lớn (`PARA_ADDER_ARCH`, `PARA_MUL_ARCH`), nếu RTL có tham số đó; không có thì PACE tự giả định synthesis được chọn tự do trong tập kiến trúc;
- nhân bản logic để giảm fanout, độ sâu FIFO, chế độ arbiter;
- **ngân sách latency** theo từng đường hoặc giao dịch, lấy từ spec;
- tần số mục tiêu hoặc dải tần cần quét, và độ tin cậy `1 − α`.

### 9.2 Bài toán

```
minimize    Area(o) + λ · Latency(o)
subject to  P_ok(o, T) ≥ 1 − α
            Latency_path(o) ≤ Budget_path      cho mọi đường có ràng buộc
            o ∈ O (tập phương án khai báo)
```

### 9.3 Cách giải nhanh

1. **Loại sớm** các mục tiêu T nhỏ hơn `T_loop` (mục 4.1): báo ngay là không đạt được bằng pipeline.
2. **Tách theo hierarchy:** phần lớn phương án chỉ ảnh hưởng một mô-đun. Quy hoạch động từ lá lên gốc, giữ **tập Pareto** (area, latency, slack) cho mỗi mô-đun, loại các phương án bị trội.
3. **Nguyên lý chi phí biên bằng nhau:** ở điểm tối ưu, area tăng thêm cho mỗi ps rút ngắn bằng nhau giữa các cụm. Dùng nhân tử Lagrange để phân bổ kiến trúc nhanh.
4. **Chèn register tự do** (nếu được phép): min-area retiming kiểu Leiserson–Saxe, giải bằng min-cost flow, với ràng buộc latency.
5. **Kiểm tra toàn cục:** top-K phương án được đánh giá đầy đủ, có vòng điểm bất động và congestion, vì placement là tương tác toàn cục.
6. **Quét T:** lặp các bước trên cho một dải tần → bảng Pareto F × latency × area.

---

## 10. Độ chính xác: nguồn sai số, mục tiêu, kế hoạch kiểm chứng

### 10.1 Nguồn sai số và tầng xử lý

| Nguồn | Mức ảnh hưởng (định tính) | Tầng giảm sai số |
|---|---|---|
| Kiến trúc toán tử do synthesis chọn | Rất lớn ở data path số học | M1 (đường bao), B2 |
| Đầu vào lệch theo bit | Lớn ở chuỗi số học | M1 (profile) |
| Fanout, sizing, buffer | Vừa đến lớn | M2 |
| Dây dài giữa khối | Lớn ở node mới và khối lớn | M3 |
| Congestion và detour | Lớn ở khối nặng dây | M4 |
| Synthesis tái cấu trúc, duplicate, retime | Vừa | Tham số khả năng synthesis; σ |
| Clock tree, OCV, IR drop | Vừa | Overhead và margin hiệu chỉnh |
| Logic điều khiển ngẫu nhiên | Vừa | σ lớn hơn; đánh dấu độ bất định cao |

### 10.2 Mục tiêu (giả thuyết, cần kiểm chứng)

| Chỉ số | Chế độ A | B1 | B2 |
|---|---|---|---|
| Spearman giữa slack dự đoán và post-route (endpoint) | ≥ 0.8 | ≥ 0.85 | ≥ 0.9 |
| Sai số delay đường tới hạn (MAPE) | xếp hạng là chính | ≤ 15% | ≤ 10% |
| Độ phủ của biên `D_hi` | — | ≥ 1−α | ≥ 1−α |
| Recall điểm nóng congestion so với overflow sau global route | ≥ 0.7 | ≥ 0.8 | ≥ 0.8 |

### 10.3 Kế hoạch kiểm chứng

1. Thiết kế thử: OpenTitan (AES, HMAC, OTBN), Ibex, một khối DSP/MAC, và một thiết kế nội bộ có kết quả post-route.
2. Flow tham chiếu: OpenROAD với ASAP7 hoặc Nangate45, hoặc flow thương mại của người dùng.
3. **Ablation:** tắt lần lượt M2, M3, M4 và profile của M1; đo đóng góp của từng tầng vào Spearman và MAPE.
4. **Chéo công nghệ:** hiệu chỉnh trên một thư viện, đo trên thư viện khác, để xem chế độ A và B1 giữ thứ hạng tốt đến đâu.
5. **Hiệu quả tài nguyên:** so area của phương án PACE chọn với phương án bảo thủ (margin cố định) ở cùng tần số đạt được sau PD.

---

## 11. Ngân sách thời gian chạy dưới 2 phút

Ước lượng cho một IP khoảng 1 triệu gate-equivalent (chưa đo, cần xác nhận khi có prototype):

| Bước | Thời gian ước lượng | Ghi chú |
|---|---|---|
| pyslang: parse + semantic | 5–40 s | Cache IR theo hash file; lần sau chỉ biên dịch file đổi |
| Dựng IR, nhận dạng toán tử, gom cụm | ~5 s | Tuyến tính theo số biểu thức |
| M1 + M2 (một lượt) | 2–5 s | O(E·log W) |
| M3 + M4 (một lượt) | 2–4 s | numpy; ≤ 10⁴ cụm, lưới 256² |
| Vòng điểm bất động ×3 | ~15 s | |
| M5 + báo cáo | ~3 s | |
| Đọc Liberty (B1) / dựng hạt nhân (B2) | 2 s / 10–30 s lần đầu | Cache theo file thư viện |
| Khám phá ~100 phương án (tăng dần) | 10–30 s | Chỉ tính lại cone bị ảnh hưởng |
| **Tổng** | **~1–1,5 phút** | |

Các kỹ thuật giữ thời gian:
- profile arrival nén O(log W);
- gom cụm toán tử trước placement;
- cache theo hash (IR, hạt nhân, thư viện);
- đánh giá tăng dần;
- dùng numpy cho đại số tuyến tính (máy hiện có numpy; scipy sẽ giúp phần ma trận thưa nhưng không bắt buộc).

---

## 12. Kiến trúc tool và lộ trình triển khai

### 12.1 Thành phần

| Script | Chức năng | Đầu ra |
|---|---|---|
| `pace_frontend.py` | pyslang → IR (JSON), nhận dạng toán tử, register, fanout | `ir.json` |
| `pace_lib.py` | Chế độ B: đọc Liberty (và LEF) → bộ tham số B1, hoặc hạt nhân B2 | `lib_params.json`, `kernels.json` |
| `pace_kit.py` | Sinh calibration kit; nạp kết quả STA và P&R → θ, σ, phân vị conformal | `calibration.json` |
| `pace_estimate.py` | M1–M6 + vòng điểm bất động + M5 | `estimate.json` |
| `pace_plan.py` | Đọc file phương án → tối ưu, quét tần số | `pareto.json` |
| `pace_report.py` | HTML: slack theo endpoint, đường tới hạn gắn dòng RTL, heatmap congestion, so sánh phương án và thư viện | `report.html` |

Có thể đóng gói thành một skill theo định dạng của repo (`SKILL.md`, `rule.md`, `reference/`, `scripts/`), dùng `vlsit-create-skill`.

### 12.2 Lộ trình

| Giai đoạn | Nội dung | Kết quả kiểm chứng |
|---|---|---|
| P0 | Front-end pyslang + M1 + chế độ A cho một khối số học | So xếp hạng kiến trúc với số liệu sách và một lần synthesis |
| P1 | M2, M6, tối ưu phương án, chặn dưới `T_loop` | Pareto cho bộ MAC và một khối OpenTitan |
| P2 | Chế độ B1 (Liberty) + calibration kit | Spearman và MAPE so với post-route |
| P3 | M3, M4 và vòng điểm bất động | Recall điểm nóng congestion |
| P4 | Chế độ B2 (template + NLDM), M5 đầy đủ, báo cáo | Độ phủ của biên, area tiết kiệm |

---

## 13. Giới hạn và rủi ro

- **Front-end:** pyslang phủ SystemVerilog rất rộng, nhưng phần nhận dạng toán tử và mở vòng lặp là do PACE tự viết. Mẫu RTL lạ sẽ rơi về mô hình "logic chung" với σ lớn.
- **Floorplan chưa biết:** vị trí IO, macro SRAM, hard IP và tỉ lệ cạnh die ảnh hưởng mạnh đến M3 và M4. Không có gợi ý floorplan thì kết quả dây và congestion chỉ mang tính tương đối.
- **Synthesis tự tái cấu trúc:** retime, duplicate, đổi kiến trúc ngoài tập mô hình. PACE báo giả định của mình (ví dụ `assume_datapath_merge`) để người dùng đối chiếu.
- **Clock và độ biến thiên:** clock tree, OCV và IR drop chỉ được xét qua overhead và margin hiệu chỉnh, không mô hình hoá riêng.
- **Ngoài phạm vi:** CDC, multi-cycle path và false path phải được khai báo; PACE không tự suy ra.
- **Biên conformal** chỉ đảm bảo khi thiết kế mới giống dữ liệu hiệu chỉnh. Một kiểu kiến trúc chưa có trong kit sẽ được đánh dấu là ngoài phạm vi.

---

## 14. Ví dụ tính tay: bộ MAC 16×16 + 32 (chế độ A, số minh hoạ)

**Chức năng:** `acc_next = acc + a·b`, với a và b 16 bit, acc 32 bit. Dùng tham số τ của mục 7.1.

**Mục tiêu:** chu kỳ T = 40 FO4 = 200τ. Overhead = clk→q 15 + setup 10 + skew 10 = 35τ. **Ngân sách logic** = 165τ.

### 14.1 Các thành phần

| Thành phần | Tính | Delay (τ) | Area (GE, xấp xỉ) |
|---|---|---|---|
| Bộ mã hoá Booth radix-4 + chọn | 9 + 8 | 17 | ~150 |
| Cây Dadda, 9 hàng (8 tích riêng + dấu) | 4 tầng × 18 | 72 | ~550 |
| Cây Dadda, 10 hàng (gộp thêm `acc`) | 5 tầng × 18 (10 > 9 nên thêm tầng) | 90 | ~610 |
| Bộ cộng cuối 32 bit, ripple | 9 + 31×8 + 9 | 266 | ~224 |
| Bộ cộng cuối 32 bit, Brent-Kung | 9 + 9×7 + 9 | 81 | ~320 |
| Bộ cộng cuối 32 bit, Kogge-Stone | 9 + 5×7 + 9 | 53 | ~400 |
| Register 32 bit / 64 bit (carry-save) | — | — | ~160 / ~320 |

### 14.2 Các phương án

| Phương án | Đường tới hạn | μ (τ) | Ngân sách 165τ | Area logic + reg (GE, gồm register `acc` 32 bit) | Latency |
|---|---|---|---|---|---|
| O1: 1 chu kỳ, gộp carry-save, Kogge-Stone | 17 + 90 + 53 | 160 | sát (dư 5τ) | ~1320 | 1 |
| O2: 1 chu kỳ, gộp carry-save, Brent-Kung | 17 + 90 + 81 | 188 | **vi phạm** | ~1240 | 1 |
| O3: 1 chu kỳ, không gộp (nhân xong rồi cộng), Kogge-Stone hai lần | 17 + 72 + 53 + 53 | 195 | **vi phạm** | ~1660 | 1 |
| O4: 2 tầng, register carry-save giữa cây và bộ cộng cuối Brent-Kung | tầng 1: 17 + 90 = 107; tầng 2: 81 | 107 / 81 | dư nhiều | ~1560 | 2 |
| O5: 2 tầng như O4 nhưng bộ cộng cuối ripple | tầng 2: 266 | 266 | **vi phạm** | ~1460 | 2 |

### 14.3 Xác suất (giả sử σ = 8% của μ)

- **O1:** μ = 160, σ = 12.8 → `z = (165 − 160)/12.8 ≈ 0.39` → **P(vi phạm) ≈ 35%**. Không đạt ở α = 5%.
- **O4, tầng 1:** μ = 107, σ = 8.6 → `z ≈ 6.7` → P(vi phạm) không đáng kể. Tầng 2 cũng vậy.

### 14.4 Kết luận của ví dụ

- Nếu spec cho latency 2: chọn **O4**. Area tăng khoảng 240 GE so với O1 (thêm 64 flop carry-save ≈ +320 GE, bù một phần nhờ Brent-Kung thay Kogge-Stone ≈ −80 GE), đổi lấy margin rất lớn. Thêm vào đó, Kogge-Stone còn rủi ro dây và congestion mà M3–M4 sẽ cộng vào.
- Nếu spec bắt buộc latency 1: chỉ O1 khả thi về mặt danh nghĩa, nhưng **rủi ro 35%**. PACE sẽ báo cần hạ tần số (khoảng 190τ cho logic, tức ~45 FO4) hoặc chấp nhận rủi ro.
- Gộp `acc` vào cây carry-save (O1 so với O3) rút được 35τ và tiết kiệm area. Đây là kiểu cải tiến mà đếm tầng logic thông thường không thấy.

Lưu ý: vòng hồi tiếp `acc → acc_next` có một register. Chặn dưới `T_loop` chính là delay của vòng này, nên thêm pipeline vào vòng (O4) **đổi chức năng** nếu không có kỹ thuật bù (ví dụ hai bộ tích luỹ xen kẽ). Ví dụ này giả định spec cho phép kết quả trễ thêm một chu kỳ. PACE sẽ đánh dấu ràng buộc này cho người thiết kế xác nhận.

---

## 15. Tài liệu tham khảo

- Fang et al., *MasterRTL: A Pre-Synthesis PPA Estimation Framework*, arXiv 2311.08441 — https://ar5iv.labs.arxiv.org/html/2311.08441
- Fang et al., *Annotating Slack Directly on Your Verilog: Fine-Grained RTL Timing Evaluation (RTL-Timer)*, DAC 2024, arXiv 2403.18453 — https://arxiv.org/abs/2403.18453
- Nemani, Najm, *Delay estimation of VLSI circuits from a high-level view*, DAC 1998 — https://www.eecg.utoronto.ca/~najm/papers/dac98-nemani.pdf
- Verma, Ienne, *Improved use of the carry-save representation for the synthesis of complex arithmetic circuits*, ICCAD 2004 — https://www.epfl.ch/labs/lap/wp-content/uploads/2018/05/VermaNov04_ImprovedUseOfTheCarrySaveRepresentationForTheSynthesisOfComplexArithmeticCircuits_ICCAD04.pdf
- *Automated pipelining* (ACM) — https://doi.org/10.1145/2660768
- Elastic MILP RTL exploration, Asilomar 2017 — https://www.cs.upc.edu/%7Ejordicf/gavina/BIB/files/ElasticModel_Asilomar2017.pdf
- *PipeRTL: Timing-Aware Pipeline Optimization at IR-Level*, arXiv 2605.01836 — https://arxiv.org/pdf/2605.01836
- *TimingLLM*, arXiv 2604.23602 — https://arxiv.org/pdf/2604.23602
- Kiến thức nền (không trích dẫn trực tiếp ở đây, cần bổ sung nguồn khi viết bản chính thức): logical effort (Sutherland, Sproull, Harris); retiming (Leiserson, Saxe); max-plus algebra cho hệ sự kiện rời rạc (Baccelli et al.); RUDY (Spindler, Johannes); luật Rent và phân bố dây (Landman–Russo, Davis–De–Meindl); xấp xỉ max của Clark; conformal prediction (Vovk, Gammerman, Shafer).

---

## Phụ lục A — Bảng hạt nhân toán tử (chế độ A, xấp xỉ)

Ký hiệu: W là độ rộng; `t_pg = t_xor`, `t_pre = t_aoi`, `t_s = t_xor`, `t_c` là carry của full adder, `t_fa` là nhánh sum của ô 3:2, `t_r` là một tầng reduction.

| Toán tử / kiến trúc | Delay xấu nhất | Area (GE) |
|---|---|---|
| Ripple adder | `t_pg + (W−1)·t_c + t_s` | ≈ 7W |
| Carry-select (k khối) | `t_pg + (W/k)·t_c + log₂k·t_mux + t_s` | ≈ 11W |
| Brent-Kung | `t_pg + (2⌈log₂W⌉ − 1)·t_pre + t_s` | ≈ 10W |
| Sklansky | `t_pg + ⌈log₂W⌉·t_pre + t_s` (fanout lớn, cần M2) | ≈ 0.5·W·log₂W·1.5 + 5W |
| Kogge-Stone | `t_pg + ⌈log₂W⌉·t_pre + t_s` | ≈ 1.5·W·log₂W + 5W |
| Incrementer (`+1`) | `⌈log₂W⌉·t_and + t_xor` | ≈ 4W |
| Equality | `t_xor + ⌈log₂W⌉·t_r` | ≈ 3W |
| Magnitude compare | như bộ trừ prefix, không cần nhánh sum | ≈ 6W |
| Mux N:1 (cây) | `⌈log₂N⌉·t_mux` | ≈ (N−1)·W·2.5 |
| Chuỗi ưu tiên N điều kiện | `N·t_mux` (cân bằng: `⌈log₂N⌉·t_mux + t_dec`) | ≈ N·W·2.5 |
| Barrel shifter | `⌈log₂W⌉·t_mux` | ≈ W·log₂W·2.5 |
| Multiplier Booth-4 + Dadda + bộ cộng cuối | `t_booth + L(⌈W/2⌉+1)·t_fa + t_final(2W)` | ≈ W²·2.2 + bộ cộng cuối |
| Reduction (`\|v`, `&v`, `^v`) | `⌈log₂W⌉·t_r` | ≈ W |
| Đọc bộ nhớ flop (depth D) | `⌈log₂D⌉·t_mux` | ≈ D·W·(A_dff + 2.5) |

Dãy Dadda `L(R)`: số tầng để giảm R hàng còn 2 là số k nhỏ nhất sao cho `d_k ≥ R`, với `d = 2, 3, 4, 6, 9, 13, 19, 28, 42, 63, ...` và `d_{k+1} = ⌊1.5·d_k⌋`.

## Phụ lục B — Công thức thống kê

**Max của hai biến Gauss (Clark).** Cho `X₁ ~ N(μ₁, σ₁²)`, `X₂ ~ N(μ₂, σ₂²)`, hệ số tương quan ρ:

```
a  = √(σ₁² + σ₂² − 2ρσ₁σ₂)
α  = (μ₁ − μ₂) / a
E[max]   = μ₁·Φ(α) + μ₂·Φ(−α) + a·φ(α)
E[max²]  = (μ₁² + σ₁²)·Φ(α) + (μ₂² + σ₂²)·Φ(−α) + (μ₁ + μ₂)·a·φ(α)
Var[max] = E[max²] − E[max]²
```

Hai đường dùng chung một đoạn logic có ρ > 0. Ước lượng ρ bằng tỉ lệ delay chung trên tổng delay.

**Conformal theo lớp.** Với tập hiệu chỉnh của lớp c có n mẫu tỉ lệ `r_i = D_thực / D_mô_hình`, lấy phân vị thứ `⌈(n+1)(1−α)⌉` của các `r_i` làm `q_c`. Biên `D_hi = q_c · μ`.

## Phụ lục C — Lược đồ file phương án (ví dụ)

```json
{
  "design": "m_mac",
  "targets": {"frequency_mhz": [500, 600, 700, 800], "confidence": 0.95},
  "latency_budget": [{"path": "a,b -> o_result", "max_cycles": 2}],
  "options": {
    "PARA_PIPE_MAC": [0, 1],
    "PARA_FINAL_ADDER": ["ripple", "brent_kung", "kogge_stone"],
    "replicate_high_fanout": [false, true]
  },
  "synthesis_capability": {"assume_datapath_merge": true, "allow_retiming": false},
  "floorplan_hint": {"aspect": 1.0, "io": {"left": ["a", "b"], "right": ["o_result"]}},
  "technology": {"mode": "A", "fo4_ps": null, "liberty": null, "lef": null, "b_option": null}
}
```

Ở chế độ B: đặt `"mode": "B"`, đường dẫn `liberty` (tuỳ chọn `lef`), và `"b_option": "B1"` hoặc `"B2"`.


---

# PHẦN II — Cấu trúc tool, mô hình toán và phương pháp từng bước, nguồn gốc ý tưởng

Phần này mô tả tool PACE theo từng bước xử lý. Mỗi bước có cùng bố cục:
- **Mục đích**: bước giải quyết việc gì.
- **Vào / Ra**: dữ liệu nhận và dữ liệu xuất.
- **Mô hình toán**: công thức và giải nghĩa các ký hiệu.
- **Thuật toán**: cách tính, kèm độ phức tạp.
- **Nguồn gốc**: ý tưởng nào đã có (kèm tham khảo), ý tưởng nào đã có nhưng được áp dụng theo cách khác, và ý tưởng nào là **mới do tôi đề xuất**.

**Cách phân loại nguồn gốc** dùng xuyên suốt:

| Nhãn | Ý nghĩa |
|---|---|
| **[ĐÃ CÓ]** | Kỹ thuật đã công bố, dùng gần như nguyên dạng |
| **[ĐIỀU CHỈNH]** | Kỹ thuật đã có ở lĩnh vực hoặc ngữ cảnh khác (synthesis, placement, HLS, SSTA), được đem sang ước lượng ở mức RTL hoặc ghép theo cách khác |
| **[MỚI]** | Do tôi đề xuất trong tài liệu này. Trong khảo sát nhanh (mục 1.2 và tài liệu tham khảo), tôi chưa thấy công bố nào làm đúng như vậy |

Cảnh báo về chữ "mới": khảo sát của tôi chỉ là tìm kiếm nhanh trên web, không phải tra cứu bằng sáng chế hay tổng quan tài liệu đầy đủ. Một ý **[MỚI]** chỉ có nghĩa là "tôi tự nghĩ ra và chưa thấy trong phạm vi đã tìm". Trước khi công bố hay đăng ký sở hữu trí tuệ, cần tra cứu tài liệu và bằng sáng chế đầy đủ (IEEE Xplore, ACM DL, Google Patents).

---

## 16. Cấu trúc tool

### 16.1 Sơ đồ khối và luồng dữ liệu

```
                 ┌───────────────────────────── cấu hình ─────────────────────────────┐
                 │  options.json (phương án, ngân sách latency, tần số, độ tin cậy,   │
                 │  khả năng synthesis, gợi ý floorplan, chế độ công nghệ A/B1/B2)    │
                 └──────────────┬─────────────────────────────────────────────────────┘
                                │
 RTL (.sv) ──► [S1 Front-end pyslang] ──► ir.json ──► [S2 Đồ thị và gom cụm] ──► graph.json
                                                                  │
 Liberty/LEF ──► [S3 Thư viện hạt nhân: A | B1 | B2] ──► kernels.json
                                                                  │
 Calibration kit ──► [S11b Hiệu chỉnh] ──► calibration.json       │
                                                                  ▼
               ┌──────────────── [S10 Vòng điểm bất động, ≤ 3 lần lặp] ────────────────┐
               │ [S4 Arrival max-plus] → [S6 Logical effort, buffer] → [S7 Area]       │
               │        ↑                                               ↓              │
               │ [S9 Congestion RUDY + Rent + chữ ký dây] ← [S8 Placement thô]         │
               └──────────────────────────────┬────────────────────────────────────────┘
                                              ▼
                [S5 Chặn dưới vòng hồi tiếp]   [S11a Thống kê, xác suất]
                                              ▼
                [S12 Tối ưu phương án + S13 đánh giá tăng dần và cache]
                                              ▼
                [S14 Báo cáo: slack, đường tới hạn trên dòng RTL, heatmap, Pareto]
```

### 16.2 Các mô-đun phần mềm

| Mô-đun | Bước | Thư viện ngoài | Giao diện |
|---|---|---|---|
| `pace_frontend.py` | S1 | pyslang | `frontend <filelist> --top <top> --out ir.json` |
| `pace_graph.py` | S2 | — | `graph ir.json --out graph.json` |
| `pace_lib.py` | S3 | — (parser Liberty tự viết) | `lib --mode A\|B1\|B2 [--liberty f.lib] [--lef t.lef] --out kernels.json` |
| `pace_kit.py` | S11b | numpy | `kit generate --out kit/` · `kit fit --results results.csv --out calibration.json` |
| `pace_estimate.py` | S4–S11a | numpy | `estimate graph.json kernels.json [--calibration ...] --out estimate.json` |
| `pace_plan.py` | S12–S13 | numpy | `plan graph.json kernels.json options.json --out pareto.json` |
| `pace_report.py` | S14 | — | `report estimate.json pareto.json --out report.html` |

### 16.3 Dữ liệu trung gian và cache

| File | Nội dung | Khoá cache |
|---|---|---|
| `ir.json` | toán tử word-level, register, fanout, hierarchy, dòng nguồn | SHA-256 từng file RTL + tham số top |
| `graph.json` | cụm, cạnh có độ rộng, vòng hồi tiếp | hash của `ir.json` |
| `kernels.json` | hạt nhân `K` theo (toán tử, kiến trúc, W, tải, slew) | hash Liberty/LEF + chế độ |
| `calibration.json` | θ, σ theo lớp, phân vị conformal | hash dữ liệu hiệu chỉnh |
| `estimate.json` | arrival, slack, xác suất từng endpoint, lưới congestion | tổ hợp các khoá trên |

Mỗi bước kiểm tra khoá trước khi tính lại. Sửa một file RTL chỉ làm mất cache của các mô-đun bị ảnh hưởng.

### 16.4 Nguyên tắc thiết kế phần mềm

- Mọi bước là hàm thuần (vào → ra), chạy độc lập được, thử nghiệm riêng được.
- Mỗi giá trị trong báo cáo truy được ngược về dòng RTL và về tầng mô hình tạo ra nó.
- Mọi giả định (ví dụ `assume_datapath_merge`) được ghi vào kết quả.
- Mẫu RTL không nhận dạng được rơi về mô hình "logic chung", được gắn σ lớn và đánh dấu trong báo cáo, không bị bỏ qua.

**Nguồn gốc của cấu trúc tool.** Chia pha front-end / IR / mô hình / tối ưu / báo cáo là cấu trúc **[ĐÃ CÓ]** của mọi công cụ EDA (ví dụ Yosys, OpenROAD). Dùng cache theo hash cho từng pha là **[ĐÃ CÓ]** (build system kiểu Make, Bazel). Đặc thù là toàn bộ chuỗi chạy không cần synthesis và gói trong 2 phút.

---

## 17. S1 — Front-end pyslang → IR

**Mục đích.** Biến mã SystemVerilog thành đồ thị toán tử mức word có độ rộng bit, register và fanout.

**Vào / Ra.** Danh sách file `.sv`, tên top, tham số → `ir.json`.

**Phương pháp.**
1. `SyntaxTree` cho từng file; `Compilation` để có kiểu, độ rộng và giá trị tham số đã giải.
2. Duyệt cây ký hiệu từ top: mỗi `InstanceSymbol` là một mô-đun con.
3. Mỗi `always_ff` có cạnh clock tạo ra register (điểm cắt). Mỗi `assign` và `always_comb` tạo logic tổ hợp.
4. Biểu thức → nút IR theo bảng nhận dạng ở mục 3.3: giữ toán tử mức word, gắn `src = file:dòng`.
5. Mở vòng `for` có cận hằng. Nội tuyến hàm. `case` → muxN hoặc decoder; chuỗi `if/else if` → chuỗi ưu tiên.
6. Đếm fanout: số tham chiếu tới mỗi tín hiệu sau khi mở vòng, nhân theo số bit được dùng.

**Mô hình toán.** Chưa có công thức delay ở bước này. IR là đồ thị có hướng `G = (V, E)`. Mỗi nút `v` có `op(v)`, độ rộng `W(v)` và `fanout(v)`. Mỗi cạnh mang khoảng bit `[lsb:msb]` được dùng.

**Độ phức tạp.** Tuyến tính theo số biểu thức sau khi mở vòng.

**Nguồn gốc.**
- Dùng slang hoặc pyslang để phân tích SystemVerilog: **[ĐÃ CÓ]** (MikePopoloski/slang).
- Giữ IR ở mức word thay vì bit-blast: **[ĐIỀU CHỈNH]**. Các công cụ HLS và synthesis giữ toán tử mức word (ví dụ cell `$add`, `$mul` của Yosys RTLIL). Các công trình dự đoán timing ở mức RTL gần đây (MasterRTL, RTL-Timer) lại chuyển sang mức bit. PACE quay lại mức word có chủ đích, để giữ thông tin kiến trúc.
- Tham số `assume_datapath_merge`, nói rõ giả định về khả năng gộp carry-save của công cụ synthesis đích: **[MỚI]**. Nó biến một khác biệt giữa các công cụ synthesis thành một tham số tường minh của ước lượng.

---

## 18. S2 — Đồ thị timing và gom cụm

**Mục đích.** Từ IR dựng đồ thị timing: các cone tổ hợp giữa register, các cụm cho placement, và các vòng hồi tiếp.

**Vào / Ra.** `ir.json` → `graph.json`.

**Phương pháp.**
1. **Cone:** với mỗi bit của register đích, lấy cone tổ hợp ngược về các register nguồn và cổng vào. Để nhanh, làm theo khoảng bit chứ không theo từng bit (một cone cho mỗi "lát" bit có cùng cấu trúc).
2. **Cụm cho placement:** mỗi toán tử word-level là một cụm. Logic nhỏ (cổng đơn lẻ) được gộp vào cụm láng giềng có nhiều kết nối nhất, đến khi tổng số cụm ≤ 10⁴.
3. **Đồ thị hồi tiếp:** nút là cụm, cạnh có trọng số `r_e` = số register trên cạnh. Tìm các thành phần liên thông mạnh (Tarjan) để xác định vòng.

**Mô hình toán.** Đồ thị retiming `G_r = (V, E, d, r)`, với `d(v)` là delay của cụm (tính ở S4) và `r(e)` là số register trên cạnh.

**Độ phức tạp.** Tarjan O(V + E). Gom cụm O(E·log V) với hàng đợi ưu tiên.

**Nguồn gốc.**
- Cone tổ hợp và đồ thị retiming: **[ĐÃ CÓ]** (Leiserson, Saxe, *Retiming synchronous circuitry*, Algorithmica 1991).
- Thuật toán Tarjan: **[ĐÃ CÓ]** (Tarjan 1972).
- Gom cụm theo kết nối: **[ĐÃ CÓ]** (các phương pháp clustering trong placement nhiều mức, ví dụ hMETIS, Karypis et al. 1999).
- Cone theo "lát" bit có cùng cấu trúc để giảm số cone: **[ĐIỀU CHỈNH]**. Ý tương tự bit-slicing trong datapath compiler, ở đây dùng để giữ thời gian tính trong ngân sách.

---

## 19. S3 — Thư viện hạt nhân toán tử

**Mục đích.** Cho mỗi (toán tử, kiến trúc, độ rộng) một hạt nhân delay `K(i, j)` và một hàm area.

**Vào / Ra.** Chế độ (A, B1, B2), Liberty và LEF tuỳ chọn → `kernels.json`.

### 19.1 Chế độ A: công thức giải tích

**Mô hình toán.** Delay một tầng cổng theo logical effort:

```
d = g · h + p
```

- `g`: logical effort, mức "khó kéo tải" của cổng so với inverter. INV = 1, NAND2 = 4/3, NOR2 = 5/3.
- `h`: electrical effort, tỉ số điện dung tải trên điện dung vào.
- `p`: parasitic delay, delay tự thân của cổng.

Hạt nhân của từng kiến trúc là tổng delay các tầng trên đường từ bit vào j đến bit ra i (Phụ lục A). Ví dụ Kogge-Stone: `K(i, j) = t_pg + ⌈log₂(i − j + 1)⌉·t_pre + t_s`, nghĩa là sinh propagate/generate, rồi số tầng prefix để carry đi được khoảng cách `i − j`, rồi XOR ra tổng.

**Nguồn gốc.**
- Logical effort: **[ĐÃ CÓ]** (Sutherland, Sproull, Harris, *Logical Effort*, 1999).
- Công thức độ sâu của adder và multiplier: **[ĐÃ CÓ]** (Kogge, Stone 1973; Brent, Kung 1982; Sklansky 1960; Booth 1951; MacSorley 1961 cho radix-4; Wallace 1964; Dadda 1965; tổng hợp trong luận án Zimmermann, ETH 1997).
- Viết các công thức này thành **hạt nhân theo khoảng cách bit** `K(i, j)` thay cho một con số delay cho cả toán tử: **[MỚI]** (xem S4).

### 19.2 Chế độ B1: hiệu chỉnh tham số từ Liberty

**Mô hình toán.**
1. **FO4 thật.** Tìm điểm cố định của slew: `s_{k+1} = slew_out(INV, s_k, 4·C_in)` đến khi hội tụ, rồi `FO4 = ½(cell_rise + cell_fall)` tại điểm đó.
2. **g và p của mỗi cell.** Tra bảng NLDM tại 3–4 tải `h_m`, hồi quy bình phương tối thiểu `d_m = g·h_m + p` để có `(g, p)`. Chuẩn hoá theo `τ = FO4 / 5`.
3. **Flop, area, dây.** `clk→q` và `setup` từ bảng của DFF; µm² mỗi GE = area của NAND2_X1; r, c, pitch từ LEF.

**Nguồn gốc.**
- Bảng NLDM trong Liberty và nội suy song tuyến: **[ĐÃ CÓ]** (định dạng Liberty, Synopsys).
- Trích tham số logical effort từ thư viện: **[ĐÃ CÓ]** (thực hành trong sách Logical Effort, chương về hiệu chỉnh công nghệ).
- Dùng bộ tham số trích được làm cầu nối để **cùng một mô hình** chạy được cả khi không có và khi có thư viện: **[ĐIỀU CHỈNH]**.

### 19.3 Chế độ B2: template mức cell và STA mini

**Mô hình toán.** Mỗi template là một netlist nhỏ của cell thật. Delay qua cell c tra bảng:

```
d_c = NLDM_delay_c(s_in, C_load),   s_out = NLDM_slew_c(s_in, C_load)
C_load = Σ C_in(cell nhận) + c_dây · L
```

Sizing nhanh: duyệt ngược từ tải, chọn kích thước sao cho `C_load / C_in ≈ 4` (effort mỗi tầng gần tối ưu theo logical effort). STA mini lan truyền `(arrival, slew)` theo thứ tự topo trong template.

**Nguồn gốc.**
- STA với NLDM: **[ĐÃ CÓ]** (STA tiêu chuẩn; OpenSTA).
- Ước lượng sớm bằng template toán tử đã đặc trưng hoá: **[ĐIỀU CHỈNH]** từ đặc trưng hoá toán tử trong HLS (ví dụ thư viện delay toán tử của các công cụ HLS) và datapath generator (ví dụ thư viện kiến trúc toán tử của các công cụ synthesis thương mại).
- Cache hạt nhân B2 theo khoá `(toán tử, kiến trúc, W, nhóm tải, nhóm slew)`, để thời gian không tăng theo kích thước design, và **chạy song song B1 và B2 trên cùng IR** để so hai thư viện: **[MỚI]** như một cách tổ chức tool. Từng thành phần riêng thì đã có.

---

## 20. S4 — Lan truyền arrival theo đại số max-plus (M1)

**Mục đích.** Tính thời điểm từng bit sẵn sàng qua chuỗi toán tử, đúng cả khi các bit đến lệch nhau.

**Vào / Ra.** Đồ thị, hạt nhân → arrival profile ở mọi nút, delay `d(v)` của từng cụm, slack thô ở mọi endpoint.

**Mô hình toán.**

*Đại số max-plus* (còn gọi là đại số nhiệt đới, tropical) là tập số thực mở rộng với hai phép:

```
a ⊕ b = max(a, b)        (đóng vai "cộng")
a ⊗ b = a + b            (đóng vai "nhân")
```

Với vector arrival vào `a ∈ ℝ^W` và ma trận hạt nhân `K ∈ ℝ^{W×W}` (giá trị `−∞` khi bit ra i không phụ thuộc bit vào j):

```
out = K ⊗ a,    tức  out_i = ⊕_j ( K_ij ⊗ a_j ) = max_j ( K_ij + a_j )
```

**Giải nghĩa.** Bit ra i sẵn sàng khi bit vào chậm nhất trong các bit nó phụ thuộc đến, cộng với delay từ bit đó tới bit i. Đây đúng là định nghĩa arrival time của STA, viết thành phép nhân ma trận.

**Ghép chuỗi.** Hai toán tử nối tiếp là `out = K₂ ⊗ (K₁ ⊗ a) = (K₂ ⊗ K₁) ⊗ a`. Nhờ tính kết hợp, có thể nén trước một chuỗi toán tử thành một hạt nhân duy nhất và tái dùng.

**Nén profile.** Ma trận W×W đầy đủ quá lớn cho W = 64. Với mọi kiến trúc trong bảng, `K(i, j)` chỉ phụ thuộc khoảng cách `δ = i − j` và đơn điệu theo δ. Vì vậy:
- Arrival được lưu tại `S = O(log₂W)` chỉ số bit cách đều theo log: 0, 1, 2, 4, 8, ..., W−1.
- Hạt nhân được lưu tại các khoảng cách `δ` cùng dạng.
- Phép `K ⊗ a` tính trên các mẫu: O(S²) thay cho O(W²).

Với hạt nhân dạng log (prefix adder), việc nén là gần đúng rất sát. Với ripple (tuyến tính theo δ), nội suy tuyến tính giữa các mẫu là đúng.

**Đường bao kiến trúc.** Với mỗi toán tử, tính hai lần: với kiến trúc nhanh nhất có `K_min`, với kiến trúc nhỏ nhất có `K_max`. Mỗi endpoint có `[D_min, D_max]`.

**Thuật toán.** Duyệt theo thứ tự topo của đồ thị tổ hợp; mỗi nút một phép max-plus trên profile nén.

**Độ phức tạp.** O(E·S²) với S ≈ log₂W, tức gần tuyến tính theo kích thước design.

**Nguồn gốc.**
- STA là bài toán đường dài nhất, viết được trong đại số max-plus: **[ĐÃ CÓ]** (đại số max-plus cho hệ sự kiện rời rạc: Baccelli, Cohen, Olsder, Quadrat, *Synchronization and Linearity*, 1992; dùng trong phân tích timing mạch: ví dụ các công trình về timing đồng bộ và chu kỳ tối thiểu).
- Lan truyền arrival từng bit qua cây số học để chọn cấu trúc: **[ĐÃ CÓ]** trong synthesis cây multiplier có xét arrival (Oklobdzija, Villeger, Liu, *A method for speed optimized partial product reduction*, IEEE TC 1996; Verma, Ienne, ICCAD 2004).
- **[MỚI]**: dùng **hạt nhân max-plus phụ thuộc khoảng cách bit, có tham số kiến trúc**, cùng **profile nén theo log** làm "đại số timing" cho toàn bộ RTL ở mức word, kèm đường bao `[D_min, D_max]` theo tập kiến trúc mà synthesis có thể chọn. Các công trình đã biết hoặc dùng một delay cho cả toán tử (HLS), hoặc bit-blast toàn bộ (MasterRTL, RTL-Timer), hoặc chỉ xét arrival trong phạm vi một cây số học (Oklobdzija, Verma–Ienne).

---

## 21. S5 — Chặn dưới tần số do vòng hồi tiếp

**Mục đích.** Biết trước tần số nào **không thể đạt** chỉ bằng thêm pipeline hay retiming.

**Vào / Ra.** Đồ thị retiming có `d(v)` từ S4 → `T_loop` và vòng tới hạn.

**Mô hình toán.**

```
T_loop = max over vòng C of  ( Σ_{v∈C} d(v) ) / ( Σ_{e∈C} r(e) )
```

**Giải nghĩa.** Trong một vòng hồi tiếp, số register là cố định theo chức năng: thêm register làm đổi kết quả. Tổng delay của vòng phải chia đều cho số register đó, nên chu kỳ không thể nhỏ hơn tỉ số trên, dù retiming khéo đến đâu. Trong đại số max-plus, `T_loop` chính là **trị riêng** của ma trận của đồ thị.

**Thuật toán.** Thuật toán Howard (lặp chính sách) hoặc thuật toán Karp cho maximum cycle mean, chạy trên từng thành phần liên thông mạnh.

**Độ phức tạp.** Karp O(V·E); Howard thường nhanh hơn nhiều trong thực tế.

**Cách dùng trong PACE.**
- Tính `T_loop` với cả `D_min` và `D_max` của S4.
  - Nếu `T < T_loop(D_min) + overhead`: không có kiến trúc toán tử nào trong tập và không có pipeline nào giúp được. Báo cần đổi thuật toán: lookahead, tách Shannon, carry-save trong vòng, hoặc xen kẽ hai bộ tích luỹ.
  - Nếu `T_loop(D_min) ≤ T − overhead < T_loop(D_max)`: đạt được bằng cách nâng kiến trúc các toán tử trong vòng.

**Nguồn gốc.**
- Chặn dưới chu kỳ bằng maximum cycle ratio: **[ĐÃ CÓ]** (Leiserson, Saxe 1991; Karp, *A characterization of the minimum cycle mean in a digraph*, 1978; Dasdan, Gupta, *Faster maximum and minimum mean cycle algorithms*, 1998; Cochet-Terrasson et al. cho thuật toán Howard, 1998).
- **[MỚI]**: tính chặn dưới này **ngay trên RTL, trên cả hai biên của đường bao kiến trúc**, để phân loại tự động mục tiêu tần số thành ba vùng: đạt được bằng pipeline, đạt được bằng đổi kiến trúc toán tử, hoặc cần đổi thuật toán.

---

## 22. S6 — Logical effort theo đường và chèn buffer (M2)

**Mục đích.** Thay delay "mỗi tầng một hằng số" bằng delay của cả đường đã được sizing, xét fanout.

**Vào / Ra.** Đường tới hạn và gần tới hạn từ S4, fanout từ S1 → delay đã hiệu chỉnh, số và area buffer.

**Mô hình toán.**

```
G = Π g_i                    effort logic của đường
B = Π b_i                    effort phân nhánh, b_i ≈ fanout của tầng i
H = C_tải_cuối / C_vào_đầu   effort điện
F = G · B · H                effort của đường

N_opt = log₄ F               số tầng tối ưu
D     = N · F^(1/N) + Σ p_i  delay nhỏ nhất của đường khi sizing tối ưu
```

**Giải nghĩa.** Logical effort chứng minh: delay của một đường là nhỏ nhất khi mỗi tầng gánh cùng một effort `F^(1/N)`, và effort tầng tốt nhất vào khoảng 4. Fanout lớn làm F lớn; khi `F^(1/N)` vượt kích thước cell lớn nhất có trong thư viện (`ρ_max`), phải thêm tầng buffer.

**Thuật toán.**
1. Với mỗi đường trong top-k của mỗi endpoint, tính F, rồi D.
2. Nếu `F^(1/N) > ρ_max`, tăng N đến khi thoả. Số tầng thêm vào là buffer; area buffer cộng vào M6.
3. Net có fanout rất lớn được thay bằng cây buffer `⌈log₄ fanout⌉` tầng.

**Độ phức tạp.** O(số đường xét × độ dài đường).

**Nguồn gốc.**
- Toàn bộ công thức: **[ĐÃ CÓ]** (Sutherland, Sproull, Harris 1999).
- Áp dụng logical effort theo đường lên **đường suy ra từ RTL** trước synthesis, với fanout đếm từ IR: **[ĐIỀU CHỈNH]**.

---

## 23. S7 — Mô hình tài nguyên (M6)

**Mục đích.** Area của mỗi phương án, làm hàm mục tiêu và đầu vào cho placement.

**Mô hình toán.**

```
A_logic = Σ_op A_op(kiến_trúc, W)            (bảng GE, Phụ lục A; hoặc area cell thật ở B2)
A_reg   = Σ_register W · A_dff
A_buf   = Σ buffer (S6) + Σ repeater (S8)
A_die   = (A_logic + A_reg + A_buf) / u
```

`u` là utilization cho phép, giảm khi có congestion (S9).

**Nguồn gốc.**
- Đếm area theo gate-equivalent và công thức area theo kiến trúc: **[ĐÃ CÓ]** (Zimmermann 1997; các mô hình area toán tử trong HLS).
- Area là hàm của utilization phụ thuộc congestion trong cùng vòng lặp: **[ĐIỀU CHỈNH]** (S10).

---

## 24. S8 — Placement thô (M3)

**Mục đích.** Ước lượng vị trí tương đối của các cụm để có độ dài dây và mật độ, mà không cần placement thật.

**Vào / Ra.** Cụm có area, cạnh có độ rộng, gợi ý IO → toạ độ cụm, độ dài dây mỗi net.

**Mô hình toán.** Placement bậc hai: tìm toạ độ x, y cực tiểu hoá tổng bình phương độ dài dây có trọng số:

```
min Φ(x) = Σ_{(i,j)} w_ij (x_i − x_j)²
∂Φ/∂x = 0  ⇒  L x = b_x           (tương tự cho y)
```

- `L` là ma trận Laplacian: `L_ii = Σ_j w_ij`, `L_ij = −w_ij`.
- `b_x` chứa đóng góp của các pin IO cố định.
- `w_ij` theo mô hình bound-to-bound: tỉ lệ với số bit của net chia cho số pin, để net nhiều pin không bị quá trọng số.

**Giải nghĩa.** Bài toán tương đương một hệ lò xo: mỗi net là lò xo kéo các cụm lại gần nhau; IO là các điểm neo. Nghiệm là vị trí cân bằng. Bước trải mật độ sau đó đẩy các cụm ra khỏi vùng quá dày.

**Delay dây.**

```
dây ngắn:   t = R_drv · c · L + ½ · r · c · L²          (Elmore)
dây dài:    t ≈ L · 2 · √(r · c · R₀ · C₀)               (repeater tối ưu, gần tuyến tính theo L)
```

`r, c` là điện trở, điện dung dây mỗi đơn vị dài; `R₀, C₀` là của inverter cơ sở.

**Thuật toán.** Conjugate gradient trên `L` thưa, 100–300 vòng; rồi 3–5 vòng trải mật độ (cell shifting trên lưới); HPWL cho mỗi net.

**Độ phức tạp.** Mỗi vòng CG O(E). Với ≤ 10⁴ cụm: vài giây bằng numpy.

**Nguồn gốc.**
- Placement bậc hai: **[ĐÃ CÓ]** (Kleinhans et al., *GORDIAN*, IEEE TCAD 1991; Kim, Lee, Markov, *SimPL*, ISPD 2010).
- Mô hình bound-to-bound: **[ĐÃ CÓ]** (Spindler, Schlichtmann, Johannes, *Kraftwerk2*, IEEE TCAD 2008).
- Elmore delay: **[ĐÃ CÓ]** (Elmore 1948). Delay dây có repeater tối ưu: **[ĐÃ CÓ]** (Bakoglu, *Circuits, Interconnections, and Packaging for VLSI*, 1990).
- Chạy placement thô **trên cụm toán tử suy ra từ RTL**, trước synthesis, chỉ để có dây cho ước lượng timing: **[ĐIỀU CHỈNH]**. Ý tương tự có trong floorplanning sớm và ước lượng dây cho HLS.

---

## 25. S9 — Congestion: RUDY, luật Rent và chữ ký cấu trúc dây (M4)

**Mục đích.** Ước lượng vùng nghẽn dây trước PD và hệ quả lên timing và area.

**Vào / Ra.** Toạ độ và net từ S8, Rent exponent từ IR, capacity từ LEF hoặc tham số → lưới `U(g)`, hệ số detour mỗi net, utilization cho phép.

### 25.1 RUDY cho dây giữa cụm

```
ρ_n = (w_n + h_n) / (w_n · h_n)                    mật độ dây của net n trong hộp bao
Demand(g) = Σ_n ρ_n · |bbox(n) ∩ g|
U(g) = Demand(g) / Capacity(g)
```

**Giải nghĩa.** Một net có hộp bao w × h cần khoảng `w + h` độ dài dây (định tuyến chữ L). RUDY giả định độ dài này rải đều trong hộp bao. Cộng mọi net cho ra bản đồ nhu cầu dây.

**Nguồn gốc.** **[ĐÃ CÓ]** (Spindler, Johannes, *Fast and accurate routing demand estimation for efficient routability-driven placement*, DATE 2007).

### 25.2 Luật Rent cho dây bên trong cụm

```
T = k · G^p               T: số đầu nối của một khối G cổng, p: Rent exponent
L̄(G) ∝ G^(p − 0.5)        độ dài dây trung bình trong khối, khi p > 0.5
```

**Giải nghĩa.** p đo mức "nối rộng" của logic: p nhỏ (≈ 0.5) là logic cục bộ; p lớn (≈ 0.7–0.8) là logic nối chằng chịt, dây trung bình dài ra khi khối lớn lên. PACE ước lượng p cho từng mô-đun ngay trên IR: chia đôi đệ quy bằng min-cut, ghi (G, T) ở mỗi mức, hồi quy `log T` theo `log G`.

**Nguồn gốc.** Luật Rent: **[ĐÃ CÓ]** (Landman, Russo, IEEE TC 1971). Phân bố độ dài dây suy từ Rent: **[ĐÃ CÓ]** (Davis, De, Meindl, IEEE TED 1998). Ước lượng p trực tiếp từ IR mức RTL theo từng mô-đun: **[ĐIỀU CHỈNH]**.

### 25.3 Chữ ký cấu trúc dây

Một số cấu trúc có nhu cầu dây cao hơn nhiều so với cái RUDY ở mức cụm nhìn thấy, vì cả cấu trúc chỉ là **một** cụm và dây của nó nằm **bên trong** cụm đó:

| Cấu trúc | Nhu cầu dây (đơn vị pitch bit × chiều dài) | Lập luận |
|---|---|---|
| Barrel shifter W bit | `Σ_{s=0}^{log₂W − 1} W · 2^s ≈ W²` | Tầng s nối bit i với bit `i ± 2^s` |
| Kogge-Stone W bit | `≈ W · log₂W` dây, trong đó có dây dài W/2 | Mỗi tầng prefix nối khoảng cách tăng gấp đôi |
| Crossbar N×M, độ rộng W | `∝ (N + M) · W ·` cạnh khối | Mỗi cổng vào phải đi qua vùng của mọi cổng ra |
| Mux N:1 rộng W | `N · W` dây hội tụ về một vùng nhỏ | Mật độ pin cao |

Nhu cầu này được rải trên vùng của cụm và cộng vào `Demand(g)`.

**Nguồn gốc.** **[MỚI]**: một **thư viện chữ ký giải tích về nhu cầu dây theo cấu trúc** được nhận dạng từ RTL, cộng vào bản đồ RUDY ở mức cụm. Các công thức số dây của từng cấu trúc (ví dụ số dây của Kogge-Stone) đã có trong tài liệu về adder và mạng chuyển mạch. Phần mới là gắn chúng vào ước lượng congestion trước synthesis.

### 25.4 Tác động ngược lên timing và area

```
L'_n = L_n · ( 1 + κ · mean_{g ∈ bbox(n)} max(0, U(g) − u₀)^γ )      (detour)
u    = u_max · ( 1 − β · overflow_toàn_cục )                          (giảm utilization)
```

**Giải nghĩa.** Khi một ô lưới bị dùng quá ngưỡng u₀, router phải đi vòng, nên dây dài ra theo mức quá tải. κ, γ, β là hệ số được hiệu chỉnh (S11b); mặc định κ = 1, γ = 2, β = 0.5 cho chế độ A.

**Nguồn gốc.** Hệ số detour theo mức quá tải là **[ĐIỀU CHỈNH]** từ các mô hình dự đoán congestion và wirelength trong placement có xét routability. Dạng hàm cụ thể ở trên là **[MỚI]** như một giả định cần hiệu chỉnh, chưa được kiểm chứng.

---

## 26. S10 — Vòng điểm bất động giữa timing, area và congestion

**Mục đích.** Các tầng phụ thuộc vòng tròn; vòng lặp tìm một trạng thái tự nhất quán.

**Mô hình toán.** Gọi trạng thái là `z = (kiến trúc mỗi toán tử, buffer, utilization)`. Một lượt PACE là ánh xạ `z_{k+1} = Ψ(z_k)`:

```
Ψ:  z → area (S7) → placement (S8) → congestion, detour (S9)
      → arrival, delay (S4, S6) → nâng kiến trúc ở đường thiếu slack → z mới
```

Dùng giảm chấn để tránh dao động:

```
z_{k+1} = Ψ(z_k), nhưng chỉ đổi kiến trúc của toán tử khi
lợi ích slack > ε và chưa đổi qua lại trong 2 lần lặp gần nhất
```

Dừng khi `z` không đổi hoặc sau 3 lần lặp.

**Quy tắc nâng kiến trúc.** Trên mỗi đường thiếu slack, chọn toán tử có tỉ lệ `ΔArea / ΔDelay` nhỏ nhất (area thêm ít nhất cho mỗi ps giảm được).

**Nguồn gốc.**
- Vòng lặp timing–placement: **[ĐÃ CÓ]** trong placement có xét timing (timing-driven placement với vòng cập nhật trọng số net, ví dụ các công cụ placement thương mại và học thuật).
- Chọn cổng theo tỉ lệ chi phí trên lợi ích: **[ĐÃ CÓ]** trong gate sizing (ví dụ TILOS, Fishburn, Dunlop 1985).
- **[MỚI]**: vòng điểm bất động **ở mức RTL, trước synthesis**, trong đó **congestion ước lượng làm đổi lựa chọn kiến trúc toán tử** (ví dụ Kogge-Stone trong vùng nghẽn bị thay bằng Sklansky hay Brent-Kung), thay vì chỉ cộng margin cố định.

---

## 27. S11 — Thống kê, xác suất không vi phạm và hiệu chỉnh

### 27.1 S11a — Arrival ngẫu nhiên và xác suất

**Mô hình toán.**

```
A_e ~ N(μ_e, σ_e²)
μ_e  = θ₀ + θ₁·D_M1 + θ₂·D_M2 + θ₃·D_dây + θ₄·D_cong
σ_e² = Σ_k (s_k · D_k)²
```

- `D_k`: thành phần delay do từng tầng mô hình đóng góp.
- `θ_k`: hệ số hiệu chỉnh (mặc định 1).
- `s_k`: sai số tương đối của tầng k cho lớp toán tử của đường đó.

**Max của nhiều đường hội tụ** dùng xấp xỉ Clark (Phụ lục B), ghép từng cặp theo thứ tự μ giảm dần. Tương quan ρ giữa hai đường ước lượng bằng tỉ lệ delay của đoạn logic dùng chung.

**Xác suất vi phạm:**

```
P_e  = 1 − Φ( (T − t_clk→q − t_setup − t_skew − μ_e) / σ_e )
P_ok ≥ 1 − Σ_e P_e                    (cận Boole, an toàn khi các endpoint phụ thuộc nhau)
```

`Φ` là hàm phân phối của phân phối chuẩn.

**Giải nghĩa.** Thay câu hỏi "slack có dương không" bằng "xác suất slack âm là bao nhiêu". Một endpoint có nhiều đường cùng sát tới hạn sẽ có μ cao hơn đường riêng lẻ (do max) và được báo là rủi ro hơn.

**Nguồn gốc.**
- Xấp xỉ Clark: **[ĐÃ CÓ]** (Clark, *The greatest of a finite set of random variables*, Operations Research 1961).
- Phân tích timing thống kê dùng Clark: **[ĐÃ CÓ]** (Visweswariah et al., *First-order incremental block-based statistical timing analysis*, DAC 2004).
- **[ĐIỀU CHỈNH]**: nguồn ngẫu nhiên ở đây là **sai số của mô hình ước lượng** (do thiếu synthesis và PD), không phải biến thiên quy trình chế tạo như trong SSTA.

### 27.2 S11b — Hiệu chỉnh: calibration kit, Bayesian ridge, conformal theo lớp

**Calibration kit.** Tool sinh tự động 30–60 kernel RTL nhỏ: các bộ cộng, multiplier, cây mux, comparator, shifter, counter, crossbar, mỗi loại ở 2–3 độ rộng và vài phương án pipeline. Người dùng chạy chúng **một lần** qua flow synthesis + P&R của mình cho mỗi công nghệ và nạp lại kết quả STA (delay đường, slack, overflow sau global route).

**Bayesian ridge.**

```
y = Φ_feat · θ + ε,   ε ~ N(0, σ²),   θ ~ N(0, λ⁻¹ I)
θ̂ = (Φᵀ Φ + λ σ² I)⁻¹ Φᵀ y,    Cov(θ) = σ² (Φᵀ Φ + λ σ² I)⁻¹
```

- Mỗi hàng của `Φ_feat` là đặc trưng của một đường: `[D_M1, D_M2, D_dây, D_cong, fanout_max, W, lớp toán tử]`.
- `y` là delay đo được sau PD.
- Chỉ vài chục hệ số, nên vài chục mẫu là đủ ổn định, khác với ML cần hàng nghìn mẫu.

**Conformal theo lớp (Mondrian).** Với mỗi lớp toán tử c có n mẫu tỉ số `r_i = D_thực / μ_i`:

```
q_c = phân vị thứ ⌈(n + 1)(1 − α)⌉ của { r_1, ..., r_n }
D_hi = q_c · μ_e
```

**Giải nghĩa.** Nếu thiết kế mới có cùng phân phối với dữ liệu hiệu chỉnh (giả định "exchangeable"), thì xác suất delay thật vượt `D_hi` không quá α. Đảm bảo này không cần giả định phân phối chuẩn. Chia theo lớp toán tử (Mondrian) để lớp nào sai số lớn thì biên rộng riêng cho lớp đó, thay vì một biên chung bảo thủ cho tất cả.

**Nguồn gốc.**
- Bayesian linear regression: **[ĐÃ CÓ]** (ví dụ Bishop, *Pattern Recognition and Machine Learning*, 2006).
- Conformal prediction và biến thể Mondrian: **[ĐÃ CÓ]** (Vovk, Gammerman, Shafer, *Algorithmic Learning in a Random World*, 2005).
- Đặc trưng hoá toán tử bằng chạy synthesis một lần: **[ĐÃ CÓ]** trong HLS (đặc trưng hoá thư viện toán tử).
- **[MỚI]**: dùng conformal theo lớp toán tử để cho ra **biên delay có độ phủ đảm bảo ở mức RTL**, hiệu chỉnh bằng **một calibration kit nhỏ do tool tự sinh** thay cho tập huấn luyện ML lớn. Các công cụ dự đoán RTL đã biết (MasterRTL, RTL-Timer, TimingLLM) cho ước lượng điểm và cần huấn luyện lại theo công nghệ.

---

## 28. S12 — Tối ưu phương án

**Mục đích.** Chọn tổ hợp phương án có area nhỏ nhất (cộng phạt latency) mà xác suất không vi phạm đạt yêu cầu.

**Mô hình toán.**

```
minimize    Area(o) + λ · Latency(o)
subject to  P_ok(o, T) ≥ 1 − α
            Latency_đường(o) ≤ Budget_đường      với mọi đường có ràng buộc
            o ∈ O
```

O là tích Đề-các của các tập phương án mà thiết kế khai báo (Phụ lục C). Khi tool được phép tự đặt register, có thêm biến retiming `ρ(v) ∈ ℤ`.

**Thuật toán.**

1. **Loại sớm** bằng S5: bỏ mọi T nhỏ hơn `T_loop(D_min) + overhead`.
2. **Quy hoạch động theo hierarchy với tập Pareto.** Với mỗi mô-đun, từ lá lên gốc, giữ tập các phương án không bị trội theo bộ ba (area, latency, slack xấu nhất). Phương án bị trội (tệ hơn ở mọi tiêu chí) bị loại.
3. **Phân bổ theo chi phí biên bằng nhau.** Với các toán tử độc lập trên cùng đường, nghiệm tối ưu thoả:

   ```
   ∂Area_i / ∂Delay_i = −λ_T      với mọi toán tử i được nâng cấp
   ```

   **Giải nghĩa:** ở tối ưu, mỗi ps rút ngắn ở bất kỳ toán tử nào đều tốn cùng một lượng area; nếu không, chuyển việc tăng tốc sang toán tử rẻ hơn sẽ giảm tổng area. λ_T là nhân tử Lagrange của ràng buộc thời gian, tìm bằng chia đôi.
4. **Retiming tối thiểu area** (nếu được phép): bài toán quy hoạch tuyến tính nguyên có ma trận unimodular, giải bằng đối ngẫu min-cost flow.
5. **Đánh giá toàn cục top-K** phương án bằng vòng S10 đầy đủ, vì placement và congestion là tương tác toàn cục mà bước 2 bỏ qua.
6. **Quét T** để dựng bảng Pareto F × latency × area.

**Độ phức tạp.** Phụ thuộc kích thước tập Pareto. Thực tế số phương án mỗi mô-đun là nhỏ (vài chục), nên quy hoạch động nhanh. Min-cost flow là đa thức.

**Nguồn gốc.**
- Tối ưu Pareto và quy hoạch động theo hierarchy: **[ĐÃ CÓ]** (khám phá không gian thiết kế trong HLS và floorplanning).
- Nguyên lý chi phí biên bằng nhau (điều kiện KKT): **[ĐÃ CÓ]** (tối ưu lồi; gate sizing; Boyd, Vandenberghe, *Convex Optimization*, 2004).
- Retiming tối thiểu area bằng min-cost flow: **[ĐÃ CÓ]** (Leiserson, Saxe 1991; Shenoy, Rudell, *Efficient implementation of retiming*, ICCAD 1994).
- **[MỚI]**: **hợp đồng phương án** (thiết kế khai báo tham số trade-off và ngân sách latency theo spec), kết hợp với **ràng buộc xác suất** `P_ok ≥ 1 − α` lấy từ S11, làm bài toán chọn vi kiến trúc ở mức RTL không cần synthesis.

---

## 29. S13 — Đánh giá tăng dần và cache

**Mục đích.** Giữ khám phá nhiều phương án trong ngân sách thời gian.

**Phương pháp.**
1. **Vùng ảnh hưởng:** đổi một phương án chỉ đổi một tập nút IR; tính lại các cone đi qua các nút đó, theo thứ tự topo.
2. **Cache hạt nhân ghép:** tích max-plus của một chuỗi toán tử không đổi được nhớ lại (nhờ tính kết hợp, S4).
3. **Placement khởi động nóng:** dùng nghiệm placement của phương án trước làm điểm bắt đầu cho CG, thường hội tụ trong ít vòng.
4. **Cache theo hash** cho mọi tệp trung gian (mục 16.3).

**Nguồn gốc.**
- STA tăng dần: **[ĐÃ CÓ]** (các công cụ STA thương mại; OpenSTA).
- Khởi động nóng trong lặp placement: **[ĐÃ CÓ]**.
- Cache tích max-plus của chuỗi toán tử: **[ĐIỀU CHỈNH]** (hệ quả trực tiếp của cách viết S4).

---

## 30. S14 — Báo cáo và giải thích

**Mục đích.** Người thiết kế phải biết **sửa dòng nào** và **vì sao**.

**Nội dung báo cáo.**
- Mỗi endpoint: μ, σ, `D_hi`, xác suất vi phạm, đường tới hạn dạng chuỗi dòng RTL `file:dòng`.
- **Phân tách delay theo tầng mô hình:** bao nhiêu từ cấu trúc (M1), điện (M2), dây (M3), congestion (M4). Nhìn vào đó biết nên đổi kiến trúc, giảm fanout, hay đặt lại khối.
- **Độ nhạy:** `∂slack / ∂(kiến trúc toán tử)` và `∂slack / ∂(fanout)` cho top-k toán tử, xếp theo mức cải thiện trên area tăng thêm.
- Heatmap congestion có đánh dấu cấu trúc gây ra (chữ ký ở S9).
- Bảng Pareto F × latency × area; phương án được chọn cho từng F; T_loop và vòng tới hạn.
- Danh sách mọi giả định và mọi mẫu RTL rơi về "logic chung".

**Nguồn gốc.**
- Gắn kết quả timing lên mã nguồn: **[ĐÃ CÓ]** (RTL-Timer chú thích slack lên Verilog).
- **[MỚI]**: **phân tách delay theo tầng mô hình vật lý** (cấu trúc / điện / dây / congestion) để chỉ ra loại sửa đổi nên làm. Điều này khả thi vì PACE là tổng của các mô hình vật lý, không phải một mô hình ML hộp đen.

---

## 31. Bảng tổng hợp nguồn gốc

| Bước | Nội dung | Nhãn | Tham khảo chính |
|---|---|---|---|
| S1 | Phân tích SystemVerilog bằng pyslang | ĐÃ CÓ | slang (M. Popoloski) |
| S1 | IR mức word giữ thông tin kiến trúc | ĐIỀU CHỈNH | Yosys RTLIL; HLS |
| S1 | Tham số khả năng synthesis (`assume_datapath_merge`) | **MỚI** | — |
| S2 | Cone, đồ thị retiming, Tarjan, gom cụm | ĐÃ CÓ | Leiserson–Saxe 1991; Tarjan 1972; hMETIS |
| S3-A | Logical effort; công thức adder, multiplier | ĐÃ CÓ | Sutherland et al. 1999; Kogge–Stone; Brent–Kung; Dadda; Zimmermann 1997 |
| S3-B1 | Trích tham số từ Liberty NLDM | ĐÃ CÓ / ĐIỀU CHỈNH | Liberty; sách Logical Effort |
| S3-B2 | Template + STA mini; cache theo (op, arch, W, tải, slew); chạy song song B1/B2 | ĐIỀU CHỈNH / **MỚI** (cách tổ chức) | Đặc trưng hoá toán tử HLS; OpenSTA |
| S4 | STA dạng max-plus | ĐÃ CÓ | Baccelli et al. 1992 |
| S4 | Arrival từng bit trong cây số học | ĐÃ CÓ | Oklobdzija et al. 1996; Verma–Ienne 2004 |
| S4 | **Hạt nhân max-plus theo khoảng cách bit, có tham số kiến trúc, profile nén log, đường bao [D_min, D_max] cho toàn RTL** | **MỚI** | — |
| S5 | Maximum cycle ratio làm chặn dưới chu kỳ | ĐÃ CÓ | Leiserson–Saxe; Karp 1978; Dasdan 1998; Howard |
| S5 | **Chặn dưới tính trên hai biên đường bao để phân loại ba vùng mục tiêu** | **MỚI** | — |
| S6 | Logical effort theo đường, chèn buffer | ĐÃ CÓ / ĐIỀU CHỈNH | Sutherland et al. 1999 |
| S7 | Area theo GE và kiến trúc | ĐÃ CÓ | Zimmermann 1997 |
| S8 | Placement bậc hai, bound-to-bound, Elmore, repeater | ĐÃ CÓ / ĐIỀU CHỈNH | GORDIAN 1991; SimPL 2010; Kraftwerk2 2008; Elmore 1948; Bakoglu 1990 |
| S9 | RUDY | ĐÃ CÓ | Spindler–Johannes DATE 2007 |
| S9 | Luật Rent, phân bố dây; ước lượng p từ IR | ĐÃ CÓ / ĐIỀU CHỈNH | Landman–Russo 1971; Davis–De–Meindl 1998 |
| S9 | **Thư viện chữ ký nhu cầu dây theo cấu trúc nhận dạng từ RTL** | **MỚI** | — |
| S9 | Dạng hàm detour và giảm utilization | ĐIỀU CHỈNH / **MỚI** (dạng hàm) | routability-driven placement |
| S10 | **Vòng điểm bất động ở mức RTL, congestion làm đổi kiến trúc toán tử** | **MỚI** | (ý vòng lặp: timing-driven placement; TILOS 1985) |
| S11a | Xấp xỉ Clark, SSTA | ĐÃ CÓ / ĐIỀU CHỈNH | Clark 1961; Visweswariah et al. 2004 |
| S11b | Bayesian ridge, conformal Mondrian | ĐÃ CÓ | Bishop 2006; Vovk et al. 2005 |
| S11b | **Biên conformal theo lớp toán tử ở mức RTL + calibration kit nhỏ do tool sinh** | **MỚI** | — |
| S12 | Pareto, KKT, retiming min-cost flow | ĐÃ CÓ | Boyd–Vandenberghe 2004; Shenoy–Rudell 1994 |
| S12 | **Hợp đồng phương án + ràng buộc xác suất cho chọn vi kiến trúc RTL** | **MỚI** | — |
| S13 | STA tăng dần, khởi động nóng; cache tích max-plus | ĐÃ CÓ / ĐIỀU CHỈNH | OpenSTA |
| S14 | Chú thích slack lên RTL | ĐÃ CÓ | RTL-Timer (DAC 2024) |
| S14 | **Phân tách delay theo tầng mô hình vật lý để chỉ ra loại sửa đổi** | **MỚI** | — |

**Tóm lại, phần đóng góp mới tập trung ở bảy điểm:**
1. Đại số timing max-plus với hạt nhân theo kiến trúc và profile nén cho toàn RTL (S4).
2. Phân loại mục tiêu tần số bằng chặn dưới vòng hồi tiếp trên đường bao kiến trúc (S5).
3. Chữ ký nhu cầu dây theo cấu trúc trong ước lượng congestion trước synthesis (S9).
4. Vòng điểm bất động trong đó congestion làm đổi kiến trúc toán tử (S10).
5. Biên conformal theo lớp toán tử với calibration kit nhỏ (S11b).
6. Hợp đồng phương án với ràng buộc xác suất (S12).
7. Phân tách delay theo tầng mô hình để định hướng sửa RTL (S14).

**Phần lớn còn lại là kỹ thuật đã có**, được ghép lại và đưa về mức RTL. Giá trị của PACE nằm ở cách ghép và ở việc toàn bộ chạy được dưới 2 phút mà không cần synthesis. Như đã nói ở đầu Phần II, tính mới của bảy điểm trên cần được tra cứu tài liệu và bằng sáng chế đầy đủ trước khi khẳng định.

---

## 32. Tham khảo bổ sung cho Phần II

Các tài liệu sau là kiến thức nền được trích theo tên tác giả, tiêu đề và năm. Tôi chưa mở lại từng tài liệu trong phiên này, nên cần kiểm tra trích dẫn khi viết bản chính thức.

- Baccelli, Cohen, Olsder, Quadrat, *Synchronization and Linearity: An Algebra for Discrete Event Systems*, Wiley, 1992.
- Bakoglu, *Circuits, Interconnections, and Packaging for VLSI*, Addison-Wesley, 1990.
- Bishop, *Pattern Recognition and Machine Learning*, Springer, 2006.
- Booth, *A signed binary multiplication technique*, Q. J. Mech. Appl. Math., 1951.
- Boyd, Vandenberghe, *Convex Optimization*, Cambridge University Press, 2004.
- Brent, Kung, *A regular layout for parallel adders*, IEEE Trans. Computers, 1982.
- Clark, *The greatest of a finite set of random variables*, Operations Research, 1961.
- Cochet-Terrasson, Cohen, Gaubert, McGettrick, Quadrat, *Numerical computation of spectral elements in max-plus algebra*, IFAC, 1998.
- Dadda, *Some schemes for parallel multipliers*, Alta Frequenza, 1965.
- Dasdan, Gupta, *Faster maximum and minimum mean cycle algorithms for system-performance analysis*, IEEE TCAD, 1998.
- Davis, De, Meindl, *A stochastic wire-length distribution for gigascale integration (GSI)*, IEEE Trans. Electron Devices, 1998.
- Elmore, *The transient response of damped linear networks with particular regard to wideband amplifiers*, J. Applied Physics, 1948.
- Fishburn, Dunlop, *TILOS: A posynomial programming approach to transistor sizing*, ICCAD, 1985.
- Karp, *A characterization of the minimum cycle mean in a digraph*, Discrete Mathematics, 1978.
- Karypis, Aggarwal, Kumar, Shekhar, *Multilevel hypergraph partitioning (hMETIS)*, IEEE TVLSI, 1999.
- Kim, Lee, Markov, *SimPL: An effective placement algorithm*, ICCAD 2010.
- Kleinhans, Sigl, Johannes, Antreich, *GORDIAN: VLSI placement by quadratic programming and slicing optimization*, IEEE TCAD, 1991.
- Kogge, Stone, *A parallel algorithm for the efficient solution of a general class of recurrence equations*, IEEE Trans. Computers, 1973.
- Landman, Russo, *On a pin versus block relationship for partitions of logic graphs*, IEEE Trans. Computers, 1971.
- Leiserson, Saxe, *Retiming synchronous circuitry*, Algorithmica, 1991.
- MacSorley, *High-speed arithmetic in binary computers*, Proc. IRE, 1961.
- Oklobdzija, Villeger, Liu, *A method for speed optimized partial product reduction and generation of fast parallel multipliers using an algorithmic approach*, IEEE Trans. Computers, 1996.
- Shenoy, Rudell, *Efficient implementation of retiming*, ICCAD, 1994.
- Sklansky, *Conditional-sum addition logic*, IRE Trans. Electronic Computers, 1960.
- Spindler, Johannes, *Fast and accurate routing demand estimation for efficient routability-driven placement*, DATE, 2007.
- Spindler, Schlichtmann, Johannes, *Kraftwerk2 — A fast force-directed quadratic placement approach using an accurate net model*, IEEE TCAD, 2008.
- Sutherland, Sproull, Harris, *Logical Effort: Designing Fast CMOS Circuits*, Morgan Kaufmann, 1999.
- Tarjan, *Depth-first search and linear graph algorithms*, SIAM J. Computing, 1972.
- Visweswariah et al., *First-order incremental block-based statistical timing analysis*, DAC, 2004.
- Vovk, Gammerman, Shafer, *Algorithmic Learning in a Random World*, Springer, 2005.
- Wallace, *A suggestion for a fast multiplier*, IEEE Trans. Electronic Computers, 1964.
- Zimmermann, *Binary Adder Architectures for Cell-Based VLSI and their Synthesis*, luận án ETH Zürich, 1997.
