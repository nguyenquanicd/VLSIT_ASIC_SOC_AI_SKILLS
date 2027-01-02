---
name: vlsit-asic-ip-microspec
description: Discuss and write an ASIC IP micro-architecture specification in the VLSIT template as Markdown with TeX math; optionally export DOCX and PDF with Pandoc. Includes protocol-grounded Q&A, evidence-based reference-IP research, a CSR workbook with a version register, draw.io block and FSM diagrams, a complete port table, and user-confirmed WaveDrom waveforms. Use when the user wants to define or document an ASIC IP.
compatibility: Python 3.8 or later. Standard library for most scripts; openpyxl and PyMuPDF (AGPL-3.0) are optional. Pandoc is used for DOCX export; Typst is the recommended PDF engine. Install external tools or packages only after the user agrees. LaTeX is optional only for the TikZ diagram fallback. Network access is used only for reference research and approved downloads.
---

# ASIC IP micro-specification

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR); Value Change Dump (VCD); Application-Specific Integrated Circuit (ASIC); Finite-State Machine (FSM); Advanced Peripheral Bus (APB). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
Guides the user from an idea to a complete ASIC IP design specification in the VLSIT template. The authoritative specification is Markdown; equations use TeX math, figures use relative Markdown image links, and Pandoc can create optional DOCX and PDF deliverables. The workflow asks questions with options and examples, grounds protocol statements in converted standards, studies evidence-backed reference IP, fills the CSR workbook, describes every signal, and creates sourced block/FSM diagrams and user-confirmed waveforms. It does not write RTL.

Reply to the user in the language the user writes; write the specification in English (rule R-005).

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python and check the environment (rules: R-085, R-009)
- [ ] 3. Fix the naming rule (rules: R-026, R-003, R-054, R-055, R-056)
- [ ] 4. Understand the IP (rules: R-041, R-046 to R-048, R-003, R-004)
- [ ] 5. Ground the protocols (rules: R-006, R-009, R-007, R-008)
- [ ] 6. Research reference IP (rules: R-011, R-010, R-009)
- [ ] 7. Discuss the specification section by section (rules: R-014, R-025, R-076, R-077, R-043, R-060 to R-066)
- [ ] 8. Write the specification (rules: see step 8)
- [ ] 8b. Functional safety (rules: R-087, DEC-012, R-088)
- [ ] 9. Registers (rules: see step 9)
- [ ] 10. Waveform plan, block diagram and waveforms (rules: see step 10)
- [ ] 10b. Module specifications (rules: R-081, R-082, R-084, R-083)
- [ ] 11. Check and review (rules: R-089, R-090 to R-092, R-021)
- [ ] 12. Export the selected deliverables (rules: R-045)
- [ ] 13. Verify against the rules (rules: R-046 to R-066, R-076, R-077)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python and check the environment

Every script in `scripts/` is Python 3. Locate a working Python before running any of them:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

On Linux or macOS run the twin script:

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

