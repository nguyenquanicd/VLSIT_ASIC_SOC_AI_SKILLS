---
name: vlsit-physical-block-diagram
description: Draw the architecture block diagram of one physical block in a multi-physical-block SoC as an editable draw.io page with the VLSIT library, following the generic block structure (two-half async bridges, pipeline stages, <block>CRM, <block>CSR, block-local bus names) and checking connector length, text overlap, names and manager-to-subordinate arrow direction. Use when the user asks to draw or update a physical block diagram.
compatibility: Python 3.8 or later using the standard library only, on Windows or Linux; no network access. The render action needs the draw.io desktop application. The VLSIT draw.io library is read from the sibling skill vlsit-rtl-hierarchy-diagram (assets/VLSIT_DRAWIO_LIB_V1.drawio.xml). Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python.
---

# Physical block diagram

This skill draws the architecture block diagram of one physical block of a System-on-Chip (SoC) built from several physical blocks, as a page of a draw.io file. It writes a spec JSON, generates the page with the VLSIT draw.io library, checks it mechanically and renders it to PNG. It does not derive anything from Register-Transfer Level (RTL) code, and it does not repair existing pages by itself; `check` only reports their defects.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

Terms used below: Advanced eXtensible Interface 4 (AXI4), Clock and Reset Manager (CRM), Control and Status Registers (CSR), pipeline stage (P); `<block>` is the short name of the physical block, and BLKCRM and BLKCSR stand for its `<block>CRM` and `<block>CSR`. See [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the block content (rules: R-003, R-005, R-011, R-013, R-014)
- [ ] 4. Write the spec JSON
- [ ] 5. Choose the target (rules: R-002)
- [ ] 6. Generate
- [ ] 7. Check (rules: R-008, R-009, R-010, R-011, R-006, R-004, R-014 to R-019)
- [ ] 8. Render and look (rules: R-012)
- [ ] 9. Verify against the rules (rules: R-001 to R-019, R-003, R-005, R-011, R-007, R-002)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python

Every script in `scripts/` is Python 3 and uses only the standard library. Locate a working Python before running any of them:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the full path of a working Python 3 (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not continue without Python and do not guess a path. Tell the user that Python 3 is needed and let them choose: install it themselves (python.org, or `vlsit_find_python.sh --options` for the command of each Linux family), or let you install it with `vlsit_find_python.ps1 -Install` (uses winget) or `vlsit_find_python.sh --install` (uses the system package manager). Run the install only after they agree, then run the locator again.

### 3. Collect the block content

Read [reference/vlsit_block_structure.md](reference/vlsit_block_structure.md). Gather from the user and from the material they name (an existing draw.io page, a specification): the block name and its short name `<block>` for the local names of R-014 (`<block>CSR`, `<block>SBUS`, `<block>CFGBUS`, `<block>CRM`), its clock, its managers and subordinates, its internal buses, its peripherals, its BLKCRM role, the peer blocks it talks to directly (mailboxes, debug, CRM downstream) and every arrow direction. To read an existing draw.io page, list its cells with their labels and positions and keep the source page name for each component.

Ask the user only for what is missing, in one short message at the point where it is needed; never invent a component or a direction (R-003). If the user asks for a bus arrangement or an arrow convention that differs from R-005 or R-011, accept it and plan a Notes entry for it. If the user states a new drawing rule, ask whether it should be added to rule.md (R-013).

### 4. Write the spec JSON

Write the spec in the format of [reference/vlsit_spec_format.md](reference/vlsit_spec_format.md), starting from [reference/vlsit_example_secure_block.json](reference/vlsit_example_secure_block.json). Mark each physical frame `physical`, set `block` to the short name and frame of the drawn block (R-014; `generate` then draws every shape outside that frame gray, R-015), write each edge from manager to subordinate, use two edges with separate `at` values for two-way links, and fill the Notes panel with decisions, defaults, deviations and TBD items. Save the spec next to the target file so that the page can be regenerated later.

### 5. Choose the target

Ask the user whether the page goes into an existing draw.io file or into a new file (R-002). If a page of the same name already exists, ask before replacing it. Warn the user that a file open in draw.io must be reopened to show the change.

### 6. Generate

```powershell
<python> "<skill folder>/scripts/vlsit_physical_block_diagram.py" generate <spec.json> --into <existing.drawio>
<python> "<skill folder>/scripts/vlsit_physical_block_diagram.py" generate <spec.json> --new-file <new.drawio>
```

`--into` writes a time-stamped backup beside the file first and refuses an existing page name unless `--force` is given after the user agreed. `--new-file` refuses an existing file unless `--force` is given.

### 7. Check

```powershell
<python> "<skill folder>/scripts/vlsit_physical_block_diagram.py" check <file.drawio> --page "<page>" --spec <spec.json>
```

It checks library provenance (R-008), connector length of at least 40 px (R-009), overlaps of texts, shapes and connectors (R-010), one-way arrows and their direction against the spec (R-011), async boundary crossings between physical frames (R-006) and the generic structure items (R-004, as warnings). Fix the spec, regenerate with `--force` into the same target and check again until the result is PASS. Read every WARN line. On a legacy page drawn by hand, `--skip library` reports the geometry defects without the provenance errors.

### 8. Render and look

```powershell
<python> "<skill folder>/scripts/vlsit_physical_block_diagram.py" render <file.drawio> --page "<page>" --out <page.png>
```

Open the PNG and look at it: labels inside their boxes, readable arrows, a layout that reads left to right. The check estimates text size, so the picture is the final judge (R-012). If draw.io desktop is missing, `render` exits 3; tell the user and report the page as checked but not seen.

### 9. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md) (R-001 to R-013). Run the checks that name a script, and inspect the rest by hand: R-003 sources, R-005 and R-011 defaults or recorded deviations, R-007 CRM topology, R-002 the user's choice of target. Report the target file and page, the backup name, the last `check` line, the PNG path, the rules verified and how, and say plainly what could not be verified.

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_block_structure.md](reference/vlsit_block_structure.md) | Step 3 and 4: the architecture philosophy, the page layout, spacing that passes the check and the arrow direction table |
| [reference/vlsit_spec_format.md](reference/vlsit_spec_format.md) | Step 4: the keys of the spec JSON |
| [reference/vlsit_example_secure_block.json](reference/vlsit_example_secure_block.json) | Step 4: a complete spec (DEMO1 Secure Block) to copy from |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | An abbreviation is unclear |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>`. A Python script runs the same way on both systems.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_physical_block_diagram.py generate` | Step 6: build the page from the spec JSON |
| `scripts/vlsit_physical_block_diagram.py check` | Step 7, and on any existing page the user wants reviewed |
| `scripts/vlsit_physical_block_diagram.py render` | Step 8: export the page to PNG with draw.io desktop |

The library is found at `../vlsit-rtl-hierarchy-diagram/assets/VLSIT_DRAWIO_LIB_V1.drawio.xml` relative to this skill folder; pass `--library <path>` or set `VLSIT_DRAWIO_LIB` when it lives elsewhere.

## Output

- The draw.io page, in the existing file the user chose (with a backup named `<file>.bak_<timestamp>.drawio`) or in a new file.
- The spec JSON next to the target file.
- A PNG of the page, saved where the user wants it or in a scratch folder when it is only for the visual check.

Report the paths, the last `check` result line, what the user should review (assumptions, deviations, TBD items) and anything not verified.
