# Architecture JSON schema

`spec/src/<SOC>_arch.json` is the single source of the architecture. Every draw.io page spec and every workbook of this skill is generated from it, and `consistency` checks the outputs against it. Start from [vlsit_example_arch.json](vlsit_example_arch.json) (generic DEMO1; every value there is illustrative).

## Contents

- Top level
- Technology, die and estimation
- Clock sources
- Blocks
- Interrupt controllers
- Boot
- Workbooks
- Drawing and notes
- Rules the `check` action applies

## Top level

| Key | Type | Meaning |
|---|---|---|
| `soc` | string | SoC name; letters, digits, `_` and `-` |
| `version`, `date`, `author`, `status` | string | Shown in every Summary sheet |
| `application` | string | One line; used in the reports |
| `sources` | list | `{key, doc, what}`: the source keys used in `source` fields |

## Technology, die and estimation

| Key | Meaning |
|---|---|
| `technology.node`, `technology.source` | Process node only when the input gives it; otherwise "TBD" |
| `die.core_w_mm`, `die.core_h_mm` | Core size; when absent it is computed from the block areas, `channel_overhead` (default 0.08) and `aspect` |
| `die.io_ring_mm`, `die.pad_pitch_um` | IO ring width (default 0.3) and pad pitch (default 60); shown as default assumptions until given |
| `die.channels[]` | `{name, rect}`: routing channel, `rect` in core mm, overlapping no block |
| `pads[]` | `{edge, label, count, block, at_mm}`: IO group on die edge `N`, `S`, `E` or `W`; length = count x pad pitch; centred on the part of `block` that touches the edge unless `at_mm` gives its start |
| `estimation.ge_area_um2` | Area of one gate equivalent (NAND2 X1) in um2 |
| `estimation.util` | Placement utilization (default 0.6) |
| `estimation.sram_mm2_per_mbit` | SRAM macro density including periphery |
| `estimation.sram_halo` | SRAM halo and channel ratio (default 0.15) |
| `estimation.block_overhead` | CRM, CSR, bridge halves and routing ratio (default 0.15) |
| `estimation.source` | Required: where the parameters come from |

Area of one block instance = (std-cell + SRAM + hard macro) x (1 + block_overhead), where std-cell = sum(qty x area_um2, or qty x kGE x 1000 x ge_area_um2) / util, and SRAM = sum(qty x sram_kb) x 8 / 1024 x sram_mm2_per_mbit x (1 + sram_halo).

## Clock sources

| Key | Meaning |
|---|---|
| `oscillator` | `{name, mhz, source}`; feeds the root CRM |
| `pll_spec` | `{ref_min, ref_max, pfd_min, pfd_max, vco_min, vco_max, odiv[], source}` from the PLL datasheet |
| `plls[]` | `{name, block, ndiv, mdiv, odiv, out_mhz, purpose}`; out = osc / ndiv x mdiv / odiv |

## Blocks

`blocks[]`, one entry per physical block:

| Key | Meaning |
|---|---|
| `name` | Short name, for example `CPU`; local names use it as prefix (`CPUCRM`, `CPUCSR`, `CPUSBUS`) |
| `label` | Shown name; default `BLK<name>` |
| `full` | Full name |
| `kind` | `bus` for a system bus block (drawn as a bar on the TOP page); any other word otherwise |
| `instances` | Number of copies on the die (default 1) |
| `summary` | One line shown on the floorplan |
| `page` | draw.io page name; default `<name> Block` |
| `place` | `[x0, y0, x1, y1]` in mm on the core; when no block has one the core is cut by estimated area, a first cut to be replaced; otherwise the rest are shelf-packed |
| `place_extra[]` | More rectangles of the same form, for an L-shaped or other rectilinear block |
| `place_reason` | Why the block sits there; shown in the area table of the floorplan |
| `regions[]` | `{name, kind, rect}` inside the block, `kind` `macro`, `memory`, `core`, `logic` or `hub`; when absent, regions are derived from `macro_mm2`, `sram_kb` and CPU-core IPs; `[]` draws none |
| `color` | Fill colour of the block; default by `kind`: `cpu`, `accel`, `secure`, `bus`, `dram`, `mem`, `peri`, `media`, `analog` |
| `notes[]` | Extra lines for the Notes panel of the block page |
| `crm` | `{parent, pll, clocks[]}`; `parent` is the upstream block (`null` for the one root), `pll` a name from `plls` or `null`; `clocks[]` is `{name, mhz, reason, source}` |
| `ports[]` | `{bus, role, protocol, width}`; `bus` is a block of kind `bus`; `role` `M` when this block is the manager, `S` when it is the subordinate |
| `ips[]` | `{name, category, qty, kge or area_um2, sram_kb, sram_config, macro_mm2, macro_wh, role, optional, status, source, note}`; `role` `M` for an IP that is a manager on the block bus; `optional` draws it dashed |
| `irq[]` | `{name, lines, to[], type, polarity, desc, source}`; `to` lists interrupt controllers |
| `windows[]` | `{name, base, size}`; base as hex text (`0x8000_0000`), size as `16M`, `1G`, `64K` or a number |

