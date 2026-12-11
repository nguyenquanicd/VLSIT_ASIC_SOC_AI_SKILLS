---
name: vlsit-asic-ip-feature-research
description: Research Application-Specific Integrated Circuit (ASIC) intellectual-property (IP) and System-on-Chip (SoC) features, architecture, integration, prevalence, licensing and patent evidence, at product level, at implementation level from open RTL repositories, or as an idea brief. Use when the user wants a source-grounded feature study, RTL design references or improvement opportunities.
compatibility: Python 3.8 or later using the standard library only. Research requires internet access. Downloads must use openly accessible sources or files the user is authorized to provide; the downloader does not use credentials or bypass access controls.
---

# ASIC IP feature research

This skill performs evidence-led research into functions, features, architecture and microarchitecture of an Application-Specific Integrated Circuit (ASIC) intellectual-property (IP) block or system-on-chip (SoC). It does not design or modify register-transfer-level (RTL) code, provide legal advice, or claim market-wide prevalence from a limited document sample.

Reply in the language the user uses unless the user requests otherwise. Research reports and figures created by this skill are always in English. Expand every domain abbreviation at first use and explain it; maintain the local glossary for terms used repeatedly. Rules in [rule.md](rule.md) override this workflow, and this workflow overrides reference guidance.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Define the research question and workspace
- [ ] 3b. Choose the research profile (rules: R-027)
- [ ] 4. Choose the source mode and freeze the protocol (rules: R-026, R-029)
- [ ] 5. Register user documents, then find and approve what is missing (rules: SHA-256, R-028, R-031)
- [ ] 6. Extract claims and evaluate feature prevalence (rules: R-032, R-033)
- [ ] 7. Analyze system relationships and integration
- [ ] 8. Review licensing and patent evidence
- [ ] 9. Propose improvements and illustrations
- [ ] 10. Write and audit the report bundle (rules: R-030)
- [ ] 11. Verify against the rules
- [ ] 12. Announce the outputs (rules: R-034)
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Treat each rule as mandatory.

### 2. Find Python

Before any script, locate Python 3.8 or later using `scripts/vlsit_find_python.ps1` on Windows or `scripts/vlsit_find_python.sh` on Linux/macOS. It prints the full path of a working Python (called `<python>` below) and exits 0, or prints `NOT FOUND` and exits 3. Do not guess a path. When it reports `NOT FOUND`, tell the user that Python 3.8 or later is needed and let them choose: install it themselves from python.org, or let you run `scripts/vlsit_find_python.ps1 -Install` (uses winget, Windows). Run the install only after they agree, then run the locator again. Do not proceed with scripts until Python is available.

### 3. Define the research question and workspace

Identify the target IP or SoC, the feature/function or architecture question, intended applications and users, relevant product/market scope, technology or interface constraints, and desired depth. Ask concise questions for material gaps; do not silently choose an ambiguous expansion such as Neural Processing Unit versus Network Processing Unit. The user must supply an absolute or workspace-relative research output directory. Ask for it if absent. Preserve existing files and keep all acquired materials inside the chosen research directory.

### 3b. Choose the research profile

Read [reference/vlsit_research_profiles.md](reference/vlsit_research_profiles.md). Propose the profile that the wording of the request points to and ask the user to confirm it (R-027): `high` (existing products, features, system architecture), `low` (RTL repositories, reference designs, microarchitecture) or `full` (both), with the advantages, disadvantages and token cost of each. When the target is an application system rather than an IP block (for example a vending machine), list its candidate IP blocks and let the user choose which to study; search per block. The profile sets the thresholds and the report sections; record it at `init --profile` and change it later with `set-profile`.

### 4. Choose the source mode and freeze the protocol

Ask how the sources are obtained (R-026), in the question format of the house rules: options with their advantages and disadvantages, a recommendation and an open choice.

