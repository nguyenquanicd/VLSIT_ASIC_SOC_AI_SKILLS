# Specification writing guide

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-013 to R-017, R-024, R-025, R-046 to R-066). The template is `templates/VLSIT_ASIC_IP_Design_Specification_Template.md`; follow its section titles exactly.

The specification source is Markdown. Write inline equations in TeX as `$...$` and display equations as `$$...$$`; keep each display equation outside Markdown tables. Link figures by relative Markdown paths under the specification's `figures/` directory. See [vlsit_document_formats.md](vlsit_document_formats.md) for examples and optional DOCX/PDF export.

| Section | What to put there | Typical questions to the user |
|---|---|---|
| 1 Purpose, scope | Problem, boundary, included and excluded functions, SoC context, feature list, and the real-world applications of every feature in 1.4 (R-041, R-046 to R-048) | Which function must it do and not do? Which SoC and workload? Which real product uses each feature and what number does it fix? |
| 2 References | Exact title, revision and clauses; conflict order; compliance table | Which protocol revision and role? Which deviations are accepted? |
| 3 Requirements | One shall per requirement with REQ-ID, source, applicability and verification method | Which behaviors are mandatory and how are they verified? |
| 4 Features and configurations | Configuration table; optional features absent, tied off or runtime-disabled | Which configurations ship? |
| 5 Architecture | Blocks, block diagram (R-017), dataflow, invariants | What are the blocks and what is stored? |
| 6 Interfaces and ports | Interface inventory, full port list with the function, clock domain, signal type (level or pulse) and reset value of every port (R-025), protocol behavior and key waveforms, interrupts | Which ports, widths, reset values, error and unsupported cases? Is each input a level or a pulse, and in which clock domain? |
| 7 Clock, reset, power | Domains, CDC, resets, power intent | How many clocks and resets? Any low-power mode? |
| 8 Parameters | Parameter table, VLSIT comment lines, configurations, illegal values | Which values may change, and which are illegal? |
| 9 Data representation | Widths, endianness, encodings, invalid behavior | Which encodings and overflow rules? |
| 10 Functional behavior | States, operations, the waveform plan confirmed by the user (R-024), cycle tables, throughput, memories | What happens cycle by cycle, with backpressure? Which waveforms are the minimum? |
| 11 Registers | Pointer to the CSR workbook, generator and clocks (11.1), programming/use flowchart and step table (11.2, R-043, R-060 to R-066), connection of the fields to the design (11.3), APB access behavior of the CSR (11.4, R-031, R-049 to R-050) | Which settings, actions, state and events? What is the mandatory sequence, and which optional paths can software select? (fill the workbook; question bank, Registers) |
| 12 Errors | Error table, precedence, recovery, waveforms | What are the errors and how does the system recover? |
| 13 PPA | Hard requirements and goals with conditions; frequency and combinational depth target per clock domain (13.1, R-079); deep paths and their architecture decisions (13.2, R-080) | Frequency, area, power targets and corners? Maximum logic depth per stage, and why it is needed? |
| 14 RTL contract | Coding baseline, hierarchy with a structural top that holds no logic (R-089), synthesis assumptions | Hierarchy and synthesis setup? |
| 15 Verification | Strategy, test plan, assertions, coverage, formal, CDC | Which levels and which protocol checkers? |
| 16 DFT | Scan, MBIST, test ports, clock-gating test enable | Which test methods apply? |
| 17 Physical, timing | Clocks, I/O budgets, exceptions, physical assumptions | Who owns constraints? Any exceptions? |
| 18 Security, safety | Each topic Required, Not required (confirmed) or TBD | Is there a threat model or safety goal? With an ASIL, do step 8b of SKILL.md: the analysis is linked as a subsection of 18 (R-087, R-088) |
| 19 Traceability | Every REQ to module, test, method, configuration | Generated from sections 3 and 15 |
| 20 Assumptions, decisions | Assumptions, dependencies, decisions, open items, TBD with impact | Which points remain open? |
| 21 Glossary, 22 References | Terms and the sources actually used | Not applicable |

## FSM state diagram, section 10.1 (rules R-068 to R-071)

Inventory every FSM and document its purpose, owning block, state functions, abstract transition events and precise guards in section 10.1. Insert a checked figure or approved linked views for each FSM. Follow the [FSM workflow and rulebook](drawio/vlsit_fsm_diagram_rules.md). Apply the top diagram’s connectivity and documentation requirements to every required detail block diagram (R-075).

