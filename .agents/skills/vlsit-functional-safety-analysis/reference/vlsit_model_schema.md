# Safety model (JSON)

Guidance only; the mandatory requirements are in [rule.md](../rule.md). A complete model is [vlsit_example_safety.json](vlsit_example_safety.json). `check` reports missing fields and broken references. IDs are unique over the whole file.

## Sections

| Section | Fields |
|---|---|
| `meta` | `ip`, `version`, `date`, `asil` (A to D), `source_spec`, `selected_config`; optional `development`, `abbreviations` (pairs) |
| `budget` | `pmhf_share` (0 to 1, part of the item target), `lifetime_h`, `area_overhead_limit` (fraction), `gates_per_mem_bit`; for each optional `<name>_source` |
| `fit_basis` | `logic_permanent_per_mgate`, `memory_permanent_per_mbit`, `flop_transient_per_mflop`, `memory_transient_per_mbit`, each with `value`, `source`, `confidence` |
| `assumptions` | `id`, `topic`, `status` (open, confirmed), `text` |
| `malfunctions` | `id`, `function`, `guide_word`, `text`, `effect` |
| `safety_goals` | `id`, `text`, `status` (assumed, given), `asil`, `safe_state`, `ftti_ms`, `malfunctions` |
| `requirements` | `id`, `level` (FSR, TSR, HSR), `text`, `parents`; HSR also `mechanisms` or `blocks`, and `verification` |
| `blocks` | see below |
| `connections` | `from`, `to`, `label` (up to 28 characters), `kind` (data, control, alarm), optional `draw` false to keep a minor connection out of the diagram |
| `mechanisms` | `id`, `name`, `type`, `principle`, `alarm`, `dc_rf`, `dc_latent`, `fdti_ms`, `frti_ms`, `dc_basis`, `confidence`, `effects` (where its hardware is counted), optional `argument` |
| `routes` | `id`, `name`, `path` (block IDs in order), `spans` (`sm`, `from`, `to`), optional `to_stored` or `from_stored` (true when that end is a memory that only holds the code), optional `gaps` (`"A>B": "reason"`) |
| `fmeda` | see below |
| `configs` | `id`, `name`, `mechanisms`, `note`; with RTL one entry with `as_built` true |
| `dfa` | `id`, `initiator`, `elements`, `coupling`, `measure`, `residual` |
| `fault_reaction` | `collector`, `reaction`, `output` |
| `recommendations` | `id`, `priority` (must, should, could), `finding`, `change`, `mechanisms`, `blocks`, `alternative`, `verification`, `status` (proposed, accepted, rejected, done) |
| optional | `decomposition` (`requirement`, `into`, `independence`), `fault_injection` (`id`, `target`, `fault_model`, `sm`, `criterion`), `open_issues` (`id`, `text`, `owner`, `impact`), `sections` |

`sections` holds the narrative of the safety specification in Markdown, by key: `summary_vi`, `scope`, `assumptions`, `malfunctions`, `safety_goals`, `requirements`, `mechanisms`, `dfa`, `fmeda`, `configs`, `verification`, `open_issues`, `recommendations`. Do not repeat the tables there.

## Additional fields for an analysis from RTL

| Field | Meaning |
|---|---|
| `meta.source_rtl` | `top`, `inventory`, `parameters`, `files`; its presence switches the RTL checks on |
| block `rtl` | instances of this leaf block: `top.u_a` is the own logic, `top.u_a/**` the instance with everything below |
| block `planned` | true for hardware that a recommendation adds; no `rtl` |
| mechanism `rtl_status` | implemented, partial, absent |
| mechanism `rtl_evidence` | list of `file:line` for generation, check and alarm |
| mechanism `rtl_note` | what is missing when the state is partial |
| `rtl_candidates`, `rtl_findings` | one answer for each ID of the inventory: an ID of this model (`SM-`, `REC-`, `DFI-`, `OI-`, `AOU-`) or a reason |

## Blocks

| Field | Meaning |
|---|---|
| `id`, `name`, `function` | `name` is the instance name in the diagram; keep it under 34 characters |
| `parent` | ID of the enclosing block, or null at the top; any depth |
| `kind` | `external` for a neighbour outside the analysed design |
| `gates`, `flops`, `mem_bits` | leaf blocks only; `gates` includes the flops, without memory cells |
| `size_basis`, `size_confidence` | where the size comes from |
| `sm` | the mechanism this block implements; the block exists only in configurations with it |
| `safety_related`, `not_related_reason` | set to false only with a reason |
| `col`, `row` | optional position in the diagram, when the automatic layout is unclear |

Connect leaf blocks, not parents. The parent tabs derive their wires from the leaves.

## FMEDA rows

| Field | Meaning |
|---|---|
| `id`, `block`, `subpart` | `block` is a leaf |
| `type` | permanent or transient |
| `mode`, `local_effect`, `goal_effect`, `goals` | |
| `share` | part of the block failure rate; adds up to 1 for each block and type |
| `f_safe`, `f_safe_basis` | fraction that cannot violate the goal, and why |
| `violation` | `single`: violates the goal alone; `multiple`: only with a second fault |
| `sm_rf`, `sm_latent` | lists of `{"sm": "SM-01"}`; optional `dc` replaces the catalog value for this row and needs an `argument` when it is higher |
