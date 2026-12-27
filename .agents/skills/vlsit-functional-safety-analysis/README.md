# vlsit-functional-safety-analysis

**English.** Functional safety analysis of an ASIC IP or SoC under ISO 26262:2018. Give it a design specification, the complete Register-Transfer Level (RTL) code, or both, and an Automotive Safety Integrity Level (ASIL). From RTL it lists every instance with its state, finds the mechanisms that really exist, writes the analysis from the code and compares it with an earlier one. It stops twice for your approval (safety goals, then safety mechanisms and configurations) and writes:

- `<ip>_safety_spec.md`: assumptions, malfunctions, safety goals, FSR/TSR/HSR (Functional/Technical/Hardware Safety Requirements), dependent failures, FMEDA results, scores;
- `<ip>_safety.drawio`: legend, top, one tab for each block with protection deeper inside, data routes from code generation to check, fault reaction;
- recommendations: priority, change, alternative, verification and the effect of each one on the metrics;
- `<ip>_fmeda.xlsx`: Failure Modes, Effects and Diagnostic Analysis (FMEDA) with live formulas and a verdict for each safety goal and configuration;
- `<ip>_safety_manual.md`: what the integrator must do, confirm and test.

Each safety goal is judged on its own and the weakest one decides. The action `optimize` finds the set of mechanisms with the least hardware that reaches the ASIL and says whether the minimum is proven; `sensitivity` shows which assumption turns the verdict.

Example request: "Analyse this SPI controller specification for ASIL B and tell me which safety configuration passes." "Analyse the safety of the RTL in rtl/filelist.f for ASIL D and tell me what to improve." or "Which mechanisms reach ASIL D with the smallest area?"

For every safety mechanism the analysis also decides how software injects an error in silicon to test it, with register, expected alarm, guard and test sequence. The clock and reset monitors are implemented outside the IP at integration: they count in the score, and every result notes this and shows the score of the IP alone.

Results based on assumed failure rates are labelled as estimates and are not sign-off evidence. The skill does not replace an independent functional safety assessment.

**Tiếng Việt.** Phân tích an toàn chức năng (functional safety) cho IP hoặc SoC theo ISO 26262:2018. Đầu vào là spec thiết kế, toàn bộ RTL, hoặc cả hai, cùng mức ASIL. Khi có RTL, skill liệt kê mọi instance cùng flop và memory, tìm các cơ chế an toàn thật sự có trong code, viết lại phân tích từ code và so sánh với bản phân tích cũ. Skill dừng hai lần để bạn duyệt (safety goal, rồi cơ chế an toàn và các cấu hình), sau đó tạo:

- `<ip>_safety_spec.md`: giả định, malfunction, safety goal, FSR/TSR/HSR, lỗi phụ thuộc, kết quả FMEDA, bảng điểm;
- `<ip>_safety.drawio`: tab chú giải ký hiệu, tab top, một tab cho mỗi block có cơ chế bảo vệ nằm sâu bên trong, tab đường dữ liệu từ nơi sinh mã đến nơi kiểm tra, tab phản ứng lỗi;
- đề xuất cải tiến: mức ưu tiên, thay đổi, phương án khác, cách kiểm chứng và tác động lên các chỉ số;
- `<ip>_fmeda.xlsx`: FMEDA có công thức sống và kết quả ĐẠT/KHÔNG ĐẠT cho từng safety goal và từng cấu hình;
- `<ip>_safety_manual.md`: những việc bên tích hợp phải làm, xác nhận và kiểm tra.

Mỗi safety goal được chấm riêng, goal yếu nhất quyết định kết quả. Lệnh `optimize` tìm tập cơ chế tốn ít phần cứng nhất mà vẫn đạt ASIL và nói rõ đã chứng minh là tối thiểu hay chưa; `sensitivity` chỉ ra giả định nào làm đổi kết quả.

Ví dụ yêu cầu: "Phân tích spec SPI controller này cho ASIL-B, cấu hình safety nào thì đạt?" hoặc "Phân tích safety cho RTL trong rtl/filelist.f mức ASIL-D và đề xuất cải tiến."

Với mỗi safety mechanism, phân tích còn chỉ rõ software inject lỗi trên silicon thế nào để kiểm tra: thanh ghi, alarm mong đợi, cơ chế chống kích hoạt nhầm, trình tự test. Clock monitor và reset monitor được implement ngoài IP khi tích hợp: vẫn tính vào điểm, và mọi kết quả đều ghi chú điều này kèm điểm của riêng IP.

Kết quả dựa trên FIT giả định được ghi nhãn là ước lượng, không dùng để sign-off. Skill không thay thế đánh giá an toàn độc lập.

Try the example / Chạy thử ví dụ:

```sh
python scripts/vlsit_functional_safety_analysis.py all reference/vlsit_example_safety.json --out <folder>
```
