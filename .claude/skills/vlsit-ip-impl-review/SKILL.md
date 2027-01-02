---
name: vlsit-ip-impl-review
description: Review an ASIC IP implementation against its specification with a mandatory RTL cross-check and the available verification, lint, CDC, RDC, SDC and synthesis evidence, producing a scored bilingual report with a consistency matrix. Use when the user asks whether the RTL really implements the specification.
compatibility: Python 3.8 or later using the standard library only. Optional Verilator, slang, Yosys or Icarus Verilog to run additional checks, always after the user approves. Windows or Linux, no installation without the user's agreement.
---

# ASIC IP implementation review

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR); Synopsys Design Constraints (timing context) (SDC); Clock-Domain Crossing (CDC); Reset-Domain Crossing (RDC); Application-Specific Integrated Circuit (ASIC); Finite-State Machine (FSM); Advanced Peripheral Bus (APB); System on Chip (SoC). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
Answer one question: **does the RTL implement what the specification says, and does the evidence
prove it?** The review reads the specification, the RTL and every verification, lint, CDC, RDC,
SDC and synthesis artefact that exists, builds a consistency matrix, and reports the gaps with a
locator, a severity and the owner who must fix them.

The RTL is mandatory (R-019): if it is missing, stop and say so. The design under review is never
modified (R-024).

**Precedence:** [rule.md](rule.md) overrides this file, and this file overrides the files under
`reference/`, when they differ.

**Reply language:** reply in the user's language; the report is bilingual, English first and then
Vietnamese (R-013).

Apply ARI-06, COM-07 and COM-12/P35 even with a custom project rule file. Reject `===`, `!==`, `==?` and `!=?` in synthesizable code. Use sized binary comparison or an explicit mask. Inspect every read and write for the full vector or array bounds, including each dimension and each indexed slice. Require a guard or a proven bound for runtime indexes. Elaborate and lint the approved configuration matrix with every legal option and synthesis branch represented. Treat latch and confirmed out-of-range findings as errors, with no waiver. Keep per-configuration evidence.

## What the run produces

| Output | Content |
|---|---|
| `REVIEW_<IP>_IMPL.md` | executive summary, scorecard, one chapter per review area, the consistency matrix, the evidence appendix |
| `findings.json` | every finding with area, severity, label, locator and owner |
| `inventory.json` | the facts extracted from the specification |
| `rtl_inventory.json` | modules, ports, parameters, FSM states, instantiations with file and line |
| `artifacts.json` | each verification, lint, CDC, RDC, SDC and synthesis artefact with tool, version and date |
| `run_report.md` | what was reviewed, the approved test plan, what could not be assessed |


> **Final report.** Write the dated file `vlsit_impl_<YYYY-MM-DD>.md`; `vlsit_review_report.py build --review impl --date <YYYY-MM-DD> --out <out>` creates it and `vlsit_review_report.py check <file>` verifies it. Every finding carries an assessment, a verdict (`waive`, `fix`, `none`) and, for a `fix`, the RTL change and the reason it works. Section 2 lists every review item with its RTL location and behaviour analysis, and section 3 every potential bug with its trigger, impact and confirming test (R-030 to R-033). The report carries one findings register with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, one row per finding and potential bug: the AI writes `Pending` and never fills the last three columns; only the named engineer sets `Fix RTL`, `Update document`, `Waive` or `Need more info` with a name and a `YYYY-MM-DD` date (R-034). A script that needs a change during a run is updated in the skill and mirrored at once, so the next run reuses it.


> **Gate.** Run `vlsit_review_gate.py metrics`, `sample` and `group` before delivery: no unwaived Critical, waivers inside budget, every finding with a verdict and the waiver fields, a deterministic audit sample of at least 10 percent, and the findings grouped by root cause. `Pending` rows of the findings register are reported, not failed, until sign-off; at sign-off `vlsit_report_check.py`, `vlsit_review_report.py check` and `metrics` run with `--require-confirmation` and fail every row still `Pending` (R-034). The full policy is [reference/vlsit_gate_policy.md](reference/vlsit_gate_policy.md).

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Take the input and refuse to continue without RTL (rules: R-019)
- [ ] 4. Extract the specification facts
- [ ] 5. Inventory the RTL
- [ ] 6. Cross-check the static contract (rules: R-020)
- [ ] 7. Cross-check the behaviour (rules: R-021, R-025)
- [ ] 7b. Review item by item and hunt potential bugs (rules: R-030, R-031, R-032)
- [ ] 8. Review the artefacts (rules: R-022, R-023)
- [ ] 9. Propose additional tests and get approval (rules: R-024)
- [ ] 10. Analyse and score
- [ ] 11. Write the report and the matrix (rules: R-013, R-025, R-034)
- [ ] 11b. Publish the bugs and update the overall report (rules: R-035)
- [ ] 12. Verify against the rules and report (rules: R-020, R-022, R-023, R-025, R-030 to R-034, R-013, R-014)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) in full. Step 12 checks the result by rule ID.

### 2. Find Python

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

