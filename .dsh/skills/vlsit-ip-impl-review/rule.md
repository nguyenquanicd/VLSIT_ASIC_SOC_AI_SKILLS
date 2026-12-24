# Rules

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Control and Status Register (CSR); Synopsys Design Constraints (timing context) (SDC); Clock-Domain Crossing (CDC); Reset-Domain Crossing (RDC); Application-Specific Integrated Circuit (ASIC); Finite-State Machine (FSM); Advanced Peripheral Bus (APB); System on Chip (SoC). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
These rules are mandatory every time this skill runs. When this file, `SKILL.md` and a file
under `reference/` differ, this file wins, and `SKILL.md` wins over `reference/`.

Each rule has a permanent ID (R-NNN) that is never reused or renumbered.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| Evidence and truth | R-001 .. R-006 | 6 |
| Technical review | R-007 .. R-011 | 5 |
| Report | R-012 .. R-018 | 7 |
| Implementation evidence | R-019 .. R-029 | 11 |
| Item-by-item review and potential bugs | R-030 .. R-033 | 4 |
| Engineer confirmation | R-034 | 1 |
| Bug report | R-035 | 1 |
<!-- VLSIT_RULE_MAP_END -->

## Evidence and truth

### R-001 Named input only
MUST review the specification file, or the folder, that the user names, and read every
companion file that folder holds before forming a judgment.
- Why: a review that misses the verification log or the research note reaches a wrong verdict.
- Check: manual - the inventory of the reviewed folder appears in the report appendix.

### R-002 Locator on every finding
MUST attach a locator to every finding: a section number, a requirement ID, a table or figure
number, or a line number of the reviewed file.
- Why: a finding without a locator cannot be checked or fixed, and it cannot be told apart from
  an opinion.
- Check: `scripts/vlsit_report_check.py` fails a finding that carries no locator.

### R-003 Fact or inference
MUST label every substantive statement as `FACT` when it is read from the specification, a cited
standard or a dated source, and as `INFERENCE` when it is the reviewer's reasoning, never
presenting an inference as a fact.
- Why: the report drives a silicon investment decision, and a guess dressed as a fact is the most
  expensive kind of error.
- Check: `scripts/vlsit_report_check.py` counts the labels and fails an unlabelled finding.

### R-004 Benchmark source order
MUST obtain commercial-IP comparison data in this order: a web search first, then a request to
the user, then the reviewer's own assessment labelled `INFERENCE (no external source)`.
- Why: the requester owns the business context and may hold the only authoritative datasheets,
  while an unlabelled memory of a competitor becomes a false benchmark.
- Check: manual - each comparison row names its source and date, or carries the inference label.

### R-005 Standards citation
MUST name the standard, its revision and the clause for every compliance finding, never citing
a clause number that was not read.
- Why: a wrong clause sends the designer to the wrong requirement and undermines the review.
- Check: manual - every standards row names a revision; sample rows are checked against the
  catalog in `reference/vlsit_standards_catalog.md`.

### R-006 Review list from the design
MUST derive the review list from the application, features and functions the specification
states, never falling back on a generic checklist that the design did not earn.
- Why: an IP that has no CSR cannot be faulted for a weak CSR, while a bridge without a timeout
  must be faulted for it; only the stated use decides what matters.
- Check: manual - each review item cites the feature or function that makes it relevant.

## Technical review

### R-007 ASIC feasibility
MUST assess synthesizability, clock and reset architecture, CDC and RDC structure, and the timing
path the design creates, stating which part could not be assessed and why.
- Why: a specification can be protocol-correct and still be unbuildable at the target frequency.
- Check: manual - the ASIC chapter answers each of the four topics or names the missing input.

### R-008 Area with a stated basis
MUST give an area estimate as a structural proxy (flip-flop count, multiplexers, adders, width
of storage) with the assumptions written beside it, labelling a synthesized number only when a
synthesis run with a named library produced it.
- Why: a proxy presented as mapped area misleads cost and floorplan decisions.
- Check: manual - every area number is labelled `proxy` or `mapped` with the library and corner.