| Option | What happens | Advantage | Disadvantage |
|---|---|---|---|
| A. My documents first, search only for the gap (recommended) | You give a folder or list of documents; the skill registers and qualifies them, reports what is still missing, and only then proposes a supplementary search | Uses what you already have and are authorized to use; the search is limited to the shortfall | You must collect the documents first |
| B. Search for everything | The skill finds all candidates and asks approval per batch | No preparation by you | Misses documents you hold; more candidates to review |
| C. My documents only, no search | The skill analyses only what you provide | No network use; full control of the corpus | Likely `INCOMPLETE` if the thresholds are not met |
| D. Idea only, no references yet | The skill writes an idea brief: assumptions, candidate blocks, open questions and a search plan (R-029) | Fast and cheap; gives structure to an early idea | Status `EXPLORATORY`; no evidence tables, manifest or evidence-based diagrams |

Read [reference/vlsit_source_qualification.md](reference/vlsit_source_qualification.md) and [reference/vlsit_research_method.md](reference/vlsit_research_method.md). Record the research question, inclusion/exclusion criteria, search engines/catalogs, exact queries, search date, time range, language, product families, and how sources will be deduplicated before counting. In option A, freeze the criteria before assessing the user documents and freeze the queries only when the supplementary search is proposed; in options C and D record that no search was performed; in option D go to step 10 and write the idea brief of [reference/vlsit_research_profiles.md](reference/vlsit_research_profiles.md) section 4 instead of steps 5 to 9. Search primary sources for product documents and reputable peer-reviewed venues for papers. Keep other source types as context only; they do not satisfy the minimum counts.

### 5. Register user documents, then find and approve what is missing

**5a. User documents first (options A and C).** Ask for the folder or the list of documents. Run `inventory` on the folder (read-only: path, size, SHA-256, whether already registered), classify each file as a datasheet/databook or a paper, and ask the user for the missing facts of each (product-family key, publisher or venue, year, peer-review status, licence notice). Register each document with `register --access-basis user-authorized` (the user confirms they are authorized to use it), qualify it by the criteria below, and run `check` to get the counts. Report the achieved and missing counts, the product families and topics that are still thin, and the documents that do not qualify with the reason.

**5b. Supplementary search (option A, or B from the start).** When a threshold or a topic is short, say exactly what is missing and propose the search (queries, catalogs, number of candidates to find) as a separate question: search, or stay with the user documents and label the study `INCOMPLETE`. Search only after the user answers yes. Candidates the user already supplied are not proposed again.

**5c. Candidate rules (all options).** In the `high` and `full` profiles, find at least ten distinct, eligible datasheets/databooks covering distinct product families and at least ten distinct, relevant, full-text peer-reviewed scientific papers. Check publisher, venue, review status, relevance, revision/date, full-text availability, legal access basis and duplicate relationships. Do not count abstracts, search snippets, vendor marketing pages, duplicate editions, or an inaccessible paper as a full-text paper.

Before downloading a batch (user-supplied files need no download), show a compact candidate list with title, publisher/venue, date, direct source link, access basis, estimated file size when known, license/copyright notice and intended local filename. Ask the user to approve that batch. Never sign in, evade a paywall, defeat a download restriction, or infer that public visibility grants redistribution rights. Then use `vlsit_asic_ip_feature_research.py` to initialize the evidence directory and record approved downloads or user-provided files. Read [reference/vlsit_license_and_patent_review.md](reference/vlsit_license_and_patent_review.md) for the distinctions and evidence required.

**5d. Implementation references (`low` and `full` profiles).** Search per block with `scripts/vlsit_rtl_repo_search.py search`, inspect each candidate with `inspect` (pinned commit, HDL files, testbench, licence), show the batch and record the approved repositories with `add-repo` (R-028). At least five distinct licensed repositories are needed. Read only the top, FSM and interface files and cite them as `repository@commit:path:line`.

Keep each search batch to fifteen candidates per catalog; report the result and ask before the next batch (R-031).

If a minimum of the profile cannot be met, continue only if useful, label the work `INCOMPLETE`, show the achieved and missing counts, and do not present its prevalence or recommendation as meeting the agreed evidence threshold. Do not manufacture sources or lower the threshold silently.

