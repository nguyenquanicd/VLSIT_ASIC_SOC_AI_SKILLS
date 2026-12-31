---
name: vlsit-formal-verification
description: Plan formal verification of an ASIC IP from its design specification alone, check compliance with the standards it follows, write the test plan and the SVA limited to the keywords of the chosen formal tool, then run a tool the user supplies after the plan is approved. Use when the user asks to plan, write assertions for or run formal verification of an IP.
compatibility: Python 3.8 or later using the standard library only, on Windows or Linux. Windows PowerShell 5.1 (Windows) or POSIX sh (Linux, macOS) is used only to locate or install Python. A formal tool is needed only for the run step, and the network only to download a standard or a tool the user approved.
---

# Formal verification

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: SystemVerilog Assertions (SVA); Register-Transfer Level (RTL); Application-Specific Integrated Circuit (ASIC); Intellectual Property (hardware IP) (IP). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
This skill turns a design specification into a formal verification plan and a set of SVA properties, and after the user approves the plan it runs a formal tool and reports the result in detail. The only design input is the specification: it needs no RTL to plan or to write the properties. It does not write or change RTL, and before the plan is approved it runs the formal tool only to probe the tool build on the skill's own sample designs, to compile the property code against a stub made from the specification and, when RTL exists, to load the real project without checking any property. The property code it hands over has been compiled by the tool (R-046).

Three ideas run through the workflow. First, every SVA keyword must belong to the subset that the chosen tool accepts (groups allowed, opt-in and forbidden, in a tool profile). Second, a design that claims an industry standard is checked against that standard unless its specification states a limitation. Third, each specified behavior becomes one long, integrated property, not many small ones.

Reply to the user in the language they use. The plan, the SVA and the report are in English.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Collect the inputs, the tool and the profile (rules: R-004, R-019, R-020, R-028, R-003, R-038, R-021)
- [ ] 4. Extract the specification facts (rules: R-004, R-006)
- [ ] 5. Review the specification in depth (rules: R-035, R-036, R-004, R-037)
- [ ] 6. Standards and compliance (rules: R-007, R-008, R-011, R-009, R-010)
- [ ] 7. Write the test plan and the SVA (rules: see step 7)
- [ ] 8. Check the plan, the SVA and the inventory (rules: R-040, R-023, R-013, R-046, R-032, R-029)
- [ ] 9. Load the project and get the plan approved (rules: R-027, R-048, R-028, R-046)
- [ ] 10. Run the tool (rules: R-029, R-028, R-044, R-030, R-032, R-020)
- [ ] 11. Report the result (rules: R-031, R-030, R-039, R-043, R-045)
- [ ] 12. Measure the strength of the properties (rules: R-041, R-028)
- [ ] 12b. Publish the bugs and update the overall report (rules: R-051)
- [ ] 13. Verify against the rules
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

### 3. Collect the inputs, the tool and the profile

