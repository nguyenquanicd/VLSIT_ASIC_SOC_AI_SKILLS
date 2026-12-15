# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins. A design rule that the user gives for the SoC at hand overrides the matching skill default, as R-003 states.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-004 | 4 |
| Input and research | R-005 .. R-008 | 4 |
| Documents | R-009 .. R-012 | 4 |
| Drawings | R-013 .. R-017, R-025 .. R-030 | 11 |
| Workbooks | R-018 .. R-024 | 7 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or generated only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST NOT overwrite an existing report, architecture JSON, page spec, draw.io page or workbook without the user's yes and `--force`, keeping a time-stamped backup of every file it replaces.
- Why: the user may have edited the file by hand, and a silent overwrite destroys that work.
- Check: `vlsit_soc_architecture.py` refuses an existing output without `--force` and names the backup; manual - a recorded yes for each `--force`.

### R-003 Let the user's design rules win
MUST apply a design rule that the user states for the SoC in place of the matching default of this skill, and record it in the pre-analysis report (table "User design rules") and in the Notes panel of each page it changes.
- Why: the skill is generic, and the user's team owns the conventions of their own chip.
- Check: manual - each user rule appears in the pre-analysis report and the outputs follow it.

### R-004 Stay generic
MUST NOT put a project name, a process node, a foundry, a vendor IP or a numeric parameter into the outputs unless the input, the research or the user gives it with a source.
- Why: the skill serves any SoC, and a value carried over from another project looks like a requirement.
- Check: manual - every such value in the architecture JSON has a `source`; `check` fails an IP number without one.

## Input and research

### R-005 Classify the input and turn gaps into open items
MUST classify each input as a specification, an intention, an existing specification or a reference specification and turn each gap into an open item of the pre-analysis report with the assumption used meanwhile, never inventing a requirement.
- Why: the architecture must be traceable to what the customer asked, and a hidden assumption becomes a silent requirement.
- Check: manual - the input table of the pre-analysis report lists every input with its kind, and every assumption points to an open item.

### R-006 Research at least 10 commercial SoCs
MUST collect at least 10 commercial SoCs of the same application, from reputable vendors and on sale now, each with a datasheet or product-brief source, in the research report.
- Why: the proposal must start from what the market already ships, not from memory.
- Check: manual - the commercial table holds at least 10 rows, each with a source key that resolves in the source list.

### R-007 Research at least 10 innovation samples
MUST collect at least 10 innovation samples (test chips, conference or journal papers, research prototypes) with a source and the idea taken for this SoC.
- Why: the brainstorm needs ideas beyond the current products.
- Check: manual - the innovation table holds at least 10 rows, each with a source and an "idea taken" entry.

### R-008 Give every number a source
MUST give every number of the architecture (area, gate count, memory size, frequency, bandwidth, PLL setting) a source: an input document, a research entry, a user decision or a stated assumption.
- Why: an unsourced number looks exactly like a confirmed one.
- Check: `vlsit_soc_architecture.py check` - `estimation.source` and the `source` of every IP number; manual for the rest.

## Documents

### R-009 Use the folder layout
MUST write the research report as `research/<SOC>_research_report.md` (sources under `research/sources/`), the pre-analysis report as `spec/<SOC>_pre_analysis_report.md`, the draw.io file and the workbooks in `spec/`, and the architecture JSON, page specs and generators in `spec/src/`, with one research report and one pre-analysis report per SoC.
- Why: the user and later runs find every file in the same place.
- Check: `vlsit_soc_architecture.py init` creates the layout; manual - no output outside it.

### R-010 Open every report with a header and an abbreviation table
MUST start each report with a header table (SoC, document, version, date, author, language, status, input) followed by the abbreviation table, and write each term in full at its first use.
- Why: the reports go to readers outside the architecture team.
- Check: manual - both tables are the first two sections of each report.