### R-009 Quantified performance
MUST state performance as cycles, latency, throughput or clock ratio taken from the
specification, flagging every performance claim of the specification that has no number.
- Why: unquantified performance is the most common way a specification hides a design gap.
- Check: manual - each performance row has a value and a unit, or is listed as unquantified.

### R-010 Software and application ease
MUST assess how much software work the IP forces: register model, initialization, driver
complexity, error reporting and compatibility with the surrounding software stack.
- Why: a protocol-correct IP with a poor programming model costs more in firmware than in area.
- Check: manual - the software chapter names the registers and the flows, or states that none exist.

### R-011 Domain analyses
MUST cover the domain analyses approved for this skill: protocol compliance and interop, CDC/RDC
and reset, DFT readiness, security and RAS, integration effort and bring-up, documentation and
traceability, and verification quality.
- Why: these are the seven ways an IP fails in a real SoC, and each needs its own evidence.
- Check: manual - the report has one chapter per analysis, each with at least one finding.

## Report

### R-012 Score and verdict
MUST score each review area from 0 to 5 with a justification, assign every finding a severity of
`Blocker`, `Major`, `Minor` or `Observation`, and state one overall verdict of `Ready`,
`Conditional` or `Not ready`.
- Why: a scored and severity-tagged report can be compared between revisions while remaining
  readable.
- Check: `scripts/vlsit_scorecard.py` computes the totals, and the verdict matches the thresholds
  in `reference/vlsit_scorecard_schema.md`.

### R-013 Bilingual and technical
MUST write every chapter in English first and then in Vietnamese, keeping technical terms in
English inside the Vietnamese text.
- Why: the requester works in Vietnamese while the specification, the standards and the terms
  are in English, so the Vietnamese text must not invent translated jargon.
- Check: `scripts/vlsit_report_check.py` finds both language blocks for every chapter.

### R-014 Fixed structure
MUST keep this order: executive summary, scorecard, one chapter per review area, then the
evidence appendix; each chapter holds its findings, its score and the actions it implies.
- Why: a stable structure lets a reader compare two reviews without re-learning the document.
- Check: `scripts/vlsit_report_check.py` checks the chapter list and order.

### R-015 Sourced market data
MUST attach a source and a date to every statement about a commercial IP or SoC, never stating a
competitor number that no source supports.
- Why: a wrong competitor figure becomes a wrong product decision.
- Check: manual - the comparison table has a source column with no empty cell.

### R-016 No silent overwrite
MUST NOT overwrite an existing review report unless the user passes `--force`.
- Why: an earlier review may hold conclusions that were discussed and approved.
- Check: manual - a second run without the flag stops with an error.

### R-017 Precedence
MUST state that `rule.md` overrides `SKILL.md`, and `SKILL.md` overrides the files under
`reference/`, when they differ.
- Why: reference files are background knowledge and may be looser than the rules.
- Check: the sentence appears in `SKILL.md` and in this file.

### R-018 Reply language
MUST reply to the user in the language the user writes.
- Why: the report is bilingual but the conversation is not.
- Check: manual - the run report is written in the user's language.

## Implementation evidence

### R-019 RTL is mandatory
MUST stop the review and tell the user which artefacts are missing when the specification, the
RTL or the verification source set is absent or unreadable, never falling back to a
specification-only review.
- Why: the question this skill answers is whether the RTL implements the specification; without
  the RTL the answer would be invented.
- Check: manual - a run without RTL stops before any chapter is written.

### R-020 Port and parameter cross-check
MUST compare the specification port table and parameter table against the RTL top module — name,
direction, width, parameter default and legal range — reporting every difference with the RTL file
and line.
- Why: a port that exists in one artefact and not the other is the first thing that breaks at
  integration.
- Check: `scripts/vlsit_crosscheck.py` reports the port and parameter mismatch list.

