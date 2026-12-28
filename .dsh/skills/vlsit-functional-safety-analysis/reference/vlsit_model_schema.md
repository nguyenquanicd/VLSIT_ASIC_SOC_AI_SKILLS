# Safety model (JSON)

<!-- VLSIT_TOC_START -->
**Contents**

- [Sections](#sections)
- [Coverage, timing and cost of a mechanism](#coverage-timing-and-cost-of-a-mechanism)
- [Fault injection campaigns](#fault-injection-campaigns)
- [Error injection of a mechanism](#error-injection-of-a-mechanism)
- [Mechanisms at integration](#mechanisms-at-integration)
- [Additional fields for an analysis from RTL](#additional-fields-for-an-analysis-from-rtl)
- [Blocks](#blocks)
- [FMEDA rows](#fmeda-rows)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md). A complete model is [vlsit_example_safety.json](vlsit_example_safety.json). `check` reports missing fields and broken references. IDs are unique over the whole file.

## Sections

| Section | Fields |
|---|---|
| `meta` | `schema` (`vlsit-fusa/2`; without it the model counts as old and the checks of the new fields are warnings), `ip`, `version`, `date`, `asil` (A to D), `source_spec`, `selected_config`; optional `development`, `abbreviations` (pairs) |
| `budget` | `pmhf_share` (0 to 1, part of the item target), `lifetime_h`, `area_overhead_limit` (fraction), `gates_per_mem_bit`, `mpfdi_h` (multiple-point fault detection interval); for each optional `<name>_source` |
| `fit_basis` | `logic_permanent_per_mgate`, `memory_permanent_per_mbit`, `flop_transient_per_mflop`, `memory_transient_per_mbit`, each with `value`, `source`, `confidence`; optional `logic_transient_per_mgate` for transients of combinational logic |
| `base_rate` | `method`, `technology`, `mission_profile`, `junction_temp_c`, `confidence_level`, `soft_error_conditions`, `package`, `scaling`; `set_reason` when transients of combinational logic are not counted; optional `die_model`, see [vlsit_evidence_guide.md](vlsit_evidence_guide.md) |
| `assumptions` | `id`, `topic`, `status` (open, confirmed), `text`, `check` (how the integrator confirms it) |
| `malfunctions` | `id`, `function`, `guide_word`, `text`, `effect` |
| `safety_goals` | `id`, `text`, `status` (assumed, given), `asil`, `safe_state`, `ftti_ms`, `malfunctions` |
| `requirements` | `id`, `level` (FSR, TSR, HSR), `text`, `parents`; HSR also `mechanisms` or `blocks`, and `verification`; optional `injection_for` (mechanisms whose error injection it requires) |
| `blocks` | see below |
| `connections` | `from`, `to`, `label` (up to 28 characters), `kind` (data, control, alarm), optional `draw` false to keep a minor connection out of the diagram |
| `mechanisms` | `id`, `name`, `type`, `principle`, `alarm`, `dc_rf`, `dc_latent`, `fdti_ms`, `frti_ms`, `dc_basis`, `confidence`, `effects` (where its hardware is counted), `injection` (see below), optional `argument`, `location`, `aou`, `location_reason` |
| `routes` | `id`, `name`, `path` (block IDs in order), `spans` (`sm`, `from`, `to`), optional `to_stored` or `from_stored` (true when that end is a memory that only holds the code), optional `gaps` (`"A>B": "reason"`) |
| `fmeda` | see below |
| `configs` | `id`, `name`, `mechanisms`, `note`, `extra_reason` (`{"SM-02": "reason"}` for a mechanism that no gate needs); with RTL one entry with `as_built` true |
| `optimize` | optional limits of the search: `must`, `forbid` (mechanism IDs), `margin` (0.25 keeps 25 % of each allowance unused), `min_block_spfm`, `max_latency_cycles` |
| `dfa` | `id`, `class`, `initiator`, `elements`, `coupling`, `measure`, `applies_to` (the redundant mechanisms), `mechanisms` (that control it), `recheck` (why the same initiator does not defeat the measure), `verification`, `result`; or `not_applicable` with the reason. Classes: `clock`, `clock_glitch`, `reset`, `supply`, `test_debug`, `shared_bus`, `configuration`, `short`, `latch_up` |
| `systematic` | `id`, `activity`, `status` (done, open, not_applicable), and `evidence`, `owner` or `reason`; the activities by phase are in [vlsit_asic_implementation_guide.md](vlsit_asic_implementation_guide.md) |
| `ffi` | `id`, `kind` (memory, time, information), `source`, `target`, `interference`, `measure`, `verification`; needed when blocks of different criticality share the element |
| `port_failures` | `port`, `failure`, `goals`, `indication` |
| `responsibilities` | `activity`, `supplier`, `integrator` |
| `fault_reaction` | `collector` (names the alarm block by ID or name; `optimize` never removes its mechanism), `reaction`, `output` |
| `recommendations` | `id`, `priority` (must, should, could), `finding`, `change`, `mechanisms`, `blocks`, `alternative`, `verification`, `status` (proposed, accepted, rejected, done), optional `injection_for` (mechanisms that get an error injection) |
| optional | `decomposition` (`requirement`, `into`, `independence`), `fault_injection` (see below), `open_issues` (`id`, `text`, `owner`, `impact`), `sections` |

`sections` holds the narrative of the safety specification in Markdown, by key: `summary_vi`, `scope`, `assumptions`, `malfunctions`, `safety_goals`, `requirements`, `mechanisms`, `dfa`, `fmeda`, `configs`, `verification`, `open_issues`, `recommendations`, `systematic`. Do not repeat the tables there.

## Coverage, timing and cost of a mechanism

| Field | Meaning |
|---|---|
| `runs` | `continuous`, `periodic`, `startup` or `on_demand`. The last three get no credit against transient faults; a periodic test only with `transient_argument` in the entry of the row |
| `dc_rf`, `dc_rf_transient`, `dc_latent` | coverage of permanent faults, of transient faults (default: `dc_rf`) and of latent faults |
| `dc_method` | `deterministic` (proved for all faults of the mode), `formula` with `dc_formula`, `fault_injection` with a finished campaign, `expert` (at most 99 %) |
| `test_interval_h` | longest time between two runs; not longer than `budget.mpfdi_h` |
| `corrects`, `corrected_report` | true for a mechanism that corrects, and how software sees the corrected error |
| `covers_address` | true when a memory code includes the address |
| `cost` | `source`, `latency_cycles`, optional `power`, `verification`; `gates` only when no block implements the mechanism |
| `preserved` | for a mechanism named in `applies_to` of a `dfa` entry: how synthesis, test insertion and layout keep the redundancy, and how the netlist is checked |
| `requires`, `excludes` | mechanisms that must, or must not, be in the same configuration |

## Fault injection campaigns

`id`, `target`, `fault_model`, `level` (rtl, netlist), `sm`, `population` (size of the fault list), `sample`, `confidence`, `error_margin`, `workload`, `observation` (where a wrong output is seen), `diagnostic` (where the alarm is seen), `window_ms`, `criterion`; after the run `result` with `detected`, `undetected` (dangerous) and `safe`. Stuck-at faults at RTL level need `level_argument`.

## Error injection of a mechanism

`injection` describes how software tests the mechanism in silicon; background in [vlsit_error_injection.md](vlsit_error_injection.md).

| Field | Meaning |
|---|---|
| `status` | `planned`: part of the design that is specified; `implemented`, `partial` or `absent`: state in the RTL; `not_applicable` |
| `reason` | only for `not_applicable`: why, and which test replaces it |
| `scope` | `detector` or `alarm`; `alarm` is always `partial` |
| `control` | register and field that software writes |
| `stimulus` | the injected error and its place |
| `expected` | alarm, status, counter or interrupt |
| `restore` | how the design returns to normal |
| `guard` | what prevents an unintended injection |
| `hardware` | where the injection logic is counted |
| `evidence` | `file:line` list when it exists in the RTL |

`partial` and `absent` need a recommendation with the mechanism in `injection_for`; every other state except `not_applicable` needs a hardware requirement with it.

## Mechanisms at integration

| Field | Meaning |
|---|---|
| `location` | `element` (default) or `integration`: implemented by the integrator, outside the analysed element |
| `aou` | ID of the Assumption of Use with the required coverage, detection time and start-up test |
| `location_reason` | only when a clock or reset monitor is really part of the element, for example in the analysis of a whole SoC |

A mechanism at integration has no block, no `injection` and needs no hardware requirement of the element. With RTL its `rtl_status` is `external`. It is credited like any other mechanism, and all outputs name it and show the result of the element alone.

## Additional fields for an analysis from RTL

| Field | Meaning |
|---|---|
| `meta.source_rtl` | `top`, `inventory`, `parameters`, `files`; its presence switches the RTL checks on |
| block `rtl` | instances of this leaf block: `top.u_a` is the own logic, `top.u_a/**` the instance with everything below |
| block `planned` | true for hardware that a recommendation adds; no `rtl` |
| mechanism `rtl_status` | implemented, partial, absent; external for a mechanism at integration |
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
| `modes_excluded` | reason for each class of failure mode without a row, for example `{"timing": "..."}` |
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
| `mode_class` | `omission`, `commission`, `timing`, `value`; for memories `cell` (up to two wrong bits in a word), `cell_multi`, `address`, `control`, `output` |
| `share` | part of the block failure rate; adds up to 1 for each block and type |
| `share_basis` | `uniform`, `expert`, `cone` (from the RTL scan) or `netlist` |
| `f_safe`, `f_safe_basis`, `f_safe_method` | fraction that cannot violate the goal, why, and `structural`, `usage_time` (transient faults only) or `fault_injection` |
| `goal_view` | optional values for one goal: `{"SG-02": {"f_safe": 0.5, "f_safe_basis": "...", "f_safe_method": "structural", "violation": "multiple"}}` |
| `f_perceived`, `f_perceived_basis` | optional part of the latent faults that the driver or operator notices without a mechanism |
| `violation` | `single`: violates the goal alone; `multiple`: only with a second fault |
| `sm_rf`, `sm_latent` | lists of `{"sm": "SM-01"}`; optional `dc` replaces the catalog value for this row and needs an `argument` when it is higher |
