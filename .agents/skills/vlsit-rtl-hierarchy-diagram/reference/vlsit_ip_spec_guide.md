# IP specification from existing RTL

Follow RHD-106 through RHD-111. Use the sibling [ASIC IP microspec figure guide](../../vlsit-asic-ip-microspec/reference/vlsit_diagrams_and_waveforms.md) and its [drawing rules](../../vlsit-asic-ip-microspec/rule.md) for figure formats and validation. Resolve the sibling in the same platform skill tree as this skill. The specification describes the analyzed implementation and configuration, using the cleaned Register-Transfer Level (RTL) snapshot as the hardware source. Cite matching build or simulation evidence where available.

## Prepare and cite the evidence

1. Allocate a run-owned temporary parent outside the original source trees and record original source hashes or the source revision. Prepare `rtl_nocomment` with the command in the [snapshot runtime guide](vlsit_snapshot_runtime.md). A failed preparation may leave a partial tree. Treat it as invalid and retry in a fresh destination after resolving the error.
2. Use the project file list, ordered sources, macros, include search paths, top and parameter overrides when known. Map external RTL and include directories to cleaned copies as well. Rewrite any simulator or elaborator inputs to use the cleaned copies and prevent fallback to original RTL. Flag missing dependencies, unresolved active branches and unavailable build context.
3. Use the hierarchy script as an inventory aid. It is a text scanner and can report inactive branches or miss constructs. Confirm modules, instance paths and connections in the cleaned RTL or a matching elaboration. For citations use original source-root-relative paths and unchanged line numbers, for example `rtl/m_ctrl.sv:42–55`. Compare original SHA-256 values before disposing of scratch.

## Write `<top>_ip_spec.md`

Keep one document with navigable links to module sections and relative image paths under `figures/`. Draft the text before figure generation so the figure specifications use the same evidence, identifiers and scope. Complete the figure links after validation. Use this order:

1. **Scope and evidence**. Top, source revision or hashes, build configuration, analysis scope, diagram depth, clock assumptions and evidence types. Identify unresolved configurations and black-box modules.
2. **IP function and architecture**. Explain the primary use, data/control flow and functional decomposition. Link the hierarchy overview and the IP block view. List the top ports, parameters, interface endpoints, protocols, widths and timing relationships.
3. **Operations and timing**. Give each operation an ID. Describe prerequisites, acceptance, progression, completion, output and error paths, including reset, latency, sustained throughput, backpressure and concurrency where the design defines them. Distinguish RTL-derived cycle counts from measured performance. Record unknowns with their cause.
4. **Module descriptions**. Follow hierarchy order, top first, and link from each parent to its children. For each module give purpose, source, instance paths and overrides, inputs/outputs, clock/reset behavior, functional groups and their relationships, datapath transformations, state and control priorities, observable timing and errors. Include applicable module block and Finite-State Machine (FSM) figures and cross-reference the operation waveforms. Document a reused module once and record individual instance differences separately.
5. **Software-visible behavior**. When implemented, describe address decoding, register and field layout, access effects, reset values and programming sequence from the RTL. Cite the implementation of each. Note applicability when no software-visible register exists.
6. **Waveform plan and open items**. Include the confirmed plan with evidence, figure and status columns. List missing sources, ambiguous behavior, conditional configurations and validation gaps.

Use `vlsit_rtl_analysis.md` for the supporting inventory, signal groups and diagram mapping. The [analysis template](vlsit_analysis_template.md) defines its required tables. Cross-link the two documents and keep their module, operation and interface identifiers consistent.

## Draw and validate the figures

Treat each figure's source as deliverable data. For block and FSM views keep JSON, editable `.drawio` and rendered `.svg` together under `figures/`. For waveforms keep WaveJSON `.json` and `.svg` together. In the owning Markdown section, follow the relative SVG image link immediately with the matching fenced `json` or `wavedrom` content and identify the editable source in the caption. Apply microspec R-057 and R-073. Inspect the SVG at its intended scale. Report any figure still pending and the exact validation finding.

### Block diagrams

Apply the [microspec block rules](../../vlsit-asic-ip-microspec/reference/drawio/vlsit_diagram_rules.md) and R-018 to R-020, R-027 to R-029, R-075 and R-083. Use the hierarchy skill's frame or nested generator for the overview, validate its library and geometry, and export with the microspec `vlsit_drawio_to_svg.py FILE.drawio --page BLOCK_DIAGRAM --out FILE.svg`. Keep the information tab in the editable file.

Use microspec `vlsit_spec_diagram.py template`, `check VIEW.json`, then `build VIEW.json --out-dir figures` for the IP block view and each module decomposition with two or more blocks. Set a unique `out_name` ending in `.drawio` and keep the matching JSON beside the SVG. Use solid outlines for child instances and dashed `block_type: function` blocks with `(function)` on the second line for own logic. Include at most 10 function blocks per module. Give every shown block a function description and each interface its source, endpoints, direction, purpose and signals. Every functional block in a microspec view needs a genuine labeled data/control connection to a distinct peer. If the RTL cannot support this for a required view, document the affected blocks and leave the view pending until its scope can be resolved. Cite the module section for a leaf with no applicable decomposition.

### FSM diagrams

Apply all twenty [FSM drawing rules](../../vlsit-asic-ip-microspec/reference/drawio/vlsit_fsm_drawing_rulebook.md) and the [FSM workflow](../../vlsit-asic-ip-microspec/reference/drawio/vlsit_fsm_diagram_rules.md). Include explicit and distributed controllers where the RTL supports their interpretation. Record the owning module, clock/reset, state roles, encodings, outputs, reset, guards, precedence, implicit holds and explicit self-transitions. Preserve state identifiers and map short English event labels to exact conditions with source references. Use `vlsit_fsm_diagram.py check FSM.json` and `build FSM.json --out-dir figures`. Inspect the `CONDITION_MAPPING` tab, reconcile all states and transitions against the specification and require zero geometry conflicts. Use unique view identifiers and follow the rulebook's approval and continuation requirements for partitioned views.

### Waveforms

Apply microspec R-017, R-024, R-058 and R-074. Propose a plan with `WF-001`-style IDs, operation, interface or module, success/error/corner scenario, signals, RTL evidence and Figure. Cover all documented operations and relevant success, error, reset, backpressure, back-to-back, boundary and timeout scenarios. Mark unsupported scenarios with the RTL basis. Reuse any already-confirmed plan. Record the confirmation date and mark declined rows `Not required` with the decision date.

For each confirmed waveform, state clock edges, input assumptions, observable outputs and cycle boundaries. Label predictions derived from static RTL as such. If using a Value Change Dump (VCD), confirm its revision and configuration before converting it to WaveJSON and identify the simulated test. Run `vlsit_waveform_svg.py check WAVE.json`, then `render WAVE.json --out WAVE.svg` using the same cell width for both commands. Widen with `config.hscale` or `--cell` if needed. Verify values and edges against the evidence, inspect label fit, and link the waveform from its owning operation or module and from the plan.