Ask, in the question format of [reference/vlsit_question_bank.md](reference/vlsit_question_bank.md) (options with explanations and an open choice, R-004): the specification file and its revision, a new output folder, the formal tool, and the development profiles the tool build supports (R-019). Look for an installed tool:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_run.py" find-tool
```

If a Q3AFORMAL executable is found or the user gives one, use the profile [reference/vlsit_tool_profile_q3aformal.json](reference/vlsit_tool_profile_q3aformal.json) and read [reference/vlsit_tool_profile_q3aformal.md](reference/vlsit_tool_profile_q3aformal.md). To confirm that the build accepts exactly what the profile says, run the probes into a new work folder; a mismatch is fixed in the profile before any SVA is written (R-020). This probe and the compile check of step 8 are the only tool runs allowed before the approval, because neither reads the user's RTL (R-028):

```powershell
<python> "<skill folder>/scripts/vlsit_formal_run.py" probe --exe "<tool>" --probes "<skill folder>/reference/vlsit_tool_probes_q3aformal.json" --work "<new folder>"
```

When the RTL exists, find which profile can load it before choosing the development profiles, because that profile limits the keywords of the properties. This reads the RTL only to see its language constructs; the properties still come from the specification (R-003). Run it before the plan is written and keep its output for the plan (R-038). Do not add `--exe` here, because that runs the tool before the approval (R-028):

```powershell
<python> "<skill folder>/scripts/vlsit_formal_rtl_profile.py" <rtl files or folders>
```

If the user has another tool, ask for its documentation and build its profile as a copy of the JSON file (R-021); validate it with `vlsit_sva_lint.py profile-check`. If the user has no tool yet, do not stop: plan and write the SVA with the Q3AFORMAL profile, and at the run step suggest the tool (step 10). Write the profile choice and the user's confirmation into the plan.

### 4. Extract the specification facts

```powershell
<python> "<skill folder>/scripts/vlsit_formal_spec.py" extract "<spec>" --json "<output>/spec_facts.json"
```

It lists the ports with direction and width, clocks, resets, parameters, requirement IDs, limitation lines and the standards that the text names, each with its line. Read the specification itself to complete and correct the list; the script finds candidates. Ask about every gap or ambiguity that changes a property (R-004). Record each stated limitation as an excluded item (R-006).

### 5. Review the specification in depth

Read [reference/vlsit_spec_review_guide.md](reference/vlsit_spec_review_guide.md). The review asks whether an exact property can be written from each sentence of the specification (R-035):

```powershell
<python> "<skill folder>/scripts/vlsit_spec_review.py" scan "<spec>" --json "<output>/spec_scan.json"
<python> "<skill folder>/scripts/vlsit_spec_review.py" init --scan "<output>/spec_scan.json" --out "<output>/<design>_spec_review.md" --title "<design>" --spec-name "<spec file>" --date <YYYY-MM-DD>
```

The scan lists candidates; read the whole specification against the checklist, add what no pattern finds, drop what does not apply, and replace every `<<FILL ...>>` with facts of this design. Each finding gives the locator, what is missing, **why it matters for the SVA** (the property it blocks or distorts), the **risk if the specification is not updated** (the wrong result that follows), the information requested, a suggested specification text, the interim handling and a severity (R-036). Check and show the report:

```powershell
<python> "<skill folder>/scripts/vlsit_spec_review.py" check "<output>/<design>_spec_review.md"
<python> "<skill folder>/scripts/vlsit_spec_review.py" status "<output>/<design>_spec_review.md"
```

Give the report to the user and ask them to answer or to update the specification, with the questions in the format of the question bank (R-004). Record each answer in the finding's `Resolution` field; after the user updates the specification, run steps 4 and 5 again on the new revision. No property rests on an open Blocker (R-037); for a Major or Minor finding that stays open, record the interim assumption and go on.

### 6. Standards and compliance

Read [reference/vlsit_standards_compliance.md](reference/vlsit_standards_compliance.md). Confirm with the user which standards the design follows and their revisions (R-007), then:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_spec.py" standards "<spec>" --docs "<folder of the user's standard documents>"
```

For each standard without a document, ask the user to provide it; when the user has none, propose a download (file, source, size, licence) and download only after approval (R-008, R-011). Build the compliance matrix: every checkable rule of the standard gets a property with its clause (R-009, R-010), except the rules that a limitation of the specification excludes, recorded as `Not verified` with the locator.

### 7. Write the test plan and the SVA

Build the R-052 matrix from [reference/vlsit_formal_configurations.json.tpl](reference/vlsit_formal_configurations.json.tpl). Record all legal options with their spec locators and choose legal combinations that exercise every option and every combination required by the specification. Give every planned configuration the complete parameter assignment and the inventory and result paths of each profile group. Use relative paths from the matrix folder. Include the matrix in the approved plan with its option and configuration tables. Confirm ambiguous legal values and combinations during specification review.