### R-021 Behaviour cross-check
MUST compare the behaviour the specification states against the RTL structure: FSM states and
transitions, latency and cycle counts, constants (opcode, size, mask), reset values and the error
mapping.
- Why: a design can match the port list and still return the wrong response, which simulation of
  the wrong stimulus would never reveal.
- Check: manual - each behaviour row of the consistency matrix cites a specification section and
  an RTL construct.

### R-022 Evidence ingestion
MUST read every verification, lint, CDC, RDC, SDC and synthesis artefact present in the input
folder, recording the tool, its version and the date of each result, and treating an absent
artefact as a gap in the report rather than a pass.
- Why: an unread log is indistinguishable from a passing one, and a reviewer who assumes a clean
  run hides the biggest risk.
- Check: `scripts/vlsit_artifact_scan.py` lists each artefact with its tool, version, date and
  finding count.

### R-023 Stale evidence
MUST compare the date of each artefact with the date of the RTL and the specification it claims to
evidence, marking as `STALE` every artefact older than the code it checks.
- Why: a lint or CDC log from before the last RTL edit proves nothing about the current design.
- Check: `scripts/vlsit_artifact_scan.py` prints `STALE` and the dates it compared.

### R-024 Tests with approval only
MUST present the proposed additional tests as one plan, running them only after the user approves
and never modifying the RTL, the specification or the existing logs while doing so.
- Why: the reviewer may add stimulus, but the design under review must stay untouched or the
  review is no longer independent.
- Check: manual - the approved plan appears in the run report, and the hashes of the RTL and the
  specification are unchanged at the end.

### R-025 Consistency matrix and findings file
MUST produce the consistency matrix (`REQ` to module, to `file:line`, to test or property, to
status) and `findings.json` beside the report, giving a matrix row to every requirement.
- Why: the matrix is the evidence that the review looked at every requirement, and the JSON lets a
  CI compare two reviews.
- Check: `scripts/vlsit_report_check.py` fails a requirement missing from the matrix.

### R-026 Final report name and fix proposal
MUST write the final report as `vlsit_impl_<YYYY-MM-DD>.md`, giving every finding an assessment, a verdict of `waive`, `fix` or `none`, and for a `fix` the RTL change with its reason and a short SystemVerilog snippet when the change fits.
- Why: one dated file per review is what a project archives, and a verdict without the change it needs leaves the reader with the problem and no action.
- Check: `vlsit_review_report.py build --review impl` creates the skeleton and `vlsit_review_report.py check <file>` passes on the final report.

### R-027 Gate metrics and waiver budget
MUST compute the gate metrics with `vlsit_review_gate.py metrics` before delivery, replacing a `FAIL` with the fix or with an explicit waiver that carries its risk, owner and invalidation condition.
- Why: a report without a gate verdict hides the one finding that blocks sign-off.
- Check: the report quotes the `RESULT` line of the metrics command and lists the waiver usage.

### R-028 Review the review
MUST draw the deterministic audit sample with `vlsit_review_gate.py sample`, judge every sampled finding as `tp`, `fp` or `fn`, and record the false-positive and false-negative rates in the report.
- Why: an unaudited review drifts, and the two rates are the only measure of its quality.
- Check: the report has the audit table with one row per sampled finding.

### R-029 Deep sample then ask
MUST analyse in depth at most the first ten findings of each group, aggregate the rest by root cause, and ask the user before analysing more (rule R-003).
- Why: the deep analysis cost is linear in the findings and its value falls after the first few of a group.
- Check: the report states how many findings were traced and how many are aggregated.

## Item-by-item review and potential bugs

### R-030 Item-by-item review
MUST split the review into numbered review items (`RI-NN`) derived from the features, functions, FSMs, interfaces, CSRs, counters, resets and parameters the specification states, cover every requirement of the consistency matrix with at least one item, and give each item a result of `pass`, `issue` or `not-assessable`.
- Why: a review written by area can skip a function without anyone noticing, while a list of items shows each point that was checked and each point that was not.
- Check: `vlsit_review_report.py check` fails a report without a `### RI-NN` item or an item without its result; the matrix check of R-025 covers the requirements.

