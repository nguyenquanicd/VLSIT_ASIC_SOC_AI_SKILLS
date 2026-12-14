# Data file schema

The workbook is generated from one UTF-8 JSON file. `vlsit_clock_reset_check.py` checks it and `vlsit_clock_reset_generate.py` renders it. A complete example is [vlsit_example_soc.json](vlsit_example_soc.json).

## Top level

| Key | Type | Required | Meaning |
|---|---|---|---|
| `soc` | string | yes | SoC name, shown in the README title |
| `author`, `date`, `status` | string | no | README header |
| `readme` | list of strings | no | Extra README lines (purpose, scope) |
| `glossary` | list of `[term, full term, meaning]` | no | Glossary table in README |
| `pll_intro` | list of strings | no | Lines above the PLL_Plan table |
| `plls` | list of PLL | no | PLL plan |
| `blocks` | list of block | yes | One sheet per block, in this order |
| `reset_sequence` | list of step | no | Reset_Sequence sheet |
| `open_issues` | list of issue | no | Open_Issues sheet |
| `sources` | list of `[key, document, what was taken]` | no | Sources sheet; the keys are used in `evidence` |

## PLL

| Key | Meaning |
|---|---|
| `name`, `block` | PLL name and owning block or CRM |
| `ref_mhz`, `vco_mhz` | Reference and VCO frequency |
| `ref_div`, `pfd_range` | Input divider (default 1) and the allowed `[min, max]` of PFD = ref / ref_div; checked |
| `vco_range` | `[min, max]` from the datasheet; checked |
| `odiv_allowed` | Output divider values allowed by the datasheet; checked |
| `integer_n` | `true` when VCO / PFD must be an integer; checked |
| `outputs` | List of `{name, odiv, crm_div, mhz}`; `mhz` must equal `vco_mhz / odiv / crm_div` (crm_div defaults to 1) |
| `purpose`, `reason`, `status` | Shown in the table |

## Block

| Key | Meaning |
|---|---|
| `sheet` | Sheet name, at most 31 characters, unique |
| `name`, `crm` | Block title and the CRM that serves it |
| `intro` | Lines under the title |
| `high_perf` | `true` makes `interfaces` mandatory |
| `clocks`, `resets`, `relations`, `interfaces`, `notes` | See below |

### Clock

| Key | Meaning |
|---|---|
| `name` | CRM output name, as in the design |
| `consumers` | Every IP clock pin it drives, `IP : pin; IP : pin` |
| `type` | Functional, AON, Interface, Reference, External, ... |
| `source` | Source inside the CRM (PLL output, divider, mux) |
| `fmax` | Number in MHz, or `null` only with status TBD |
| `gating` | Gate, DFS, always-on |
| `desc` | Function and the reason for this Fmax |
| `evidence` | Source keys and sections; may be empty only with status TBD |
| `status` | Spec, RTL, Decision, Proposal, TBD |
| `group` | Source group; clocks of one block with the same group are SYNC at the ratio of their Fmax |
| `alias` | Name of another clock of the block that is the same net (SAME) |
| `pll_output`, `div` | `"PLL/output"` and the CRM divider; Fmax is checked against them |

### Reset

`name`, `consumers`, `polarity` (Low/High), `kind` (assert and de-assert behaviour), `sync_clock` (a clock of the block, or `async`), `sources` (OR-ed reset requests), `order` (release order number), `desc`, `evidence`, `status`.

### Relation (explanation rows under the matrix)

`a`, `b`, `relation`, `mechanism`. The matrix itself is computed; relations explain crossings and may name clocks of other blocks (the check only warns).

### Interface

`name`, `peer`, `protocol`, `clk_this`, `clk_peer`, `crossing`, `required`, `available`, `margin`, `desc`, `evidence`.

## Reset sequence step and open issue

Step: `step`, `block`, `action`, `resets`, `handshake`, `evidence`, `status`.
Issue: `id`, `topic`, `finding`, `proposal`, `blocks`, optional `confirmed`, `by`.