### 6. Extract claims and evaluate feature prevalence

Read [reference/vlsit_report_template.md](reference/vlsit_report_template.md). Write only the sections that the profile requires (table in section 3 of [reference/vlsit_research_profiles.md](reference/vlsit_research_profiles.md)); a section left out by the profile is one line that says so. In the `low` profile, the occurrence rates below are computed over the RTL repositories (features found in the code), next to the repository comparison table. Build a feature/function taxonomy and a traceable evidence matrix. For each claim record source identifier, exact page/section, brief paraphrase, source type/date, confidence and any counterevidence. Reconcile contradictions explicitly; separate documented fact, inference, assumption and unknown.

Calculate two separate corpus occurrence rates: (a) distinct eligible product families that explicitly document a feature divided by product families whose sources provide enough information to assess it, and (b) distinct eligible papers that substantively discuss the feature divided by eligible papers analyzed. Report raw numerator and denominator, exclusions, missing information, corpus selection bias and the search date. Describe these only as rates in the researched corpus, never as market share or universal popularity. Keep product availability, research attention and application relevance as separate judgments.

Then build the feature ranking table of [reference/vlsit_report_template.md](reference/vlsit_report_template.md) section 5 (R-032): every feature/function sorted from the most to the least common by the rate of the profile's primary population (product families in `high` and `full`, RTL repositories in `low`), the rate of each population as `n/N (p%)`, a usefulness level (1 marginal to 5 essential) and an area/resource level (1 very small to 5 very large) with the reason and basis of each. Put before the table the subsection "How to read and score the table": one row per column with its meaning, how it is scored and its allowed values, then the usefulness and area/resource scales with the meaning of each level, so a reviewer can check every cell. Explain every ranked feature in the feature glossary and every abbreviation in the abbreviation table at the end of the report (R-033).

### 7. Analyze system relationships and integration

Map each feature to its application role, neighboring blocks, data/control flow, protocol and software interaction. At block and microarchitecture levels, extract documented controller/datapath roles, pipeline stages, buffering, arbitration, ordering, state machines, transaction sequencing, error handling and configuration dependencies when sources describe them. State the source evidence and direction of each relationship. For any off-chip input/output (I/O) pad path, identify the documented pad or physical-layer interface (PHY) role, electrical signaling or standard, external peer/device, package or board dependency, voltage/clock/reset assumptions, and integration requirements. If a document omits a property, mark it unknown and list what must be confirmed; do not infer a pad cell, electrical rating or external chip from a logical interface name alone.

Evaluate integration dependencies and trade-offs such as power, performance and area (PPA), clock/reset, bandwidth/latency, memory, security, safety, test, software driver/Application Programming Interface (API), configuration, backward compatibility, package pins and manufacturing process. Explain which product lines or applications show the feature, with evidence and the limits of the sample.

### 8. Review licensing and patent evidence

For each feature and source, distinguish document copyright, implementation or RTL license, standards/specification access terms, patent statements and third-party dependencies. Search relevant patent databases and primary legal or standards sources for identified features. Record exact source, applicant/owner, jurisdictions, publication or grant number, status as shown by the source, claim/topic relevance, and lookup date. Label unresolved status and search coverage. Never call a feature unpatented, royalty-free, freely implementable or legally cleared solely because no matching record was found; do not give legal advice.

### 9. Propose improvements and illustrations

Propose new or enhanced features only when linked to a specific user/software/system need and evidence that current features leave it unresolved or costly. For every proposal state the unmet need, evidence and confidence, expected user benefit, architecture/software impact, integration and PPA costs, compatibility and security risks, licensing/patent uncertainty, alternatives, and an actionable validation experiment. Mark novelty as a hypothesis pending broader prior-art and legal review.

Create a draw.io file and concise visual illustrations when they materially clarify architecture, interfaces, operation, timing or state behavior. Label every block and connection from evidence; distinguish confirmed interfaces from inferred/unknown ones. Read [reference/vlsit_report_template.md](reference/vlsit_report_template.md) for diagram expectations. Visuals support the report and must not replace its citations or evidence tables.

