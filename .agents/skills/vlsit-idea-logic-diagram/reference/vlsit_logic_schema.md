# Logic figure JSON

The [worked example](vlsit_mux_register_example.json) demonstrates a two-cluster drawing with a bus shared by name. The builder uses normal draw.io cells and the canonical VLSIT library. Coordinates are in draw.io units. Local placements are measured from the enclosing cluster origin.

| Field | Meaning |
|---|---|
| title | Diagram title. |
| nets | Object keyed by the exact case-sensitive display name, such as selected_data[7:0]. The value can record width, role, source or behavior. Arrows and handoffs use the key as their identity. |
| clusters | Ordered array of regions. Each has a title, box [x,y,width,height] in canvas coordinates, and nodes and wires arrays. Use y >= 48 to leave space for the diagram title. |
| nodes | Each has a unique cluster-local id, a symbol kind, and an at [x,y] position. The size [width,height] overrides a single-cell stencil's dimensions. Multi-cell stencil dimensions come from the library. |
| inputs, outputs | Optional pin maps on nodes. Each maps a pin name to an [x,y] offset from the symbol's top-left corner. Place pins at the visible pin positions. Every declared pin must be used. |
| label | Text for a single-cell symbol. Use a separate note next to a compound symbol. Input, output and cross-cluster terminal labels come from their required net field. |
| wires | Each wire has net, from [node,pin] and to [node,pin]. Both endpoints are local to the cluster. Optional via is an ordered list of elbow coordinates. Optional show_name shows the exact net name on the wire. |
| intentions and open items | Optional top-level metadata in the same JSON for review. Keep behavior, design assumptions and references near the figure model. |

Model external terminals with input and output. A cross-cluster net has one net_out in the producing cluster and one net_in in each consuming cluster. Each terminal has one directional pin and uses the exact nets key. Add local wires to and from symbols. Multiple loads in one cluster use the same source pin and net key. Separate modeled nets need separate physical source pins. To show complex aliasing, bit slicing, or unresolved drivers, use a labeled function block with explicit inputs and outputs.

## Symbol catalog

Indices are zero-based in the [bundled VLSIT library](../assets/VLSIT_DRAWIO_LIB_V1.drawio.xml), copied from vlsit-asic-ip-microspec. The builder copies the complete stencil with provenance and applies only allowed placement and monochrome styles.

| Kind | Entry | Use |
|---|---|---|
| input, output, net_in, net_out, constant, note | 0 | Terminals, shared names, literals and annotations |
| pad | 5 | Physical I/O pad |
| dff, sync2 | 6, 7 | D flip-flop or two-stage pipeline. Use sync2 as a synchronizer only when the clock and intent support it. |
| mux2, mux2_left | 8, 9 | Two-to-one mux facing right or left. The top input is labeled 1 and the lower input 0. |
| or, xor, nor, xnor | 11, 18, 19, 23 | OR, exclusive OR and corresponding inverted-output forms |
| buffer, not | 21, 22 | Buffer and inverter |
| dff_clear, dff_pins, rs_ff | 24, 25, 26 | Detailed storage forms. Check the visible control pins, edge and polarity before selecting. |
| block | 32 | Labeled user function, AND or NAND if no exact stencil, complex mux, arithmetic, compare, clock gate, divider or delay cell |
| decrement, increment, shift_right, shift_left | 35, 36, 37, 38 | Fixed operation shown by the library entry |

For clustered figures, reserve the first 42 units from the region top for its heading and at least 12 units at each frame edge. Choose pin offsets from the visible symbol rather than its text box. The base dff box is 36 by 46 and the mux2 is approximately 25.325 by 106.95. The latter has a sloped select edge. Use waypoints for feedback and jogs when the two pin coordinates differ on both axes.
