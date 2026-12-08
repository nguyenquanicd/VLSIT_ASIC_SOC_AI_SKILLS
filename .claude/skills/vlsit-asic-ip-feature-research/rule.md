# Rules

These rules are mandatory. If this file, `SKILL.md` and a reference file differ, this file wins; `SKILL.md` wins over reference guidance. Each rule is one checkable requirement with a permanent identifier, a Why line and a Check line. No rule may contradict or duplicate another.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| Research scope and evidence | R-001 .. R-009 | 9 |
| Feature, prevalence and system analysis | R-010 .. R-015 | 6 |
| Rights, visualizations and deliverables | R-016 .. R-025 | 10 |
| Source acquisition mode | R-026 | 1 |
| Research profile, implementation references and deliverables | R-027 .. R-031 | 5 |
| Report tables | R-032 .. R-033 | 2 |
| Completion notice | R-034 | 1 |
<!-- VLSIT_RULE_MAP_END -->

## Research scope and evidence

### R-001 Define the research scope
MUST identify the target intellectual-property block or system-on-chip, feature/function question, application context and product scope before drawing conclusions; ask about missing material facts.
- Why: feature meaning and integration requirements depend on the target and its application.
- Check: manual - the report states the target, question, scope, assumptions and unresolved inputs.

### R-002 Minimum product documents
MUST base a complete study of the high-level or full research profile (R-027) on ten or more locally retained manufacturer datasheets or databooks, each mapped to a different product-family key.
- Why: repeated revisions or documents for one product family do not provide ten independent product examples.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` confirms ten or more distinct datasheet family keys with files and valid hashes; manual - inspect source type, relevance and family identity.

### R-003 Minimum scholarly papers
MUST include ten or more relevant, full-text, peer-reviewed scientific papers as the scholarly evidence corpus for a complete study of the high-level or full research profile (R-027).
- Why: abstracts and duplicated conference/journal versions do not support detailed feature analysis or the requested paper evidence threshold.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` confirms ten or more unique full-text peer-reviewed paper records with files and valid hashes; manual - verify venue, review status, relevance and duplicate grouping.