It prints the full path of a working Python 3 (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not continue without Python and do not guess a path. Tell the user that Python 3 is needed and let them choose: install it themselves from python.org, or let you install it with `vlsit_find_python.ps1 -Install` (uses winget). Run the install only after they agree, then run the locator again.

Then run `<python> "<skill folder>/scripts/vlsit_spec_tool.py" env`. It reports openpyxl, PyMuPDF, Pandoc and Typst; every diagram is drawn in draw.io by the skill's own scripts (R-085), so no diagram toolchain is needed. DOCX export needs Pandoc; PDF export needs Pandoc and a PDF engine (Typst is the default). Install nothing without the user's yes (rule R-009); say which feature is unavailable until then.

### 3. Fix the naming rule

Before any name is written, ask the user which naming rule the specification follows (R-026), using the question format of R-003: A, the default naming rule of `vlsit-rtl-generator` section 2, `VLSIT_RTL_Design_Rule.md` v2; B, the user's own rule file or document (ask for its path and read it completely); C, other. If the user gives no rule, use A and record the rule, path and version in section 2 (R-054). Apply the selected rule to every module, port, signal, parameter, state and instance name in the text, tables, diagrams and waveforms (R-055); if the user supplies a forbidden name, use the allowed form and explain the clause (R-056).

### 4. Understand the IP

Ask the user what the IP does, its protocols, configurations, performance goals and constraints, and the real-world application of each main feature (R-041, R-046 to R-048): which concrete product or system uses it, what measurable need it has, and what fails without it. Use the question style of [reference/vlsit_question_bank.md](reference/vlsit_question_bank.md): at most four questions per message, each with options, explanations, an example and an open choice (R-003). Record every "you decide" as an assumption (R-004).

### 5. Ground the protocols

For each protocol, confirm the revision and role with the user, then read the relevant section with `vlsit_protocol_docs.py` (see [reference/vlsit_protocol_catalog.md](reference/vlsit_protocol_catalog.md) and [reference/md_doc/vlsit_INDEX.md](reference/md_doc/vlsit_INDEX.md)). If the standard is not in `reference/md_doc/`, ask the user to supply it or to approve a download (rules R-006, R-009), then convert it with `vlsit_doc_to_md.py` or `vlsit_pdf_to_md.py` (rules R-007, R-008).

### 6. Research reference IP

Search GitHub and Gitee with `vlsit_ip_search.py`, and read Chinese-language pages in depth (rule R-011). Apply the evidence filter of rule R-010 and show the user a short table of qualified and excluded IP with the evidence links. Criteria and the research log format are in [reference/vlsit_ip_reference_criteria.md](reference/vlsit_ip_reference_criteria.md). Download only what the user approves (rule R-009); for OpenCores projects the skill `vlsit-opencore-ip-downloader` can be used.

### 7. Discuss the specification section by section

Walk through the template sections with the user in groups, using [reference/vlsit_spec_writing_guide.md](reference/vlsit_spec_writing_guide.md) for the content of each section and the question bank for the questions. When the user says a section is not needed, record it with `vlsit_spec_tool.py mark-not-required` (rule R-014).

For section 6.2, describe every input and output with its function, its clock domain and its signal type: level, pulse (with the width in cycles), clock, reset, data (with the qualifier that makes it valid) or static (rule R-025). Ask the user about each port whose type or clock domain is not clear; the signal-type questions are in the question bank.

For section 11.2, agree on initialization, interrupt and DMA applicability, and at least five distinct operating modes. Confirm each sequence scope, prerequisites, limitations and register actions with the designer (R-076, R-077). The flowchart and matching step table are required by R-043 and R-060 to R-066 even when the IP has no CSR; in that case identify the non-CSR interface and explain why the CSR column is N/A. Do not mark a step optional unless its condition and alternate path are clear.

### 8. Write the specification

Before drafting the architecture, apply R-086. For a new design, or a user-requested hierarchy redesign, analyze datapath, control, clock and reset domains, interfaces and reuse before drafting diagrams or module specs. The LLM must propose one initial hierarchy with the fewest modules that satisfy the design constraints. Keep non-shared logic estimated at fewer than 200 RTL code lines or fewer than 500 gates as a named function block inside its owning module, never in the IP top: the top holds connections only (R-089), so logic without another owner goes into one child module, for example `m_<ip>_core`, instead of several small ones. Estimate from the design at spec time. Exclude blank and comment-only lines and use no line-counting, synthesis or gate measurement to make the decision. State why each separate module is needed. Retain required integration and technology boundaries. Put only actual modules in the hierarchy and map requirements to the owning modules. For bug fixes, modifications and rework of an existing design, preserve the existing hierarchy unless the user explicitly requests a hierarchy change.

```powershell
<python> "<skill folder>/scripts/vlsit_spec_tool.py" init "<IP name>" --out "VLSIT_<DESIGN_FUNCTION>_HDS/VLSIT_<DESIGN_FUNCTION>_HDS.md"
```

`init` also adds the `Signal type` column to the port table of 6.2 and the waveform plan table to 10.3. Fill every section (rule R-013) with REQ-IDs; specify every remainder or wrap-around behavior by its bounds, signedness and bounded implementation, never as `%` (R-078, ARI-05); ask for the target frequency and the maximum combinational logic depth of every clock domain, telling the user why (the depth sizes the architecture before RTL so that no large combinational block misses the frequency), record them in 13.1 and check every deep path of the architecture against them in 13.2, putting each added pipeline stage into the cycle tables of section 10 (R-079, R-080); and add a verification method and a traceability row for each requirement (rule R-015). Do not copy reference code (rule R-012). Apply R-094 to every configuration, branch and array/vector access. A complete worked example is in [example/apb_tlul_bridge/](example/apb_tlul_bridge/README.md).

Keep this Markdown file as the authoritative specification. Write inline equations as TeX `$...$`, display equations as `$$...$$`, and link figures with relative Markdown image paths under `figures/`. Use [reference/vlsit_document_formats.md](reference/vlsit_document_formats.md) for syntax examples and export behavior (rules R-044 and R-045).

### 8b. Functional safety

Do this step when the user, the application or the specification names an Automotive Safety Integrity Level (ASIL) A to D, or another requirement to detect or control hardware faults (R-087). If the application suggests one but nobody named it, for example a vehicle or a machine with people nearby, ask with question 12a. Without a safety requirement, mark the topic row of section 18 as not required and go on.

1. Write the ASIL into the row `Safety goal / integrity level` of section 18, for example `ASIL B, assumed (DEC-012)`.
2. Find the analysis to use:

   ```powershell
   <python> "<skill folder>/scripts/vlsit_safety_link.py" find --project "<project folder>"
   ```

   It prints the workflow of the skill `vlsit-functional-safety-analysis` when that skill is installed, otherwise the bundled copy [reference/safety_fallback/vlsit_safety_workflow.md](reference/safety_fallback/vlsit_safety_workflow.md) with the same method, rules and scripts. Read the printed workflow and its `rule.md`, and follow them completely, including their stops for the user.
3. The input is the drafted HDS, and also the RTL when it exists. Save the model and its outputs in `<HDS folder>/safety/`, with the model named `safety.json`. Take block names from section 14.2.
4. Bring the selected mechanisms back into the design: hierarchy and block diagram, ports and alarms, registers, FSMs, reset values, area and latency. Add the registers with which software injects an error into each mechanism, their guard and the test sequence. Clock and reset monitors stay outside the IP: list what the integrator must provide. The HDS and the safety model must describe the same hardware (R-088).
5. Link the result:

   ```powershell
   <python> "<skill folder>/scripts/vlsit_safety_link.py" link "<HDS folder>/VLSIT_<DESIGN_FUNCTION>_HDS.md" "<HDS folder>/safety/safety.json"
   ```

   It writes one subsection of section 18 and prints a requirement row for each hardware safety requirement that section 3 does not have yet. Add these rows to section 3 and their tests to section 19, then run `link` again.
6. Show the user the result, the open recommendations and the assumptions of use. A failed gate or an estimate that matters goes to section 20.

Repeat points 3 to 5 when the architecture changes later; `check` reports a link that is out of date.

### 9. Registers

If the IP has software-visible registers, the register RTL will be built by APB-CSR-Generator from the workbook (the RTL skill runs it), so plan the registers for what that generator can build. Read [reference/vlsit_csr_generator.md](reference/vlsit_csr_generator.md) first. Ask the question-bank items (Registers, R-030): for each function, identify `rw`, `wo`, `rwi`, `ro` and `w1c` fields, reset values, software sequences, IP major/minor version and whether the register clock differs from APB. Describe the answer in JSON, validate it, fill the workbook and print module ports for the specification; section 11 records the workbook, the generator's behavior (R-031), and any unsupported behavior with the user's decision (R-049 to R-050). When registers exist, reserve offset `0x0` for the read-only `<prefix>_version` register with `ver_major[31:16]` and `ver_minor[15:0]` as the first register; ask whether the user wants to change the version numbers (question bank 27) and, if not, use `ver_major` 0x0001 and `ver_minor` 0x0000; state in section 11.3 that the fields are driven by library tie cells through `m_vlsit_tie` (R-067). Details in [reference/vlsit_csr_workbook.md](reference/vlsit_csr_workbook.md).

```powershell
<python> "<skill folder>/scripts/vlsit_csr_tool.py" validate regs.json
<python> "<skill folder>/scripts/vlsit_csr_tool.py" fill regs.json --out "<IP>_CSR.xlsx" --auto-reserved
<python> "<skill folder>/scripts/vlsit_csr_tool.py" ports regs.json
```

Record software-visible capability registers in the source CSR JSON and workbook (R-093). Classify the section 8 parameters and link the JSON from section 11.3. For wrapper-owned capabilities, link the wrapper CSR JSON with the per-instance capability contract. For an IP with no software consumer, link the approved non-applicability record in the same format. See [the capability contract](reference/vlsit_capability_registers.md).

Run `vlsit_capability_check.py regs.json` before creating or updating the workbook. Keep the CSR-Generator design and generated RTL unchanged. Use its existing `ro` inputs for the capability fields.

Use the module name required by the selected project naming rule (R-026, R-054 to R-056) in the JSON. Ask for the design prefix of register names (question bank 25) and follow R-032 to R-034, R-037 and R-051 for naming and field descriptions: `<prefix>_<function>` registers, fields of at most 20 characters, a one-line register description and a field description with `Usage: `, a hexadecimal `Values:` block, `Unit: ` and `Limits: `; `validate` checks these. Fill sections 11.1, 11.3 and 11.4 from the `ports` output and generator reference; ask the user about `i_protect_en`, `i_slverr_en`, field connections and each applicable generator limit (R-031, R-049 and R-050). Then draw the 11.2 programming/use flowchart in draw.io with `vlsit_flow_diagram.py` and six-column step table under R-043 and R-060 to R-066; then give each sequence its own numbered subsection under 11.2 with scope, limitations and a step table for each applicable sequence (R-076, R-077). If there is no software-visible CSR, explain N/A and document the actual usage interface.

### 10. Waveform plan, block diagram and waveforms

1. **Agree the waveform plan first (rule R-024).** From sections 6.3 and 10.2 build a list with an ID (WF-001, ...), the function or operation, the scenario (success, error or corner case) and the signals shown. It must cover every operation of 10.2, the success and the error case of every interface, and the special cases of this IP (reset, backpressure, back-to-back, boundary, timeout). Show the list to the user and ask which waveforms are the minimum, with the question format of R-003: for example A, the proposed list (recommended); B, only one success and one error per interface; C, the proposed list plus extra corner cases; D, the user's own list. Record the answer in the table of section 10.3 with the date; a waveform the user declines gets a dated Not required line in its Figure cell. Draw nothing before the answer.
2. Draw the IP top in section 5.2 of the TOP file; the block diagram of each module goes into section 4.2 of its module specification (step 10b, R-083) (R-018 to R-020, R-027 to R-029, R-057, R-073, R-075). Fill and check a diagram JSON per level, then build it. Every functional block needs a genuine connector to another block and a function description. Review direction, purpose and signals for each interface. Use `BLOCK_DIAGRAM` for the figure and `BLOCK_INFORMATION` for the two tables and legend. Insert only the diagram SVG and its inline JSON. Use `vlsit_spec_diagram.py insert` for section 5.2. Follow [the block diagram guide](reference/vlsit_diagrams_and_waveforms.md) for detailed views.
3. Reconcile the inventory of all FSMs against the approved architecture and configurations. In section 10.1, describe each FSM's purpose and each state's role, then document abstract transition events with precise condition mappings. Follow [all twenty drawing rules](reference/drawio/vlsit_fsm_drawing_rulebook.md) and [the FSM workflow](reference/drawio/vlsit_fsm_diagram_rules.md). Validate and build each view with `vlsit_fsm_diagram.py`, resolve all geometry findings, inspect its SVG, and use `insert` with a unique view identifier. Keep the complete source and preview bundle next to the figure (R-057, R-068 to R-071, R-073).
4. Draw every other diagram in draw.io as well (R-085): a sequence diagram with `vlsit_sequence_diagram.py`, a flowchart with `vlsit_flow_diagram.py`; never Mermaid, LaTeX/TikZ, Graphviz or PlantUML. `build` must print `RESULT: PASS`, then `insert --section <n> --id <id>` places the SVG, the inline JSON (R-073) and the caption, and replaces a Mermaid block of that section.
5. Describe every planned waveform as WaveJSON, run `vlsit_waveform_svg.py check` until labels fit, render SVG, and put the `wavedrom` block immediately after its image link (R-017, R-057, R-058, R-073, R-074). Link the image in the Figure cell of the plan. Formats and commands are in [reference/vlsit_diagrams_and_waveforms.md](reference/vlsit_diagrams_and_waveforms.md).

### 10b. Module specifications

The specification is a folder (R-081): `VLSIT_<DESIGN_FUNCTION>_HDS/VLSIT_<DESIGN_FUNCTION>_HDS.md` is the TOP file, and every module of section 14.2 with Source `new` or `structural` gets `modules/M<NN>_<module>.md`. Fill the Source and Module specification columns of 14.2, then count the modules and tell the user before writing any module file (R-082):

```powershell
<python> "<skill folder>/scripts/vlsit_spec_tool.py" modules "<folder>/VLSIT_<DESIGN_FUNCTION>_HDS.md"
```

Use `m_<ip>` as the exact IP top name derived from the front matter's `ip_name`. For example, the top for `x` is `m_x`; the TOP file describes it and all pure RTL belongs in children such as `m_x_ctrl` and `m_x_dp` (R-089). Then create and fill each required module file (R-084):

```powershell
<python> "<skill folder>/scripts/vlsit_spec_tool.py" init-module m_x_ctrl --number 01 --top-spec ../VLSIT_<DESIGN_FUNCTION>_HDS.md --out "<folder>/modules/M01_m_x_ctrl.md"
```

Keep a module file shorter than the TOP format and refer to the TOP file for what it defines. In section 4.1 split the logic written directly in the module's RTL into function blocks by function (at most 10) and list the child instances; in section 4.2 draw them with `vlsit_spec_diagram.py`, giving each function block `"block_type": "function"` and the label line 2 `(function)` so that it is drawn dashed, and each child instance the default solid outline (R-083). Insert the figure with `vlsit_spec_diagram.py insert <module file> --section 4.2 ...`. Draw every FSM and every waveform of the module as in step 10, then run:

```powershell
<python> "<skill folder>/scripts/vlsit_spec_tool.py" check-module "<folder>/modules/M01_m_x_ctrl.md"
```

Apply R-090 to R-092 across the TOP and module specifications. Define observable update and hold behavior, resolve simultaneous events, and link each critical scenario to its assertion requirement or other verification method. Record undecided priorities or timings as open items for the design owner.

### 11. Check and review

Run `vlsit_spec_tool.py check` and fix every error. R-089 enforces the exact top name and structural role, including with `--existing-rtl` or `--naming user`. Review additional user naming rules, scenario coverage, event priority, timing intent and the choice of SVA or alternate test by hand. The checker validates the structured fields and links for R-090 to R-092. Review the open items (section 20) with the user and ask which are resolved. When a step recurred without a script, propose a new script (rule R-021).

### 12. Export the selected deliverables

If the user has not specified output formats, ask them to choose: A, Markdown only (small and easy to diff in Git; drawback: no Word/PDF review copy; example: commit the `.md` and `figures/` folder); B, Markdown and DOCX (reviewers can edit and comment in Word; drawback: page layout can reflow and company styles need a reference DOCX; example: send DOCX to the design-review team); C, Markdown and PDF (fixed layout for sharing; drawback: not directly editable; example: attach the PDF to a review package); D, all three (recommended when the project needs Git history, Word review and stable sharing; drawback: regenerate DOCX/PDF after source edits; example: keep `.md` in Git and distribute the DOCX/PDF); E, another combination. Explain that the `.md` remains the source in every option. Give a short reason and example for each option, then use the user's choice. Do not ask again when the requested formats are already clear.

Generate DOCX and/or PDF from the Markdown source with `scripts/vlsit_spec_export.py`; never edit the generated files as the source. Use `--reference-doc` only when the user supplies or selects a Word style template. PDF uses Pandoc with Typst by default; an installed alternative engine may be selected. If the selected engine is missing, report the dependency and do not install it without approval. Read [reference/vlsit_document_formats.md](reference/vlsit_document_formats.md) before exporting. Confirm that each requested file exists and has nonzero size (rule R-045).

### 13. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md), using script outputs where supported and otherwise inspecting the conversation and files. Include every applicable rule from R-046 to R-066 and review sequence coverage and tables against R-076 and R-077. Report which rules were verified and how, and say plainly what could not be verified.

## Reference

See the [Digital Signature IP software sequence example](reference/examples/vlsit_digital_signature_software_sequences.md) for the 11.2 subsection layout, register actions and how to document unresolved integration limits.

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_question_bank.md](reference/vlsit_question_bank.md) | Steps 3, 4 and 7: wording of questions with options and examples |
| [reference/vlsit_protocol_catalog.md](reference/vlsit_protocol_catalog.md) | Step 5: which protocols and revisions to look for, where to get them, licences |
| [reference/md_doc/vlsit_INDEX.md](reference/md_doc/vlsit_INDEX.md) | Step 5: the converted standards available now |
| [reference/vlsit_ip_reference_criteria.md](reference/vlsit_ip_reference_criteria.md) | Step 6: evidence filter and research log format |
| [reference/vlsit_spec_writing_guide.md](reference/vlsit_spec_writing_guide.md) | Steps 7 and 8: what each template section must contain, including applications (R-041, R-046 to R-048), FSM diagrams (R-068 to R-071), version registers (R-067), and the programming/use flow in 11.2 (R-043, R-060 to R-066) |
| [reference/vlsit_document_formats.md](reference/vlsit_document_formats.md) | Steps 8 and 12: Markdown/TeX syntax, Pandoc DOCX/PDF export, PDF engine requirements and optional Word reference styles |
| [reference/vlsit_csr_workbook.md](reference/vlsit_csr_workbook.md) | Step 9: workbook layout and JSON format |
| [reference/vlsit_csr_generator.md](reference/vlsit_csr_generator.md) | Step 9: what APB-CSR-Generator builds, its limits, field types, APB behavior, what section 11 must state |
| [reference/vlsit_diagrams_and_waveforms.md](reference/vlsit_diagrams_and_waveforms.md) | Step 10: block/FSM figure sources, inline figure data and waveform formats |
| [reference/drawio/vlsit_fsm_diagram_rules.md](reference/drawio/vlsit_fsm_diagram_rules.md) | Step 10: FSM shape, label and layout requirements (R-068 to R-071) |
| [reference/drawio/vlsit_diagram_rules.md](reference/drawio/vlsit_diagram_rules.md) | Step 10 with draw.io: the block-diagram drawing rules that R-020 makes mandatory |
| [reference/drawio/README.md](reference/drawio/README.md) | Step 10 with draw.io: the library and the reference diagram |
| [reference/safety_fallback/vlsit_safety_workflow.md](reference/safety_fallback/vlsit_safety_workflow.md) | Step 8b, only when `find` reports the bundled copy: the functional safety analysis, with its own [rule.md](reference/safety_fallback/rule.md), `reference/` and `scripts/` |
| [reference/templates/VLSIT_ASIC_IP_Design_Specification_Template.md](reference/templates/VLSIT_ASIC_IP_Design_Specification_Template.md) | Step 8: the template (copied by `vlsit_spec_tool.py init`) |
| [reference/templates/VLSIT_RTL_Design_Rule.md](reference/templates/VLSIT_RTL_Design_Rule.md) | Steps 3, 7 and 8: naming and coding rules the specification must follow (R-026 and R-054 to R-056) |
| [reference/templates/README.md](reference/templates/README.md) | Step 8: the original README of the spec_template folder (the bundled Markdown template includes the section 11.2 sequence requirements; the draw.io library is in `reference/drawio/`) |
| [reference/templates/VLSIT_CSR_Specification_Template.xlsx](reference/templates/VLSIT_CSR_Specification_Template.xlsx) | Step 9: the workbook template (copied by `vlsit_csr_tool.py fill`) |
| [reference/org_doc/README.md](reference/org_doc/README.md) | Step 5: where original documents are kept and why |
| [example/apb_tlul_bridge/README.md](example/apb_tlul_bridge/README.md) | Step 8: a finished specification with block diagram and waveforms |

