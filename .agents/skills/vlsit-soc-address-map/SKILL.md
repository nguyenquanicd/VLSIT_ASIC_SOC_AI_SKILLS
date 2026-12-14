---
name: vlsit-soc-address-map
description: Build the address map of a multi-physical-block SoC from its block diagram, block and IP descriptions and optional RTL, asking the designer for gaps, writing a JSON/YAML spec for review and exporting an Excel workbook with the global map per master view, one decode sheet per BUS (each level cuts the address MSBs) and a master-to-component translation sheet. Use when the user asks to create, update or check a SoC address map or bus decode configuration.
compatibility: Python 3.8 or later using the standard library only, on Windows or Linux; no network access. Optional, only when the user chooses them - PyYAML to read a YAML spec and openpyxl as the workbook engine. Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python.
---

# SoC address map

This skill builds the address map of a System-on-Chip (SoC) made of several physical blocks. From the general block diagram, the block and IP descriptions and, when available, the Register-Transfer Level (RTL) code, it infers a spec, asks the designer for what is missing, has the spec reviewed, then exports one workbook: the global map per master view, one decode sheet per BUS in which each level cuts the address MSBs, and a translation sheet from master to component. It does not write RTL for the crossbars, and it does not decide security policy on its own.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

Terms used below: naturally aligned power-of-two window (NAPOT), Advanced eXtensible Interface 4 (AXI4), Advanced Peripheral Bus (APB). See [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Choose the format and the engine (rules: R-005)
- [ ] 4. Collect the input (rules: R-003, R-004)
- [ ] 5. Write the spec (rules: R-007, R-011, R-012, R-009, R-010, R-003)
- [ ] 6. Check the spec (rules: R-012)
- [ ] 7. Designer review (rules: R-006)
- [ ] 8. Build the workbook (rules: R-016, R-002)
- [ ] 9. Verify the workbook
- [ ] 10. Verify against the rules (rules: R-003, R-004, R-005, R-006, R-010, R-013, R-015)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python

Every script in `scripts/` is Python 3 and uses only the standard library by default. Locate a working Python before running any of them:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the full path of a working Python 3 (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not continue without Python and do not guess a path. Tell the user that Python 3 is needed and let them choose: install it themselves (python.org, or `vlsit_find_python.sh --options` for the command of each Linux family), or let you install it with `vlsit_find_python.ps1 -Install` (uses winget) or `vlsit_find_python.sh --install` (uses the system package manager). Run the install only after they agree, then run the locator again.

### 3. Choose the format and the engine

```powershell
<python> "<skill folder>/scripts/vlsit_soc_address_map.py" ready
```

Show the user the line it prints and ask two things (R-005): the spec format they will review and edit (JSON, always available; or YAML, which needs PyYAML) and the workbook engine (`stdlib`, always available; or `openpyxl`). Install a missing package only after they agree. A JSON spec can always be given to the designer as a YAML review copy with `yaml`.

### 4. Collect the input

Read the material the user names: the general block diagram (for example a draw.io file with one tab per physical block), the block and IP descriptions, any earlier address map, and the RTL when it exists (port lists for address widths, memory sizes, and which managers share a local bus). For every fact, keep where it came from (R-003).

List what the map still needs and ask the designer in one short message per round (R-004). The usual gaps are in [reference/vlsit_designer_questions.md](reference/vlsit_designer_questions.md). Do not ask what the material already answers.

### 5. Write the spec

Write `<project>_address_map_spec.json` (or `.yaml` when the user chose YAML) in the format of [reference/vlsit_spec_format.md](reference/vlsit_spec_format.md), starting from `init` or from [reference/vlsit_example_demo_spec.json](reference/vlsit_example_demo_spec.json):

- one NAPOT window per physical block, slaves inside it (R-007);
- the BUS tree from each system BUS down to every local BUS, each with `method` `slice` (cut MSBs), `sub` (non-NAPOT, subtract the base) or `keep` (full address, with the reason in `note`) (R-011, R-012);
- the links between system BUSes, which keep the full address;
- the masters, with the access of each one on each slave; propose the rights of non-CPU masters from their application and say why (R-009);
- the designer's decisions and the open items (R-010);
- `assumption: true` and `source` on every inferred value (R-003).

### 6. Check the spec

```powershell
<python> "<skill folder>/scripts/vlsit_soc_address_map.py" check <spec>
```

Fix every `ERROR` and run it again until the result is `PASS`. An `ASK DESIGNER` line means a BUS cannot be configured to cut the address as the spec says (R-012): ask the designer how to resolve it, and do not work around it. Read every `WARN` line; each assumption must be shown to the designer.

### 7. Designer review

Give the designer the spec (with `yaml <spec> --out <copy>.yaml` as a review copy when they prefer YAML), the assumptions, the keep-full rules and their reasons, the proposed access of non-CPU masters and the open items. Change the spec on their answers, run `check` again, and continue only after their approval (R-006).

### 8. Build the workbook

```powershell
<python> "<skill folder>/scripts/vlsit_soc_address_map.py" build <spec> --out-dir <folder> --engine stdlib
```

Use `--engine openpyxl` when the user chose it in step 3. The default name is `<prefix>_<project>_Address_Map_All_Views.xlsx` (R-016). `build` refuses an existing file; ask the user before passing `--force` (R-002). The workbook holds the global map per master view, the BUS tree, one `BUS_<name>` sheet per BUS and the `Address Translation` sheet.

### 9. Verify the workbook

```powershell
<python> "<skill folder>/scripts/vlsit_soc_address_map.py" verify <spec> <workbook>
```

It reads the workbook back with the standard library and compares the sheets, the access cells and the interface address of every component with the spec. Fix and rebuild until the result is `PASS`. Open the workbook once if Excel is available, to see that it opens without a repair prompt.

### 10. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). Run the checks that name a script, and inspect the rest by hand: R-003 sources, R-004 questions, R-005 the user's choice, R-006 the designer's approval, R-010 decisions, R-013 the cut implementation, R-015 unmatched addresses. Report the spec path, the workbook path, the last `check` and `verify` lines, the assumptions and open items, and what could not be verified.

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_spec_format.md](reference/vlsit_spec_format.md) | Step 5: keys of the spec, number formats, how a slave finds its BUS |
| [reference/vlsit_example_demo_spec.json](reference/vlsit_example_demo_spec.json) | Step 5: a complete synthetic spec (DEMO1: 10 BUSes, 33 slaves, 5 master views) to copy from |
| [reference/vlsit_pulp_axi_notes.md](reference/vlsit_pulp_axi_notes.md) | Steps 5 and 6: what pulp-platform/axi can and cannot do with addresses, and when to keep the full address |
| [reference/vlsit_designer_questions.md](reference/vlsit_designer_questions.md) | Step 4: the usual gaps and how to ask about them |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | An abbreviation is unclear |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>`. A Python script runs the same way on both systems.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_soc_address_map.py ready` | Step 3: which optional engines this machine has |
| `scripts/vlsit_soc_address_map.py init` | Step 5: a starter spec to fill in |
| `scripts/vlsit_soc_address_map.py check` | Step 6, and after every change of the spec |
| `scripts/vlsit_soc_address_map.py yaml` | Step 7: a YAML review copy of a spec, or a JSON copy of a YAML spec |
| `scripts/vlsit_soc_address_map.py build` | Step 8: export the workbook |
| `scripts/vlsit_soc_address_map.py verify` | Step 9: compare the workbook with the spec |

## Output

- The spec `<project>_address_map_spec.json` (or `.yaml`) next to the project files, so the map can be rebuilt after a change.
- The workbook `<prefix>_<project>_Address_Map_All_Views.xlsx` in the folder the user chose.

Report both paths, the last `check` and `verify` result lines, the assumptions the designer still has to confirm, the keep-full rules with their reasons, the open items, and anything not verified.