Read [reference/vlsit_test_plan_template.md](reference/vlsit_test_plan_template.md) and [reference/vlsit_sva_style_guide.md](reference/vlsit_sva_style_guide.md). Write `<design>_formal_test_plan.md` with the sections of R-012 (the review findings and their resolutions are its section 3), the property inventory CSV and the SVA file (`<design>_formal.sv`). Write the SVA in a wrapper around the design (R-047); start it from the port table, giving a value to each parameter that a width uses:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_sva.py" scaffold --facts "<output>/spec_facts.json" --design <design module> --param <NAME> <VALUE> --out "<output>/<design>_formal.sv"
```

Fill it with: one explicit clock per property (R-025), labels `as_`, `am_`, `c_` (R-026), signals as the ports of the wrapper (R-027), reset as explicit conditions (R-022), assumptions only on inputs with their source (R-014), a cover for every assertion (R-015) written as a scenario that really happens (R-040), reference models listed with their specification locator (R-042), and each behavior as one long integrated property (R-023). Put the profile and the limiting constructs from step 3, and the start state of every run, into the formal configuration section (R-038, R-044). Create the inventory with `vlsit_formal_inventory.py init`, then fill it:

- a cover has the same `plan_id` as the assertions it activates, and the same run setup (`mode`, `engine`), because only then does it count for them (R-039);
- `instance` names the instance of a property that lives in a bound monitor (empty in the wrapper form);
- `required_depth` and `depth_reason` are filled for every assertion planned with a bounded engine (R-043).

For `events` rows with a bounded engine write each assertion and assumption as a one-cycle check on reference registers (R-049), and state what a pulse on an asynchronous reset can still do (R-050).

If the user's profile or confirmation allows an opt-in group, put the properties that use it in a separate group, because the tool checks them with a different command (R-019).

Rank formal checks by the defects they can expose. Use the specification to target boundary values, saturation and wrap, reset during activity, simultaneous event priority and backpressure or timeout when applicable. For each target, name the plausible defect, write a property that fails on the wrong outcome and a cover that demonstrates activation under the same setup (R-013, R-015, R-039, R-040).

### 8. Check the plan, the SVA and the inventory

For R-053, check that assumptions use the reviewed signals at the DUT boundary and that the SVA, RTL, project and tool scripts contain no internal force or assumption:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_constraints.py" <SVA, RTL and project files> --top <formal top> --facts "<output>/spec_facts.json"
```

Review indirect constraints and macro-generated or tool-specific syntax. If an internal override is necessary for diagnosis, stop before applying it. Present the affected requirement and signal, legal alternatives, reason and effect on proof or reachability. Ask the user to decide. Record the approved diagnostic exception as described in [reference/vlsit_formal_constraint_approval.md](reference/vlsit_formal_constraint_approval.md), then use `--constraint-exception` with compile, load, approve and run for that diagnostic. Continue with a clean project for sign-off.

Before approval, require `vlsit_formal_config.py "<matrix.json>"` to exit 0. Review the declared domain, the legality of each combination and each inventory's applicable assertions and covers against the specification.

```powershell
<python> "<skill folder>/scripts/vlsit_sva_lint.py" check "<sva>" --profile "<profile>" --ports "<output>/spec_facts.json" --emit "<output>/lint.json"
<python> "<skill folder>/scripts/vlsit_formal_inventory.py" check "<inventory>" --requirements "<requirements file>" --sva-emit "<output>/lint.json"
<python> "<skill folder>/scripts/vlsit_formal_inventory.py" check-plan "<plan>"
```

Add `--allow-profile <name>` to the lint only for an opt-in profile the user confirmed. Fix every `ERROR` (`COVER-SHAPE` is a cover that can be true without its scenario, R-040); read each `WARN` (`SMALL`: the property should absorb more of its behavior, R-023; `INPUT-ONLY`: the cover shows only stimulus, R-040; `DUPLICATE`: two properties have the same body). The requirements file has one requirement ID per line, and `ID | Not required (confirmed by user, YYYY-MM-DD): reason` for an excluded one (R-013). To feed the existing verification flow, export the formal rows with `vlsit_formal_inventory.py to-vplan`.

