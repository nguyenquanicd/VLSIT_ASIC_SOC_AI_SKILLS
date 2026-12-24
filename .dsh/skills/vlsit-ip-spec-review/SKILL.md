---
name: vlsit-ip-spec-review
description: Review an ASIC IP design specification against its standards, commercial IP practice and ASIC feasibility, producing a scored bilingual Markdown report. Use when the user asks to review, audit or assess an IP specification before integration or tapeout.
compatibility: Python 3.8 or later using the standard library only. Optional web search for commercial-IP comparison, and optional Yosys with a Liberty file for a mapped area number. Windows or Linux, no installation without the user's agreement.
---

# ASIC IP specification review

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR); Synopsys Design Constraints (timing context) (SDC); Clock-Domain Crossing (CDC); Reset-Domain Crossing (RDC); Application-Specific Integrated Circuit (ASIC); Advanced Peripheral Bus (APB); System on Chip (SoC). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
Review one IP specification and report whether the design is worth building, where it departs
from its standards, how it compares with commercial practice, and what must change before
integration or tapeout. The review never invents a fact: every statement is labelled `FACT` with
a locator or `INFERENCE` with its reasoning (R-002, R-003).

**Precedence:** [rule.md](rule.md) overrides this file, and this file overrides the files under
`reference/`, when they differ.

**Reply language:** reply to the user in the language the user writes; the report is bilingual
and technical, English first and then Vietnamese (R-013).

## What the run produces

| Output | Content |
|---|---|
| `REVIEW_<IP>.md` | executive summary, scorecard, one chapter per review area, evidence appendix (R-014) |
| `inventory.json` | the extracted facts of the specification: sections, requirement IDs, open items, tables, figures, quantities |
| `scorecard.json` | the score of each area, the findings and the verdict, used to render the scorecard table |
| `run_report.md` | what was reviewed, what could not be, and how each gap was handled |

The report skeleton, the scorecard schema and the criterion for every area ship with the skill.


> **Final report.** Write the dated file `vlsit_spec_<YYYY-MM-DD>.md`; `vlsit_review_report.py build --review spec --date <YYYY-MM-DD> --out <out>` creates it and `vlsit_review_report.py check <file>` verifies it. Every finding carries an assessment, a verdict (`waive`, `fix`, `none`) and, for a `fix`, the RTL change and the reason it works. Section 2 lists every review item with its behaviour walk-through, and section 3 every potential bug with its trigger, impact and confirming question or test (R-023 to R-026). The report carries one findings register with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, one row per finding and potential bug: the AI writes `Pending` and never fills the last three columns; only the named engineer sets `Update specification`, `Fix RTL`, `Waive` or `Need more info` with a name and a `YYYY-MM-DD` date (R-027). A script that needs a change during a run is updated in the skill and mirrored at once, so the next run reuses it.


> **Gate.** Run `vlsit_review_gate.py metrics`, `sample` and `group` before delivery: no unwaived Critical, waivers inside budget, every finding with a verdict and the waiver fields, a deterministic audit sample of at least 10 percent, and the findings grouped by root cause. `Pending` rows of the findings register are reported, not failed, until sign-off; at sign-off `vlsit_report_check.py`, `vlsit_review_report.py check` and `metrics` run with `--require-confirmation` and fail every row still `Pending` (R-027). The full policy is [reference/vlsit_gate_policy.md](reference/vlsit_gate_policy.md).

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python (rules: R-008)
- [ ] 3. Take the input (rules: R-001)
- [ ] 4. Extract the facts
- [ ] 5. Build the review list and confirm the scope (rules: R-006)
- [ ] 6. Compare with the standards
- [ ] 7. Compare with commercial practice (rules: R-004, R-015)
- [ ] 8. Review the technical areas (rules: R-002)
- [ ] 8b. Review item by item and hunt potential bugs (rules: R-023, R-024, R-025)
- [ ] 9. Score
- [ ] 10. Write the report and check it (rules: R-013, F-001, F-002, R-027)
- [ ] 10b. Publish the bugs and update the overall report (rules: R-028)
- [ ] 11. Verify against the rules and report (rules: R-002, R-003, R-012, R-013, R-014, R-023 to R-027)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) in full before anything else. Step 11 checks the result by rule ID.

### 2. Find Python

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

