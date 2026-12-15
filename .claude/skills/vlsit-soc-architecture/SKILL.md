---
name: vlsit-soc-architecture
description: Build the architecture of a multi-physical-block SoC from a spec, an intention or a reference spec - research at least 10 commercial and 10 innovative SoCs, write the pre-analysis report, draw floorplan, TOP, per-block, booting and clock/reset tabs in draw.io, and build memory map, gate size, interrupt map and clock/reset workbooks. Use when the user asks to define, propose or pre-analyse a new SoC architecture.
compatibility: Windows PowerShell 5.1 or POSIX sh on Linux or macOS. Python 3.8 or later (standard library; openpyxl optional). Network access for the research step. draw.io desktop for rendering pages. Needs the sibling skills vlsit-physical-block-diagram, vlsit-soc-address-map and vlsit-soc-clock-reset-info.
---

# SoC architecture

This skill turns a basic input (a specification, an intention, an existing specification or a reference specification) into a first System-on-Chip (SoC) architecture built from physical blocks: a research report, a pre-analysis report, one draw.io file (Draft Floorplan, TOP, one tab per physical block, Booting Flow, Clock Reset Network) and four Excel workbooks (memory map, gate size collection, interrupt map, clock and reset information). It is generic: no project, process or vendor value enters the outputs unless the input, the research or the user gives it. It proposes; it does not sign off a floorplan, write Register-Transfer Level (RTL) code or replace the physical design team.

Reply to the user in the language they use. Write the two Markdown reports in the user's language; write the draw.io pages and the workbooks in English.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`. A design rule that the user gives for the SoC at hand overrides the matching default of this skill (R-003).