## Version register (rule R-067)

When an IP has a software-visible register block, the first register is a read-only 32-bit version register at offset `0x0`, named `<prefix>_version`. The `ver_major` field occupies `[31:16]` and `ver_minor` occupies `[15:0]`. Ask the user whether to change the version numbers (question bank 27); when they keep them, the default is `ver_major` = `0x0001` and `ver_minor` = `0x0000` (reset value `0x00010000`, version 1.0). Store the numbers in the CSR JSON `ip_version` key; the CSR checker confirms the name, field names, layout, type, and reset value. In section 11.3, write that both field inputs are driven by library tie cells through `m_vlsit_tie` (one tie-high cell for each 1 bit, one tie-low cell for each 0 bit), never by a register or by constants on the ports. The rule does not apply to IP without a software-visible register block.

## Programming and use flow, section 11.2 (rules R-043, R-060 to R-066, R-076 and R-077)

Document separate initialization, interrupt service and Direct Memory Access (DMA) sequences, followed by one separate sequence for each of at least five distinct supported operating modes (R-076). Show reset and basic configuration through enable and readiness for initialization. For interrupt service, show setup, cause detection, servicing and acknowledgement. For DMA, show ownership, buffer or descriptor setup as applicable, trigger, completion and error handling. For each mode, give its selection, operation, completion and exit or mode-switch conditions where applicable. Ask the designer about gaps. Keep an explicit applicability entry for unsupported interrupts or DMA. If fewer than five modes exist, document all supported modes and the designer-approved shortfall.

Use a numbered level-four subsection under 11.2 for each sequence. Inside each applicable subsection, place the scope, entry prerequisites and limitations before the step table (R-077). Keep a separate applicability subsection for any unsupported interrupt or DMA sequence. See the [Digital Signature example](examples/vlsit_digital_signature_software_sequences.md). Document the exact interface action and register or field references. Use N/A with a reason for non-register actions. Keep the basic draw.io flowchart overview and its matching table. Use the same six columns for each additional sequence table.

Include at least one flowchart for the basic software programming and use of the IP, drawn in draw.io with `scripts/vlsit_flow_diagram.py` (R-060, R-085). Do not mark 11.2 Not required, even when the IP has no software-visible CSR; in that case show its normal interface-use sequence and explain why the CSR column is N/A. Show the normal path and every optional or alternative mode the design supports. Label each node with a unique ID such as `S01` and `[M]` or `[O]`. A decision node and its branch labels state when an optional path is taken. `M` means the step is required on the shown operating path; `O` means it is conditional and may be skipped.

Add a table directly under the flowchart with the exact columns `No.`, `Step`, `Option (M/O)`, `Interface`, `CSR`, and `Description`. Each node must map to one row, and the ID and M/O value must match. In `Interface`, name the actual master-facing protocol and action (for example APB write/read, status polling, interrupt acknowledge, or data transfer). In `CSR`, use the exact workbook register and field and state the software write/read/poll value or action. If there is no software-visible CSR, write `N/A` and explain why, while still identifying the actual IP usage interface. In `Description`, explain why the action is performed and the function it serves. Cross-check the sequence against sections 6 and 10 and the CSR workbook; ask the user about unresolved ordering or behavior rather than inventing it.

## Real-world applications of the features, section 1.4 (rules R-041, R-046 to R-048)

One row per feature ID of 1.3. Columns: Feature ID, Real-world application, What the application needs, Typical values, Consequence if missing or wrong, Requirements, Source. How to write each cell:

- **Application:** a named system and an example product, not a field. Good: "three-phase inverter of a brushless DC motor drive in an e-bike controller". Bad: "motor control", "many systems".
- **Need:** the physical or system reason, in one sentence, that fixes a value of the IP (frequency, resolution, throughput, latency, depth, voltage or current class).
- **Typical values:** at least one number with unit and a range, so parameters and test corners can be chosen from it.
- **Consequence:** the failure the user would see; it shows which behavior must never fail and which test is critical.
- **Requirements and Source:** the REQ-IDs and where the statement comes from (user answer with date, standard clause, reference IP, or an assumption ASM-nnn of section 20). Ask the user; if the user does not know, propose an application from a reference IP or a standard and record it as an assumption (R-004), never invent a product.

