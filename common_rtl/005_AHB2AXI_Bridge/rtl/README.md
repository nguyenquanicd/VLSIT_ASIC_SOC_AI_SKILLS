# RTL Files / Tệp RTL

## English

Synthesizable SystemVerilog for the single supported top, `m_ahb2axi_top`. The controller uses the AHB and AXI boundary modules and five synchronous FIFO instances from `common_rtl/002_SyncFIFO`.

Compile the sources in `filelist.f` with top `m_ahb2axi_top`. The filelist includes the reused FIFO RTL. The [rule-check report](rule_check_report.md) records 0 errors and 2 advisory warnings. [Verilator lint](lint_verilator_final.log) passed with 0 errors and 27 warnings; the warnings are documented in the project README. No testbench is included and functional simulation has not been run.

Rule COM-13 (2026-12-13): `m_ahb2axi_ahb_if.sv` and `m_ahb2axi_ctrl.sv` assign each signal of a process from one `if` / `else if` chain or one `case` / `casez`, and the burst arrays are declared `[15:0]` (TYP-07). A yosys equivalence check proved both modules equivalent to the previous version; Verilator lint gives the same warnings as before.

## Tiếng Việt

SystemVerilog tổng hợp được cho top duy nhất `m_ahb2axi_top`. Controller dùng module giao diện AHB, AXI và năm FIFO đồng bộ từ `common_rtl/002_SyncFIFO`.

Biên dịch các file trong `filelist.f` với top `m_ahb2axi_top`. Filelist có RTL FIFO dùng lại. [Báo cáo rule-check](rule_check_report.md) ghi nhận 0 lỗi và 2 cảnh báo tham khảo. [Log Verilator](lint_verilator_final.log) đạt với 0 lỗi và 27 cảnh báo; README dự án giải thích cảnh báo. Không có testbench; chưa chạy mô phỏng chức năng.

Rule COM-13 (2026-12-13): `m_ahb2axi_ahb_if.sv` và `m_ahb2axi_ctrl.sv` gán mỗi tín hiệu của một process trong một chuỗi `if` / `else if` hoặc một `case` / `casez`, và các mảng burst khai báo `[15:0]` (TYP-07). Kiểm tra tương đương bằng yosys chứng minh hai module tương đương bản trước; lint Verilator cho cùng cảnh báo như trước.
