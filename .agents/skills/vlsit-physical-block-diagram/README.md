# vlsit-physical-block-diagram

**EN:** Read the [local glossary](reference/vlsit_glossary.md) for expansions and context. Common terms used here are defined below.

**VI:** Xem [bảng thuật ngữ của skill](reference/vlsit_glossary.md) để hiểu đầy đủ và tránh nhầm ngữ cảnh. Các từ chính được giải thích dưới đây.

| Abbreviation | English full term | Nghĩa trong ngữ cảnh |
|---|---|---|
| SoC | System-on-Chip | Chip gồm nhiều physical block ghép ở TOP. |
| AXI4 / AXI4-Lite | Advanced eXtensible Interface 4 / its Lite variant | Bus chính / bus rút gọn chỉ dùng truy cập CSR. |
| BLKCRM / `<block>CRM` | Block Clock and Reset Manager | Khối quản lý clock và reset của mỗi block, đặt tên theo block. |
| BLKCSR / `<block>CSR` | Block Control and Status Registers | Thanh ghi điều khiển và trạng thái của block, đặt tên theo block. |
| P | Pipeline stage | Tầng pipeline trên lane bus, số tầng cấu hình bằng parameter. |

## Overview

**EN** — Draws the architecture block diagram of one physical block in a multi-physical-block SoC
as a draw.io page built only from the VLSIT library. The page follows the generic block structure:
async boundaries between blocks, AXI4 and AXI4-Lite bridges split into a BUS-clock half and a
block-clock half with P stages, one BLKCRM, BLKCSR, dashed optional parts and a Notes panel, with block-local names `<block>CSR`, `<block>SBUS`, `<block>CFGBUS`, `<block>CRM` (R-014), every part outside the drawn block in gray (R-015), few crossings each with a jump arc, straight short routing, labels that fit and no isolated box (R-016 to R-019). A
checker enforces connectors of at least 40 px, no overlap of texts, shapes and connectors, and
one-way arrows from manager to subordinate.

**VI** — Vẽ block diagram kiến trúc của một physical block trong SoC nhiều physical block thành
trang draw.io, chỉ dùng thư viện VLSIT. Trang theo cấu trúc block chung: ranh giới async giữa các
block, cầu AXI4 và AXI4-Lite chia hai nửa (clock BUS và clock block) có tầng P, một BLKCRM,
BLKCSR, các phần tùy chọn vẽ nét đứt và khung Notes; tên thành phần chung theo block: `<block>CSR`, `<block>SBUS`, `<block>CFGBUS`, `<block>CRM` (R-014), các khối nằm ngoài block vẽ màu xám (R-015), ít đường cắt nhau và chỗ cắt có cung nhảy, đường nối ngắn và thẳng, chữ nằm gọn trong khối, không có khối bị bỏ rời (R-016 đến R-019). Bộ kiểm tra bắt buộc đường nối dài tối thiểu
40 px, chữ/hình/đường nối không chồng lấn, và mũi tên một chiều từ manager đến subordinate.

## Requirement

**EN** — Python 3.8 or later, standard library only, no network access. `render` needs the
draw.io desktop application. The VLSIT library is read from the sibling skill
`vlsit-rtl-hierarchy-diagram`.

**VI** — Python 3.8 trở lên, chỉ dùng thư viện chuẩn, không cần mạng. Lệnh `render` cần draw.io
desktop. Thư viện VLSIT được đọc từ skill `vlsit-rtl-hierarchy-diagram` cùng repo.

## Input Skill

**EN** — A description of the block from the user, optionally an existing draw.io page or
specification to take the components from, and the target: an existing draw.io file or a new one.

**VI** — Mô tả block của user, có thể kèm trang draw.io hoặc spec có sẵn để lấy thành phần, và
nơi ghi: file draw.io có sẵn hoặc file mới.

## Output Skill

**EN** — A new page in the chosen draw.io file (with a time-stamped backup when the file
existed), the spec JSON used to generate it, and a PNG for the visual check.

**VI** — Một trang mới trong file draw.io đã chọn (có backup kèm thời gian nếu file đã tồn tại),
file spec JSON để sinh lại trang, và ảnh PNG để kiểm tra bằng mắt.

## How to use

**EN** — Ask for it in plain words, for example "draw the block diagram of physical block
BLKCPU0" or "add a Secure Block tab to FX1_Diagram_v2.0.drawio"; the assistant picks the skill
from its description. You can also invoke it by name with your tool's skill command. The worked
example is [reference/vlsit_example_secure_block.json](reference/vlsit_example_secure_block.json).

**VI** — Yêu cầu bằng lời thường, ví dụ "vẽ block diagram cho physical block BLKCPU0" hoặc "thêm
tab Secure Block vào FX1_Diagram_v2.0.drawio"; trợ lý tự chọn skill theo mô tả. Cũng có thể gọi
theo tên bằng lệnh skill của công cụ. Ví dụ đầy đủ ở
[reference/vlsit_example_secure_block.json](reference/vlsit_example_secure_block.json).

**EN** — Rules R-005 (bus interfaces) and R-011 (arrow convention) are defaults; a block with a
special need may deviate when you ask, and the deviation is recorded in the Notes panel. A new
drawing rule you state is added to `rule.md` only after you agree.

**VI** — Rule R-005 (interface bus) và R-011 (quy ước mũi tên) là mặc định; block có yêu cầu đặc
biệt có thể khác khi bạn yêu cầu, và điểm khác được ghi vào khung Notes. Rule vẽ mới bạn đưa ra
chỉ được thêm vào `rule.md` sau khi bạn đồng ý.
