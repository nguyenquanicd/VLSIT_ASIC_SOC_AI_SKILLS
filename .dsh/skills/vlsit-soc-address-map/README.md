# vlsit-soc-address-map

**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| SoC | System-on-Chip | Chip gồm nhiều physical block ghép ở TOP. |
| NAPOT | Naturally aligned power-of-two window | Cửa sổ kích thước 2^n, base chia hết cho kích thước; cắt địa chỉ chỉ bằng dây. |
| MSB | Most significant bit | Bit cao của địa chỉ, bị cắt khi đi qua mỗi tầng giải mã BUS. |
| AXI4 / AXI4-Lite / APB | Advanced eXtensible Interface 4 / Lite variant / Advanced Peripheral Bus | Các giao thức BUS mà skill biết cách cắt địa chỉ. |
| DECERR | Decode error response | Phản hồi lỗi khi địa chỉ không khớp rule nào. |

## Overview

**EN** — Builds the address map of a multi-physical-block SoC. From the general block diagram,
the block and IP descriptions and optional RTL, the assistant infers a spec (JSON, or YAML), asks
the designer for missing facts, has the spec reviewed, then exports one Excel workbook: a global
map with one row per slave and one column per CPU or master view (R/W/X), a BUS tree, one decode
sheet per BUS from the system BUSes down to every local BUS, and a translation sheet that shows the
address at master, BUS 1, BUS 2 and the component. Each decode level cuts the address MSBs, so a
component sees its window from 0; a rule that keeps the full address must say why, and a cut the
BUS IP cannot make is sent back to the designer. The cut follows pulp-platform/axi
(`axi_modify_address`, wrapper assignment, `paddr` slice).

**VI** — Xây dựng address map cho SoC nhiều physical block. Từ block diagram tổng quát, mô tả
block, IP và RTL (nếu có), trợ lý suy ra spec (JSON hoặc YAML), hỏi designer phần còn thiếu, cho
designer duyệt spec, rồi xuất một workbook Excel: sheet map toàn hệ thống (mỗi hàng một slave, mỗi
cột một CPU hoặc master view với quyền R/W/X), sheet cây BUS, mỗi BUS một sheet giải mã từ system
BUS xuống từng local BUS, và sheet chuyển đổi địa chỉ master → BUS 1 → BUS 2 → component. Mỗi tầng
giải mã cắt MSB nên component thấy cửa sổ từ 0; rule nào giữ full address phải ghi lý do, và chỗ
cắt mà IP BUS không cấu hình được thì hỏi lại designer. Cách cắt theo pulp-platform/axi
(`axi_modify_address`, gán trong wrapper, cắt `paddr`).

## Requirement

**EN** — Python 3.8 or later, standard library only, no network access. Optional, only when you
choose them: PyYAML to read a YAML spec, openpyxl as the workbook engine. The assistant runs
`ready` and asks you which spec format and which engine to use.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn, không cần mạng. Tùy chọn khi bạn chọn:
PyYAML để đọc spec YAML, openpyxl làm engine ghi Excel. Trợ lý chạy `ready` rồi hỏi bạn chọn định
dạng spec và engine.

## Input Skill

**EN** — The general block diagram, block and IP descriptions, optional RTL and an earlier
address map, and your answers to the questions the assistant asks.

**VI** — Block diagram tổng quát, mô tả block và IP, RTL (nếu có), address map cũ (nếu có), và câu
trả lời của bạn cho các câu hỏi trợ lý đặt ra.

## Output Skill

**EN** — The spec `<project>_address_map_spec.json` (or `.yaml`) and the workbook
`<prefix>_<project>_Address_Map_All_Views.xlsx`, checked with `check` and `verify`.

**VI** — File spec `<project>_address_map_spec.json` (hoặc `.yaml`) và workbook
`<prefix>_<project>_Address_Map_All_Views.xlsx`, đã kiểm tra bằng `check` và `verify`.

## How to use

**EN** — Ask in plain words, for example "build the address map of DEMO1 from DEMO1_Diagram.drawio"
or "add BUS decode sheets to the address map"; the assistant picks the skill from its description.
You can also invoke it by name with your tool's skill command. The worked example, fully synthetic, is
[reference/vlsit_example_demo_spec.json](reference/vlsit_example_demo_spec.json).

**VI** — Yêu cầu bằng lời thường, ví dụ "làm address map cho DEMO1 từ DEMO1_Diagram.drawio" hoặc
"thêm sheet giải mã BUS vào address map"; trợ lý tự chọn skill theo mô tả. Cũng có thể gọi theo
tên bằng lệnh skill của công cụ. Ví dụ đầy đủ, hoàn toàn giả lập, ở
[reference/vlsit_example_demo_spec.json](reference/vlsit_example_demo_spec.json).
