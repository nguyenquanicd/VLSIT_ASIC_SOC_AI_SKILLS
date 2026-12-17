---
name: vlsit-idea-logic-diagram
description: Turn a hardware idea, behavior description, sketch or draw.io sample into an editable logic diagram. Choose suitable logic symbols, arrange large circuits in same-tab clusters, and show shared nets by identical names. Use when asked to draw combinational or sequential logic from a concept.
compatibility: Python 3.8+ standard library on Windows, Linux and macOS. Bundled VLSIT symbol library. draw.io desktop is optional for preview or export. Offline.
---

# Draw a logic diagram from an idea

Reply in the language the user uses. [rule.md](rule.md) overrides this file, and this file overrides the reference files.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Turn the idea into a logic model (rules: R-001, R-002)
- [ ] 3. Choose symbols and arrange the drawing (rules: R-002 to R-005)
- [ ] 4. Build the editable file (rules: R-006, R-007)
- [ ] 5. Verify by rule ID (rules: R-001 to R-007)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely.

### 2. Turn the idea into a logic model

Identify the external inputs and outputs, operations, feedback, clock domains, sample edges and reset behavior relevant to the request. Read [the drawing guide](reference/vlsit_drawing_guide.md) for patterns from the supplied samples and the applicable microspec drawing rules. Ask about ambiguity that changes behavior. Use labeled abstractions for unresolved implementation details and record design assumptions (R-001, R-002).

### 3. Choose symbols and arrange the drawing

Open the [designer's draw.io reference](reference/vlsit_reference.drawio) and choose the tab closest to the circuit. Use [the JSON schema and symbol catalog](reference/vlsit_logic_schema.md), the [example JSON model](reference/vlsit_mux_register_example.json) and the [bundled draw.io symbol library](assets/VLSIT_DRAWIO_LIB_V1.drawio.xml) from vlsit-asic-ip-microspec. Plan the signal flow before routing. Divide crowded logic into functional or clock-domain regions and use identical named net stubs wherever they improve clarity. Place every region of the delivered circuit in the same tab (R-002 to R-005).

### 4. Build the editable file

Resolve Python using [vlsit_find_python.ps1](scripts/vlsit_find_python.ps1) on Windows or run [vlsit_find_python.sh](scripts/vlsit_find_python.sh) with sh on Linux and macOS. Use the reported interpreter. Run the model checker, then write the draw.io file (R-006, R-007).

~~~text
python scripts/vlsit_idea_logic_diagram.py check MODEL.json
python scripts/vlsit_idea_logic_diagram.py build MODEL.json --out DESIGN.drawio
~~~

Use a new output path. For a microspec figure, export the logic tab to SVG using draw.io and keep the JSON, SVG and editable draw.io together. Follow the embedding guidance in [the drawing guide](reference/vlsit_drawing_guide.md).

Use [vlsit_library_symbols.py](scripts/vlsit_library_symbols.py) to list the local stencil entries or validate the provenance of a generated file.

### 5. Verify by rule ID

Review R-001 to R-007 against the validated model and drawing. Inspect the rendered page when draw.io is available. Trace each critical path from input through logic to output, including polarity, feedback and shared nets. Report the files, assumptions or open behavior, and which checks ran.