### R-031 RTL behaviour analysis per item
MUST read every RTL construct an item involves (always blocks, assigns, instances and the signals they drive), cite it as `<file>.sv:<line>`, and write a step-by-step analysis of what the code does at reset, in the normal flow, under back-pressure, with simultaneous events, at boundary values and on error paths, derived from the code and compared with the expected behaviour.
- Why: a port or FSM-name match says nothing about what the logic does in a corner case, and a description copied from the specification hides exactly the difference the review exists to find.
- Check: `vlsit_review_report.py check` fails an item without an RTL location or with a behaviour analysis shorter than 150 characters; manual - the analysis follows the code, not the specification text.

### R-032 Potential-bug hunt
MUST hunt for potential bugs in every item through the categories of `reference/vlsit_item_review_guide.md` (FSM, handshake, counters, width, FIFO, CSR, reset, clock crossing, combinational logic, parameters, error handling), and record each as a `PB-NN` with its RTL location, the trigger scenario, the behaviour, the expected behaviour, the impact, the severity, the confidence `FACT` or `INFERENCE`, and the test, assertion or formal property that would confirm it.
- Why: the bugs that escape to silicon are the ones no existing test reaches, and only a reviewer who looks for the failing scenario finds them before tapeout.
- Check: `vlsit_review_report.py check` fails a potential bug with a missing field, an explanation too short, no RTL location or no confidence label.

### R-033 Review points and potential bugs in the report
MUST write in the final report a "Review items" section with every item and a "Potential bugs" section with every potential bug, or the statement "No potential bug found" with its reason, linking each issue item to its PB or F IDs and each potential bug to at least one item, and explaining each in enough detail for the designer to reproduce and judge it without rereading the RTL.
- Why: a reader who sees only the findings cannot tell what was checked and passed, and a potential bug without its scenario and impact cannot be prioritised.
- Check: `vlsit_review_report.py check` fails a missing section, an issue item without a related ID, an undefined ID and a potential bug that no item refers to.

## Engineer confirmation

### R-034 Findings register with engineer confirmation
MUST put every finding (`F-NN`) and every potential bug (`PB-NN`) in one findings register table with the columns `ID`, `Severity`, `Title`, `Evidence`, `Proposed verdict`, `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`, write `Pending` in `Engineer Confirmation` and leave `Engineer`, `Date` and `Resolution` empty; only the named engineer replaces `Pending` with `Fix RTL`, `Update document`, `Waive` or `Need more info` and fills the name, the `YYYY-MM-DD` date and the resolution (commit, document revision or waiver ID). A decided row without the engineer name or an ISO date is invalid, and sign-off requires that no row is `Pending`.
- Why: the verdict of the review is a proposal; the engineer who owns the design makes the decision, and the register records who decided what and when.
- Check: `vlsit_review_report.py check` and `vlsit_report_check.py` fail a finding missing from the register, a value outside the allowed set and a decided row without a name or a `YYYY-MM-DD` date; at sign-off `vlsit_review_report.py check --require-confirmation` and `vlsit_review_gate.py metrics --require-confirmation` fail every row still `Pending`.

## Bug report

### R-035 Bug report of the step and overall bug report
MUST record every finding that needs a change or an answer in `bug_report/vlsit_<ip>_impl_review.md` below the IP root before the run is declared complete, in the format of `reference/vlsit_bug_report_standard.md`, or state there that no bug was found, and then update `spec/VLSIT_<IP>_BUG_REPORT.md` with `vlsit_bug_report.py summary`.
- Why: a bug that stays inside one report is missed when bugs are fixed and closed, and the overall report is the only place that shows the history of all steps.
- Check: `vlsit_bug_report.py check` with `--source <review report>` and `vlsit_bug_report.py summary` print `RESULT: PASS`.