## Scripts

Run each script as `<python> "<skill folder>/scripts/<script>.py" <action>`.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows), `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/vlsit_spec_tool.py` | Steps 2, 8, and 11: `env`, `init` (adds the signal-type column and the waveform plan table), `check` (also checks the port table, the waveform plan and the module links of 14.2), `sections`, `mark-not-required`; step 10b: `modules` (module count, R-082), `init-module`, `check-module` (R-083, R-084) |
| `scripts/vlsit_safety_link.py` | Step 8b: `find` the safety analysis to use, `link` its result into section 18, `check` the link; `sync` is for maintainers after a change of the safety skill |
| `scripts/vlsit_spec_export.py` | Step 12: export the Markdown source to selected DOCX/PDF formats with Pandoc |
| `scripts/vlsit_protocol_docs.py` | Step 5: `list`, `toc`, `section`, `search`, `index`, `fetch` (only with approval) |
| `scripts/vlsit_doc_to_md.py` | Step 5: convert DOCX, HTML, Markdown or text standards; `verify` the result |
| `scripts/vlsit_pdf_to_md.py` | Step 5: convert PDF standards (needs PyMuPDF); `verify` the result |
| `scripts/vlsit_pdf_render.py` | Step 5: render a page of a standard PDF to an image for reading (needs PyMuPDF); never a source of a specification figure (R-085) |
| `scripts/vlsit_ip_search.py` | Step 6: `search` GitHub or Gitee, `evaluate` one page |
| `scripts/vlsit_csr_tool.py` | Step 9: `validate`, `fill`, `dump` the CSR workbook and `ports` (the module ports that the generator builds) (needs openpyxl) |
| `scripts/vlsit_spec_diagram.py` | Steps 10 and 10b: `template`, `from-spec`, `check`, `build`, `insert` (`--section 4.2` for a module file; `"block_type": "function"` draws a dashed function block, R-083) (draw.io block diagram, with `vlsit_drawio_frame_diagram.py`, `vlsit_drawio_geometry_check.py`, `vlsit_drawio_to_svg.py`, `vlsit_layout_search.py`) |
| `scripts/vlsit_fsm_diagram.py` | Step 10: `template`, `check`, `build`, `insert` (VLSIT-library FSM diagrams and previews, with `vlsit_fsm_layout.py`, `vlsit_fsm_library_symbols.py` and `vlsit_fsm_to_svg.py`) |
| `scripts/vlsit_flow_diagram.py` | Steps 9 and 10: `template`, `check`, `build`, `insert --section 11.2.1 --id <id>` (draw.io flowchart of 11.2 and any other flowchart, R-060, R-085) |
| `scripts/vlsit_sequence_diagram.py` | Step 10: `template`, `check`, `build`, `insert --section 5.3 --id <id>` (draw.io sequence diagram, R-085) |
| `scripts/vlsit_waveform_svg.py` | Step 10: check label fit (`check`, honours `config.hscale`), then render WaveJSON to SVG; the interactive WaveDrom viewer is in `vlsit-wavedrom-waveform` |
| `scripts/vlsit_library_symbols.py` | Step 10 with draw.io: `validate` a .drawio file against the VLSIT library |
| `scripts/vlsit_approved_packages.txt` | Not run: the record of the third-party packages the user approved (openpyxl, PyMuPDF; rule R-022); `vlsit_skillkit.py validate` reads it |

