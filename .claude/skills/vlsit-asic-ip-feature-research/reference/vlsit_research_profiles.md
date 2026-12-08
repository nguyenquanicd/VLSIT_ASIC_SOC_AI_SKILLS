# Research profiles, idea-only work and deliverables

This guide supports rules R-027 to R-031. It tells the assistant how to match the depth of the study to what the user needs, how to handle a user who has only an idea, and how to keep track of the final outputs.

## 1. Pick the profile from the question

Read the request and propose the profile whose signals dominate; the user confirms or changes it (R-027).

| Signal in the request | Recommended profile |
|---|---|
| "RTL", "Verilog", "SystemVerilog", "VHDL", "GitHub", "implement", "how to design", "reference design", "FSM", "microarchitecture", "testbench" | `low` |
| "products", "vendors", "market", "compare", "features of", "which chips", "datasheet", "prevalence", "patent", "licence" | `high` |
| Both kinds of signal, or "complete study", "before we define the spec" | `full` |
| No reference yet, "I have an idea", "brainstorm" | profile as above, source mode `idea` (section 4) |

Question to ask, in the house format:

| Option | What you get | Advantage | Disadvantage |
|---|---|---|---|
| A. `high` - products and architecture | Existing products, their features, system architecture, corpus occurrence rates, licensing and patent notes | Shows what the market offers and how features are combined | 10 datasheet families + 10 papers; the highest token cost; little code you can reuse |
| B. `low` - implementation | Open RTL repositories, reference designs, microarchitecture, state machines, interfaces and testbenches | Directly usable for the RTL and verification stages; low token cost | Says little about commercial products; open designs vary in quality |
| C. `full` - both | Everything in A and B | Complete picture | Highest cost and longest run |

## 2. Decompose an application system first

When the target is an application or product (a vending machine, a smart meter, a drone controller) rather than an IP block, list the candidate IP blocks before searching, for example for a vending machine: control finite-state machine (FSM), coin and note acceptor interface, credit counter and change dispenser, product selection keypad, display driver, and an optional bus interface to a processor. Ask the user which blocks to study. Search per block, not for the whole product: a search for the whole product returns finished products instead of designs.

## 3. What each profile requires

| Item | `high` | `low` | `full` |
|---|---|---|---|
| Threshold (script-checked) | 10 datasheet families + 10 papers (R-002, R-003) | 5 licensed RTL repositories at pinned commits (R-028) | all three |
| Report section 5, feature ranking (R-032) | ranked by product-family rate | ranked by RTL-repository rate, next to the repository comparison table (section 3a of the template) | ranked by product-family rate, repository rate in its own column |
| Report section 14, abbreviation and feature glossary (R-033) | required | required | required |
| Report section 6, architecture | system level | microarchitecture from the RTL: blocks, FSM, datapath, interfaces, parameters | both |
| Report section 7, physical integration | required | only what the repositories document (pins, FPGA board, clocks) | required |
| Report section 9, licensing and patents | document rights and patent search | repository licences (SPDX identifiers) and their reuse conditions; patent search only when the user asks | both |
| Report section 10, improvements | required | gaps and weaknesses of the open designs, with what to add | required |
| Typical search catalogs | manufacturer sites, IEEE Xplore, ACM, publisher sites | GitHub, Gitee, OpenCores, university course repositories | all |

Sections that a profile does not require are written as one line "Not in the `low` profile (R-027)" instead of being left out silently.

### 3a. Implementation references (low and full)

1. Search with `scripts/vlsit_rtl_repo_search.py search "<block keywords>" --lang Verilog --limit 10` per block (at most fifteen per batch, R-031). Use the block name and its function ("coin acceptor fsm", "change dispenser"), not only the product name.
2. Inspect each `CANDIDATE` with `inspect <url>`: it prints the pinned commit, the HDL file count, the testbench files and the licence, and the `add-repo` flags.
3. Show the user the candidate table (name, licence, HDL, testbench, last push, why it is relevant) and ask approval of the batch.
4. Record each approved repository with `add-repo ... --approved`. Repositories without a licence may be cited as context but never counted or copied.
5. Read only the files needed: the top module, the FSM and the interface modules. Cite them as `repository@commit:path:line`.

Compare the repositories in a table: function covered, architecture style (one-hot or binary FSM, Moore or Mealy), parameters, interfaces, testbench and coverage, synthesis or FPGA evidence, licence, and known defects found while reading.

## 4. Idea-only work (R-029)

Use the source mode `idea` when the user has no reference and does not want a search yet. Produce an **idea brief** (`idea_brief.md`) with exactly these parts:

1. **Restated idea and assumptions** - each assumption labeled `assumption` or `general knowledge`; no citation.
2. **Candidate blocks** - the decomposition of section 2 with the function of each block and its likely interfaces.
3. **Open questions** - what the user must decide (for example coin types, display type, payment methods, clock frequency).
4. **Proposed search plan** - the recommended profile, the block-level queries, the catalogs and the first batch size.

The check reports `EXPLORATORY` (exit 5). Report the deliverables that cannot be produced, with the reason, for example `source manifest: not-produced - no reference available in idea mode`, and draw a block diagram only when the user asks for it, titled `CONCEPT - not evidence-based` (R-019). To continue, move to the mode `documents-first` or `search` with `set-profile`; the history is kept in `vlsit_research_profile.json`.

## 5. Deliverable register (R-030)

Record each output as soon as it is written:

```powershell
<python> "<skill folder>/scripts/vlsit_asic_ip_feature_research.py" deliverable "<research directory>" --id report --kind report --path vlsit_research_report.md
<python> "<skill folder>/scripts/vlsit_asic_ip_feature_research.py" deliverable "<research directory>" --id block_diagram --kind diagram --status not-produced --reason "no reference documents the block connections"
```

When the user asks for a revision, write it to a new name (`vlsit_research_report_v2.md`) and record it with the same `--id`; the previous row becomes `superseded`. Editing a recorded final file in place is refused, so every version stays available. `deliverables` lists the final set; `deliverables --all` lists the history. The report ends with a table of the final deliverables and of those not produced. The run ends with `summary` and the completion notice of R-034 (SKILL.md step 12): every final file with its absolute path and content, every deliverable not produced with the reason, and the bundle files.

Typical deliverables and when they are not produced:

| Deliverable | `--kind` | Not produced when |
|---|---|---|
| Research report or idea brief | `report` or `brief` | never; one of them is always final |
| Source manifest | `manifest` | idea mode, or no source was approved |
| Block or architecture diagram (draw.io) | `diagram` | no source documents the structure, and the user did not ask for a concept diagram |
| FSM or waveform figure | `figure` | no source documents the states or the timing |
| Repository comparison or feature matrix | `data` | fewer than two sources to compare |