A working Python 3.8 or later, or `NOT FOUND` with exit code 3; then ask the user before
installing anything. The scripts use the standard library. Verilator, slang, Yosys or Icarus are
optional and are used only for the additional tests the user approves.

### 3. Take the input and refuse to continue without RTL

Inventory the folder the user names. The three mandatory inputs are the specification Markdown,
the RTL source set with its file list, and the verification source set. If any is missing, stop
and name what is missing (R-019). Then read the companion artefacts that do exist: lint, CDC, RDC,
SDC, synthesis, research notes and figures.

### 4. Extract the specification facts

```powershell
<python> "<skill folder>/scripts/vlsit_spec_inventory.py" "<spec.md>" --out inventory.json
```

It reports sections, requirement IDs, open items, tables, figures, quantified claims and the
requirement-to-test matrix.

### 5. Inventory the RTL

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_inventory.py" "<rtl folder>" --filelist "<filelist.f>" --out rtl_inventory.json
```

It lists every module with its ports (name, direction, width), parameters, FSM state names,
instantiations, clock and reset usage, with `file:line` for each.

### 6. Cross-check the static contract

```powershell
<python> "<skill folder>/scripts/vlsit_crosscheck.py" --spec-md "<spec.md>" --rtl rtl_inventory.json --out crosscheck.json
```

It compares the specification port and parameter tables with the RTL and prints every mismatch:
missing port, extra port, width difference, direction difference, parameter default or range
difference. A mismatch is a finding with the RTL file and line (R-020).

### 7. Cross-check the behaviour

Build the behaviour rows by hand from the specification and the RTL: FSM states and transitions,
latency and cycle counts, constants (opcode, size, mask), reset values, error mapping, and the
handshake rules (R-021). For each row record: specification section, the RTL construct, the
`file:line`, and the verdict `match`, `mismatch`, `not implemented` or `not specified`.

Write the matrix as you go: every requirement of `inventory.json` gets one row of `matrix.csv` with
the columns of [reference/vlsit_findings_schema.md](reference/vlsit_findings_schema.md). Step 11
checks the matrix, and a requirement without a row fails the review (R-025).

### 7b. Review item by item and hunt potential bugs

Read [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md). Split the
review into numbered items (`RI-NN`), one per function, FSM, interface, CSR group, counter, reset
and parameter range the specification states, so that every matrix requirement belongs to an
item (R-030). For each item:

1. Open every RTL construct involved and cite it as `<file>.sv:<line>-<line>`.
2. Write a step-by-step analysis of what the code does at reset, in the normal flow, under
   back-pressure, with simultaneous events, at boundary values and on error paths, derived from
   the code, and compare it with the expected behaviour (R-031).
3. Hunt potential bugs through the categories of the guide. Record each as a `PB-NN` with its
   location, trigger, behaviour, expected behaviour, impact, severity, confidence (`FACT` or
   `INFERENCE`) and the test, assertion or formal property that would confirm it (R-032). An
   `INFERENCE` bug goes into the test plan of step 9.
4. Give the item its result `pass`, `issue` or `not-assessable` and the related PB and F IDs.

`scripts/vlsit_rtl_deep_check.py` helps with the structural categories; its output is an input
to the analysis, not a substitute for it.

### 8. Review the artefacts

```powershell
<python> "<skill folder>/scripts/vlsit_artifact_scan.py" "<input folder>" --rtl "<rtl folder>" --spec "<spec.md>" --out artifacts.json
```

It finds every log and report, extracts the tool, version, date and the error, warning and
violation counts, and marks `STALE` every artefact older than the RTL or the specification it
claims to evidence (R-022, R-023). Read the logs that carry findings; a zero-finding log is
evidence only when it is current.

### 9. Propose additional tests and get approval

From the cross-check and the artefact review, propose a test plan: what to run, with which tool,
on which stimulus, and what it would prove. Present it as one list and wait for approval (R-024).
Then run the approved items and record the command, the tool version and the result. Never modify
the RTL or the specification.

### 10. Analyse and score

For each review area record the evidence, the gap, the risk and the owner of the fix: `RTL`,
`specification`, `verification`, `SDC/timing`, `synthesis environment` or `unknown`. Score the
areas and produce the table:

```powershell
<python> "<skill folder>/scripts/vlsit_scorecard.py" scorecard.json --out scorecard.md
```

The areas, weights and verdict thresholds are in
[reference/vlsit_scorecard_schema.md](reference/vlsit_scorecard_schema.md); the criterion for each
area is in [reference/vlsit_review_framework.md](reference/vlsit_review_framework.md).

### 11. Write the report and the matrix

Start from [reference/vlsit_report_template.md](reference/vlsit_report_template.md), which adds
the consistency matrix chapter to the specification-review skeleton. Every chapter has the
English block and then the Vietnamese block (R-013). The matrix has one row per requirement
(R-025) and the JSON schema is in [reference/vlsit_findings_schema.md](reference/vlsit_findings_schema.md).

```powershell
<python> "<skill folder>/scripts/vlsit_report_check.py" "REVIEW_<IP>_IMPL.md" --scorecard scorecard.json --matrix matrix.csv --inventory inventory.json --out findings.json
```

It fails on a missing chapter, an unpaired language block, a finding without a locator or
severity, a requirement missing from the matrix and a placeholder. It also fails a finding or
potential bug missing from the findings register (section 1.2 of the template), a register value
outside `Pending`, `Fix RTL`, `Update document`, `Waive` and `Need more info`, and a decided row
without the engineer name or a `YYYY-MM-DD` date (R-034). Re-run until `RESULT: PASS`.

### 11b. Publish the bugs and update the overall report

Publish every register row that needs a change or an answer as a bug and cite its ID in `Source ID` (R-035). Read [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md) for the folder, the names, the field mapping and the case where another step already recorded the bug. Ask for the IP root folder when it is not clear.

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" init --root <IP root> --ip <ip> --step impl_review
<python> "<skill folder>/scripts/vlsit_bug_report.py" add <IP root>/bug_report/vlsit_<ip>_impl_review.md --title "<title>"
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <IP root>/bug_report/vlsit_<ip>_impl_review.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_impl_review.md --source <vlsit_impl_<YYYY-MM-DD>.md>
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step impl_review
```

