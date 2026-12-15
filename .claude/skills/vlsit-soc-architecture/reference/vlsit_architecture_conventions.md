# Architecture conventions

The generic defaults this skill applies when the user gives no rule of their own. A user design rule replaces the matching default (R-003); record it in the pre-analysis report and in the Notes panel of the pages it changes.

## Contents

- Physical block philosophy
- Clock and reset
- Interrupts
- Memory map
- Estimation defaults
- Draw.io pages
- Document and workbook theme

## Physical block philosophy

- A physical block is a unit of physical design with its own clock domain. Every link between two physical blocks is asynchronous.
- A bus link between two blocks is a bridge in two halves (AXI4 or AXI4-Lite), one half in each block, each on the clock of its own block. Pipeline stages (P) on either side are parameters.
- Every block has a `<block>CRM` (Clock and Reset Manager) and a `<block>CSR` (Control and Status Registers) reached by an AXI4-Lite bridge. `<block>CSR` holds the IRQ combiner of the block.
- Names inside a block use the block prefix: `<block>SBUS` (system bus), `<block>PBUS` (peripheral bus), `<block>CRM`, `<block>CSR`.
- Arrows point from the manager to the subordinate. A two-way link is two connectors.
- System bus blocks (kind `bus`) are drawn as bars on the TOP page.

## Clock and reset

- One root CRM receives the crystal oscillator and holds the root PLL. Every other CRM has exactly one parent CRM; the tree has no loop.
- A CRM either has its own PLL ("with PLL") or divides and gates the clock of its parent ("no PLL"); the label says which.
- Every reset leaves a CRM asynchronously; every IP has a reset synchroniser (RSYNC) on each clock it uses.
- Every PLL setting respects the reference, PFD, VCO and output divider ranges of its datasheet (`pll_spec`).
- Every clock has an Fmax and a reason (bandwidth, protocol, PHY ratio, performance target).

## Interrupts

- One interrupt per small peripheral; a peripheral with several events combines them in its own status register.
- Each block reaches each interrupt controller through one slot of at most 16 level lines from its IRQ combiner.
- One sheet per CPU or per interrupt controller in the interrupt map, plus a capacity check against the number of sources.

## Memory map

- Every window is naturally aligned (base a multiple of a power-of-two size) so that each bus level decodes by cutting address MSBs.
- No two windows overlap. The full map and the per-bus decode are built by `vlsit-soc-address-map`.

## Estimation defaults

Use the input or the research first. When neither gives a value, use these defaults, mark each as an assumption with the reason, and add a request for the real value:

| Parameter | Default | Reason |
|---|---|---|
| Utilization | 0.6 | Common starting point for a block-level placement with macros |
| SRAM halo | 0.15 | Macro halo and channel |
| Block overhead | 0.15 | CRM, CSR, bridge halves, routing |
| Channel overhead (die) | 0.08 | Channels between blocks |
| Gate equivalent area, SRAM density | No default | Process dependent: take them from the library, a foundry brief or a research source; until then the check warns |

The Gate Size Collection workbook takes the DC (Design Compiler) `report_area` result in um2: Combinational + Noncombinational area of the IP synthesized alone, without Macro / Black Box area and without Net Interconnect area. Before the DC result exists, the estimate from kGE fills the column with status "Assumption". A workbook that the owners have filled by hand is edited in place, never regenerated (R-018).

## Draw.io pages

- Tab order: Draft Floorplan, TOP, one tab per physical block (in the order of `blocks`), Booting Flow, Clock Reset Network.
- Draft Floorplan is drawn by `vlsit_soc_architecture.py floorplan`; every other page is generated, checked and rendered through `vlsit-physical-block-diagram` with the VLSIT draw.io library, and keeps its spec JSON in `spec/src/`.
- The page checks are those of that skill: connectors of at least 40 px, no overlap, at most 2 crossings per connector, parallel connectors at least 10 px apart, labels that fit, parts outside the block frame gray, an async boundary on every inter-block connector.
- The Draft Floorplan is drawn to scale, states die size, core size and scale, and carries Table 1 (assumptions), Table 2 (gate size, area, shape and reason per block), a legend and notes.

## Floorplan placement

Order of work, from the outside in:

1. Pads first: group the IO by interface, count the pads (signals plus power and ground), give each group an edge. The die is pad limited when an edge is too short.
2. Blocks with their own PHY or analog macro go on the edge of their pads; analog and PLLs sit near the crystal and away from the noisiest logic.
3. Bus blocks are spines or a central region that every client abuts; a client that cannot abut its bus needs a named routing channel.
4. Memory-heavy blocks are rectangles that hold whole macro banks; cores sit next to their cache or tightly coupled memory.
5. Debug, secure and clock-root logic sit near their pads; high-bandwidth pairs (accelerator and memory) are neighbours.
6. Block shapes follow the estimate: aspect ratio about 1:4 or squarer except for spines and channels; record why each block is where it is in `place_reason`.

The picture is a proposal: macro sizes, halos, pad count, density and power grid come from the library, package and physical design, and the notes say which of these are still open.

## Document and workbook theme

| Use | Colour |
|---|---|
| Title row and section rows | Light purple `E4DFEC`, section `CDBFE3` |
| Key cells | Very light purple `F3EFF9` |
| Background | White |
| Text and borders | Black, thin borders |
| Font | Arial |

Markdown reports use plain tables; when a report is exported, use the same three colours. Draw.io pages keep the VLSIT library styles.
