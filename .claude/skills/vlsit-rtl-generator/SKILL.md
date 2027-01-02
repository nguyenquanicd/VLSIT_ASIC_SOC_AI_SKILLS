---
name: vlsit-rtl-generator
description: Generate synthesizable SystemVerilog RTL from a design specification written in the VLSIT ASIC IP template, or modify existing RTL after the designer approves a change plan, under VLSIT_RTL_Design_Rule.md, then check it with a rule checker and lint and deliver a specification-based functional testcase suite. Use when the user asks to write, generate, create or fix RTL from a specification, or to bring RTL into line with the VLSIT RTL rules.
compatibility: Python 3.8 or later, standard library only, except the CSR step: openpyxl (approved by the user on 2026-10-28) and the APB-CSR-Generator repository. Windows or Linux, offline. Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python. Lint needs Verilator or slang, found in PATH or in an OSS CAD Suite folder; without one the skill still runs the rule check and reports that lint was not run. Nothing is installed without the user's agreement.
---

# VLSIT RTL generator

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Design Under Test (DUT); Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR); Clock-Domain Crossing (CDC); Value Change Dump (VCD); Application-Specific Integrated Circuit (ASIC); Finite-State Machine (FSM); Advanced Peripheral Bus (APB). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
This skill writes synthesizable SystemVerilog design RTL from a specification that follows the VLSIT ASIC IP specification template, or changes existing RTL after the designer approves a plan. Every file follows the VLSIT RTL design rules, and the result is checked by a rule-check script and by lint. It delivers a simulation testbench and at least ten integrated functional testcases. The approved specification defines the test behavior. Ask the designer to resolve open specification points.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the inputs (rules: R-003, R-007, R-046, R-061, R-002)
- [ ] 4a. Scan the specification and ask (rules: R-005, R-006, R-108)
- [ ] 4b. Plan the change (rules: R-008)
- [ ] 4c. Offer the reusable library (rules: R-037, R-049, R-050, R-051, R-052, R-053)
- [ ] 5. Write the RTL (rules: see step 5)
- [ ] 5b. CSR block (rules: see step 5b)
- [ ] 5c. Record the decisions in the specification (rules: R-046, R-053 to R-061)
- [ ] 6. Make the filelist and lint (rules: R-014, R-015, R-101, ELAB-395, R-100, R-104)
- [ ] 7. Check the whole set (rules: R-109)
- [ ] 8. Record deviations (rules: R-011)
- [ ] 8b. Specification-based simulation testbench (rules: see step 8b)
- [ ] 9. Verify against the rules and report (rules: R-016, R-001, R-015)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory, and step 9 checks the result against them by ID.

### 2. Find Python

Every script in `scripts/` is Python 3 and uses only the standard library. Locate a working Python before running any of them.

Windows:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

Linux and macOS:

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

