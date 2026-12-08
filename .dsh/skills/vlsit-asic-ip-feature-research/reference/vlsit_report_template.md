# ASIC IP feature research report template

Use this outline for the English report. Write the sections that the research profile requires ([vlsit_research_profiles.md](vlsit_research_profiles.md) section 3); a section that the profile does not require is one line saying so. Remove other sections that do not apply only after stating why. In the idea mode write the idea brief of [vlsit_research_profiles.md](vlsit_research_profiles.md) section 4 instead of this report. Every material conclusion must link to the source register and a precise evidence locator.

## 1. Executive summary

State target, question, status (`READY` or `INCOMPLETE`), top findings, confidence and limits. Do not label a corpus rate as market share.

## 2. Scope and method

Record the research profile (`high`, `low` or `full`) and why it was chosen, the block decomposition when the target is an application system, the source mode (user documents first, search for everything, user documents only, or idea only), the number of documents supplied by the user and the number found by search, target and application context, product generation, search date (or that no search was performed), exact queries, catalogs/databases, inclusion and exclusion criteria, languages, date limits and deduplication method.

## 3. Evidence inventory and quality

Summarize the number of qualifying product-family documents and peer-reviewed full-text papers, with exclusions and shortfalls. Link every entry to `vlsit_source_manifest.csv`.

## 3a. Implementation references (low and full profiles)

| Repository@commit | Licence | HDL | Block/function covered | Architecture (FSM style, datapath, parameters) | Interfaces | Testbench/coverage | FPGA/silicon evidence | Defects or gaps found | Reuse verdict |
|---|---|---|---|---|---|---|---|---|---|

Cite code as `repository@commit:path:line`. Stars are context, not quality.

## 4. Feature/function taxonomy

| Feature ID | Normalized feature | Source terminology | Function/user outcome | Evidence status | Confidence |
|---|---|---|---|---|---|

## 5. Feature ranking by corpus occurrence (R-032)

Rank every feature/function of the taxonomy from the most to the least common. The **ranking %** is the occurrence rate of the profile's primary population: product families in the `high` and `full` profiles, RTL repositories in the `low` profile. It is an estimate from the researched corpus, never a market share (R-010). Keep the other populations in their own columns; never average them.

The report section has three parts in this order: **5.1 How to read and score the table** (the column table and the two scales below, copied into the report and adapted to the study), **5.2 Feature ranking table**, and the notes under it. A reader must be able to check every cell from 5.1 alone.

### 5.1 How to read and score the table

| Column | Meaning | How it is scored | Allowed values |
|---|---|---|---|
| Rank | Position of the feature in the ranking | Rows sorted by Ranking % from high to low; equal percentages keep the higher usefulness first | 1, 2, 3 ... without gaps |
| Feature/function | Normalized feature name from the taxonomy (section 4) | Synonyms in the sources are merged under one name; the name is explained in table 14.2 | text |
| Products n/N (%) | How many studied product families document the feature | n = families whose datasheet explicitly documents it; N = families whose documents are detailed enough to show it (R-011); p = round(100 x n / N) | `n/N (p%)` or `n/a` |
| IP/RTL repos n/N (%) | How many studied RTL repositories implement the feature | n = repositories whose code implements it (cited file and line); N = repositories that implement the block studied | `n/N (p%)` or `n/a` |
| Papers n/N (%) | How much research attention the feature receives | n = eligible papers that substantively discuss it; N = eligible papers analyzed | `n/N (p%)` or `n/a` |
| Ranking % | The value used to sort the rows | p of the primary population of the profile (products in `high`/`full`, repositories in `low`); an estimate from this corpus, not a market share | 0-100 |
| Usefulness (1-5) | Value of the feature for the user of the IP or SoC | Level from the usefulness scale below, judged from the application needs and the sources | integer 1-5 |
| Why useful | The reason for the usefulness level | One sentence naming the application need or the consequence of leaving the feature out | text, cited when possible |
| Area/resource (1-5) | Cost of adding the feature to the IP | Level from the area/resource scale below, relative to the base IP without the feature | integer 1-5 |
| Area basis | Where the area level comes from | `measured` (cited synthesis or datasheet figure), `documented` (the source states the cost) or `estimated` (engineering estimate, with the structure named) | text |
| Confidence | How far the row can be trusted | `high`: several independent explicit sources agree; `medium`: few sources or some inference; `low`: one source, conflict or mostly inference; `assumption`: idea mode | high, medium, low, assumption |

Cell rules (checked by `report-check`; keep them in the report under 5.1):

- A rate cell is `n/N (p%)` with `p` = round(100 x n / N), or `n/a` when that population was not studied; `N` counts only the sources able to show the feature (R-011).
- Ranking % equals `p` of the primary population; rows are sorted by ranking % from high to low and ranks run 1, 2, 3 ...
- Usefulness and area/resource are integers from 1 to 5 on the scales below, each with its reason.

**Usefulness scale** (value for the user of the IP or SoC):

| Level | Meaning |
|---:|---|
| 5 | Essential: the IP cannot serve its main applications without it |
| 4 | High: expected by most users; its absence needs a workaround in software or another block |
| 3 | Medium: valuable in a clear subset of applications |
| 2 | Low: convenience, or needed only by a niche application |
| 1 | Marginal: rarely used, or superseded by another feature |