### R-004 Honest incomplete status
MUST label a study `INCOMPLETE` whenever a source threshold of its research profile (R-002, R-003, R-028) or any required evidence gate is unmet; a complete status (`READY`) requires every threshold of the profile and all evidence gates, and an idea-only study is `EXPLORATORY` (R-029), never `READY`.
- Why: a partial search must not be mistaken for a complete evidence base.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` prints the status of the recorded profile and mode; manual - the report status and counts agree with it and with the qualifying manifest rows.

### R-005 Search provenance
MUST record search date, exact queries, search/catalog sources, date and language limits, inclusion/exclusion criteria and source access basis, or the statement that no search was performed because the corpus is user-supplied (R-026).
- Why: another researcher needs to understand selection bias and reproduce or extend the search.
- Check: manual - all protocol fields appear in the report or its linked research log.

### R-006 Source diversity and deduplication
MUST deduplicate revisions, mirrors, translations and preprint/publication versions so each product family or paper contributes at most once to its corresponding rate.
- Why: copies of the same evidence inflate counts and create false prevalence.
- Check: script checks family keys, identifiers and file hashes; manual - review duplicate groups and source-family assignments.

### R-007 Source quality
MUST qualify each counted source using documented authority and relevance criteria rather than citation count or search rank alone.
- Why: popularity in a search engine does not establish technical quality or peer review.
- Check: manual - the source register records publisher/venue, date/revision, review status where applicable, relevance and qualification rationale.

### R-008 Claim traceability
MUST link every material technical, adoption, license or patent claim to a specific source and page, section, figure, claim number or dated database record.
- Why: traceable claims can be checked when sources disagree or change.
- Check: manual - sample each report section and confirm every material claim has a resolvable citation locator.

### R-009 Separate fact, inference and unknown
MUST distinguish documented facts, reasoned inferences, assumptions, disputed claims and unknowns, including significant contradictory evidence.
- Why: a plausible architectural interpretation is not the same as a manufacturer statement.
- Check: manual - review claims, confidence labels and counterevidence for each major feature.

## Feature, prevalence and system analysis

### R-010 Separate prevalence rates
MUST calculate product-document occurrence and scholarly-paper occurrence separately, with raw numerators, denominators, exclusions, missing information and selection limits.
- Why: product documentation and research attention measure different populations and cannot be meaningfully blended into one percentage.
- Check: manual - reproduce each reported numerator/denominator from unique qualifying source records and confirm the rate is labeled as corpus occurrence, not market share.

### R-011 Assess only what sources can reveal
MUST exclude unassessable product families from a feature denominator and report their omitted count when documents do not provide enough evidence to determine feature presence.
- Why: missing documentation is not evidence that a feature is absent.
- Check: manual - denominator and not-assessable counts reconcile with the manifest and extraction table.

### R-012 Explain function and application
MUST explain each important feature's function, user/system need, operating context, relevant block/microarchitecture organization and relationships to neighboring blocks, with evidence for each relationship.
- Why: a list of feature names does not explain architecture or application value.
- Check: manual - each prioritized feature has function, context, relationship and citations.

### R-013 Analyze external I/O paths
MUST identify documented off-chip pad or physical-interface requirements, external peers, relevant electrical/protocol assumptions and integration dependencies; mark undocumented properties unknown.
- Why: a logical interface name does not establish a pad cell, voltage, signaling mode or compatible external device.
- Check: manual - every off-chip interface row is sourced or explicitly marked unknown with follow-up requirements.

### R-014 Evaluate integration trade-offs
MUST assess relevant power, performance and area, clock/reset, bandwidth/latency, memory, security, safety, test, software, backward compatibility, package and process dependencies, marking irrelevant items with a reason.
- Why: an isolated feature may impose substantial SoC-level cost or constraints.
- Check: manual - the integration matrix covers each applicable category and cites evidence or states an open question.

### R-015 Support improvement proposals
MUST connect every proposed new or enhanced feature to an evidenced unresolved need, expected benefit, alternatives, costs, compatibility/security risks, uncertainty and a validation experiment.
- Why: a feature idea without a need and trade-off is not an actionable design recommendation.
- Check: manual - each proposal contains all required fields and supporting citations.

## Rights, visualizations and deliverables

### R-016 Respect access and copyright
MUST use only directly accessible open sources or files the user is authorized to provide, with batch approval and no bypass of authentication, paywalls or technical access restrictions.
- Why: research access does not grant permission to evade controls or redistribute protected material.
- Check: manual - approval precedes downloads and every retained file has a recorded access basis and source notice.

### R-017 Limit legal conclusions
MUST distinguish document copyright, implementation license, standards terms, patent evidence and third-party dependencies, and avoid legal-clearance claims without qualified legal review.
- Why: a source's publication or an unsuccessful search does not establish implementation rights or patent clearance.
- Check: manual - rights findings identify evidence, jurisdiction, search date and uncertainty, with a legal-advice limitation.

### R-018 Do not redistribute restricted materials
MUST keep downloaded source documents in the user's designated research workspace and restrict redistribution to cases explicitly permitted by applicable rights.
- Why: internal research retention and public redistribution are different uses.
- Check: manual - deliverable links remain within the chosen workspace and no restricted source is embedded in a public report.

### R-019 Evidence-grounded visuals
MUST create draw.io diagrams or other figures only when useful to explain architecture, function, interfaces, timing or states, with supported, inferred and unknown relationships labeled distinctly; a figure drawn without any reference (idea-only work, R-029) is made only when the user asks for it and carries the label `CONCEPT - not evidence-based` in its title.
- Why: diagrams should clarify the evidence without implying undocumented connectivity.
- Check: manual - inspect each figure against its source citations and the report's uncertainty labels; a figure without citations carries the concept label.

### R-020 English research artifacts
MUST write the research report, diagrams and skill materials in English, while keeping each skill README and the repository-wide README bilingual in English and Vietnamese.
- Why: a consistent technical artifact supports reuse while bilingual README files serve this repository's users.
- Check: manual - inspect deliverable and README language.

### R-021 Define abbreviations
MUST expand and explain each domain abbreviation at first use in prose and preserve exact identifiers; the report's abbreviation table is governed by R-033.
- Why: an acronym can have several meanings across semiconductor, software and networking contexts.
- Check: manual - inspect the first occurrence of each abbreviation and the identifiers for correct contextual meaning.

### R-022 Preserve output and provenance
MUST write only to the user-supplied research directory, record source uniform resource locators (URLs) and Secure Hash Algorithm 256-bit (SHA-256) digests, and preserve existing outputs unless the user explicitly approves replacement.
- Why: provenance enables integrity checks and user-owned research files must remain safe.
- Check: script confirms hashes and refuses to replace files; manual - verify paths, links and prior-file handling.

### R-023 Date patent and standards findings
MUST state the lookup date, jurisdiction and database/standards source for time-sensitive patent and standards findings, and identify any unchecked jurisdictions or revisions.
- Why: legal status and standards editions can change over time and vary by region.
- Check: manual - each time-sensitive finding includes its date, coverage and source.

### R-024 Mechanical evidence validation
MUST run the bundle checker after registering sources and distinguish its mechanical checks from expert judgments about quality, relevance, correctness and rights.
- Why: a valid manifest and checksum do not prove that research conclusions are true.
- Check: recorded command output and a manual audit of claims, source quality, rights, calculations and diagrams.

### R-025 Report limitations and confidence
MUST report search blind spots, source conflicts, confidence, missing evidence and the limited generalizability of the corpus.
- Why: a useful study makes its uncertainty visible rather than turning it into false precision.
- Check: manual - the report includes an evidence-limits section and confidence is supported by stated criteria.

## Source acquisition mode

### R-026 User documents first
MUST ask the user, with options, explanations and an open choice, how the sources are obtained (the user supplies reference documents first, the skill searches for everything, the user's documents only with no search, or the user's idea only (R-029)); user-supplied documents are then registered and qualified before any search, a supplementary search is proposed only for the measured shortfall, and it runs only after the user approves it.
- Why: the user often holds the documents that matter for the question, and a search that ignores them repeats work, adds sources the user did not choose and may fetch material the user already has under a better licence.
- Check: manual - the report states the chosen mode; with the user-first mode the manifest shows the user-authorized records registered before any downloaded record, the shortfall (counts and missing families or topics) is stated before the search proposal, and no search or download precedes the approval of the proposal; with the no-search mode the report is `INCOMPLETE` unless the user documents alone meet both thresholds.

## Research profile, implementation references and deliverables

### R-027 Choose the research profile
MUST ask the user, with options, explanations, a recommendation derived from the wording of the question and an open choice, which research profile applies - `high` (existing products, features and system architecture), `low` (implementation references: RTL repositories, reference designs and microarchitecture) or `full` (both) - record it with `init --profile` or `set-profile`, and apply only the thresholds and report sections of that profile; a target that is an application system rather than an IP block is first decomposed into candidate IP blocks and the user chooses which blocks to study.
- Why: a product survey and an implementation survey answer different questions; running the full product protocol for a user who needs RTL references spends many tokens and returns little the user can apply.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` prints the recorded profile; manual - the report states the profile, why it was chosen, the block decomposition when the target is a system, and contains the sections that the profile requires in `reference/vlsit_research_profiles.md`.

