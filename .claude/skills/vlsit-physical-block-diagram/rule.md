# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

Terms: System-on-Chip (SoC); Advanced eXtensible Interface 4 (AXI4) and its Lite variant (AXI4-Lite); Clock and Reset Manager (CRM); Control and Status Registers (CSR); pipeline stage (P). `<block>` is the short name of the physical block, as the user gives it (for example SEC for the Secure Block); BLKCRM and BLKCSR stand for the `<block>CRM` and `<block>CSR` of any block. See [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Content | R-003 .. R-007, R-014 | 6 |
| Drawing | R-008 .. R-011, R-015 .. R-019 | 9 |
| Process | R-012 .. R-013 | 2 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or installed only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST ask the user in every run whether the page goes into an existing draw.io file or into a new file, back up an existing file before writing into it, and never replace a page of the same name or an existing file without the user's yes.
- Why: the user may have edited the file by hand, and a silent overwrite destroys that work.
- Check: `generate` refuses an existing page name or output file without `--force` and writes a backup before it changes an existing file; manual - the user's choice of target is recorded in the chat.

## Content

### R-003 No invented content
MUST NOT invent a component, connection, interface direction, size or name; ask the user for what is missing, and name the source document or page of every component taken from existing material.
- Why: an architecture diagram is read as a specification, so an invented box becomes a silent design error.
- Check: manual - every node and edge in the spec JSON traces to the user's words or to a named source.

### R-004 Generic physical block structure
MUST draw the block with the generic structure: the physical block frame, a dashed async boundary between blocks, the BUS-clock half of each async bridge inside BLKBUS and the block-clock half inside the block, a P stage on each side of every bridge, one BLKCRM, the BLKCSR, optional parts such as Reserved IO dashed, and a Notes panel that records decisions and open items.
- Why: every block of the SoC is built and integrated the same way, so the diagrams must show the same skeleton to be comparable.
- Check: `check` warns about missing structure items; manual - compare the page with [reference/vlsit_block_structure.md](reference/vlsit_block_structure.md).

### R-005 Bus interfaces of a block
MUST give the block an AXI4 bridge and an AXI4-Lite bridge to the system BUS, with AXI4-Lite used only for CSR access from the BUS into the block and the AXI4 direction set by whether the block contains a manager, unless the user explicitly requests a different arrangement, which is then recorded in the Notes panel.
- Why: this is the default integration contract of every block, but a block with special needs may deviate on the user's decision.
- Check: manual - the bridges and their directions match this rule, or a deviation the user requested that the Notes panel records.

### R-006 Asynchronous block-to-block connections
MUST route every connection between two physical blocks across a drawn async boundary, with no direct synchronous link between blocks.
- Why: each physical block runs on its own clock, so any crossing without an async interface is a clock-domain-crossing defect.
- Check: `check` reports every inter-block connector that crosses no async boundary line.

### R-007 Undecided CRM topology
MUST draw the BLKCRM chain topology (daisy-chain, star or a mix) only as the user states it, and otherwise mark it as TBD.
- Why: the CRM topology is not frozen, and a drawn choice would be read as a decision.
- Check: manual - the CRM link label or the Notes panel states the topology or TBD.

### R-014 Block-local names
MUST name the common parts inside a physical block after the block: `<block>CSR` for its CSR, `<block>SBUS` for its high-speed or main data bus, `<block>CFGBUS` for its configuration bus that reaches the CSR, `<block>CRM` for its CRM, and the same pattern for any other common part (for example `<block>PBUS` for a peripheral bus), with no separator between `<block>` and the suffix, unless the user explicitly requests other names, which are then recorded in the Notes panel.
- Why: one naming pattern tells at a glance which block a register file, bus or CRM belongs to, across every diagram of the SoC.
- Check: `check` with the spec key `block` (or `--block` and `--block-frame`) reports every CSR, CRM, SBUS, CFGBUS or PBUS name inside the block frame that does not start with `<block>`.

## Drawing

### R-008 Library styles only
MUST build every shape and connector from the VLSIT draw.io library (entry 0 text, entries 1 and 27 connectors, entry 32 rectangles) with black text and lines on white or transparent fills (or the gray of R-015 for parts outside the drawn block), the only allowed non-template element being the dashed "Async interface" boundary line without arrowheads.
- Why: the library is the house standard, and one visual language keeps all diagrams consistent.
- Check: `check` validates the library provenance and the protected style keys of every cell.

### R-009 Visible connectors
MUST give every connector a length of at least 40 px between its two end shapes.
- Why: a shorter connector hides its ends, so the reader cannot tell what it connects or which way it points.
- Check: `check` measures every connector and fails below 40 px.

### R-010 No overlap
MUST NOT let a text overlap a shape, another text or a connector, let a connector pass through a shape that is not its own end or container, let two shapes overlap unless one fully contains the other, or draw a filled shape above a shape it contains.
- Why: an overlapped label, such as an interface name partly hidden under a P block, becomes unreadable.
- Check: `check` reports every overlapping pair, using an estimate of the rendered text size, and every filled shape drawn above a shape inside it; `generate` draws containers first.

### R-011 One-way arrows
MUST draw every arrow in one direction only - bus from manager to subordinate, mailbox from the writing side to the side that receives the interrupt, CRM from the upstream to the downstream CRM, interrupt from source to sink, debug from debugger to target - drawing two separate arrows when both directions exist, unless the user explicitly requests another convention, which is then recorded in the Notes panel.
- Why: a two-headed arrow hides which side starts a transaction, and that is the information the reader needs.
- Check: `check` fails on any two-headed arrow and, with `--spec`, on any connector whose direction differs from the spec JSON.

### R-015 Gray parts outside the block
MUST draw every shape outside the frame of the block being drawn - BLKBUS, peer blocks, external references and everything inside them - gray (fill #f5f5f5, border #666666, text #333333), and every shape inside the block white with black border and text; connectors, free texts and the Notes panel stay black on white, unless the user explicitly requests other colors, which are then recorded in the Notes panel.
- Why: the gray context makes the block under study stand out, so the reader sees at once which parts belong to it.
- Check: `check` with the spec key `block` (or `--block-frame`) reports every shape outside the block frame that is not gray and every shape inside it that is gray; `generate` applies the colors.

### R-016 Few crossings, each with a jump
MUST place shapes and route connectors so that connectors cross as rarely as possible, with no connector crossing more than two other connectors, and draw every crossing that remains with a draw.io line jump (`jumpStyle=arc`) on the connector drawn later, so that no two connectors touch at a crossing; crossings with the dashed async boundary lines do not count.
- Why: a crossing is where the reader loses a line, and a plain crossing looks like an electrical junction.
- Check: `check` counts the crossings of every connector, fails above two and fails on any crossing whose later connector has no jump; `generate` gives every connector `jumpStyle=arc`.

### R-017 Short, straight routing
MUST draw a connector between two shapes that face each other with a free corridor between them as one straight line, give no connector more than four bends, and keep parallel connector segments at least 10 px apart so that no two connectors merge or run along a shared track.
- Why: steps and shared tracks hide which end belongs to which line, while a straight line between facing shapes is read at once.
- Check: `check` fails on a bent connector between facing shapes, on more than four bends and on parallel segments closer than 10 px.

### R-018 Labels fit their shapes
MUST size every shape so that each word of its label fits inside its width and all label lines fit inside its height, keeping the text at 18 px and breaking long labels with `<br>` instead of shrinking the font.
- Why: a label that runs over its border reads as part of the neighbouring shape or line.
- Check: `check` fails on a word wider than its shape (estimated per character) and warns when the lines may be taller than the shape; the PNG of R-012 is the final judge.

### R-019 Every block connected
MUST connect every solid box to at least one other shape through a connector that the source shows, or record in the Notes panel why it stands alone; frames, dashed optional boxes and the Notes panel are exempt.
- Why: an isolated box does not show how the part takes part in the block, and it often hides a forgotten connection.
- Check: `check` warns about every solid box without a connector; manual - each warning has a Notes entry or is fixed.

## Process

### R-012 Checked and seen before done
MUST run `check` until it prints PASS and export and look at a PNG of the page before reporting the diagram as finished.
- Why: the geometry check catches measurable defects, and only the picture shows whether the layout reads well.
- Check: the last `check` output shows PASS, and the PNG was opened in the current run.

### R-013 New user rules
MUST ask the user whether a new drawing rule they state should be added to this rule.md, and change the file only after they agree.
- Why: the rule set is shared by every run, so it changes only on the user's explicit decision.
- Check: manual - every change of rule.md follows a recorded yes from the user.