Run `add` once per bug and fill its table before `sync`. When nothing was found, run `init`, `check` and `summary` only. Fix every `ERROR`, and give the user the links of both reports.

### 12. Verify against the rules and report

Check every rule ID of [rule.md](rule.md): R-020, R-022, R-023, R-025 and R-030 to R-034 through the script
results, R-013 and R-014 through the report check, the rest by reading the report. Report to the
user: the artefacts reviewed and their dates, the static and behaviour mismatches, the verdict,
the number of review items with their results, the potential bugs with their severity and confidence, the five most important findings with their owner, the approved test plan and its result, the findings register count (engineer confirmed and
`Pending`, which the engineer must decide before sign-off), and what could not be assessed.

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1`, `scripts/vlsit_find_python.sh` | Step 2, and after a Python install |
| [`scripts/vlsit_spec_inventory.py`](scripts/vlsit_spec_inventory.py) | Step 4: the specification facts |
| [`scripts/vlsit_rtl_inventory.py`](scripts/vlsit_rtl_inventory.py) | Step 5: modules, ports, parameters, FSM and instances with `file:line` |
| [`scripts/vlsit_crosscheck.py`](scripts/vlsit_crosscheck.py) | Step 6: the static specification-to-RTL mismatch list |
| [`scripts/vlsit_artifact_scan.py`](scripts/vlsit_artifact_scan.py) | Step 8: every log and report with tool, version, date and staleness |
| [`scripts/vlsit_scorecard.py`](scripts/vlsit_scorecard.py) | Step 10: the weighted score and verdict |
| [`scripts/vlsit_report_check.py`](scripts/vlsit_report_check.py) | Step 11 and after any edit of the report |
| [`scripts/vlsit_rtl_deep_check.py`](scripts/vlsit_rtl_deep_check.py) | RTL analysis: latch, missing case default, blocking assignment in always_ff, multiple drivers, reset without a synchroniser |
| [`scripts/vlsit_review_report.py`](scripts/vlsit_review_report.py) | Final report `vlsit_impl_<date>.md`: `build` creates it, `check` verifies the review items, the potential bugs and the verdict and fix proposal of every finding |
| [`tests/vlsit_test_review_report.py`](tests/vlsit_test_review_report.py) | After changing `vlsit_review_report.py` |
| [`tests/vlsit_test_report_check.py`](tests/vlsit_test_report_check.py) | After changing `vlsit_report_check.py` or `vlsit_scorecard.py` (findings register) |
| `scripts/vlsit_bug_report.py` | Step 11b: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

## Reference

| File | Read it when |
|---|---|
| [reference/vlsit_review_framework.md](reference/vlsit_review_framework.md) | Step 10: the criterion, the common failures and the evidence per area |
| [reference/vlsit_standards_catalog.md](reference/vlsit_standards_catalog.md) | Step 7: the standard and the clause behind each behaviour rule |
| [reference/vlsit_scorecard_schema.md](reference/vlsit_scorecard_schema.md) | Step 10: areas, weights, score meaning and verdict |
| [reference/vlsit_findings_schema.md](reference/vlsit_findings_schema.md) | Step 11: the shape of `findings.json` and the matrix columns |
| [reference/vlsit_item_review_guide.md](reference/vlsit_item_review_guide.md) | Step 7b: building the review items, analysing the RTL behaviour and hunting potential bugs |
| [reference/vlsit_report_template.md](reference/vlsit_report_template.md) | Step 11: the bilingual report and matrix skeleton |
| [reference/vlsit_market_reference_ips.md](reference/vlsit_market_reference_ips.md) | Step 10, only if the market position area is scored |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Step 11b: folder, file names, bug fields, decisions and the overall report |

## Environment

Python 3.8 or later, standard library only. Optional Verilator, slang, Yosys or Icarus Verilog for
the tests the user approves; they are found in `PATH` or in an OSS CAD Suite folder. No network
access is required. Nothing is installed without the user's agreement.