Terms used below: Clock and Reset Manager (CRM), Control and Status Registers (CSR), Design Compiler (DC), Phase-Locked Loop (PLL). See [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

All mechanical work goes through `scripts/vlsit_soc_architecture.py` (path relative to this skill folder), run with the Python that step 2 finds:

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" <action> ...
```

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python and check the prerequisites
- [ ] 3. Collect the input and set up the folders (rules: R-005, R-003, R-009, R-002)
- [ ] 4. Research, then gate 1 (rules: R-006, R-007, R-010, R-012)
- [ ] 5. Pre-analysis and architecture data, then gate 2 (rules: R-010, R-011, R-004, R-008)
- [ ] 6. Draft Floorplan (rules: R-013, R-015, R-025)
- [ ] 7. TOP, then gate 3
- [ ] 8. One tab per physical block (rules: R-014)
- [ ] 9. Booting Flow
- [ ] 10. Clock Reset Network (rules: R-016, R-017)
- [ ] 11. Workbooks (rules: R-018, R-019, R-020, R-021, R-022, R-023)
- [ ] 12. Check consistency, verify against the rules, report (rules: R-024)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory, and step 12 checks the result against them by ID.

### 2. Find Python and check the prerequisites

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the full path of a working Python 3.8 or later (`<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. If Python is missing, tell the user and let them choose: install it themselves, or let you run the locator with `-Install` / `--install`; run an installer only after they agree.

Then run `ready`. It lists the three sibling skills and the optional openpyxl package and exits 3 when a skill is missing; stop and tell the user which one.

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" ready
```

The launchers `scripts/vlsit_run.ps1` (Windows) and `scripts/vlsit_run.sh` (Linux, macOS) run the same script without knowing the Python path: `vlsit_run.ps1 --python vlsit_soc_architecture.py -- <action> ...`.

### 3. Collect the input and set up the folders

Read every input the user names. Classify each one as a specification, an intention, an existing specification or a reference specification, and note its gaps (R-005). Record every design rule the user states for this SoC (R-003). Ask only for what blocks the next step, in one short message; any other gap becomes an open item with an assumption.

Ask the user for the SoC name and the project folder, then create the layout (R-009):

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" init <SOC> --out <project folder> --lang <report language> --author "<name>"
```

It creates `research/`, `research/sources/`, `spec/` and `spec/src/`, the two report skeletons and a starter `spec/src/<SOC>_arch.json` copied from the generic example. It refuses existing files unless `--force` is given after the user agreed (R-002).

### 4. Research, then gate 1

Read [reference/vlsit_research_brief.md](reference/vlsit_research_brief.md). Run the research subagents in parallel with the brief, merge the results and check the counts: at least 10 commercial SoCs (same application, reputable vendor, on sale now) and at least 10 innovation samples, each with a source (R-006, R-007). Fill `research/<SOC>_research_report.md`: header, abbreviations, method, both tables, comparison, brainstorm, conclusions, sources (R-010). Say what could not be verified.

Gate 1: show the user the report and stop until they approve it or ask for changes (R-012).

### 5. Pre-analysis and architecture data, then gate 2

Fill `spec/<SOC>_pre_analysis_report.md` from the template: header, abbreviations, the open-items table first, then the input summary, requirements, assumptions, proposal, area estimate and risks (R-010, R-011). Fill `spec/src/<SOC>_arch.json` with the same content, following [reference/vlsit_arch_schema.md](reference/vlsit_arch_schema.md) and the defaults of [reference/vlsit_architecture_conventions.md](reference/vlsit_architecture_conventions.md). Give every number a source (R-004, R-008) and fill `workbooks.*.inputs`, `assumptions` and `requests` for the Summary sheets.

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" check spec/src/<SOC>_arch.json
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" estimate spec/src/<SOC>_arch.json
```

Fix every `ERROR` until `RESULT: PASS`; read every `WARN` and either fix it or record it as an open item. Gate 2: show the report and the check result; stop until the user approves.

### 6. Draft Floorplan

The floorplan is a physical picture, not a box list (R-025). Before drawing, decide the placement in the architecture JSON (keys in [reference/vlsit_arch_schema.md](reference/vlsit_arch_schema.md), how to place in [reference/vlsit_architecture_conventions.md](reference/vlsit_architecture_conventions.md)):

1. `pads`: each IO group with its die edge, pad count and owning block; `die.io_ring_mm` and `die.pad_pitch_um` from the package or library when known.
2. `blocks[].place` (plus `place_extra` for a rectilinear block) and `place_reason`: blocks with pads on their die edge, each block abutting its bus spine, memory near its users.
3. `die.channels`: the routing channels left between blocks. `blocks[].regions` only when the derived macro, memory bank and CPU core regions are not good enough.

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" floorplan spec/src/<SOC>_arch.json --out spec/<SOC>_Architecture.drawio
<python> <pbd> render spec/<SOC>_Architecture.drawio --page "Draft Floorplan" --out <scratch>/floorplan.png
```

`<pbd>` is `vlsit-physical-block-diagram/scripts/vlsit_physical_block_diagram.py` next to this skill folder; here it only renders. The `floorplan` action checks the placement and draws nothing while it has errors; it writes the page as the first tab and keeps the other tabs (`--force` replaces an existing floorplan, keeping a backup). Fix warnings in the JSON or record them as open items. Open the PNG and look at it (R-013, R-015, R-025): every label readable, the picture believable to a physical design engineer.

### 7. TOP, then gate 3

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" spec top spec/src/<SOC>_arch.json --out spec/src/TOP_spec.json
```

Then generate, check and render the page with the page-diagram skill. TOP and the block pages use this loop, in the tab order of R-013:

```powershell
<python> <pbd> generate spec/src/TOP_spec.json --into spec/<SOC>_Architecture.drawio
<python> <pbd> check spec/<SOC>_Architecture.drawio --page "TOP" --spec spec/src/TOP_spec.json
<python> <pbd> render spec/<SOC>_Architecture.drawio --page "TOP" --out <scratch>/top.png
```

When a check fails, change the architecture JSON rather than the page, regenerate the spec and the page with `--force`, and check again until `PASS`. Gate 3: show the floorplan and the TOP page; stop until the user approves.

### 8. One tab per physical block

For each block, in the order of `blocks`:

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" spec block spec/src/<SOC>_arch.json --block <name> --out spec/src/<name>_Block_spec.json
```

The generated spec is a starting point with the generic structure (R-014): BUS side, two-half bridges with pipeline stages, `<block>SBUS`, the IPs, `<block>CSR` with the IRQ combiner, `<block>CRM` and its parent. When the block needs more detail (internal buses, sub-wrappers, direct peer links), edit the spec by hand following the page-diagram skill before generating. Generate, check and render each page.

### 9. Booting Flow

First write `boot` in the architecture JSON from the boot section of the pre-analysis report: time columns, actor lanes, one entry per step with its trigger, actions, result, handshake and failure action, the actors held in reset, and the boot chains of researched SoCs with their sources (R-026, R-027, R-028).

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" booting spec/src/<SOC>_arch.json --out spec/<SOC>_Architecture.drawio
<python> <pbd> render spec/<SOC>_Architecture.drawio --page "Booting Flow" --out <scratch>/booting.png
```

### 10. Clock Reset Network

Set `crm` of every block, `plls`, `crm_policy` (link signals, synchroniser stages, release wait) and `crm_example_block` in the architecture JSON (R-016, R-017, R-029, R-030).

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" crm spec/src/<SOC>_arch.json --out spec/<SOC>_Architecture.drawio
<python> <pbd> render spec/<SOC>_Architecture.drawio --page "Clock Reset Network" --out <scratch>/crm.png
```

For both pages: fix every `ERROR` in the JSON, read every `WARN`, replace an existing page with `--force`, then open the PNG and look at it. Layout and content of the two pages are in [reference/vlsit_architecture_conventions.md](reference/vlsit_architecture_conventions.md).

### 11. Workbooks

Write each workbook in `spec/` under the file name set in `workbooks.<kind>.file`.

1. Memory map: build the address-map spec from the blocks and windows and export it with `vlsit-soc-address-map` (R-018). Then add the Summary sheet:
   ```powershell
   <python> "<skill folder>/scripts/vlsit_soc_architecture.py" summary spec/<SOC>_Address_Map.xlsx --arch spec/src/<SOC>_arch.json --workbook memory_map
   ```
2. Gate size collection (R-019):
   ```powershell
   <python> "<skill folder>/scripts/vlsit_soc_architecture.py" gatesize spec/src/<SOC>_arch.json --out spec/<SOC>_Gate_Size_Collection.xlsx
   ```
   Once the block owners have started filling it, never regenerate it: edit it in place.
3. Interrupt map (R-020):
   ```powershell
   <python> "<skill folder>/scripts/vlsit_soc_architecture.py" intmap spec/src/<SOC>_arch.json --out spec/<SOC>_Interrupt_Map.xlsx
   ```
4. Clock and reset information: build the data file and the workbook with `vlsit-soc-clock-reset-info`, using a reasoned, marked assumption wherever the input is silent (R-021). Then add the Summary sheet with `summary ... --workbook clock_reset`. A sheet already called Summary is renamed `Previous_Summary` (`--rename-existing` changes the name); running `summary` again replaces only the sheet this skill added.

`gatesize` and `intmap` use openpyxl when it is installed and the built-in writer otherwise (`--writer stdlib|openpyxl` forces one). Every workbook starts with the Summary sheet (input conditions, assumptions, information requested) in the light purple, white and black theme (R-022, R-023).

### 12. Check consistency, verify against the rules, report

```powershell
<python> "<skill folder>/scripts/vlsit_soc_architecture.py" consistency spec/src/<SOC>_arch.json --drawio spec/<SOC>_Architecture.drawio --xlsx spec
```

It checks the tab order, that the floorplan, TOP and CRM pages show every block, that each block page shows its IPs, `<block>CRM` and `<block>CSR`, that each workbook starts with a complete Summary, and that the workbooks hold every block sheet, interrupt ID, window base and clock of the architecture JSON. Fix every error until `RESULT: PASS` (R-024).

Then check the result against every rule ID in [rule.md](rule.md): run the checks that name a script and inspect the rest by hand. Report to the user, in their language: the files written and their paths, the last `check` and `consistency` lines, the open items that need their decision, the assumptions in use, the information still requested, and what could not be verified (for example a page not rendered because draw.io desktop is missing).

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_research_brief.md](reference/vlsit_research_brief.md) | Step 4: subagent brief, source quality, table columns |
| [reference/vlsit_research_report.md.tpl](reference/vlsit_research_report.md.tpl) | Used by `init`; read it to see the research report sections |
| [reference/vlsit_pre_analysis_report.md.tpl](reference/vlsit_pre_analysis_report.md.tpl) | Used by `init`; read it to see the pre-analysis report sections |
| [reference/vlsit_arch_schema.md](reference/vlsit_arch_schema.md) | Step 5: every key of the architecture JSON and what `check` tests |
| [reference/vlsit_example_arch.json](reference/vlsit_example_arch.json) | Step 5: a complete generic example (DEMO1) to copy from |
| [reference/vlsit_architecture_conventions.md](reference/vlsit_architecture_conventions.md) | Steps 5 to 11: physical block, CRM, interrupt and memory-map defaults, estimation defaults, page rules, theme |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | An abbreviation is unclear |

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_run.ps1` and `scripts/vlsit_run.sh` | Any step, to run `vlsit_soc_architecture.py` through the launcher |
| `scripts/vlsit_soc_architecture.py ready` | Step 2: sibling skills and openpyxl |
| `scripts/vlsit_soc_architecture.py init` | Step 3: folders, report skeletons, starter architecture JSON |
| `scripts/vlsit_soc_architecture.py check`, `estimate` | Step 5, and after every change of the architecture JSON |
| `scripts/vlsit_soc_architecture.py floorplan` | Step 6: the to-scale Draft Floorplan page |
| `scripts/vlsit_soc_architecture.py spec top, block` | Steps 7 and 8: page spec for `vlsit-physical-block-diagram` |
| `scripts/vlsit_soc_architecture.py booting`, `crm` | Steps 9 and 10: the Booting Flow and Clock Reset Network pages |
| `scripts/vlsit_flow_pages.py` | Imported by the main script: those two pages, their checks and the arrow router |
| `scripts/vlsit_floorplan.py` | Imported by the main script: floorplan geometry checks and drawing |
| `scripts/vlsit_soc_architecture.py gatesize`, `intmap` | Step 11: gate size and interrupt map workbooks |
| `scripts/vlsit_soc_architecture.py summary` | Step 11: Summary sheet for the memory map and clock and reset workbooks |
| `scripts/vlsit_soc_architecture.py consistency` | Step 12 |
| `scripts/vlsit_xlsx.py` | Imported by the main script: the theme, the two workbook writers and the Summary sheet insertion |

Exit codes: 0 success, 1 error (the reason is printed), 3 a prerequisite is missing.

## Output

```text
<project folder>/
  research/<SOC>_research_report.md        research/sources/
  spec/<SOC>_pre_analysis_report.md        spec/<SOC>_Architecture.drawio
  spec/<SOC>_Address_Map.xlsx              spec/<SOC>_Gate_Size_Collection.xlsx
  spec/<SOC>_Interrupt_Map.xlsx            spec/<SOC>_Clock_Reset_Info.xlsx
  spec/src/<SOC>_arch.json                 spec/src/*_spec.json (one per page), data files of the sibling skills
```

The workbook file names come from `workbooks.<kind>.file`; the ones above are the defaults that `init` writes. Every replaced file keeps a `<name>.bak_<timestamp>` copy beside it.