## Interrupt controllers

`irq_controllers[]`: `{name, block, cpu, sources, targets, first_id, max_lines_per_block, note}`. Each block that sends at least one interrupt to a controller gets one slot of `max_lines_per_block` (default 16) level lines from its `<block>CSR` IRQ combiner, in the order of `blocks`. ID = first_id + max_lines_per_block x slot + line.

## Boot

| Key | Meaning |
|---|---|
| `boot.times[]` | `{id, label, duration}`: the time columns; without it every step takes the next column |
| `boot.actors[]` | One lane each: a name, or `{name, detail}` |
| `boot.steps[]` | `{id, no, actor, time, span, title, runs_on, trigger, actions[], result, next_action, handshake, on_failure, next[]}`; `next` items are a step id or `{to, label}` |
| `boot.holds[]` | `{actor, from, to, text}`: dashed bar from time `from` to time `to` |
| `boot.comparison[]` | `{soc, first, chain, keys, rollback, debug, takes, source}` |
| `boot.notes[]` | Extra notes |

## Clock and reset network

| Key | Meaning |
|---|---|
| `blocks[].crm.at` | `[x, y]` in core mm: centre of the CRM box, when not the centre of the block |
| `crm_policy.link_signals[]` | What one parent-to-child link carries |
| `crm_policy.rsync_stages`, `crm_policy.release_wait_cycles` | Synchroniser depth and cycles between clock enable and reset release; TBD when not given |
| `crm_example_block` | Block shown in the reset scheme; default the block with most IPs |
| `crm_notes[]` | Extra notes |
| `blocks[].ips[].clock` | Clock of the IP reset synchroniser; default the first block clock |

## Workbooks

`workbooks.common` and `workbooks.<kind>` for kind `memory_map`, `gate_size`, `interrupt_map`, `clock_reset`:

| Key | Meaning |
|---|---|
| `file` | File name of the workbook in `spec/` (used by `consistency`) |
| `inputs[]` | `{item, detail, source, status, owner}`: Summary section 1 |
| `assumptions[]` | Same keys: Summary section 2 |
| `requests[]` | Same keys: Summary section 3 |

The rows of `common` come first in every workbook, then the rows of the workbook's own kind.

## Drawing and notes

`floorplan_notes[]`, `top_notes[]`, and `drawing.floorplan_px_per_mm`, `drawing.crm_px_per_mm` to force a scale.

## Rules the `check` action applies

Errors: duplicate block, no `estimation.source`, an IP number without `source`, a CRM parent that is not a block, not exactly one root CRM, a CRM loop, a block or channel outside the core or overlapping another, a region outside its block, pads of an edge longer than the edge, overlapping address windows, an interrupt to an unknown controller, more lines than `max_lines_per_block`, a highest ID above `sources`, a PLL outside `pll_spec`, a `crm.pll` that is not in `plls`, an unknown `crm_example_block`, a boot step with an unknown actor or time, two steps in one lane at one time, a next step earlier in time, a reset bar over a step, a comparison row without a source. Warnings: missing `ge_area_um2` or `sram_mm2_per_mbit`, a clock without `reason`, a drawn area below 90 % of the estimate, no pads, pads of a block that does not touch that edge, a block that does not abut its bus, memories and cores larger than the room left in their block, a window that is not naturally aligned, PLLs without `pll_spec`.
