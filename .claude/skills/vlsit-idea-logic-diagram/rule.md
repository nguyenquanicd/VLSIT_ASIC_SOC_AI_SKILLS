# Rules

rule.md overrides SKILL.md, which overrides the reference files. Check each rule by ID before delivery.

### R-001 Preserve design intent
MUST derive behavior from the user's description, equations, sketch, clip or specification, and distinguish stated behavior from assumptions and open items. Ask about uncertainties that change implementation semantics. Show a named functional abstraction where implementation remains undefined. Preserve signal names, bit ranges, active polarity, sample edges, reset priority and clock domains when supplied.

- Why: a presentation choice can otherwise appear to change circuit behavior.
- Check: trace each output, feedback path and clock or reset annotation to the design input or a documented assumption.

### R-002 Select symbols per function
MUST use the bundled byte-identical copy of the VLSIT draw.io library from vlsit-asic-ip-microspec. Choose a symbol according to the operation and necessary depth. Use an explicitly labeled VLSIT function block when the available gate, storage or multiplexer stencil would imply the wrong behavior. Show mux selection mapping, register behavior, bus slices and constants where needed to understand the path.

- Why: a compact diagram should still communicate exact selection, wiring and storage semantics.
- Check: compare each symbol and pin with the intended operation. Run the VLSIT provenance validator on the generated page.

### R-003 Keep clusters on one tab
MUST place the circuit on one editable LOGIC_DIAGRAM tab. Keep a small coherent circuit together and use separate, titled, non-overlapping regions on that tab when splitting improves readability. Choose boundaries by function, repeated channel, or clock domain and keep tightly coupled logic and local feedback together where practical.

- Why: readable local paths keep the overall circuit in one view.
- Check: inspect the page count, cluster layout and each feedback path.

### R-004 Match shared nets by name
MUST give each logical net one exact, case-sensitive identifier. For a net shared by clusters, draw local output and input stubs labeled with that identical name. Omit the long inter-cluster wire when the name establishes the connection. Use a second net when a slice, inversion, register or synchronizer changes signal identity. Record each driver and load in the editable figure model. Leave unresolved or multi-driver topology explicitly abstract until its connection semantics are specified.

- Why: the reader can trace a shared signal without crossing multiple clusters or confusing adjacent signals.
- Check: the checker requires one physical driver per modeled net, paired handoff stubs, matching local net names, and a load. Visually trace multi-sink nets and look for unintended name reuse.

### R-005 Keep wiring and labels readable
MUST follow the common microspec conventions for black and white, 18 pt text, hidden grid and VLSIT symbol provenance. Arrange data flow consistently, align comparable paths, route orthogonally with short local paths, and use arrows toward the destination. Distinguish a real fanout from independent wire crossings. Keep wires clear of unrelated symbols and keep labels legible at the intended zoom.

- Why: ambiguity in a wire or label can be mistaken for a circuit change.
- Check: run the geometry checks and inspect a rendered preview when available. Check label fit, pin attachment, jumps, fanout and feedback manually.

### R-006 Preserve editable outputs
MUST deliver the editable draw.io file and its JSON figure source. Preserve supplied files and existing outputs. When incorporating the figure into a microspec, keep the SVG with the draw.io and JSON sources, and place the matching inline JSON directly after the image link.

- Why: reviewers can inspect and revise the circuit and have a reproducible specification figure.
- Check: compare the delivered files and any spec insertion against the source and run a second build against the same path to check overwrite protection.

### R-007 Verify and report
MUST check the model and generated VLSIT provenance, and report which visual and semantic checks were performed. Identify assumptions and the affected part of the circuit. Report any unavailable preview dependency.

- Why: reviewers can distinguish mechanically verified connectivity from design interpretation and visual checks.
- Check: record the checker outcome, preview status and final audit by rule ID.