Then compile. The lint does not know widths or types, so only the tool decides whether the SVA compiles (R-046). The script builds a stub of the design from the port table, loads the property files and starts the real command of every assert and cover row with a small bound; it reads no RTL:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_sva.py" compile --exe "<tool>" --facts "<output>/spec_facts.json" --design <design module> --sva "<sva>" --inventory "<inventory>" --out-dir "<output>/compile"
```

Add `--profile Q3A-P0-R0.10` when the `prove` rows need it. Compile each group that has its own file (an opt-in group) in its own folder. Fix every rejection and compile again; never delete or weaken a property to make it compile without telling the user (R-032). A verdict on the stub means nothing. When the user has no tool yet, offer the download (R-029); if they decline, say plainly that the SVA is not compiled.

### 9. Load the project and get the plan approved

When RTL exists, build the tool project now, not after the approval (for Q3AFORMAL a `.q3a` manifest with `top <design>_formal` (the wrapper), the RTL sources, `property_source` for the SVA file, the start-state lines, any `define` or `parameter` line and the `option profile` line of an opt-in group; the RTL file list and any port name mapping come from the user, R-027). Copy the sources into the output folder and load the project. No property is checked (R-048):

```powershell
<python> "<skill folder>/scripts/vlsit_formal_run.py" load --exe "<tool>" --project "<project.q3a>" --inventory "<inventory>" --facts "<output>/spec_facts.json" --out "<output>/load.json"
```

Fix every diagnostic and load again; the script prints a hint for the usual ones (a library or cell file missing from the file list, simulation-only code behind a macro, an output port left out of an instance). Never edit the user's files: change a copy only when the behavior stays the same, and write every difference into the plan. If the diagnostic shows that the profile cannot read the design, change the profile and go back to step 7.

Then present the plan, the SVA and the inventory to the user: the facts, the standards and the compliance matrix, the properties and covers, the reference models, the configuration, the start state and the bounds, the open questions, and what the proof will not show. Ask for approval with options (approved, approved with changes, not approved). On approval, record it, with the approver and the date, in the plan (R-028) and in the approval file:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_run.py" approve --plan "<plan>" --sva "<every file with properties or models>" --inventory "<inventory>" --compile "<output>/compile/compile.json" --load "<output>/load.json" --approver "<name as the user gave it>" --out "<output>/approval.json"
```

The approval holds for that exact plan, property code and inventory (the `status` and `evidence` columns, which a run fills, may change): after any other edit the run refuses, and the user approves again (R-028). `approve` refuses when the compile records do not cover every property file and every assert and cover row. Give several records after `--compile` for several groups. `--not-compiled "<reason>"` records a plan without a tool; such an approval cannot run in Q3AFORMAL (R-046). `--not-loaded "<reason>"` replaces `--load` when there is no RTL yet or the profile has no listing command (four-state). The approval also holds for the loaded project file: a new source, define, parameter or start-state line needs a new load and a new approval, while a fix inside an RTL file is rerun under the same approval and reported.

### 10. Run the tool

Run each approved configuration and profile group into its own results folder. Set every tracked parameter explicitly in the Q3AFORMAL manifest (or with matching load/run overrides in supported modes). A custom tool must emit the actual parameter map as string values in `run_configuration.parameters` in each property's JSON result. Run the full planned property inventory for each matrix entry. Keep targeted `--only` reruns as diagnostic evidence and use a full run for the matrix.

