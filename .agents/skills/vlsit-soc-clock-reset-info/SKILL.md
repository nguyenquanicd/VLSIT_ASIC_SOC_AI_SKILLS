---
name: vlsit-soc-clock-reset-info
description: Build a clock and reset information Excel workbook for a multi-physical-block SoC from IP specifications, RTL and architecture decisions, one sheet per block listing every clock and reset its CRM must generate with Fmax and reason, the clock relationship matrix and interface bandwidth, plus PLL plan, reset sequence and open issues. Use when the user asks for clock reset information, a clock plan or the CRM requirement list of an SoC.
compatibility: Python 3.8 or later using the standard library only, on Windows or Linux; the openpyxl package is optional. Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python.
---

# SoC clock and reset information

This skill collects, from IP specifications, RTL and architecture decisions, every clock and reset that each block Clock and Reset Manager (CRM) of a System-on-Chip (SoC) must generate, and writes them into an Excel workbook: one sheet per physical block with Fmax and its reason, a computed clock relationship matrix and the interface bandwidth of high-performance blocks, plus the Phase-Locked Loop (PLL) plan, the reset sequence and the open issues. It works for any SoC. It does not design the CRM Register-Transfer Level (RTL), write timing constraints or change any source document.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

Terms used below are defined in [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Gather the inputs (rules: R-004)
- [ ] 4. Extract the RTL ports
- [ ] 5. Read the specifications in parallel
- [ ] 6. Build the clock plan and the data file (rules: R-006, R-005, R-008, R-009, R-010)
- [ ] 7. Check
- [ ] 8. Generate the workbook (rules: R-002)
- [ ] 9. Verify against the rules (rules: R-004, R-005, R-007, R-008, R-009)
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

### 3. Gather the inputs

Find, from the conversation and the project folder, everything that sets clocks and resets: the list of physical blocks and their IPs (block diagram), the IP specifications and RTL, the CRM specification, the process and the PLL datasheet (VCO range, output dividers, integer-N), the bus and memory decisions, and the target performance (resolution and frame rate, TOPS, bandwidth). Ask the user only for what is missing and needed, in one short message; record what stays unknown as TBD (R-004). Ask where the workbook goes and what it is called if the project does not say.

### 4. Extract the RTL ports

For every IP with RTL, list its top-level clock and reset ports:

```powershell
<python> "<skill folder>/scripts/vlsit_clock_reset_extract.py" <rtl folder or filelist.f> --out <scratch>/<ip>_ports.json [--top <module>]
```

The classification is by name; confirm each port against the specification. When the script warns that it guessed the top, pass `--top`.

### 5. Read the specifications in parallel

Split the IPs into groups and start one subagent per group in a single message, each with the brief in [reference/vlsit_extraction_brief.md](reference/vlsit_extraction_brief.md). Each returns JSON with clock and reset pins, stated frequencies, throughput needs, interfaces and conflicts. Check that every IP came back, and compare the pins with the step 4 output.

### 6. Build the clock plan and the data file

Write the data file in the format of [reference/vlsit_data_schema.md](reference/vlsit_data_schema.md), starting from [reference/vlsit_example_soc.json](reference/vlsit_example_soc.json):

1. For each block, one clock row per CRM output with every consumer pin, the design names (R-006), Fmax and the reason (R-005), and a `group` per clock source so that the matrix is computed.
2. For throughput-bound blocks set `high_perf` and fill the interface table: required bandwidth, bandwidth at Fmax and margin (R-008).
3. Fill resets with the synchronising clock, the reset sources and the release order; use [reference/vlsit_crm_conventions.md](reference/vlsit_crm_conventions.md) only where the project documents are silent.
4. Choose PLL settings that the datasheet allows and link clocks to them with `pll_output` and `div` (R-009).
5. Put every conflict and every unsourced choice into `open_issues` (R-010).

Save the data file next to the workbook so that it can be regenerated.

### 7. Check

```powershell
<python> "<skill folder>/scripts/vlsit_clock_reset_check.py" <data.json>
```

Fix every ERROR and run it again until it prints `RESULT: PASS`. Read each WARN: a name of another block in a relation is fine, a typo is not.

### 8. Generate the workbook

```powershell
<python> "<skill folder>/scripts/vlsit_clock_reset_generate.py" <data.json> --out <SoC>_Clock_Reset_Info.xlsx [--writer auto|openpyxl|stdlib] [--force]
```

An existing workbook is refused without `--force`; with `--force` a backup `<name>.bak_<timestamp>.xlsx` is written first (R-002). Use `--force` only when the user wants the workbook replaced.

### 9. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). The `check` result covers R-004, R-005 (presence), R-007 (presence), R-008 and R-009; inspect the rest by hand: reasons in descriptions, names against the specifications and the extract output, conflicts in Open_Issues, and that no source file changed. Report the workbook path, the backup name if any, the last `check` line, the counts of blocks, clocks and resets, the main findings and open issues, and say plainly what could not be verified.

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_data_schema.md](reference/vlsit_data_schema.md) | Step 6: the keys of the data file |
| [reference/vlsit_example_soc.json](reference/vlsit_example_soc.json) | Step 6: a complete example (reduced from a real SoC draft) to copy from |
| [reference/vlsit_extraction_brief.md](reference/vlsit_extraction_brief.md) | Step 5: the brief for each spec-reading subagent |
| [reference/vlsit_crm_conventions.md](reference/vlsit_crm_conventions.md) | Step 6: defaults when the project documents say nothing |
| [reference/vlsit_workbook_layout.md](reference/vlsit_workbook_layout.md) | The user asks about the sheets, columns or colours, or wants the layout changed |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | An abbreviation is unclear |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" ...`. A Python script runs the same way on both systems.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_clock_reset_extract.py` | Step 4: clock and reset ports of RTL top modules |
| `scripts/vlsit_clock_reset_check.py` | Step 7, and after every change of the data file |
| `scripts/vlsit_clock_reset_generate.py` | Step 8: render the workbook |

## Output

- `<SoC>_Clock_Reset_Info.xlsx` where the user or the project puts its documents, and the data file `<SoC>_clock_reset.json` beside it.
- The extraction files in a scratch folder.

Report the paths, the `check` result, what the user should review (Proposal and TBD rows, Open_Issues) and anything not verified.