### 10. Write and audit the report bundle

Write the English Markdown report (or, in option D, the idea brief), source manifest, locally retained eligible sources, and required figure files into the user-supplied research directory. Record every deliverable as soon as it is written with the `deliverable` action, and record each expected deliverable that cannot be produced as `not-produced` with the reason, for example no reference available (R-030). A revision requested by the user is saved under a new name (`_v2`) and recorded with the same `--id`, so the previous version becomes `superseded`. Use the report template and glossary. Never overwrite a prior artifact without explicit approval. Record source hashes and original links; retain access notices and do not republish restricted material. Run:

```powershell
<python> "<skill folder>/scripts/vlsit_asic_ip_feature_research.py" check "<research directory>"
```

Use `/` in the path on Linux/macOS. The check applies the thresholds of the recorded profile and audits the deliverable register. A complete evidence gate exits 0 and reports `READY`; unmet thresholds exit 4 and report `INCOMPLETE`; the idea mode exits 5 and reports `EXPLORATORY`; malformed or missing evidence, or a missing, changed or unexplained deliverable, exits 1. A `READY` result checks manifest counts, unique product-family/source identifiers, local file presence and hashes; it does not validate research quality or truth of claims. Then run `report-check "<research directory>" --report <report file>` on the final report; it checks the ranking table (columns, `n/N (p%)` arithmetic, order, 1-5 levels, reasons), the column explanation and scale tables and the abbreviation and feature glossary tables, and exits 0 with `REPORT-CHECK: PASS` or 1 with the list of problems. Correct all mechanical issues, then manually audit citations, feature counts, licenses, patent dates, diagram evidence and every percentage.

### 11. Verify against the rules

Check the report and bundle against every rule ID in [rule.md](rule.md). Distinguish script checks from manual judgments. Report the research profile, the source mode, the status (`READY`, `INCOMPLETE` or `EXPLORATORY`), actual qualifying source counts, how many came from the user and how many from the search, the final deliverables from `deliverables` and those not produced with the reason, search date, key limits, and anything not verified. Never claim a legal clearance or market-wide prevalence.

### 12. Announce the outputs

Run `summary "<research directory>"` as the last command and end the run with the completion notice of R-034, also when the run stops early or is `INCOMPLETE` or `EXPLORATORY`. Answer in the user's language and use this layout:

| Item | Content |
|---|---|
| Research directory | absolute path |
| Profile, source mode, status | for example `low`, `search`, `INCOMPLETE: rtl_repos=4/5` |
| Final deliverables | one line per file: absolute path (as a link when the interface supports it), what it contains, which to open first |
| Not produced | one line per deliverable with the reason, for example no reference available |
| Superseded versions | count and where they are kept, or none |
| Bundle files | source manifest, local sources folder, profile file, deliverable register |
| Next step | what the user can do next, for example approve the next search batch |

## Reference

Read a file when its workflow step calls for it.