It prints a working Python 3.8 or later, or `NOT FOUND` with exit code 3. If none is found, stop
and let the user choose between installing Python themselves and approving the installer. The
scripts need the standard library only; Yosys is optional and is used only for a mapped area
number (R-008).

### 3. Take the input

Ask for the specification file, or the folder that holds it, when the request does not name one
(R-001). Inventory the folder before judging it: the specification, `figures/`, `waveforms/`,
`research/`, `rtl/`, `verification/`, `sanity/`, `constraints/`. Record the inventory in the
report appendix.

If the folder holds several specifications, ask which one is under review.

### 4. Extract the facts

```powershell
<python> "<skill folder>/scripts/vlsit_spec_inventory.py" "<spec.md>" --out inventory.json
```

It reports the heading tree, the requirement IDs by area, the open items (`TBD`, `OI`, `ASM`),
the tables and figures, the quantified claims, and the traceability matrix between requirements
and tests. Read the summary it prints; it is the skeleton of the review.

### 5. Build the review list and confirm the scope

Derive the review list from the application, the features and the functions the specification
states (R-006), not from a generic template. Present the list to the user — item, why it matters
for this IP, which section supports it — and confirm it before the deep analysis, so that a
missing area is caught while it is still cheap.

### 6. Compare with the standards

Read [reference/vlsit_standards_catalog.md](reference/vlsit_standards_catalog.md) and map every
stated interface to its standard and revision. Produce a compliance table: requirement, standard
clause, the specification's statement, and the verdict (`compliant`, `deviation`, `not stated`,
`unsupported`). A deviation with a recorded decision is not a defect; a missing requirement is.

### 7. Compare with commercial practice

Search the web for the commercial IP and SoC that solve the same problem, using the application
named in the specification. Record each data point with its source and date. When the web is
unavailable, ask the user for datasheets; when the user has none, write the comparison from
reasoning and label every row `INFERENCE (no external source)` (R-004, R-015).

The packaged baseline in [reference/vlsit_market_reference_ips.md](reference/vlsit_market_reference_ips.md)
holds stable public facts for common block classes; it is a starting point, not a substitute for
a dated source.

### 8. Review the technical areas

Work through the areas in [reference/vlsit_review_framework.md](reference/vlsit_review_framework.md):
application fit, features, functions and cycle behaviour, interfaces and protocol, clock/reset/
CDC, parameters, data representation, ASIC feasibility, SDC and timing, area and power,
performance, software and application ease, DFT, security and RAS, verification quality,
documentation and traceability, integration effort and bring-up.

For each area: what the specification states, what a good design needs, the gap, the risk, and
the action. A gap with no evidence from the specification is not a finding (R-002).

### 8b. Review item by item and hunt potential bugs

Read [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md). Split the
confirmed review list into numbered items (`RI-NN`), one per function, FSM, interface, CSR group,
counter, reset, parameter range and performance target (R-023). For each item:

1. Read every section, table, figure and waveform that defines it.
2. Write a step-by-step walk-through of the behaviour the specification defines at reset, in the
   normal flow, under back-pressure, with simultaneous events, at boundary values and on error
   paths, naming each step the specification leaves undecided; analyse any RTL or pseudo-code the
   specification gives for the item the same way (R-024).
3. Hunt the specification defects that would become RTL bugs through the categories of the guide.
   Record each as a `PB-NN` with its locator, trigger, the behaviour the specification allows,
   the expected behaviour, impact, severity, confidence (`FACT` or `INFERENCE`) and the question,
   clause or test that would confirm it (R-025).
4. Give the item its result `pass`, `issue` or `not-assessable` and the related PB and F IDs.

### 9. Score

Fill `scorecard.json` against [reference/vlsit_scorecard_schema.md](reference/vlsit_scorecard_schema.md)
and render the table:

```powershell
<python> "<skill folder>/scripts/vlsit_scorecard.py" scorecard.json --out scorecard.md
```

It computes the weighted total and the verdict. A score without a one-line justification is
rejected by the script.

### 10. Write the report and check it

Start from [reference/vlsit_report_template.md](reference/vlsit_report_template.md). Write the
English block, then the Vietnamese block, for every chapter (R-013). Keep findings numbered
(`F-001`, `F-002`, ...) with a locator and a severity.

```powershell
<python> "<skill folder>/scripts/vlsit_report_check.py" "REVIEW_<IP>.md" --scorecard scorecard.json --out findings.json
```