### R-028 Implementation references
MUST count as implementation references, in the `low` and `full` profiles, only public or user-authorized RTL repositories that contain hardware description language (HDL) source files and declare a licence, each recorded with `add-repo` (or `register` for a local snapshot) at a pinned commit hash, with its HDL languages and testbench status, and at least five distinct repositories, where forks and mirrors of one repository count once and star counts are context only.
- Why: a repository without a pinned revision cannot be re-checked, one without a licence cannot be reused, and popularity does not show that a design is correct or applicable.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` counts distinct licensed repositories with a pinned revision and HDL languages against the threshold; manual - inspect the sources of each counted repository for relevance, quality and testbench evidence.

### R-029 Idea-only work
MUST record, when the user has only an idea and chooses not to collect or search for sources, the source mode `idea`, report the status `EXPLORATORY`, label every claim as an assumption or general engineering knowledge without inventing citations, and deliver an idea brief with the candidate blocks, the open questions and a proposed search plan for the chosen profile instead of evidence-based tables.
- Why: an idea needs structure and next steps, and an empty source manifest reported as `INCOMPLETE` without explanation tells the user nothing about what was or could be produced.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` exits 5 with `EXPLORATORY` in the idea mode; manual - the brief has the three parts and no claim cites a source that is not in the manifest.

