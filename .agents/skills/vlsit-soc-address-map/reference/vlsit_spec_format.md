# Spec format

The spec is one JSON object (or the same structure in YAML when the user chose YAML input). Numbers may be integers or strings: `"0x1000_0000"`, `"4096"`, `"64 KiB"`, `"1.5 GiB"` (units B, KiB, MiB, GiB; KB, MB, GB are read as powers of 1024).

## Top level

| Key | Required | Meaning |
|---|---|---|
| `project` | yes | project name, used in sheet titles and the file name |
| `prefix` | no (default `VLSIT`) | file name prefix (R-016) |
| `addr_width` | no (default 32) | system address width in bits |
| `sources` | yes | the documents, drawings and RTL the spec was taken from (R-003) |
| `decisions` | no | designer decisions, one line each with date (R-010); printed under the global map |
| `open_items` | no | questions still open (R-004); printed under the global map |
| `map_note` | no | one line printed under the title of the global map |
| `masters` | yes | list of master views, one column each in the global map |
| `buses` | yes | list of BUSes, system first, then local BUSes |
| `links` | no | rules on a system BUS that send a window to another system BUS |
| `slaves` | yes | list of slave components |

## masters

| Key | Meaning |
|---|---|
| `key` | short unique key used in `access` (for example `C0`, `NPU`) |
| `name` | column title |
| `block` | physical block of the master |
| `bus` | BUS where the master enters |
| `kind` | `CPU` (blue header) or anything else (green header) |

## buses

| Key | Meaning |
|---|---|
| `name` | BUS name, for example `PERIPBUS0` |
| `block` | physical block that holds it |
| `proto` | `AXI4`, `AXI4-Lite`, `APB`, `APB3`, `APB4` or `AHB-Lite`; any other protocol cannot cut and `check` asks the designer |
| `ip` | decoder IP, for example `pulp axi_xbar 7 x 6`; the word `xbar` sets the unmatched line to the crossbar DECERR |
| `width` | data width |
| `managers` | text: what drives this BUS |
| `system` | `true` for a BUS that sees the whole map (root or system BUS) |
| `parent` | BUS that decodes this one; omit for a root |
| `base`, `size` | window of this BUS in the system map (omit for a root: whole map) |
| `method` | how the parent cuts the address to this BUS: `slice`, `sub` or `keep` |
| `note` | reason; required for `keep` (R-012) |
| `cut_configurable` | `false` when the IP cannot cut the address; any cut then gives `ASK DESIGNER` |
| `unmatched` | text for the unmatched-address line, when the default is wrong (R-015) |
| `default_to`, `default_note` | a default rule: every address outside the rules goes to that BUS with the full address |

The input space of a BUS is the system address when every BUS above it keeps the full address, otherwise the offset from the last cut.

## links

`{"bus": "BUSNSBUS", "base": "0x0200_0000", "size": "32 MiB", "target": "BUSSSBUS", "note": "..."}` adds a keep rule on `bus` toward another BUS. A link is not a parent: the target keeps its own `parent` (usually none).

## slaves

| Key | Meaning |
|---|---|
| `name` | component name, one row of the global map |
| `block` | physical block |
| `base`, `size` | window in the system map (the aperture) |
| `real` | used size, text, for example `4 KiB regs` |
| `type` | `MMIO`, `Memory`, `ROM`, `Debug` and so on |
| `access` | `{master key: "RW"}`; missing keys are `-` (R-009) |
| `note` | note; required for a non-NAPOT window (R-007) |
| `assumption`, `source` | mark and reason of an inferred value (R-003) |
| `bus` | BUS the component hangs on; omit to let the script pick the smallest non-system BUS window that contains it |
| `ports` | for a component on several BUSes: `[{"bus": ..., "label": ..., "method": ..., "note": ...}]`; each port is one rule and one translation row |

The rule of a component is `slice` when its window is NAPOT in the input space of its BUS, otherwise `sub`. Give `method` in a port to force it.

## Example

[vlsit_example_demo_spec.json](vlsit_example_demo_spec.json) is a complete, fully synthetic spec (DEMO1, no real chip): two system BUSes (`BUSNSBUS`, `BUSSSBUS`) joined by links, 8 local BUSes with `slice`, `sub` and `keep` cuts, a secure block root with a default rule, a non-NAPOT SYSRAM window, a DDR window with one port on each system BUS, 33 slaves and 5 master views.