It fails on a missing chapter, an unpaired language block, a finding without a locator or a
severity, an unlabelled statement and a leftover placeholder. It also fails a finding or
potential bug missing from the findings register (section 1.2 of the template), a register value
outside `Pending`, `Update specification`, `Fix RTL`, `Waive` and `Need more info`, and a decided
row without the engineer name or a `YYYY-MM-DD` date (R-027). Fix and re-run until it prints
`RESULT: PASS`. The same run writes `findings.json`, the machine-readable form of the findings,
with `engineer_confirmation`, `engineer` and `date` copied from the register.

### 10b. Publish the bugs and update the overall report

Publish every register row that needs a change or an answer as a bug and cite its ID in `Source ID` (R-028). Read [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md) for the folder, the names, the field mapping and the case where another step already recorded the bug. Ask for the IP root folder when it is not clear.

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" init --root <IP root> --ip <ip> --step spec_review
<python> "<skill folder>/scripts/vlsit_bug_report.py" add <IP root>/bug_report/vlsit_<ip>_spec_review.md --title "<title>"
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <IP root>/bug_report/vlsit_<ip>_spec_review.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_spec_review.md --source <vlsit_spec_<YYYY-MM-DD>.md>
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step spec_review
```

Run `add` once per bug and fill its table before `sync`. When nothing was found, run `init`, `check` and `summary` only. Fix every `ERROR`, and give the user the links of both reports.

### 11. Verify against the rules and report

Check every rule ID of [rule.md](rule.md): R-002, R-003, R-012, R-013 and R-014 through the two
script results, R-023 to R-027 through `vlsit_review_report.py check`, the rest by reading the report. Then report to the user, in their language: the
input reviewed, the confirmed review list, the verdict and the score, the number of review items with their results, the potential bugs
with their severity and confidence, the five most important
findings, the findings register count (engineer confirmed and `Pending`, which the engineer
must decide before sign-off), what could not be assessed and why, and where the files are.

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1`, `scripts/vlsit_find_python.sh` | Step 2, and after a Python install |
| [`scripts/vlsit_spec_inventory.py`](scripts/vlsit_spec_inventory.py) | Step 4: extract the facts and the traceability matrix from the specification |
| [`scripts/vlsit_scorecard.py`](scripts/vlsit_scorecard.py) | Step 9: compute the weighted score, the verdict and the Markdown scorecard |
| [`scripts/vlsit_report_check.py`](scripts/vlsit_report_check.py) | Step 10 and after any edit of the report |
| [`scripts/vlsit_review_report.py`](scripts/vlsit_review_report.py) | Final report `vlsit_spec_<date>.md`: `build` creates it, `check` verifies the review items, the potential bugs and the verdict and fix proposal of every finding |
| [`tests/vlsit_test_review_report.py`](tests/vlsit_test_review_report.py) | After changing `vlsit_review_report.py` |
| [`tests/vlsit_test_report_check.py`](tests/vlsit_test_report_check.py) | After changing `vlsit_report_check.py` or `vlsit_scorecard.py` (findings register) |
| `scripts/vlsit_bug_report.py` | Step 10b: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

## Reference

| File | Read it when |
|---|---|
| [reference/vlsit_review_framework.md](reference/vlsit_review_framework.md) | Step 8: the criterion, the common failures and the evidence to demand for each area |
| [reference/vlsit_standards_catalog.md](reference/vlsit_standards_catalog.md) | Step 6: the standards, their revisions and how to cite a clause |
| [reference/vlsit_market_reference_ips.md](reference/vlsit_market_reference_ips.md) | Step 7: public facts about commercial blocks, with date and source |
| [reference/vlsit_scorecard_schema.md](reference/vlsit_scorecard_schema.md) | Step 9: the areas, the weights, the score meaning and the verdict thresholds |
| [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md) | Step 8b: building the review items, walking through the specified behaviour and hunting potential bugs |
| [reference/vlsit_report_template.md](reference/vlsit_report_template.md) | Step 10: the report skeleton and the bilingual block layout |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Step 10b: folder, file names, bug fields, decisions and the overall report |

## Environment

Python 3.8 or later, standard library only. Web search is optional and used only for the market
comparison. Yosys with a Liberty file is optional and used only for a mapped area number. No
network access is required for the rest of the run. Nothing is installed without the user's
agreement.