| File | Read it when |
|---|---|
| [reference/vlsit_glossary.md](reference/vlsit_glossary.md) | Defining domain terminology, acronyms or ambiguous terms in the report |
| [reference/vlsit_source_qualification.md](reference/vlsit_source_qualification.md) | Searching, selecting, deduplicating or scoring product documents and scholarly papers |
| [reference/vlsit_research_method.md](reference/vlsit_research_method.md) | Freezing the search protocol, calculating corpus occurrence rates or reconciling evidence |
| [reference/vlsit_source_manifest_schema.md](reference/vlsit_source_manifest_schema.md) | Initializing the bundle and recording direct downloads or authorized user files |
| [reference/vlsit_license_and_patent_review.md](reference/vlsit_license_and_patent_review.md) | Reviewing document rights, implementation licenses, standards terms or patent evidence |
| [reference/vlsit_report_template.md](reference/vlsit_report_template.md) | Drafting the report, comparison tables, integration analysis or figures |
| [reference/vlsit_research_profiles.md](reference/vlsit_research_profiles.md) | Choosing the research profile, decomposing a system into blocks, searching RTL repositories, writing an idea brief or recording deliverables |
| [reference/vlsit_self_test.md](reference/vlsit_self_test.md) | Checking the mechanical evidence gate and its known limits |

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` and `scripts/vlsit_find_python.sh` | Locating Python before a script run |
| `scripts/vlsit_asic_ip_feature_research.py init <directory> --profile high\|low\|full --mode <mode>` | Step 3b: creating a new evidence directory, empty source manifest, profile file and deliverable register; stops if any already exists |
| `scripts/vlsit_asic_ip_feature_research.py set-profile <directory> [--profile ...] [--mode ...] --note ...` | Changing the profile or source mode, for example from the idea mode to a search; the history is kept |
| `scripts/vlsit_asic_ip_feature_research.py download <directory> ...` | Saving one approved, directly accessible file and registering its metadata/hash |
| `scripts/vlsit_asic_ip_feature_research.py inventory <folder> [--bundle <directory>]` | Step 5a: listing the documents the user supplied (path, size, SHA-256, already registered or not); read-only |
| `scripts/vlsit_asic_ip_feature_research.py register <directory> ...` | Copying one user-provided, authorized file (or repository snapshot) into the evidence directory and registering it |
| `scripts/vlsit_asic_ip_feature_research.py add-repo <directory> ...` | Step 5d: recording one approved RTL repository at a pinned commit without downloading it |
| `scripts/vlsit_rtl_repo_search.py search "<query>"` and `inspect <url>` | Step 5d: finding RTL repositories (at most fifteen per batch) and reading the pinned commit, HDL files, testbench and licence of one |
| `scripts/vlsit_asic_ip_feature_research.py deliverable <directory> --id ... --kind ...` | Step 10: recording a deliverable as final, not produced or not applicable; a new version supersedes the previous one |
| `scripts/vlsit_asic_ip_feature_research.py report-check <directory> --report <file>` | Step 10: checking the feature ranking table and the abbreviation and feature glossary tables of the report |
| `scripts/vlsit_asic_ip_feature_research.py summary <directory>` | Step 12: printing the status, the final deliverables with absolute paths, those not produced, the superseded versions and the bundle files for the completion notice |
| `scripts/vlsit_asic_ip_feature_research.py deliverables <directory> [--all]` | Listing the final deliverables (and with `--all` their history) |
| `scripts/vlsit_asic_ip_feature_research.py check <directory>` | Checking the thresholds of the recorded profile (and what is still missing), deduplication keys, file presence, SHA-256 hashes and the deliverable register |

Command syntax and required metadata flags are documented in [reference/vlsit_source_manifest_schema.md](reference/vlsit_source_manifest_schema.md). Download, register and add-repo commands require `--approved`, representing the user's approval of the proposed batch.

## Output

The user supplies the output directory. The bundle contains an English Markdown research report (or an idea brief in option D), `vlsit_source_manifest.csv`, `vlsit_research_profile.json` (profile, source mode and their history), `vlsit_deliverables.csv` (final, superseded, not-produced and not-applicable deliverables), a `vlsit_sources/` folder for approved local copies, and draw.io/visual files when useful. Existing content is preserved; the run ends with the completion notice of step 12 (R-034): every final deliverable with its absolute path and content, those not produced with the reason, the bundle files, the profile, evidence-gate status, qualifying counts, search date and limits.

## FSM draw.io example

Use the [Moore transfer controller](reference/examples/vlsit_fsm_moore_transfer.drawio) as a visual example when state behavior helps explain a feature. Derive any research figure from the cited sources and label any unknown behavior. Draw an FSM with `vlsit-asic-fsm-draw`: each transition arrow is straight or curved by context (straight where the path is clear, curved for self-loops, two-way pairs, skips and detours) so the diagram stays compact and passes its geometry checks.