## Output

Save the authoritative specification as the folder `VLSIT_<DESIGN_FUNCTION>_HDS/` (R-081) holding the TOP file `VLSIT_<DESIGN_FUNCTION>_HDS.md` (uppercase function name, spaces and hyphens replaced by underscores; rule R-042), one module specification per `new` or `structural` module under `modules/` (each with its own `figures/` folder), and a `figures/` folder for the TOP file (diagram/FSM JSON and `.drawio` sources, waveform WaveJSON, and linked SVG images) and, when registers exist, the CSR workbook beside it, and, when a safety requirement exists, `safety/` with the safety model, safety specification, FMEDA workbook and protection diagrams (R-087), in the folder the user names; ask when no folder was named. Save only the DOCX/PDF formats the user selected. Report the paths, the module count with the status of each module file (R-082), the `vlsit_spec_tool.py check` and `check-module` results, the open items of section 20, the ASIL result with its evidence level and open recommendations, the rules verified, and what is untested.

## FSM draw.io example

Use the [Moore transfer controller](reference/examples/vlsit_fsm_moore_transfer.drawio) to see how to present reset entry, hold loops and guarded transitions in an editable specification figure. Derive the actual figure from the approved specification. Choose each transition arrow from its context (FSM-007 of the rulebook): straight where the path is clear, curved for self-loops, two-way pairs, skips and detours, so the FSM stays compact while every drawing rule holds.
