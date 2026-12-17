# Logic drawing guide

Read the sibling [microspec diagram rules](../../vlsit-asic-ip-microspec/reference/drawio/vlsit_diagram_rules.md) and [figure requirements](../../vlsit-asic-ip-microspec/rule.md). Common conventions apply to logic figures, including library provenance, monochrome styling, 18 pt text, the hidden editing grid, source preservation and readable wiring. Block-specific tab names, interface mnemonics and native tables belong to architecture views. In this skill all logic regions share the LOGIC_DIAGRAM tab and retain full signal names.

## Choose the representation for the circuit

Open the [designer's draw.io reference](vlsit_reference.drawio) to inspect the editable examples. It contains the tabs `REF-1`, `REF-JTAg Base Cell`, `REF-JTAG2AXI-Lite Bridge`, `REF-Mixed` and `REF-Reset Filter`. Use the relevant tab as a reference for symbol choice and wire routing. Apply the skill's one-tab rule to the diagram being delivered.

| Reference pattern | What to retain when drawing a new idea |
|---|---|
| Dynamic clock selection | Use parallel rows for equivalent clock branches. Keep the mutual exclusion and return paths visible. Show edge and polarity from the design, and record which clock drives each stage. |
| Reset filter | Arrange delay taps in order. Show the sampled inputs of the reduction logic, the set and reset polarities, and the reset synchronizer as a distinct function. A repeated segment may use an abstraction labeled with tap count and mapping. |
| Clock and reset controller | Combine labeled divider and clock-gating blocks with a mux symbol where the selection mapping matters. Label the selected clock consistently at each use, including the reset synchronizer. |
| Cross-domain register paths | Use neighboring regions for source and destination domains. Preserve launch, capture and synchronizer boundaries. Treat timing constraints shown in the reference as annotations and apply them only if the user's design supplies those constraints. |
| Boundary scan base cell | Put selection next to each storage element and distinguish capture, shift, update and hold. Show feedback explicitly if space allows. Otherwise use local named nets so the old value can still be traced to the relevant mux input. |
| Identification data register in `REF-1` | Label selector values, update and shift conditions, default behavior, and bus fields when specified. For a small model with same-tab net stubs, see the [two-cluster JSON example](vlsit_mux_register_example.json). |

Preserve only details supported by the request. A reference drawing can illustrate a pattern while the current design selects a different edge, tap count or implementation. Record unresolved clock or reset interactions and any choice that changes observable behavior.

## Layout and ports

Use the primary left-to-right path and put select, enable, clock and reset on available perpendicular approaches. Keep signal order and orientation consistent for repeated lanes. Place related storage and mux feedback close, then route return paths in open space. Show fanout via a common stem or matching named stubs. Use a jump for independent crossings that cannot be removed. Keep wide buses as one labeled path unless the function requires bit-level detail.

Split only when the unsplit layout becomes difficult to follow. Good boundaries include input decode versus datapath, independently repeated lanes, storage versus output formatting, or distinct clock domains. Avoid cutting through a tight local feedback loop. Place each output stub near the cluster boundary and show an input stub with exactly the same net name at each consumer cluster. Check the source and consumers against the model.

## Preview and document

Open the editable file and inspect at normal reading scale. Check connector docking at shapes with sloped or curved borders, related wire grouping, fanout, labels and clipped content. Adjust the JSON and rebuild into a fresh path. For a microspec export, render the LOGIC_DIAGRAM page to SVG with draw.io so that grouped library symbols and line jumps are rendered as drawn. Keep the companion draw.io and JSON next to the SVG, link the SVG in the owning Markdown section, and place its matching fenced JSON immediately after the image under microspec rules R-057 and R-073.
