---
name: vlsit-functional-safety-analysis
description: Analyse the functional safety of an ASIC IP or SoC from its design specification and a target ASIL under ISO 26262. Derives assumed safety goals and FSR, TSR and HSR, selects safety mechanisms, draws multi-tab draw.io protection diagrams, computes an FMEDA workbook and scores each safety configuration pass or fail. Use when the user asks for a safety analysis, safety concept, safety specification, FMEDA, or SPFM, LFM and PMHF of an IP or SoC.
compatibility: Python 3.8 or later, standard library only, on Windows, Linux or macOS; no network access. Windows PowerShell 5.1 or POSIX sh is used only to locate or install Python. The optional visual check of step 9 needs the draw.io desktop application.
---

# Functional safety analysis

This skill turns the design specification of an ASIC IP or SoC and a target Automotive Safety Integrity Level (ASIL) into an ISO 26262:2018 safety analysis: a safety specification, draw.io protection diagrams, a Failure Modes, Effects and Diagnostic Analysis (FMEDA) workbook and a pass or fail score for each safety configuration. It does not write or change Register-Transfer Level (RTL) code, run fault injection, or certify anything. Terms are in [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

Everything is generated from one JSON safety model, so the three outputs cannot disagree. The judgment goes into the model; the scripts do the arithmetic, the tracing and the drawing.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the inputs (rules: R-004, R-005)
- [ ] 4. Derive the safety goals (rules: R-003, R-006)
- [ ] 5. Build the model of the design (rules: R-009, R-010)
- [ ] 6. Derive requirements and choose mechanisms (rules: R-008, R-011, R-012, R-006)
- [ ] 7. Complete the FMEDA (rules: R-005, R-007, R-013, R-017)
- [ ] 8. Generate the outputs (rules: R-002)
- [ ] 9. Look at the result (rules: R-010, R-018, R-014, R-015, R-016)
- [ ] 10. Verify against the rules
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. It prints the Python path (`<python>` below) or `NOT FOUND` with exit code 3. Install Python only after the user agrees.

### 3. Collect the inputs

Two inputs are required: the design specification and the target ASIL. Ask for whichever is missing. Read the whole specification, then list what it says about blocks and hierarchy, interfaces, memories, data and control routes, clocks and resets, configuration registers, existing error handling, and sizes.

Ask once, in one message, only for gaps that change the analysis: the function that is safety relevant, safety goals or Fault Tolerant Time Interval (FTTI) from the customer, the share of the item failure budget, sizes, foundry failure rates. What the user cannot supply becomes a recorded assumption (R-004, R-005).

### 4. Derive the safety goals

Read [reference/vlsit_iso26262_workflow.md](reference/vlsit_iso26262_workflow.md). Apply the guide words to every function to find malfunctions, then write the safety goals, safe states and FTTI. Goals derived from an IP specification alone are assumed goals of a Safety Element out of Context (SEooC) (R-003).

**Stop 1.** Show the malfunctions, goals, safe states, FTTI and assumptions, and wait for approval (R-006). Everything later depends on them.

### 5. Build the model of the design

Start `safety.json` from [reference/vlsit_example_safety.json](reference/vlsit_example_safety.json) and [reference/vlsit_model_schema.md](reference/vlsit_model_schema.md); never leave example values in it. Enter the blocks with their real hierarchy, the connections, and one route for each safety-relevant data or address path (R-009, R-010). Go down to the module where a mechanism really sits: the diagrams get one tab for each level that contains protection.

### 6. Derive requirements and choose mechanisms

Refine the goals into Functional, Technical and Hardware Safety Requirements (FSR, TSR, HSR). For each failure mode of each block choose a mechanism from [reference/vlsit_safety_mechanism_catalog.md](reference/vlsit_safety_mechanism_catalog.md), and add the hardware of the mechanism itself as a block (R-008). Examine dependent failures (R-011).

Define at least three configurations, including one without mechanisms, so that the user sees what each step buys (R-012).

**Stop 2.** Show the mechanism list, what each protects from where to where, and the configurations, and wait for approval (R-006).

### 7. Complete the FMEDA

Read [reference/vlsit_fmeda_method.md](reference/vlsit_fmeda_method.md). Enter the failure modes of every safety-related leaf block for permanent and transient faults, with share, safe fraction, mechanisms and basis (R-005, R-007). Then run:

```powershell
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" check "<folder>/safety.json"
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" score "<folder>/safety.json"
```

Fix every `ERROR`. When the wanted configuration fails, look at the failed gate and the worst row, and improve the design or say that it fails. Never adjust a failure rate, share or coverage to reach a target (R-013, R-017).

### 8. Generate the outputs

```powershell
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" all "<folder>/safety.json" --out "<output folder>"
```

| Exit code | Meaning | Action |
|---|---|---|
| 0 | written, the selected configuration passes | go on |
| 1 | error in the model, arguments or diagram layout | read the last lines, fix, run again |
| 2 | written, the selected configuration fails a gate | go on, and report the failure first |

Existing files stop the run; add `--force` only for files made in this task or with the user's consent (R-002). `--config` draws and reports another configuration, `--asil` evaluates another level.

### 9. Look at the result

Open every tab of the draw.io file, or export it with the draw.io application, and check it against the specification: right blocks, right route, right start and end of each protection span (R-010, R-018). Read the safety specification once as an assessor would and complete the narrative in `sections`, including the Vietnamese summary (R-014, R-015, R-016).

### 10. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md) and report which were verified by script, which by inspection, and what was not verified.

## Reference

| File | Read it when |
|---|---|
| [reference/vlsit_iso26262_workflow.md](reference/vlsit_iso26262_workflow.md) | Step 4 and 6: guide words, goal and requirement wording, dependent failures, ASIL decomposition |
| [reference/vlsit_model_schema.md](reference/vlsit_model_schema.md) | Step 5: every field of the JSON model |
| [reference/vlsit_safety_mechanism_catalog.md](reference/vlsit_safety_mechanism_catalog.md) | Step 6: mechanisms by block type, coverage class, common mistakes |
| [reference/vlsit_fmeda_method.md](reference/vlsit_fmeda_method.md) | Step 7: formulas, gates, score, workbook sheets and columns |
| [reference/vlsit_example_safety.json](reference/vlsit_example_safety.json) and [reference/vlsit_example_spec.md](reference/vlsit_example_spec.md) | A complete synthetic example with its short specification |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | A term is unclear |

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_functional_safety_analysis.py` | Steps 7 and 8: `check`, `score`, `fmeda`, `drawio`, `spec`, `all` |
| `scripts/vlsit_fusa_model.py`, `scripts/vlsit_fusa_xlsx.py`, `scripts/vlsit_fusa_drawio.py` | Not run directly; modules of the script above |

## Output

Written to the folder the user names, otherwise next to `safety.json`:

| File | Content |
|---|---|
| `<ip>_safety_spec.md` | Scope, assumptions, malfunctions, goals, requirements, mechanisms, dependent failures, FMEDA results, scores, fault injection plan, open issues |
| `<ip>_safety.drawio` | `LEGEND` (every symbol, colour, mechanism and abbreviation), `TOP`, one tab for each block with protection deeper inside, `DATA_ROUTES` (each code from generation to check, with unprotected hops), `FAULT_REACTION` |
| `<ip>_fmeda.xlsx` | Summary, Assumptions, Block_FIT, SM_Catalog with the configuration matrix, FMEDA_Permanent, FMEDA_Transient, Config_Compare, Traceability; all results are live formulas |

Report the verdict of the selected configuration, the evidence level, the failed gates and worst rows, the open assumptions, and the file paths.