It prints the full path of a working Python 3 (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not continue without Python and do not guess a path. Tell the user that Python 3 is needed and let them choose: install it themselves, or let you install it with `vlsit_find_python.ps1 -Install` (winget) or `vlsit_find_python.sh --install` (the system package manager). Run the install only after they agree, then run the locator again. `vlsit_find_python.sh --options` prints the install command for each Linux family.

### 3. Collect the inputs

Decide the mode from the request, and ask once for everything that is missing:

- **Generate** new RTL: the specification file (it must follow the specification template; when it is a specification folder, read the TOP file and every module specification linked in its section 14.2, and build each module from its own file, function blocks of section 4.1 included), an optional external rule file path (see R-003; the bundled VLSIT rule is the default), the output folder, the project name and the user name for the file headers (R-007).
- **Modify** existing RTL: the RTL folder, the request or the new specification, the old specification if there is one, the rule file path, the output folder and the same header values. Read [reference/vlsit_modify_existing_rtl.md](reference/vlsit_modify_existing_rtl.md) and continue at step 4b.

Also ask once whether the specification may be edited in place when implementation decisions are recorded in it (R-046, R-061, R-002): A, edit in place after saving a copy of the original in the output folder (recommended); B, write the updated copy to the output folder and leave the original unchanged; C, other.

Read the named external rule file or the bundled `reference/VLSIT_RTL_Design_Rule.md` now (R-003). If the request is unclear about which mode applies, ask.

### 4a. Scan the specification and ask (generate mode)

```powershell
<python> "<skill folder>/scripts/vlsit_spec_gaps.py" gaps "<spec.md>"
```

It lists the unresolved items as numbered gaps and exits 2 when a BLOCK gap exists. Show the BLOCK gaps to the designer and ask about each one that changes behavior, with the question format of [reference/vlsit_question_format.md](reference/vlsit_question_format.md) (R-005, R-006). Do not write RTL for an item that is still open. Repeat the scan after the answers until no BLOCK gap is left or the designer has declared the item not applicable. Use `vlsit_spec_gaps.py facts` to print the port, parameter, clock, reset and hierarchy tables when you need them; [reference/vlsit_spec_to_rtl_map.md](reference/vlsit_spec_to_rtl_map.md) says which section feeds which RTL decision.

Use the hierarchy in the approved spec and show its module list with port tables for the existing review before writing code (R-108). For fixes, modifications and rework, keep the current hierarchy unless the user requests a hierarchy change. Write each specified function block in its owning module with a descriptive group comment under CMT-01.

### 4b. Plan the change (modify mode)

Follow [reference/vlsit_modify_existing_rtl.md](reference/vlsit_modify_existing_rtl.md): baseline check, snapshot of the originals, a change plan, and the designer's approval before the first edit (R-008). When a sibling skill named `vlsit-rtl-spec-change-implementer` is installed, use its plan and gate.

### 4c. Offer the reusable library (generate and modify mode)

Before writing any module, look for functions that the reusable library `common_rtl` already provides. Read [reference/vlsit_reuse_guide.md](reference/vlsit_reuse_guide.md), then run:

```powershell
<python> "<skill folder>/scripts/vlsit_reuse_scan.py" scan "<spec.md>" --lib "<path of common_rtl>"
```

The script ranks candidate modules by keywords; judge whether each is equivalent from its function, ports, parameters and behavior (R-037). Ask about each equivalent candidate using R-049, explain the trade-offs and recommend reuse (R-050), and follow the answer under R-051 and R-052. Ask for the path of `common_rtl` when the script cannot find it (R-053).

### 5. Write the RTL

Read the frequency and combinational-depth targets of section 13.1 and the deep-path decisions of section 13.2 first, and build each data path within its depth target as section 13.2 decides, without adding port-visible latency the specification does not define (R-104). A missing target is a BLOCK gap: ask the designer.

Write the modules leaf first and the top last, one module per file, into the output folder (R-009, R-018). Before each module read the matching example in [reference/rtl_example/](reference/rtl_example/) and write the module in its structure and style (R-020): an FSM follows `m_moore_fsm_example.sv` when its outputs depend on the state only and `m_mealy_fsm_example.sv` when they also depend on the inputs. Start each file from [reference/templates/vlsit_rtl_skeletons.md](reference/templates/vlsit_rtl_skeletons.md) and follow the rule file. After each module run the rule check and correct it before the next one:

```powershell
<python> "<skill folder>/scripts/vlsit_rtl_check.py" check "<output folder>" --top <planned top module>
```

Once the top file is written, add `--ip-name "<TOP HDS ip_name>"` to check the exact top name against the specification.

Write the top last, with its interface, parameters, declarations and instances only (R-109, HIE-02): an inverter, an AND of two enables or a multiplexer between two children also belongs in a child module. Use `--top` to name the IP integration top. Functional logic at that top is an HIE-02 error in every mode. Write every selection of three or more branches as `case` or `casez`, never as an `if` / `else if` chain (R-019), and assign each signal of a process from one selection statement only, never from several independent `if` statements (R-107, COM-13). Read [reference/vlsit_latch_examples.md](reference/vlsit_latch_examples.md) before the first `always_ff`, and give every register a load outside its reset branch that exists in every parameter configuration: a pulse gets a per-clock default of 0 before its conditional set, a register of an optional feature loads its reset value when the feature is off or lives in the generate branch of the feature, a sticky flag gets its specified clear (R-100; `m_cmd_pulse_example.sv` shows the three forms). Prefer direct RTL for simple one-use expressions; document every function and use it only when reuse or a clear abstraction justifies it (R-044). Pass every module signal a function needs as an `input` argument and never read a port, `w_*` or `reg_*` inside a function by name; keep every variable index in range in every configuration (R-102, COM-06, COM-12): equivalence tools stop on both. Name fixed protocol encodings with `LPARA_` localparams; reserve `PARA_` parameters for choices the specification makes configurable (R-045). Apply ARI-05 and R-099 to remainder behavior. Use bounded, resource-efficient logic in place of `%` or `%=`, and document why the replacement preserves the specified behavior. Fix every ERROR (R-012). Keep a list of the WARN and INFO findings for the report (R-013). Keep testbenches and assertions out of the design files (R-010).

### 5b. CSR block (only when section 11 of the specification has a workbook)

Read [reference/vlsit_csr_generator.md](reference/vlsit_csr_generator.md) first. Generate from the workbook and do not hand-edit the output (R-039, R-073 to R-075). Find the generator, check the workbook and generate into the `csr` folder:

```powershell
<python> "<skill folder>/scripts/vlsit_csr_generate.py" locate
<python> "<skill folder>/scripts/vlsit_csr_generate.py" generate "<workbook.xlsx>" --sheet CSR|ASYNC_CSR --out "<output folder>/csr" --project "<project>" --author "<user> (user)"
<python> "<skill folder>/scripts/vlsit_csr_generate.py" verify "<output folder>/csr"
```

`generate` compares the workbook with the specification skill's register conventions and prints `WARN R-043`; use `--strict-names` when those conventions apply and include every warning in the report (R-043, R-086 to R-087). The generator must be version 2.4 or newer for repeated registers; the helper chooses the newest discovered version unless `--generator` or `VLSIT_CSR_GENERATOR` is set explicitly. A workbook using `Register Event Sideband` requires generator 2.5+ (embedded) or 3.0+ (canonical). A workbook using `wo` fields requires hardware-clear support: 2.7+ (embedded) or 3.2+ (canonical). Use the sheet that section 11.1 names (`CSR` for one clock, `ASYNC_CSR` when the APB clock and the register clock differ); the generated module has parameter `PARA_ASYNCHRONOUS` and, for each repeated `PARAMETERIZED` group, `PARA_<BASE>_COUNT`, which the instance sets by name (R-079). When `locate` fails, ask the designer for the generator folder (the submodule `APB-CSR-Generator` of `VLSIT_RTL_Generator_AI_Model`, or the repository `https://github.com/nguyenquanicd/APB-CSR-Generator`). The script checks workbook limits, generates in a work folder, compares generated ports with the workbook, renames `m_csr_sync` to `m_vlsit_csr_sync`, writes the adapter and creates `CSR_GENERATED.md` and `filelist_csr.f`. For asynchronous CSR, connect the adapter to the library wrapper, list sources in the required order and verify both branches (R-079 to R-081). Then instantiate the generated module once and connect every port, clock, reset, parameter and synchronized field signal as required by R-042 and R-082 to R-085. Before you write or regenerate the CSR, ask the designer whether to change the version numbers of `<prefix>_version` (offset `0x0`, `ver_major` [31:16], `ver_minor` [15:0]); without a change keep the numbers of the specification or `0x0001` / `0x0000`, and drive both version ports from an `m_vlsit_tie` instance whose value is one local parameter (R-103). Check generated files in the `csr` folder with the rule checker and lint (R-040); use version 2.0 or newer (R-077), and remediate findings at the workbook or generator source (R-076), never by editing generated RTL (R-073).

### 5c. Record the decisions in the specification

After every answered question that chooses how a function or feature is implemented (steps 4a, 4c, 5), update the specification before the next module (R-046, R-053 to R-061). Follow [reference/vlsit_spec_feedback.md](reference/vlsit_spec_feedback.md): record the DEC row, updated behavior and example, waveform or diagram, requirement and test rows, and DEC ID in the RTL header. Make the waveform and diagram with the sibling `vlsit-asic-ip-microspec` skill (`vlsit_waveform_svg.py`, `vlsit_spec_diagram.py`) when installed; otherwise write the WaveJSON source and a cycle table and say that the SVG was not rendered.

### 6. Make the filelist and lint

```powershell
<python> "<skill folder>/scripts/vlsit_lint_rtl.py" filelist "<output folder>" --out "<output folder>/filelist.f" --top <top module>
<python> "<skill folder>/scripts/vlsit_lint_rtl.py" lint "<output folder>/filelist.f" --top <top module>
```

Fix every lint error and run lint again (R-014); a latch finding is a lint error (COM-07), so give every always_comb signal a default at the top of the process. When the script exits with 3 there is no lint tool: continue, mark lint as not run, give the designer the install options it printed, and install nothing unasked (R-015). Read [reference/vlsit_lint_and_install.md](reference/vlsit_lint_and_install.md) to judge the warnings.

Apply ARI-06, COM-07 and COM-12/P35 even with a custom project rule file. Reject `===`, `!==`, `==?` and `!=?` in synthesizable code. Use sized binary comparison or an explicit mask. Inspect every read and write for the full vector or array bounds, including each dimension and each indexed slice. Require a guard or a proven bound for runtime indexes. Elaborate and lint the approved configuration matrix with every legal option and synthesis branch represented. Treat latch and confirmed out-of-range findings as errors, with no waiver. Keep per-configuration evidence.

Elaborate the default, all legal parameter options and synthesis branches (R-101). Use the approved configuration matrix, not the binary sampling shortcut, for sign-off of parameterized RTL:

```powershell
<python> "<skill folder>/scripts/vlsit_param_elab_check.py" "<output folder>/filelist.f" --top <top module> --matrix "<approved configurations.json>" --out "<output folder>/param_elab"
```

For R-110, use the approved section 11.3 capability contract. Drive RO capability CSR inputs from the effective parameters of the instance. Run bus readback and write probes in the default build and legal overrides, then require `vlsit_capability_check.py "<CSR JSON>" --results "<measured capability results JSON>"` to pass before delivery. Keep the simulator build/run commands, logs and actual parameter overrides with the results. Use the wrapper's bus for wrapper-owned capabilities. See [the capability contract and evidence format](reference/vlsit_capability_registers.md).

Use the matrix format described by `vlsit_param_elab_check.py --help`. Put branch-specific defines in the rows. Supply `--file "<cells>\VLSIT_CELL_*.sv"` when library models are needed. Run lint for every row using its `--param NAME=VALUE` and `--define NAME[=VALUE]` options and a separate log. For each row review lint and elaboration findings and show that no latch cell survives before optimization. Static selection checks do not prove dynamic bounds. Record the range proof or guard and boundary checks for every unresolved dynamic access. Correct every finding with the forms of R-100 and run it again until `RESULT: 0 findings`. Exit code 3 means yosys with the slang plugin is missing: say so in the report as for lint (R-015).

Then measure the combinational depth for each clock domain of section 13.1 (R-104):

```powershell
<python> "<skill folder>/scripts/vlsit_logic_depth.py" measure "<output folder>/filelist.f" --top <top module> --max-depth <target levels> --clock <clock ID> --out "<output folder>/logic_depth" --json "<output folder>/logic_depth/<clock ID>.json"
```

Exit 1 means a stage above its target: restructure or pipeline that path within the specified latency and measure again; if it cannot meet the target, ask the designer with options. Exit 3 means yosys is not available: report the depth as not measured. The level count of a generic-gate netlist is an early estimate, not a timing result.

### 7. Check the whole set

Run `vlsit_rtl_check.py check` once more on the final folder with `--top <actual top module> --ip-name "<TOP HDS ip_name>"` (R-109). The name must be `m_<ip>` and all pure RTL (functional logic) belongs in child modules. Supply the IP name independently from the HDS, including when checking existing RTL. Use `--report` if the designer wants a file, and run `vlsit_rtl_check.py coverage` to list the rules that only a person can check. Go through those manual rules on the code and note the result of each one.

### 8. Record deviations

Write the reason in the module header for every deviation from a SHOULD rule (R-011).

### 8b. Specification-based simulation testbench

Read [reference/vlsit_testbench_guide.md](reference/vlsit_testbench_guide.md). Draft and revise the plan and tests in a specification-only context before integration. Use only the approved specification and incorporated protocol clauses, including for interface assumptions and expected behavior. Ask the designer for missing facts (R-022, R-023). Before finalizing the plan, ask whether code coverage is requested and which supported metric; measure and report a baseline before asking for a target the designer has not supplied (R-047).

Generate at least ten distinct integrated testcases and cover every primary function through executable checks. In each required case, check how functions interact in one sequence. Give every testcase a structured software or transaction flow header, verification method and at least five distinct executable checks (R-048, R-095). Put at least 20 assertions on each standard protocol and assertions relating converted interfaces, count their hits, and make the run fail when an enabled assertion fails or a required assertion never fires (R-024, R-025).

Save the testbench beside the RTL. Demonstrate fault detection with a baseline and controlled negative run per case. Retain a waveform for each testcase and a ledger for named engineer review of every testcase and waveform. Apply INTEGRITY_HOLD to confirmed false PASS, fabricated evidence or weak tests presented as effective (R-096 to R-098).

When a check or assertion fails and the cause is unclear, give the designer the analysis in the guide and wait before editing (R-026). Save all planned simulation waveforms, compare them in `waveform_compare.md` and explain non-matching results (R-033, R-088 to R-091). For designs with CDC, run the synthesis and metastability-model branches with at least three seeds; keep the defined branch labels and report a missing model as a gap (R-034, R-092 to R-094). Only the specified `VLSIT_SYNTHESIS` branch is excluded from RTL checks; report its warnings and check code under other macros normally (R-027, R-086 to R-089).

Describe the testbench in one design verification specification, `<verification folder>/dv_spec.md`, from `reference/templates/vlsit_dv_spec.md.tpl` (R-105): scope and DUT boundary, the environment and testbench-structure diagrams in draw.io with SVG exports, every component with its function and its interface signals, the independent build flow with its own filelist and one command per configuration, the testcase structure and how to write a testcase (reusable tasks, replayable seed, self-checking), the assertion and checker architecture with hit counting, the scoreboard or reference model, the coverage strategy, the regression with the synthesis and metastability branches, and the traceability from requirement to testcase to check. Fold the test plan, the waveform comparison summary and the results into it; write "Not applicable" with the reason for a section a small testbench does not need. Check it with `vlsit_dv_spec_check.py --issue design` before the first run and `--issue as-built` after it.

Record every defect and every R-026 analysis in `bug_report/vlsit_<ip>_rtl_generation.md` below the IP root (R-106); [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md) holds the names, the fields and the commands: one table per bug with reproduction, symptom, root cause at `file:line`, evidence, classification, proposed action and conclusion, and `Engineer Confirmation` = `Pending`. The designer decides `Fix RTL`, `Update document`, `Waive` or `Need more info` and fills Engineer, Date and Resolution; make no change for a bug before that decision. Create it with `vlsit_bug_report.py init --step rtl_generation`, extend it with `add` and `sync`, and check it with `check`, and with `--require-confirmation` before declaring the delivery complete. Then run `vlsit_bug_report.py summary --step rtl_generation`, also when no bug was found, to update `spec/VLSIT_<IP>_BUG_REPORT.md`.

### 9. Verify against the rules and report

Check the result against every rule ID in [rule.md](rule.md). Run the checks that name a script, and inspect the rest by hand. Report by rule ID (R-016): rules failed, justified, clean by script, covered by lint, inspected by hand, and what was not run, with the commands the designer can repeat. Say plainly if lint did not run (R-001, R-015).

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_spec_to_rtl_map.md](reference/vlsit_spec_to_rtl_map.md) | Step 4a: which specification section decides which part of the RTL, and typical gaps |
| [reference/vlsit_question_format.md](reference/vlsit_question_format.md) | Step 4a: wording of a question with options and examples |
| [reference/vlsit_spec_feedback.md](reference/vlsit_spec_feedback.md) | Step 5c: how to write an answered implementation decision back into the specification, with the example, waveform and test row |
| [reference/vlsit_modify_existing_rtl.md](reference/vlsit_modify_existing_rtl.md) | Step 3 and 4b: the mode and the procedure for existing RTL |
| [reference/templates/vlsit_rtl_skeletons.md](reference/templates/vlsit_rtl_skeletons.md) | Step 5: header, leaf module, FSM and top skeletons |
| [reference/vlsit_csr_generator.md](reference/vlsit_csr_generator.md) | Step 5b: what the generator builds, its limits, the APB behavior and the integration points |
| [reference/vlsit_lint_and_install.md](reference/vlsit_lint_and_install.md) | Step 6: running lint, reading warnings, install options |
| [reference/vlsit_reuse_guide.md](reference/vlsit_reuse_guide.md) | Step 4c: how to judge a library candidate, the wording of the reuse question with its advantages, what to do after the answer |
| [reference/vlsit_testbench_guide.md](reference/vlsit_testbench_guide.md) | Step 8b: source of checks, integrated testcase design and engineer review, coverage selection, assertions, failure analysis, waveform evidence, both branches of a crossing, the design verification specification and the bug report |
| `reference/templates/vlsit_dv_spec.md.tpl` | Step 8b: writing the testbench's single design verification specification (R-105) |
| `reference/rtl_example/m_moore_fsm_example.sv` | Step 5: example of a Moore FSM (current-state process, next-state process, state-only output process) |
| `reference/rtl_example/m_mealy_fsm_example.sv` | Step 5: example of a Mealy FSM (outputs depend on the state and the inputs) |
| `reference/rtl_example/m_cmd_pulse_example.sv` | Step 5: registers with a load in every build - command pulse with a per-clock default, optional counter, sticky status with its clear (R-100) |
| [reference/vlsit_latch_examples.md](reference/vlsit_latch_examples.md) | Step 5, before the first `always_ff`: the forbidden forms that made a latch in delivered RTL and their correct forms (COM-07, R-100, R-101) |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Step 8b: folder, file names, bug fields, decisions and the overall report |