**Area/resource scale** (cost of designing the feature into the IP, relative to the base IP without it):

| Level | Meaning | Typical content |
|---:|---|---|
| 1 | Very small, below about 1% | a few flip-flops, a control bit, a comparator |
| 2 | Small, about 1-5% | counters, a small FSM, a few configuration registers |
| 3 | Moderate, about 5-15% | a small FIFO or buffer, a CRC or checksum unit, an extra datapath |
| 4 | Large, about 15-40% | memories, wide datapaths, multipliers, a second protocol engine |
| 5 | Very large, above about 40% | large memories, cryptographic or DSP engines, a PHY or analog block |

The area basis says `measured` (synthesis or datasheet figure, cited), `documented` (the source states the cost) or `estimated` (engineering estimate from the described structure, with the structure named). Keep usefulness separate from occurrence: a rare feature can be very useful.

### 5.2 Feature ranking table

| Rank | Feature/function | Products n/N (%) | IP/RTL repos n/N (%) | Papers n/N (%) | Ranking % | Usefulness (1-5) | Why useful | Area/resource (1-5) | Area basis | Confidence |
|---:|---|---:|---:|---:|---:|---:|---|---:|---|---|
| 1 | Feature A | 10/10 (100%) | 5/5 (100%) | 7/10 (70%) | 100 | 5 | needed by every application of the IP | 2 | estimated: one counter and two registers | high |
| 2 | Feature B | 5/10 (50%) | n/a | 3/10 (30%) | 50 | 3 | useful only in low-power systems | 4 | measured: synthesis report in [S7] p. 12 | medium |

Under the table, write the not-reported or ambiguous counts, the denominator definitions and the sampling limits.

In the idea mode (R-029) this table is optional; when it is given, every rate cell is `n/a`, the ranking % is an assumption written as `~p` and the confidence is `assumption`.

## 6. System architecture and microarchitecture

Describe system block responsibilities and microarchitectural organization such as controller/datapath roles, pipeline stages, buffering, arbitration, ordering, state machines, transaction sequences, error handling, configuration and software flow when documented. Relate each to application needs and cite the source. Include a draw.io block diagram and, where useful, a state-machine or timing/waveform figure. Distinguish documented connections from inferred or unknown ones.

## 7. Integration and physical interface requirements

| Feature/interface | Local block | External peer | Protocol/logical contract | Pad/physical-layer-interface/electrical evidence | Clock/reset/power | Package/board/process | Open integration questions |
|---|---|---|---|---|---|---|---|

Do not infer electrical compatibility from a logical bus name. State unknown pad, voltage, termination, timing or package requirements plainly.

## 8. Configuration, registers and software usability

Describe configuration modes, status/error reporting, driver/application programming interface needs, initialization sequences, discoverability, diagnostics, backwards compatibility and user-visible failure handling where supported by evidence.

## 9. Licensing, patent and dependency review

Separate document rights, implementation license, standard/specification terms, patent evidence and third-party dependencies. Include jurisdiction, source, lookup date, status, uncertainty and legal-review limitation.

## 10. Opportunities for new or improved features

| Proposal | Unmet need and evidence | User/software benefit | Architecture and integration change | Power, performance and area (PPA), security and compatibility risks | Licensing uncertainty | Validation experiment | Confidence |
|---|---|---|---|---|---|---|---|

Treat novelty as a research hypothesis, not an originality or patent-clearance finding.

## 11. Trade-offs and recommendation

Compare no more than three strong options when multiple designs are viable. Explain benefit, cost, evidence, risk, assumptions and decision criteria.

## 12. Risks, gaps and next research steps

List unresolved source conflicts, missing product evidence, inaccessible papers, unreviewed jurisdictions, requirements needing vendor confirmation and experiments needed to validate recommendations.

## 13. Deliverables

| Deliverable ID | Kind | Status | Version | File | Reason when not produced |
|---|---|---|---|---|---|

Copy the current rows of `deliverables` output: the final set and each deliverable not produced or not applicable with its reason. Superseded versions are listed with `deliverables --all` and need not be repeated.

## 14. Abbreviations and feature glossary (R-033)

Expand every abbreviation at first use in prose and repeat it in table 14.1. Explain every feature/function of the ranking table in table 14.2, in words a designer new to the domain can follow.

### 14.1 Abbreviations

| Abbreviation | Full term | Meaning in this report |
|---|---|---|
| FIFO | First-In, First-Out buffer | Queue that stores data words and releases them in arrival order |

### 14.2 Feature/function glossary

| Feature/function | Definition | How it works | Why a user needs it | Related features |
|---|---|---|---|---|
| Feature A | One-sentence definition | Blocks, signals or sequence that implement it | Application need it serves | Features it depends on or replaces |

## 15. References

Provide citations with stable links and precise locators. Do not embed restricted source documents into the report.

## Figures

Use draw.io for editable architecture/block diagrams. Use waveform or finite-state-machine figures only when they clarify a sourced operational sequence or state relationship. Add a short caption, source citation and legend for certainty/inference. Prefer readable labels and avoid implying undocumented signal-level detail.