### R-011 Put the open items first in the pre-analysis report
MUST place the table of open items (#, Issue, IP / Block, Section, Proposal, Confirmed, By / date) right after the abbreviations of the pre-analysis report, before the analysis and proposal sections.
- Why: the reader acts on the decisions, and they must not hunt for them in the analysis.
- Check: manual - the open-items table is the first section after the abbreviations.

### R-012 Stop at three approval gates
MUST stop for the user's approval after the research report, after the pre-analysis report with the architecture JSON, and after the Draft Floorplan with the TOP page, building no later output before the gate is passed.
- Why: each later output is derived from the earlier one, and rework multiplies when a wrong base is carried forward.
- Check: manual - the conversation shows the user's yes at each gate.

## Drawings

### R-013 Build the draw.io pages in order with the VLSIT library
MUST build one draw.io file whose tabs are, in order, Draft Floorplan, TOP, one tab per physical block, Booting Flow and Clock Reset Network, and look at each rendered page. Draft Floorplan, Booting Flow and Clock Reset Network are drawn by the `floorplan`, `booting` and `crm` actions; TOP and the block pages are generated, checked to PASS and rendered through `vlsit-physical-block-diagram` with the VLSIT library.
- Why: one file in a fixed order is what reviewers expect, and the shared checker keeps every page readable.
- Check: `vlsit_physical_block_diagram.py check` PASS on TOP and each block page; `vlsit_soc_architecture.py consistency` for the tab order; manual for the rendered look.

### R-014 Keep the physical block structure
MUST draw every block-to-block link as an asynchronous two-half bridge, give every block a `<block>CRM` and a `<block>CSR` with its IRQ combiner, use block-local names and point every arrow from manager to subordinate.
- Why: the physical blocks are closed separately, and the structure must show every clock-domain crossing.
- Check: `vlsit_physical_block_diagram.py check` (R-006 boundaries, arrow direction); `consistency` for `<block>CRM` and `<block>CSR`.

### R-015 Base the floorplan on a stated estimate
MUST draw the Draft Floorplan to scale from the area estimate, show the method, the parameters and their sources in the assumption table and the Notes panel, and give each block at least the estimated area.
- Why: the floorplan is only a proposal, and the reader must see how much to trust it.
- Check: `vlsit_soc_architecture.py check` (inside the core, no overlap, drawn area against the estimate).

### R-025 Draw the floorplan as a physical picture
MUST show the die outline with its IO ring and pad groups on their edges with pad counts, the blocks in the positions intended on silicon without overlap, rectilinear where needed, the hard macros, memory banks and CPU cores to scale inside their blocks, the bus spines and routing channels, the async bridge halves on the edges that face a bus, a legend, the assumption and area tables and the reason for each block position, never as a list of equal boxes.
- Why: reviewers judge pad limits, macro room, wiring between blocks and pin positions from the picture; a box list hides all of them.
- Check: `vlsit_soc_architecture.py check` (pads fit their edge, pads on a touched edge, blocks abut their bus, macros and memories fit); manual for the rendered look and `place_reason`.

### R-016 Draw the clock and reset network from one root
MUST draw one root CRM fed by the oscillator, a parent for every other CRM without a loop, label each CRM "with PLL" or "no PLL", and state that each IP has a reset synchroniser per clock.
- Why: the CRM tree sets the boot order and the reset release of the whole chip.
- Check: `vlsit_soc_architecture.py check` (one root, no loop); manual for the labels and the Notes.

### R-017 Keep PLL ratios legal
MUST set every PLL so that its reference, PFD, VCO and output divider lie inside the ranges of its datasheet.
- Why: an illegal ratio cannot lock, and the error surfaces only in silicon.
- Check: `vlsit_soc_architecture.py check` against `pll_spec`.

### R-026 Draw the boot flow as time columns and actor lanes
MUST draw the Booting Flow with time columns left to right, one lane per actor with its title box, one box per step in the lane of the actor that runs it, an arrow from the step that triggers to the step that starts, and a dashed bar for every time span in which an actor is held in reset.
- Why: the reader must see who runs first, what runs in parallel and who releases whom.
- Check: `vlsit_soc_architecture.py booting` (known actor and time, one step per lane and time, no arrow back in time, no step under a bar); manual for the picture.

### R-027 State the handshake and failure action of every boot step
MUST give every boot step a trigger, its actions, its result, the handshake to the next step and the action on failure, in the step table under the picture, writing TBD for what is open.
- Why: boot defects hide in the hand-over between two owners and in the failure path.
- Check: `vlsit_soc_architecture.py booting` warns for every missing item; manual.

### R-028 Compare the boot chain with researched SoCs
MUST add a table that compares the proposed boot chain with chains of researched SoCs (who runs first, chain, keys, anti-rollback, debug protection, what is taken), each row with its source.
- Why: the choice of the boot order and of the root of trust needs evidence.
- Check: `vlsit_soc_architecture.py booting` (a row without a source is an error); manual.

### R-029 Draw every CRM at its place on the floorplan
MUST draw the Clock Reset Network on the floorplan outline with every CRM inside its block, each PLL beside its CRM, the oscillator, and one arrow from each parent CRM to each child, with no arrow crossing a CRM or PLL box.
- Why: clock and reset wires follow the placement, and a tree drawn without it hides long links and missing channels.
- Check: `vlsit_soc_architecture.py crm` (a link without a route is reported); manual for the picture.

### R-030 Show the reset scheme and the CRM table
MUST add to the Clock Reset Network the inside of one block (asynchronous resets from its CRM to every IP and bridge half, one reset synchroniser per clock), a table of every CRM with block, PLL, parent and clocks, and notes on the link signals and the release sequence.
- Why: the tree alone does not tell a block owner what to build.
- Check: manual, against the architecture JSON.

## Workbooks

### R-018 Build the memory map through vlsit-soc-address-map
MUST build the full memory map with `vlsit-soc-address-map`, with naturally aligned windows that do not overlap.
- Why: that skill owns the per-bus decode, and a second generator would drift from it.
- Check: `vlsit_soc_architecture.py check` for alignment and overlap; `consistency` for every window base.

### R-019 Collect gate size as DC area
MUST lay out the gate size workbook with the std-cell area per instance in um2 from DC `report_area` (Combinational + Noncombinational), and edit a workbook that owners have filled by hand in place instead of regenerating it.
- Why: the DC number is what the block owners can deliver, and a regeneration erases their entries.
- Check: `vlsit_soc_architecture.py gatesize` refuses an existing file without `--force`; manual - a filled workbook is edited in place.

### R-020 Map interrupts per controller
MUST give the interrupt map one sheet per CPU or per interrupt controller, one interrupt per small peripheral, at most 16 lines per block per controller, and a capacity check.
- Why: the interrupt map is the contract between hardware and software, and an overflowing controller is found too late otherwise.
- Check: `vlsit_soc_architecture.py check` and `intmap` (Capacity_Check sheet).

### R-021 Build the clock and reset workbook through vlsit-soc-clock-reset-info
MUST build the clock and reset workbook with `vlsit-soc-clock-reset-info` and, where the input lacks data, fill it with a reasoned assumption marked as such and listed in its Summary.
- Why: the CRM designer needs a complete first version, and a marked assumption is better than an empty cell.
- Check: that skill's checker passes; `consistency` for every clock of the architecture JSON.

### R-022 Start every workbook with a Summary sheet
MUST make "Summary" the first sheet of every workbook, with three sections: the input conditions, the analysis and assumptions, and the information requested from the user.
- Why: a reader opening any workbook must see at once what it rests on and what is still missing.
- Check: `vlsit_soc_architecture.py consistency`.

### R-023 Use the light purple, white and black theme
MUST style the workbooks and exported documents in light purple, white and black (Arial, thin black borders), while draw.io pages keep the VLSIT library styles.
- Why: the user chose one theme for every document of this skill.
- Check: manual - open each workbook; `vlsit_xlsx.py` holds the theme.

### R-024 Pass the cross-file consistency check
MUST run `consistency` on the architecture JSON, the draw.io file and the workbooks, and fix every error before reporting.
- Why: the files are read separately, and a mismatch between them misleads one of the teams.
- Check: `vlsit_soc_architecture.py consistency` prints `RESULT: PASS`.