When an example is added or changed, check it with `vlsit_rtl_check.py check reference/rtl_example` and lint it, and fix the example if it breaks a rule (R-021).

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>` (use `\` in the path on Windows). The Python scripts run the same way on Windows and Linux.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_spec_gaps.py` (`gaps`, `facts`) | Step 4a: find what the specification leaves open, print its tables |
| `scripts/vlsit_reuse_scan.py` (`list`, `scan`) | Step 4c: catalog of the library `common_rtl` and the candidates for the functions of a specification |
| `scripts/vlsit_rtl_check.py` (`check`, `coverage`) | Steps 5, 7: check the mechanical rules; list what stays manual |
| `scripts/vlsit_csr_generate.py` (`locate`, `generate`, `verify`, `ports`) | Step 5b: run APB-CSR-Generator on the CSR workbook, adapt its synchronizer, write the manifest, check the files are unedited |
| `scripts/vlsit_lint_rtl.py` (`tools`, `filelist`, `lint`) | Step 6: find lint tools, write `filelist.f`, run lint |
| `scripts/vlsit_param_elab_check.py` | Step 6: elaborate reviewed parameter and define configurations with yosys-slang and report latch, bounds and never-loaded register findings (R-101) |
| `scripts/vlsit_logic_depth.py` (`measure`, `parse`) | Step 6: synthesize to generic gates with yosys, measure the deepest combinational path and compare it with the section 13.1 target (R-104) |
| `scripts/vlsit_sim_evidence.py` (`plan`, `check`, `cdc`) | Step 8b: list the waveform plan, check the waveform evidence folder and the logs of both simulation branches of a crossing |
| `scripts/vlsit_dv_spec_check.py` | Step 8b: `--issue design` before the first run, `--issue as-built` after it; checks the structure and completeness of the testbench's `dv_spec.md` (R-105) |
| `tests/vlsit_test_dv_spec_check.py`, `tests/vlsit_test_bug_report.py` | After changing either check script or its template |
| `scripts/vlsit_approved_packages.txt` | Not run: the record of the third-party packages the user approved (openpyxl for `vlsit_csr_generate.py`); `vlsit_skillkit.py validate` reads it |
| `scripts/vlsit_bug_report.py` | Step 8b: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