### R-030 Deliverable register
MUST record every deliverable of the study in `vlsit_deliverables.csv` with the `deliverable` action - `final` with its path and hash, or `not-produced` or `not-applicable` with the reason (for example no reference available) - save each revision under a new file name so the previous final version becomes `superseded`, and list the final set and the deliverables not produced in the report.
- Why: after several revisions the user must be able to tell which files form the final result and why an expected output is missing.
- Check: `scripts/vlsit_asic_ip_feature_research.py check <directory>` fails when a final deliverable is missing or changed after it was recorded, when a not-produced row has no reason, or when there is no final report or idea brief; manual - the report's deliverable table matches `deliverables` output.

### R-031 Search budget
MUST limit each proposed search batch to fifteen candidates per catalog, report the batch result (candidates, qualified count and remaining shortfall) and ask the user before running the next batch.
- Why: unbounded searching consumes tokens on candidates the user may not need, and the user can redirect the search after seeing the first batch.
- Check: `scripts/vlsit_rtl_repo_search.py search` refuses a limit above fifteen; manual - the research log shows one user decision per batch.

## Report tables

### R-032 Feature ranking table
MUST give in the report one table of every studied feature/function ranked from the most to the least common by the corpus occurrence rate of the profile's primary population (product families in `high` and `full`, RTL repositories in `low`), with the rate of each studied population as `n/N (p%)`, a usefulness level and an area/resource level on the five-level scales of `reference/vlsit_report_template.md` section 5, each level with its reason and the area basis (measured, documented or estimated), preceded by a subsection that explains the meaning and the scoring method of every column of the table and gives the usefulness and area/resource scales with the meaning of each level.
- Why: the user decides which features to design from how common they are, how much they matter and what they cost; a sorted table with explicit scales makes that decision visible and comparable, and a reviewer can check a score only when the report says how it was given.
- Check: `scripts/vlsit_asic_ip_feature_research.py report-check <directory> --report <file>` checks the columns, the `n/N (p%)` arithmetic, the ranking order, the 1-5 levels, the non-empty reasons, a column explanation table with the meaning and scoring of every ranking column, and two scale tables defining levels 1 to 5; manual - reproduce the counts from the evidence matrix and review each level against its reason.

### R-033 Abbreviation and feature glossary tables
MUST end the report with an abbreviation table (abbreviation, full term, meaning in the report) that lists every abbreviation used in the report, and a feature/function glossary table (definition, how it works, why a user needs it, related features) that explains every feature/function of the ranking table.
- Why: a reader who meets an abbreviation or a feature name out of context needs one place that explains it.
- Check: `scripts/vlsit_asic_ip_feature_research.py report-check <directory> --report <file>` reports every capitalized abbreviation of the prose without a row and every ranked feature without a glossary row; manual - review the explanations for correctness.

## Completion notice

### R-034 Announce the outputs and their locations
MUST end every run, including an interrupted, `INCOMPLETE` or `EXPLORATORY` one, with a completion notice to the user built from `scripts/vlsit_asic_ip_feature_research.py summary <directory>`: the research directory, the profile, the source mode and the status, every final deliverable with its absolute path and a one-line description of its content, every deliverable not produced with the reason, the superseded versions kept, and the bundle files (manifest, local sources, profile file, deliverable register).
- Why: after a long study with revisions the user must know exactly which files were created, where they are and which ones to open first, without searching the directory.
- Check: `scripts/vlsit_asic_ip_feature_research.py summary <directory>` prints the lists; manual - the final response contains every final path of the summary with a description, the deliverables not produced with the reason, and the status.
