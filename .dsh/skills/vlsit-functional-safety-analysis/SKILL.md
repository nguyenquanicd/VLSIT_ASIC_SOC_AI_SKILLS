---
name: vlsit-functional-safety-analysis
description: Analyse the functional safety of an ASIC IP or SoC under ISO 26262 from its specification, its RTL or both, and a target ASIL. Derives goals and requirements, finds the mechanisms in the RTL, draws draw.io protection diagrams, computes an FMEDA, judges each goal, finds the least hardware that reaches the ASIL and writes a safety manual. Use when the user asks for a safety analysis, safety concept, FMEDA, SPFM, LFM or PMHF, a safety review of RTL, or how to reach an ASIL.
compatibility: Python 3.8 or later, standard library only, on Windows, Linux or macOS; no network access. Windows PowerShell 5.1 or POSIX sh is used only to locate or install Python. The optional visual check of step 9 needs the draw.io desktop application.
---

# Functional safety analysis

This skill turns the design specification or the Register-Transfer Level (RTL) code of an ASIC IP or SoC and a target Automotive Safety Integrity Level (ASIL) into an ISO 26262:2018 safety analysis: a safety specification, draw.io protection diagrams, a Failure Modes, Effects and Diagnostic Analysis (FMEDA) workbook, a verdict for each safety goal and configuration, the design with the least hardware that passes, recommendations that close the gaps, and a safety manual for the integrator. It does not write or change RTL, run fault injection, or certify anything. Terms are in [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

Everything is generated from one JSON safety model, so the outputs cannot disagree. The judgment goes into the model; the scripts do the arithmetic, the tracing and the drawing.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the inputs (rules: R-019, R-021, R-031, R-004, R-005)
- [ ] 3b. Scan and read the RTL (rules: R-019, R-020, R-024, R-025)
- [ ] 4. Derive the safety goals (rules: R-003, R-006)
- [ ] 5. Build the model of the design (rules: R-009, R-010)
- [ ] 6. Derive requirements and choose mechanisms (rules: see step 6)
- [ ] 7. Complete the FMEDA (rules: see step 7)
- [ ] 7b. Recommend improvements (rules: R-023, R-021)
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

Two inputs are required: a description of the design and the target ASIL. The description is the specification, the RTL, or both. Ask for whichever is missing. Use this table:

| Input | Path |
|---|---|
| Specification only | steps 4 to 10 without step 3b |
| RTL, with or without a specification | step 3b first; the analysis is written from the RTL (R-019) |
| RTL and an earlier safety analysis | step 3b, and the analysis is rewritten from the RTL (R-021) |

Read the whole specification when there is one, then list what it says about blocks and hierarchy, interfaces, memories, data and control routes, clocks and resets, configuration registers, existing error handling, and sizes.

Ask once, in one message, only for gaps that change the analysis: the function that is safety relevant, safety goals or Fault Tolerant Time Interval (FTTI) from the customer, the share of the item failure budget, sizes, foundry failure rates with their conditions, the multiple-point fault detection interval, and limits on area, latency and power (R-031). What the user cannot supply becomes a recorded assumption (R-004, R-005).

### 3b. Scan and read the RTL

Only when the input contains RTL. Read [reference/vlsit_rtl_analysis.md](reference/vlsit_rtl_analysis.md), then run:

```powershell
<python> "<skill folder>/scripts/vlsit_fusa_rtl.py" scan "<filelist or RTL folder>" --lib "<shared cells>" --top <top module> --param <NAME=VALUE> --define <NAME> --out "<work folder>"
```

Repeat `--lib`, `--param` and `--define` as needed, and add `--sizes <csv>` when synthesis sizes exist. The scan writes an inventory of every instance and a draft of the safety model. Clear every item under `Not resolved`, or report it as not analysed. Then read the RTL of all blocks, top down (R-019), and answer each mechanism candidate and each finding from the code (R-020). Never change the RTL (R-024).

If there is no specification, derive the functions from the ports, registers and state machines, and confirm them with the user at stop 1. Record each difference between specification and RTL (R-025).

### 4. Derive the safety goals

Read [reference/vlsit_iso26262_workflow.md](reference/vlsit_iso26262_workflow.md). Apply the guide words to every function to find malfunctions, then write the safety goals, safe states and FTTI. Goals derived from an IP specification alone are assumed goals of a Safety Element out of Context (SEooC) (R-003).

**Stop 1.** Show the malfunctions, goals, safe states, FTTI and assumptions, and wait for approval (R-006). Everything later depends on them.

### 5. Build the model of the design

From RTL, complete the draft of step 3b. Otherwise start `safety.json` from [reference/vlsit_example_safety.json](reference/vlsit_example_safety.json) and [reference/vlsit_model_schema.md](reference/vlsit_model_schema.md); never leave example values in it. Enter the blocks with their real hierarchy, the connections, and one route for each safety-relevant data or address path (R-009, R-010). Keep `meta.schema` at `vlsit-fusa/2`. Go down to the module where a mechanism really sits: the diagrams get one tab for each level that contains protection.

### 6. Derive requirements and choose mechanisms

Refine the goals into Functional, Technical and Hardware Safety Requirements (FSR, TSR, HSR). For each failure mode of each block choose candidates with [reference/vlsit_technique_guide.md](reference/vlsit_technique_guide.md), which gives the order of choice and the pattern for each ASIL, and [reference/vlsit_safety_mechanism_catalog.md](reference/vlsit_safety_mechanism_catalog.md). Enter more candidates than you expect to use, each with its hardware as a block (R-008), when it runs (R-035), its cost and relations (R-039), and how a corrected error is reported (R-037). Examine dependent failures by initiator (R-011, R-036).

For each of these mechanisms decide at the same time how software can test it in silicon: read [reference/vlsit_error_injection.md](reference/vlsit_error_injection.md), and fill `injection` with the control, the injected error, the expected reaction, the return to normal, the guard and the hardware, plus a hardware requirement with `injection_for` (R-026, R-027).

The clock monitor and the reset monitor belong to the integration, not to the IP. Enter them with `location` set to `integration` and the Assumption of Use that the integrator has to fulfil. They count in the score, and every result carries the note about them (R-028).

From RTL, enter the mechanisms that exist with their evidence, and one configuration with `as_built` true that holds only them (R-022). Then add the missing mechanisms as `absent`, with their planned hardware.

Do a first pass of step 7 with block sizes and expert shares. Then let the script search for the least hardware (R-038):

```powershell
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" optimize "<folder>/safety.json"
```

Read the result as an engineer: a mechanism that the search removes may serve availability, debug or a customer requirement. Put such a mechanism into `optimize.must` or give `extra_reason`; drop the others. Then define at least three configurations, including one without mechanisms, so that the user sees what each step buys (R-012).

**Stop 2.** Show the smallest, the balanced and the widest design with area, latency and margin, the one you propose and why, the mechanism list, what each protects from where to where, how software injects an error into each, which ones the integrator implements, and the configurations, and wait for approval (R-006).

### 7. Complete the FMEDA

Read [reference/vlsit_fmeda_method.md](reference/vlsit_fmeda_method.md). Enter the failure modes of every safety-related leaf block for permanent and transient faults, with class, share, safe fraction, mechanisms and basis (R-005, R-007, R-030, R-033). Give each mechanism the method behind its coverage (R-034). Read [reference/vlsit_evidence_guide.md](reference/vlsit_evidence_guide.md) and [reference/vlsit_asic_implementation_guide.md](reference/vlsit_asic_implementation_guide.md), and enter the campaigns, the activities against systematic faults from RTL to production, how redundant logic survives the implementation, interference between blocks and the data for the integrator (R-040, R-041, R-043, R-042). Then run:

```powershell
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" check "<folder>/safety.json"
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" score "<folder>/safety.json"
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" sensitivity "<folder>/safety.json"
```

`score` judges every goal on its own (R-029). `sensitivity` shows which assumption turns the verdict and which mechanism needs evidence first (R-032).

From RTL, compare the model with the inventory as well; it must end with `VERIFY: PASS` (R-019):

```powershell
<python> "<skill folder>/scripts/vlsit_fusa_rtl.py" verify "<folder>/safety.json" "<work folder>/<top>_rtl_inventory.json"
```

Fix every `ERROR`. When the wanted configuration fails, look at the failed gate and the worst row, and improve the design or say that it fails. Never adjust a failure rate, share or coverage to reach a target (R-013, R-017).

### 7b. Recommend improvements

```powershell
<python> "<skill folder>/scripts/vlsit_functional_safety_analysis.py" suggest "<folder>/safety.json"
```

It adds each further mechanism to the as-built configuration (or to the selected one, or to `--config`), alone and as the cheapest path that was found until every gate passes, and lists the largest failure modes that remain. Turn the result and the weaknesses found by reading into entries of `recommendations`, each with priority, finding, change, alternative and verification (R-023). Show the list to the user in a short table, the `must` entries first.

When an earlier model exists, list what changed: `compare "<folder>/safety.json" --with "<earlier>.json"` (R-021).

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
| [reference/vlsit_rtl_analysis.md](reference/vlsit_rtl_analysis.md) | Step 3b and 7b: RTL input, questions for each mechanism, sizes, rewriting an earlier analysis, recommendations |
| [reference/vlsit_model_schema.md](reference/vlsit_model_schema.md) | Step 5: every field of the JSON model |
| [reference/vlsit_safety_mechanism_catalog.md](reference/vlsit_safety_mechanism_catalog.md) | Step 6: mechanisms by block type, coverage class, common mistakes |
| [reference/vlsit_technique_guide.md](reference/vlsit_technique_guide.md) | Step 6: which technique for which block and ASIL with the least hardware, and how to use `optimize` |
| [reference/vlsit_evidence_guide.md](reference/vlsit_evidence_guide.md) | Step 6 and 7: base failure rates, shares, fault injection campaigns, dependent failures, systematic faults, safety manual |
| [reference/vlsit_asic_implementation_guide.md](reference/vlsit_asic_implementation_guide.md) | Step 7: safety activities in RTL, verification, synthesis, test insertion, layout, production and tools, with the evidence for each |
| [reference/vlsit_error_injection.md](reference/vlsit_error_injection.md) | Step 6: error injection for software tests in silicon, by mechanism, with guard and register example |
| [reference/vlsit_fmeda_method.md](reference/vlsit_fmeda_method.md) | Step 7: formulas, gates, score, workbook sheets and columns |
| [reference/vlsit_example_safety.json](reference/vlsit_example_safety.json) and [reference/vlsit_example_spec.md](reference/vlsit_example_spec.md) | A complete synthetic example with its short specification |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | A term is unclear |

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_functional_safety_analysis.py` | Steps 6 to 8: `check`, `score`, `optimize`, `sensitivity`, `suggest`, `compare`, `fmeda`, `drawio`, `spec`, `manual`, `all` |
| `scripts/vlsit_fusa_rtl.py` | Step 3b `scan` and step 7 `verify`, when the input contains RTL |
| `scripts/vlsit_fusa_model.py`, `scripts/vlsit_fusa_method.py`, `scripts/vlsit_fusa_optimize.py`, `scripts/vlsit_fusa_report.py`, `scripts/vlsit_fusa_xlsx.py`, `scripts/vlsit_fusa_drawio.py`, `scripts/vlsit_fusa_rtl_parse.py` | Not run directly; modules of the scripts above |
| `tests/vlsit_test_fusa.py` | After any change of a script; must end with OK |

## Output

Written to the folder the user names, otherwise next to `safety.json`:

| File | Content |
|---|---|
| `<ip>_safety_spec.md` | Scope, assumptions, malfunctions, goals, requirements, mechanisms, error injection with the software test sequence, mechanisms credited at integration, dependent failures, FMEDA results by goal and block, sensitivity, scores, least hardware, fault injection plan, open issues, recommendations with their effect, systematic faults |
| `<ip>_safety_manual.md` | For the integrator: safe states, Assumptions of Use with their confirmation, alarms, software tests, failure modes at the ports, rate conditions, responsibilities |
| `<ip>_safety.drawio` | `LEGEND` (every symbol, colour, mechanism and abbreviation), `TOP`, one tab for each block with protection deeper inside, `DATA_ROUTES` (each code from generation to check, with unprotected hops), `FAULT_REACTION` |
| `<ip>_fmeda.xlsx` | Summary, Assumptions, Block_FIT, SM_Catalog with the configuration matrix, Error_Injection, FMEDA_Permanent, FMEDA_Transient, Goals, Config_Compare, Traceability with live formulas; Blocks, Sensitivity, Base_FIT, DC_Evidence, Fault_Injection, DFA, Cost and Systematic with the values of the time of generation |

From RTL also `<top>_rtl_inventory.md` and `.json` in the work folder.

Report the verdict of the design as built and of the selected configuration with its weakest goal and margin, the blocks that stay unprotected (R-029, R-032), the smallest design that passes and the difference to the selected one (R-038), the mechanisms credited at integration with their Assumption of Use and the result of the element alone (R-028), the mechanisms that software cannot test in silicon, the `must` recommendations, the evidence level, the failed gates and worst rows, the open assumptions, and the file paths.
