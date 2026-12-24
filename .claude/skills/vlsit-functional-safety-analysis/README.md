# vlsit-functional-safety-analysis

**English.** Functional safety analysis of an ASIC IP or SoC under ISO 26262:2018. Give it a design specification and an Automotive Safety Integrity Level (ASIL). It stops twice for your approval (safety goals, then safety mechanisms and configurations) and writes:

- `<ip>_safety_spec.md`: assumptions, malfunctions, safety goals, FSR/TSR/HSR (Functional/Technical/Hardware Safety Requirements), dependent failures, FMEDA results, scores;
- `<ip>_safety.drawio`: legend, top, one tab for each block with protection deeper inside, data routes from code generation to check, fault reaction;
- `<ip>_fmeda.xlsx`: Failure Modes, Effects and Diagnostic Analysis (FMEDA) with live formulas and a pass or fail table for each configuration.

Example request: "Analyse this SPI controller specification for ASIL B and tell me which safety configuration passes."

Results based on assumed failure rates are labelled as estimates and are not sign-off evidence. The skill does not replace an independent functional safety assessment.

**Tiếng Việt.** Phân tích an toàn chức năng (functional safety) cho IP hoặc SoC theo ISO 26262:2018. Đầu vào là spec thiết kế và mức ASIL. Skill dừng hai lần để bạn duyệt (safety goal, rồi cơ chế an toàn và các cấu hình), sau đó tạo:

- `<ip>_safety_spec.md`: giả định, malfunction, safety goal, FSR/TSR/HSR, lỗi phụ thuộc, kết quả FMEDA, bảng điểm;
- `<ip>_safety.drawio`: tab chú giải ký hiệu, tab top, một tab cho mỗi block có cơ chế bảo vệ nằm sâu bên trong, tab đường dữ liệu từ nơi sinh mã đến nơi kiểm tra, tab phản ứng lỗi;
- `<ip>_fmeda.xlsx`: FMEDA có công thức sống và bảng ĐẠT/KHÔNG ĐẠT cho từng cấu hình.

Ví dụ yêu cầu: "Phân tích spec SPI controller này cho ASIL-B, cấu hình safety nào thì đạt?"

Kết quả dựa trên FIT giả định được ghi nhãn là ước lượng, không dùng để sign-off. Skill không thay thế đánh giá an toàn độc lập.

Try the example / Chạy thử ví dụ:

```sh
python scripts/vlsit_functional_safety_analysis.py all reference/vlsit_example_safety.json --out <folder>
```
