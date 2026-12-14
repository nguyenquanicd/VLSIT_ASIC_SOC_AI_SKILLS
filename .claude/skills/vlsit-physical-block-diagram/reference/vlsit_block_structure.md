# Generic physical block structure

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-004 to R-011).
The worked example is [vlsit_example_secure_block.json](vlsit_example_secure_block.json),
the DEMO1 Secure Block.

## Architecture philosophy

A System-on-Chip (SoC) such as DEMO1 is built from several physical blocks joined at the
top level. Every block-to-block connection is asynchronous.

- **Bus.** Each block reaches the system BUS (inside the BLKBUS block) through two async
  bridges, AXI4 and AXI4-Lite. A bridge is split into two halves: the half in BLKBUS runs
  on the BUS clock, the half in the block runs on the block clock. Each half has a
  pipeline stage P (depth set by a parameter) between it and its bus.
- **AXI4 direction.** A block that contains a manager (a CPU, a debugger, a DMA) drives
  AXI4 from the block to the BUS. A block without a manager receives AXI4 from the BUS.
- **AXI4-Lite.** Used only for CSR access, from the BUS into the block (to `<block>CSR`).
- **CRM.** Each block has one `<block>CRM`. It is controlled by an upstream CRM over an async
  interface; the root CRM with the PLL sits in the Secure Block. The topology (daisy-chain,
  star or a mix) is not frozen.
- **Optional parts.** `<block>CSR`, Reserved IO and similar parts are drawn dashed when they are
  optional for the block.

Rules R-005 and R-011 are defaults: the user may request a different arrangement for a
block with special needs; record every such deviation in the Notes panel.

## Local names (R-014)

Name the common parts inside a block after its short name `<block>`, with no separator:

| Part | Name | Example (Secure Block, `<block>` = SEC) |
|---|---|---|
| CSR file | `<block>CSR` | SECCSR |
| High-speed or main data bus | `<block>SBUS` | SECSBUS |
| Configuration bus that reaches the CSR | `<block>CFGBUS` | SECCFGBUS |
| Peripheral bus | `<block>PBUS` | SECPBUS |
| Clock and Reset Manager | `<block>CRM` | SECCRM |

Other common parts follow the same pattern. Put `"block": {"name": "<block>", "frame": "<frame id>"}`
in the spec so that `check` verifies the names; parts of peer blocks drawn on the right keep the
names of their own block.

## Colors (R-015)

The block being drawn is white with black lines and text. Everything outside its frame - the
BLKBUS frame and its contents, peer blocks, dashed external references - is gray: fill
`#f5f5f5`, border `#666666`, text `#333333`. Connectors, free texts and the Notes panel stay
black. `generate` applies this from the spec key `block` and draws larger shapes first, so a
filled frame never hides the shapes inside it.

## Page layout

Read left to right, as in the example:

| Column | Content |
|---|---|
| Left | BLKBUS frame: the BUS bar, an interface label above each lane, P, the BUS-side bridge halves |
| Boundary | a vertical dashed "Async interface" line with a label at each end |
| Centre | the physical block frame: block-side bridge halves, P, the block's internal bus, managers above it, subordinates below it, a peripheral bus and peripherals on the right, `<block>CRM` and Reserved IO on the top row |
| Boundary | a second vertical dashed line |
| Right | peer blocks the block talks to directly (mailbox partners, CRM downstream, debug targets), each in its own physical frame, separated by horizontal dashed lines |
| Bottom | the Notes panel: decisions, defaults, deviations, TBD items, the dashed-box legend |

## Spacing that passes the check

- Leave at least 50 px between two shapes joined by a connector; the check fails below 40 px
  (R-009). A P stage is 50 x 50 px, so a lane BUS - P - bridge needs about 120 px from the
  BUS bar to the bridge when an interface label sits above it.
- An interface label sits above its lane, between the BUS bar and the P stage. Estimate its
  width as 0.55 x 18 px per character (AXI4-Lite is about 90 px) and keep that box clear of
  every shape (R-010).
- Give two-line labels 60 px of height and three-line labels 70 px.
- When two arrows join the same pair of shapes (both directions of a mailbox), give each its
  own `at` coordinate, 30 px apart.
- Keep every inner shape at least 30 px inside its frame, and keep the bottom 40 px of a frame
  free for its label.

## Readability (R-016 to R-019)

Adapted from the drawing rules of the IP diagram skills (vlsit-rtl-hierarchy-diagram RHD-052,
RHD-057, RHD-079, RHD-097, RHD-098 and vlsit-asic-ip-microspec R-075):

- Place connected shapes next to each other so that most connectors are straight; route the
  rest around shapes, at most four bends each.
- Avoid crossings; when one is unavoidable, a connector may cross at most two others, and the
  crossing shows a jump arc (`generate` sets it on every connector).
- Keep parallel connectors at least 10 px apart; two lines must never share a track.
- Size each shape to its label at 18 px: a word in capitals takes about 0.68 x 18 px per
  character (CPU_SBUS_0 is about 116 px), so break long labels with `<br>`.
- Connect every solid box; a box without a connector needs a Notes entry.

`check` prints the number of crossings of the page on its RESULT line.

## Arrow direction table

| Connection | Arrow from | Arrow to |
|---|---|---|
| Bus (AXI4, AXI4-Lite, APB) | manager | subordinate |
| Mailbox between two blocks | the side that writes | the side that receives the interrupt |
| Interrupt | source | sink (INTMAP, PLIC, CPU) |
| CRM | upstream CRM | downstream CRM |
| Debug | debugger (SYSDBG) | target |

When both directions exist, draw two arrows.