Example for a PWM generator:

| Feature ID | Real-world application | What the application needs from the feature | Typical values | Consequence if missing or wrong | Requirements | Source |
|---|---|---|---|---|---|---|
| FEAT-001 | Speed control of a brushed DC fan or pump motor in a home appliance | Average motor voltage set by the duty cycle of a switched supply, with a switching rate above the audible range | PWM 20 kHz to 25 kHz, duty resolution 10 bit | Audible whine below 20 kHz; coarse speed steps with a low resolution | REQ-FUNC-001 | User answer 2026-10-28 |
| FEAT-003 | Three-phase inverter of a brushless DC motor drive in an e-bike controller | High-side and low-side switch of a half-bridge never conduct together, so their gate signals are separated by a dead time longer than the switch turn-off time | Dead time 0.5 us to 2 us, step 10 ns at 100 MHz | Shoot-through destroys the power transistors | REQ-FUNC-012, REQ-FUNC-013 | Gate-driver datasheet, assumption ASM-003 |
| FEAT-005 | LED dimming of a car tail light | Brightness set by the duty cycle without a visible flicker, in-phase outputs to keep the color steady | PWM above 200 Hz, 8 bit | Visible flicker on camera and on eye movement | REQ-FUNC-020 | User answer 2026-10-28 |

## Port table of 6.2 (rule R-025)

Columns: Port, Direction, Width, Meaning (function), Clock domain, Signal type, Reset / idle value, Timing / sampling, Configurations. `vlsit_spec_tool.py init` creates them.

| Signal type | Write it as | Example |
|---|---|---|
| Level | `Level` and, when useful, how long it is held | `Level (held until i_tl_a_ready)` |
| Pulse | `Pulse (N cycles)`, with the minimum width and what happens if it is missed | `Pulse (1 cycle per transfer)` |
| Clock | `Clock` | `Clock` |
| Reset | `Reset`, with its polarity and whether assertion is asynchronous | `Reset (asynchronous assertion, level)` |
| Data | `Data (valid with <qualifier>)` | `Data (valid with o_valid)` |
| Static | `Static`, for a constant or a configuration input that does not change in operation | `Static (constant 0)` |

The Clock domain cell names the domain (for example `CLK-CORE`) or `async` with the synchronizer that receives the signal.

Section 6.2 may hold the table of the top level and, below it, one table per internal module (each with its own header row), or it may point to a later section that does. `vlsit_spec_tool.py check` reads every table of 6.2 that has a `Port` column, each with its own header, so a second table is not mistaken for rows of the first. A table that lists signal types (a legend) has no `Port` column and is ignored.

## Waveform plan (rule R-024)

The table sits at the start of section 10.3, with the columns Waveform ID, Function / operation, Scenario, Signals shown, Figure and Confirmed by user. Build it from the operations of 10.2 and the interface cases of 6.3, add the special cases of the IP, show it to the user, and draw only what the user confirms. Typical entries: one success waveform per operation, one error waveform per error mechanism, reset, backpressure, back-to-back transfers, full and empty boundaries, timeout. A declined waveform stays in the table with a dated Not required line in the Figure cell, so `vlsit_spec_tool.py check` can see that the operation was considered.

## Names (rules R-026, R-054 to R-056)

Ask the user for the naming rule first and record it in section 2 (the line `Naming rule:` that `init` adds). If the user gives none, use the default naming rule of the skill `vlsit-rtl-generator`, section 2 of `VLSIT_RTL_Design_Rule.md` v2, summarized here. If the user's rule or the default forbids a name that the user typed, write the allowed form and tell the user.

Module `m_<function>`; ports `i_`/`o_` with protocol tag `<direction>_<protocol>_<signal>` (for example `i_apb_psel`); clock `i_clk_<domain>`; reset `i_rst_n_<domain>`; parameters `PARA_<NAME>`; FSM `reg_fsm_<function>_current_state` with states `ENUM_ST_<FUNCTION>`; names at most 30 characters.

## Not required

When the user confirms a point is not needed, write `**Not required (confirmed by user, YYYY-MM-DD):** reason` with `vlsit_spec_tool.py mark-not-required FILE SECTION --reason TEXT`, or type the same line into a table cell.
