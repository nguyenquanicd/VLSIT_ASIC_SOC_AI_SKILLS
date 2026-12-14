# Workbook layout

The layout is fixed in `vlsit_clock_reset_generate.py`; change it there, not by hand in a workbook.

## Sheets, in order

| Sheet | Content |
|---|---|
| README | Title, author, date, status, data file, purpose lines, how to read a block sheet, status colours, glossary |
| Summary | Every clock of every block: block, clock, type, source, Fmax, source group, status; totals |
| PLL_Plan | PLL, block, reference, VCO, VCO range, outputs (ODIV and CRM divider), purpose, reason, status |
| one sheet per block | 1 Clocks; 2 Resets; 3 relationship matrix plus explanation rows; 4 interfaces (high-performance blocks); 5 notes |
| Reset_Sequence | Chip-level release order with the handshake to the next step |
| Open_Issues | ID, topic, finding, proposal, blocks, a "Confirmed (OK / Change / Drop)" column and "By / date" for the review |
| Sources | Short key, document or RTL path, what was taken |

## Theme (purple)

| Element | Colour |
|---|---|
| Title font | 4B1A7A |
| Section bar (white bold text) | 4B1A7A |
| Table header (white bold text) | 7E57C2 |
| Key cells (README labels, matrix row heads) | EDE4F7 |
| Borders | 8E7CA8 |

## Status colours

| Status | Fill | Meaning |
|---|---|---|
| Spec | C6EFCE | Stated in an IP specification or SoC document |
| RTL | A9D08E | Read from RTL |
| Decision | BDD7EE | Architecture decision already taken |
| Proposal | FFF2CC | Recommendation of this workbook, needs review |
| TBD | F8CBAD | No source yet |

## Relationship matrix

| Value | Rule | Fill |
|---|---|---|
| `-` | Same clock | D9D9D9 |
| `SAME` | One clock is the `alias` of the other | D9C8EE |
| `SYNC n:m` | Same `group`; n:m = Fmax ratio row : column, limited to denominators up to 16 | E4D9F2 |
| `ASYNC` | Anything else | FCE4D6 |

Clocks of different physical blocks are always asynchronous, so the matrix covers one block only.

## Writers

`--writer openpyxl` and `--writer stdlib` produce the same cells, fills, fonts, merges, widths and frozen panes; the stdlib writer needs no package. `auto` picks openpyxl when it is installed.