Read [reference/vlsit_tool_install_q3aformal.md](reference/vlsit_tool_install_q3aformal.md). If the user gave a tool (a path or a link) use it. If the user has none, suggest Q3AFORMAL with its GitHub link and ask whether to download and install it, stating the file, source, size and licence; proceed only on a yes (R-029). Use the project of step 9; when the RTL arrived only after the approval, build it as in step 9, load it and ask for approval again. To confirm the profile in the tool with `vlsit_formal_rtl_profile.py <rtl> --exe <tool> --top <module> --clock <signal> --work <new folder>`; if it names another profile than the plan, update the plan and ask for approval again (R-028). Then run:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_run.py" run --exe "<tool>" --project "<project.q3a>" --inventory "<inventory>" --plan "<plan>" --approval "<output>/approval.json" --facts "<output>/spec_facts.json" --out-dir "<new results folder>" --engine pdr --timeout-ms 600000
```

It refuses to run without a valid approval (exit 3), and it first loads the real project once: when the design and the wrapper do not fit (a port name or a parameter), it prints the diagnostic and runs nothing (exit 2); correct the wrapper, compile and ask for approval again. Bounded Event Mask rows run with `--model cone` (cone of influence), which needs far less memory; `--event-model full` switches it off. The Event Mask commands read no `--parameter`, so write `parameter NAME VALUE` in the project. A row that ends `RESOURCE_LIMIT` is neither a pass nor a failure: check the free memory, close what the user agrees to close and rerun only those rows with `--only` into a new folder. For a failed Event Mask row the script writes the waveform `<property>.vcd`; read it before blaming the design, because the first suspects are the property's reading of the specification and the environment. It also refuses a `prove` or `events` run whose project declares no start state (R-044): add the `reset` or `initial` line that the profile accepts (see the tool profile document); use `--no-state` only for a design without state, and `--any-start-state "<reason>"` only when no directive is possible, and then no cover of that run counts. The results keep the build, profile, digests, engine, bound and start state of each property (R-030). Each assert and cover row runs once; the script keeps the standard output, the raw status, the exit code, the evidence folder and the counterexample bundle. Use `--engine pdr` for proofs, `bmc` for one bounded check, or `sweep` for `bmc-sweep` (every depth up to the bound; latest source build). Set the inventory column `mode` to `prove`, `four-state`, `liveness` or `events` (Event Mask: `--engine bmc` runs `dev-check-events`, `--engine pdr` runs `dev-prove-events`). For another tool use `--tool custom --command-template ...` with the pass and fail expressions the user confirmed. Never change a property or an assumption to make a run pass (R-032). If a property is rejected by the tool, report the diagnostic and stop for the user's decision (R-020).

### 11. Report the result

Keep R-053 diagnostic files in their own run folder. Use the original planned inventory to generate and check their diagnostic report. Exclude their results from inventory updates, configuration matrices for sign-off, activation claims and coverage totals.

Generate the R-052 report and check for missing evidence. Link it from the formal and coverage reports, and include the parameter values, proof and activation verdicts, and gaps for each configuration.

```powershell
<python> "<skill folder>/scripts/vlsit_formal_config.py" "<matrix.json>" --out "<configuration report.md>"
```

An exit of 0 confirms execution completeness. Use the property and requirement verdicts to determine which claims are proven, bounded, failed or open.

Use [reference/vlsit_coverage_report.md.tpl](reference/vlsit_coverage_report.md.tpl)
to write or update one `coverage/coverage_report.md`. In a combined simulation
and formal campaign, update its existing coverage report with the formal
measurements and proof links. Include the calculation, coverage before and
after approved exclusions, uncovered-point audit, exclusion ledger and related
files with their purposes. Link the coverage report from section 8 of the
formal report and add the related-files table there (R-031).

```powershell
<python> "<skill folder>/scripts/vlsit_formal_inventory.py" update "<inventory>" --results "<results>/results.json" --out "<new inventory>"
<python> "<skill folder>/scripts/vlsit_formal_report.py" generate --inventory "<new inventory>" --results "<results>/results.json" --out "<report>" --title "<design>"
<python> "<skill folder>/scripts/vlsit_formal_report.py" check "<report>" --results "<results>/results.json" --inventory "<new inventory>"
```

Read [reference/vlsit_report_template.md](reference/vlsit_report_template.md). Fill every marked hole: for each failed property read the counterexample from its bundle, write the trace step by step, classify the likely cause and suggest an action (R-031); complete the compliance conclusion and the limits. State a bounded or missing result as it is (R-030). A pass whose activation cover was not reached is `VACUOUS` or `ACTIVATION UNCHECKED`, and a bounded pass below its required depth is `BOUND SHORT`; report these words, not a pass (R-039, R-043). `inventory check` on the new inventory also rejects them. When the same design was checked before, compare the two result files and explain every property that got weaker or disappeared (R-045):

```powershell
<python> "<skill folder>/scripts/vlsit_formal_report.py" compare "<older results.json>" "<results>/results.json"
```

For an uncovered case, identify the risk before adding an assertion or cover. Use a reachable witness to activate the associated correctness check under the approved setup. Mark a cover-only probe as exploratory. Classify any counterexample against the specification and assumptions. Reproduce and report confirmed design defects before using coverage improvements as evidence of closure.

### 12. Measure the strength of the properties

Offer this after a run with passing assertions; run it only when the user wants it. It injects one small fault at a time into a copy of the project folder and runs the passing properties again (R-041). It needs the same valid approval (R-028) and never touches the user's files:

```powershell
<python> "<skill folder>/scripts/vlsit_formal_mutate.py" --exe "<tool>" --project "<project.q3a>" --inventory "<inventory>" --plan "<plan>" --approval "<output>/approval.json" --facts "<output>/spec_facts.json" --results "<results>/results.json" --mutate "<RTL files inside the project folder>" --work "<new folder outside the project folder>" --max 20
```

Read `mutation.md` in the work folder. For each `SURVIVED` or `COVER-ONLY` mutant decide with the user whether the specification states the behavior (then a property is missing: add it to the plan and ask for approval again), the specification is silent (a review finding) or the mutant is equivalent. The count is not verification evidence and does not change a verdict.

### 12b. Publish the bugs and update the overall report

Record every bug of this run (R-051). Read [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md) for the folder, the names, the field mapping and the case where another step already recorded the bug. Ask for the IP root folder when it is not clear.

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" init --root <IP root> --ip <ip> --step formal_verification
<python> "<skill folder>/scripts/vlsit_bug_report.py" add <IP root>/bug_report/vlsit_<ip>_formal_verification.md --title "<title>"
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <IP root>/bug_report/vlsit_<ip>_formal_verification.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_formal_verification.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step formal_verification
```