Exit codes: `vlsit_spec_gaps.py` 0 no BLOCK gap, 2 gaps; `vlsit_rtl_check.py` 0 pass, 1 errors, 2 bad input; `vlsit_lint_rtl.py` 0 pass, 1 lint errors, 2 bad input, 3 no lint tool; `vlsit_sim_evidence.py` 0 pass, 1 findings, 2 bad input; `vlsit_logic_depth.py` 0 within the target, 1 above, 2 bad input, 3 no yosys; `vlsit_csr_generate.py` 0 done, 1 findings, 2 generator or file not found, 3 openpyxl missing; `vlsit_reuse_scan.py` 0 done, 2 library or specification not found.

## Output

All deliverables are saved in the output folder the user names (R-018): the `.sv` files, `filelist.f`, the lint logs, the rule-check report if one was asked for, and the testbench folder with the test plan, source headers, check outcomes, fault qualification, engineer review ledger and available simulation logs, the evidence folder `waveforms_sim`, and for a design with a crossing the logs of the synthesis branch and of the metastability runs. The final message gives the folder, the file list, the top module, the rule-ID report and the commands that reproduce the checks.

## FSM draw.io example

Compare the [Moore transfer controller](reference/examples/vlsit_fsm_moore_transfer.drawio) with [the bundled Moore SystemVerilog example](reference/rtl_example/m_moore_fsm_example.sv). The diagram shows normal state transitions and reset. The SystemVerilog example also defines recovery for an invalid state encoding. When you draw an FSM, draw it with `vlsit-asic-fsm-draw`: each transition arrow is straight or curved by context (straight where the path is clear, curved for self-loops, two-way pairs, skips and detours) so the diagram stays compact and passes its geometry checks.
