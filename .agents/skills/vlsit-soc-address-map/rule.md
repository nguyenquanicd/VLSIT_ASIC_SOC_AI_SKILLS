# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

Terms: System-on-Chip (SoC); Register-Transfer Level (RTL); Advanced eXtensible Interface 4 (AXI4) and its Lite variant (AXI4-Lite); Advanced Peripheral Bus (APB); naturally aligned power-of-two window (NAPOT); decode error response (DECERR). See [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Content | R-003 .. R-010 | 8 |
| Decode | R-011 .. R-016 | 6 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or installed only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST ask the user before overwriting or deleting a file that this skill did not create in the current run, including a spec or workbook of an earlier run.
- Why: the user may have edited the file by hand, and a silent overwrite destroys that work.
- Check: `build`, `init` and `yaml` refuse an existing output without `--force`; manual - `--force` follows a recorded yes from the user.

## Content

### R-003 No invented content
MUST NOT invent a block, BUS, IP, master, window size, address, access right or connection; take each from the block diagram, the block or IP description, the RTL or the designer's answer, record the source in the spec, and mark an inferred value with `assumption: true` and its reasoning.
- Why: an address map is read as a specification, so an invented entry becomes a silent hardware or firmware defect.
- Check: `check` lists every assumption as a WARN line; manual - every spec entry traces to a named source or a designer answer.

### R-004 Ask the designer for gaps
MUST ask the designer for every missing fact the map needs (window size, BUS protocol and decoder IP, which managers share a local BUS, access policy of a master), in one short message per round, instead of guessing.
- Why: only the designer knows the intent behind the block diagram, and one focused round of questions costs less than a wrong map.
- Check: manual - each open fact is either answered in the chat or listed in `open_items` of the spec.

### R-005 Confirm the optional engines
MUST ask the user which spec format (JSON, or YAML that needs PyYAML) and which workbook engine (standard library, or openpyxl) to use before the first `build`, show what `ready` reports, and install a package only after the user agrees.
- Why: both ways are supported, and an optional package is something the user must install and keep working.
- Check: manual - the chat records the user's choice and the `ready` line.

### R-006 Spec reviewed before export
MUST write the spec, pass `check` on it and get the designer's approval of the spec before running `build`.
- Why: the designer reviews the decisions once in a compact text form, and the workbook is then only a rendering of an approved spec.
- Check: `build` refuses a spec that fails `check`; manual - the chat records the designer's approval of the spec.

### R-007 One global map with a window per block
MUST give the SoC one global system address map, give every physical block one contiguous NAPOT window, and use a non-NAPOT window (such as a memory channel of 1.5 GiB) only with a note that states the reason and that it is decoded by range compare.
- Why: one NAPOT window per block keeps every crossbar to a few rules and lets a lower level cut the address by wiring only.
- Check: `check` fails on a non-NAPOT slave window without a note; manual - each physical block owns one window in the spec.

### R-008 No overlap and natural alignment
MUST keep every slave window and every BUS rule free of overlap, and aligned to its own size when that size is a power of two.
- Why: an overlap sends one address to two subordinates, and a misaligned window cannot be decoded by bit compare.
- Check: `check` fails on any overlap, in the global map or inside one BUS, and on a slice rule over a non-NAPOT window.

### R-009 Global map per master view
MUST write the global map sheet with one row per slave component and one column per CPU and master-interface view, each cell giving R, W, X, `-` or a `*` suffix for a conditional right, and propose the rights of a non-CPU master from its application with the reason in the notes (for example, an NPU reaches memory but no peripheral).
- Why: the team reads at a glance which master reaches which component, and a non-CPU master given more reach than its job needs widens the attack and bug surface.
- Check: `check` fails on an access value outside that set or for an unknown master; `verify` compares every access cell with the spec.

### R-010 Designer constraints visible
MUST show every access restriction the designer decided (for example, a CPU that must not reach the secure block) as `-` in the global map and in the `decisions` list of the spec.
- Why: a decision that only lives in the chat is lost at the next revision of the map.
- Check: manual - each decision of the chat appears in `decisions` and in the matching access cells.

## Decode

### R-011 Each decode level cuts the MSBs
MUST write one decode sheet per BUS, from each system BUS down to every local BUS, in which every rule cuts the address MSBs so that the next level, and finally the component, sees its window starting at 0.
- Why: a component that sees only its own offset needs fewer address wires and can be reused at any base address.
- Check: `verify` checks the interface start of every component in the translation sheet; manual - every BUS of the block diagram has a sheet.

### R-012 Full address only with a reason
MUST keep the full address on a rule only when the next BUS or IP needs it (for example, a local BUS shared with managers that issue system addresses, or a link between system BUSes), write that reason in the Note column, and confirm that the crossbar or bridge can be configured that way; when it cannot, ask the designer.
- Why: an unexplained full-address path breaks R-011 silently, and a cut that the IP cannot make is a design gap only the designer can close.
- Check: `check` fails on a keep rule without a note and prints `ASK DESIGNER` for a cut on a protocol or IP marked not configurable.

### R-013 Address cut matches pulp-platform/axi
MUST describe the cut by protocol as pulp-platform/axi allows it: the crossbars (`axi_xbar`, `axi_lite_xbar`) route but never rewrite the address; AXI4 uses `axi_modify_address` at the crossbar master port; AXI4-Lite uses an assignment in the wrapper; APB uses a `paddr` slice; a NAPOT window is cut by keeping ADDR[n-1:0] and a non-NAPOT window by subtracting its base.
- Why: the configuration must be buildable with the chosen bus IP, and a wrong assumption about the crossbar would hide a missing block.
- Check: manual - the "Address cut implementation" line of each BUS sheet matches [reference/vlsit_pulp_axi_notes.md](reference/vlsit_pulp_axi_notes.md).

### R-014 Translation from master to component
MUST write a translation sheet with, for every component, the system address seen by the masters, the input address, method and output address at every BUS on its path, and the address range at the component interface.
- Why: the reader sees in one row how the address changes from the master to the component, which is what firmware and integration need.
- Check: `verify` compares the rows and interface addresses with the spec.

### R-015 Unmatched addresses documented
MUST state on every BUS sheet what an address that matches no rule returns (DECERR from the crossbar error slave, or the error response of the bridge).
- Why: firmware and verification need the error behaviour of every hole in the map.
- Check: manual - the "Unmatched address" line of each BUS sheet is filled.

### R-016 Workbook name
MUST name the workbook `<prefix>_<project>_<name>.xlsx`, with the prefix and project from the spec (default `<prefix>_<project>_Address_Map_All_Views.xlsx`), unless the user gives another name.
- Why: one naming pattern lets the team find every project document by prefix and project.
- Check: `build` derives the default name from `prefix` and `project`; manual - a different name was asked for by the user.