Run `add` once per bug and fill its table before `sync`. When nothing was found, run `init`, `check` and `summary` only. Fix every `ERROR`, and give the user the links of both reports.

### 13. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). Run the checks that name a script, and inspect the rest by hand. Report which rules were verified and how, and say plainly what could not be verified (for example, the SVA was not compiled, no tool was run, or a profile row was not probed).

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_question_bank.md](reference/vlsit_question_bank.md) | Step 3 and any question to the user: options, explanations, open choice |
| [reference/vlsit_tool_profile_q3aformal.md](reference/vlsit_tool_profile_q3aformal.md) | Steps 3 and 7: the allowed, opt-in and forbidden keywords of Q3AFORMAL and how they were verified |
| [reference/vlsit_tool_profile_q3aformal.json](reference/vlsit_tool_profile_q3aformal.json) | Read by `vlsit_sva_lint.py`; copy it to start the profile of another tool |
| [reference/vlsit_tool_probes_q3aformal.json](reference/vlsit_tool_probes_q3aformal.json) | Step 3: one probe per profile rule for `vlsit_formal_run.py probe` |
| [reference/vlsit_tool_probes_rtl_q3aformal.json](reference/vlsit_tool_probes_rtl_q3aformal.json) | Step 3: probe designs behind the RTL construct table, for `vlsit_formal_run.py probe` |
| [reference/vlsit_spec_review_guide.md](reference/vlsit_spec_review_guide.md) | Step 5: the review checklist, the finding format with reason and risk, severity, what to do when the user does not answer |
| [reference/vlsit_standards_compliance.md](reference/vlsit_standards_compliance.md) | Step 6: identify standards, obtain documents, handle limitations, fill the matrix |
| [reference/vlsit_test_plan_template.md](reference/vlsit_test_plan_template.md) | Step 7: the plan outline |
| [reference/vlsit_sva_style_guide.md](reference/vlsit_sva_style_guide.md) | Step 7: long integrated properties, timing words, reset, assumptions, cover shapes, reference models, naming |
| [reference/vlsit_tool_install_q3aformal.md](reference/vlsit_tool_install_q3aformal.md) | Step 10: find, suggest, download and install Q3AFORMAL; use another tool |
| [reference/vlsit_report_template.md](reference/vlsit_report_template.md) | Steps 11 and 12: report sections, verdict words and cause classes |
| [reference/vlsit_coverage_report.md.tpl](reference/vlsit_coverage_report.md.tpl) | Step 11: unified calculation, raw and adjusted metrics, reachability audit, exclusions and file index |
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | Defining abbreviations and terms |
| [reference/vlsit_bug_report_standard.md](reference/vlsit_bug_report_standard.md), `reference/templates/vlsit_bug_report.md.tpl` | Step 12b: folder, file names, bug fields, decisions and the overall report |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>` (use `\` in the path on Windows). A Python script runs the same way on both systems; a script in any other language needs a twin for the other system.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_formal_spec.py` | Steps 4 to 6: `extract` the facts of the specification; `standards` to see which documents the user provided |
| `scripts/vlsit_formal_sva.py` | Steps 7 and 8: `scaffold` the wrapper, `compile` the property code on a stub with the tool |
| `scripts/vlsit_sva_lint.py` | Steps 3 and 8: `check` SVA against a profile; `list` or `profile-check` a profile |
| `scripts/vlsit_formal_constraints.py` | Step 8: check formal boundary constraints and identify exact source sites for R-053 |
| `scripts/vlsit_formal_rtl_profile.py` | Step 3: which tool profile accepts the constructs of the RTL |
| `scripts/vlsit_spec_review.py` | Step 5: `scan` the specification, `init` the review report, `check` it, `status` of the open blockers |
| `scripts/vlsit_formal_inventory.py` | Steps 7, 8 and 11: `init`, `check`, `check-plan`, `to-vplan`, `update` |
| `scripts/vlsit_formal_run.py` | Steps 3, 9 and 10: `find-tool`, `probe`, `load`, `approve`, `run`, `tools` |
| `scripts/vlsit_formal_report.py` | Step 11: `generate` and `check` the report, `compare` two result files |
| `scripts/vlsit_formal_config.py` | Check legal option coverage before approval and report actual execution per configuration |
| `scripts/vlsit_formal_mutate.py` | Step 12: mutation check of the passing properties on copies of the RTL |
| `scripts/vlsit_bug_report.py` | Step 12b: `init`, `add`, `sync`, `check` and `summary` of the bug reports |

Exit codes: 0 success, 1 findings (a mismatch, a weaker result or a surviving mutant), 2 bad input, 3 prerequisite missing (no Python, no tool, or no valid approval).

## Output

Everything goes into the new folder the user named: `<design>_spec_review.md` (the review report), `<design>_formal_test_plan.md`, `<design>_formal.sv`, the property inventory CSV, `spec_facts.json`, `lint.json`, the compile folder (`compile.json`, stub and logs), the tool project and `load.json`, `approval.json`, the results folder (`results.json`, logs, evidence, bundles), the updated inventory, `<design>_formal_report.md`, `coverage/coverage_report.md` and, after step 12, the mutation work folder (`mutation.md`, `mutation.json`). Tell the user where each file is, the lint, compile and inventory results, whether the plan is approved, and, after a run, the counts by status, the verdict of each requirement and the failures with their cause classes.
