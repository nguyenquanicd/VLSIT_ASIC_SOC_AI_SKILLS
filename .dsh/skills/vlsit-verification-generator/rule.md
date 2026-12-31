# Rules

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Bus Functional Model (BFM); Verification Intellectual Property (Verification IP) (VIP); Verilog Procedural Interface (VPI); Direct Programming Interface (DPI); Design Under Test (DUT); Register-Transfer Level (RTL); Intellectual Property (hardware IP) (IP); Universal Verification Methodology (UVM); Application-Specific Integrated Circuit (ASIC); System on Chip (SoC). Read [reference/vlsit_glossary.md](reference/vlsit_glossary.md) before using this skill. Expand abbreviations on first use in generated prose; preserve code identifiers and resolve context-dependent meanings from the specification.
<!-- VLSIT_TERMINOLOGY_END -->
These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins; SKILL.md wins over the files in `reference/`.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

The rules are grouped by verification level and by cross-cutting concern. The rule ranges are fixed:

| Section | Range | When it applies |
|---|---|---|
| Core | R-100–R-119 | Every run, at every level |
| Component | R-120–R-129 | A verification component, and every component inside a VIP, block or SoC |
| VIP | R-140–R-149 | A VIP, and every VIP inside a block or SoC |
| Block | R-160–R-169 | A verification block, and every block inside a SoC |
| SoC | R-180–R-189 | A SoC or system verification environment |
| Test design and reporting | R-250–R-259 | Every run that selects, designs or reports tests |
| Testcase quality and human review | R-281–R-287 | Every run that creates, executes, assesses or reports testcases |
| Verification strategy | R-240–R-249 | Every run that plans, implements, runs, reviews or reports verification |
| Design verification specification | R-290–R-305 | Every run that designs, builds, extends or reports a verification environment |
| Bug report | R-310–R-312 | Every run that finds, analyses, fixes or reports a defect |
| Independent verification model and official device models | R-320–R-325 | Every run that plans, builds, executes, reviews or reports a test environment |
| Scalable verification | R-260–R-280 | Every run, with profile-specific applicability |
| Coverage | R-200–R-208 | Every run that plans, measures or closes coverage |
| Regression | R-215–R-222 | Every run that selects, executes or reports regression tests |
| AI | R-230–R-239 | Every run that uses an AI model for any verification artifact |

A rule is read in the slice of the selected level. `scripts/vlsit_verify_rules.py slice --level <level>` prints the core rules plus the rules of that level, so a component run does not carry the block or SoC rules in context.

"Specification" below means the design or IP specification and its requirement IDs. "Protocol standard" means the licensed standard for a protocol on a port. "RTL" means the design source under verification. "Evidence bundle" means the run folder described in `reference/vlsit_evidence_guide.md`.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| Core rules (R-100–R-119) | R-100 .. R-119 | 20 |
| Component rules (R-120–R-129) | R-120 .. R-129 | 10 |
| VIP rules (R-140–R-149) | R-140 .. R-149 | 10 |
| Block rules (R-160–R-169) | R-160 .. R-169 | 10 |
| SoC rules (R-180–R-189) | R-180 .. R-189 | 10 |
| Test design and reporting rules (R-250–R-259) | R-250 .. R-259 | 10 |
| Coverage rules (R-200–R-208) | R-200 .. R-208 | 9 |
| Regression rules (R-215–R-222) | R-215 .. R-222 | 8 |
| AI rules (R-230–R-239) | R-230 .. R-239 | 10 |
| Verification strategy rules (R-240–R-249) | R-240 .. R-249 | 10 |
| Scalable verification rules (R-260–R-280) | R-260 .. R-280 | 21 |
| Testcase quality and human-review rules (R-281–R-287) | R-281 .. R-287 | 7 |
| Design verification specification rules (R-290–R-305) | R-290 .. R-305 | 16 |
| Bug report rules (R-310–R-312) | R-310 .. R-312 | 3 |
| Independent verification model and official device model rules (R-320–R-325) | R-320 .. R-325 | 6 |
<!-- VLSIT_RULE_MAP_END -->

## Core rules (R-100–R-119)

### R-100 Report verified results only
MUST report a result as compiled, simulated, proved, covered or signed off only when a command or an inspection in the current run produced it, and list every item that was not checked.
- Why: a verification report is used to decide whether a design is safe to release, and an unverified claim is worse than an honest "not run".
- Check: manual - every claim in the final report points to a command output, a log, a coverage report, a proof result or a file that was read in this run.

### R-101 Protect existing files
MUST ask the user before overwriting or deleting a file that this skill did not create in the current run.
- Why: the file may hold the user's hand edits, and a silent overwrite destroys work that is not stored anywhere else.
- Check: manual - no existing file changed without a recorded yes from the user.

### R-102 Read the level rule slice
MUST read the core rules and the rule slice of the selected level before writing any verification artifact.
- Why: a rule that was never read cannot be followed, and reading a slice keeps the run focused on the obligations that apply.
- Check: the output of `scripts/vlsit_verify_rules.py slice --level <level>` is part of the run record.

### R-103 Specification and standard authority
MUST use the approved specification and the exact protocol clauses it incorporates as the sole authority for the test plan and testcase authorship, including stimuli, expected values, assertions and interface assumptions. Do not open, search, parse or ask another agent or tool to inspect DUT RTL for these activities. Do not use summaries, extracted interfaces, waveforms or other RTL-derived artifacts as design inputs. Obtain missing interface facts or expected behavior from the specification owner under R-104 before proceeding with affected work. After authoring, RTL may be used in a separate build, integration, execution or diagnostic phase. Any change to the plan or testcase behavior returns to specification-only authoring.
- Why: a check copied from the RTL agrees with the RTL even when the RTL is wrong, so the testbench would certify the bug it was meant to find.
- Check: record the approved specification revision and requirement references in the plan and testcase. Review authoring inputs for absence of RTL or RTL-derived design facts.

### R-104 Stop on specification gaps
MUST stop and ask about every specification gap and every ambiguity that changes verification behaviour.
- Why: an invented behaviour becomes a silent defect in the testbench and in every level that reuses it.
- Check: manual - each question and its answer are recorded in the run record.

### R-105 Question format
MUST write each question with at least two options, a concrete example per option, at most one recommendation and an open choice.
- Why: a closed or vague question hides the alternatives and produces an answer that cannot be audited.
- Check: manual - the question format matches `reference/vlsit_level_profiles.md` section 3.

### R-106 Vplan before code
MUST complete and approve the verification plan at gate G0 before any verification code is written.
- Why: a code-first plan hides missing requirements until late, when changing the environment is expensive.
- Check: `scripts/vlsit_verify_plan.py check` reports no error, and the G0 approval is recorded in `sim/docs/00_plan/signoff.md`.

### R-107 Traceability links
MUST link every scenario, test, checker and assertion to a requirement ID or a protocol clause.
- Why: an unlinked test cannot be judged for completeness, and an unlinked checker may encode an invented expectation.
- Check: `scripts/vlsit_verify_plan.py check` reports no orphan scenario, test, checker or assertion.

### R-108 One responsibility per component
MUST give each verification component one responsibility and one stable contract.
- Why: a component that does several unrelated things is hard to reuse, test and replace.
- Check: manual - the component contract names one purpose and one interface, with no unrelated behaviour.

### R-109 Deterministic tests
MUST make every test deterministic by recording its seed and timeout and by prohibiting wall-clock or unseeded randomness in test code.
- Why: a test that cannot be replayed cannot be debugged or trusted as regression evidence.
- Check: `scripts/vlsit_verify_evidence.py check` finds the seed and timeout fields, and the static review finds no unseeded randomness.

### R-110 Separate verification source set
MUST keep verification files out of the design source set and the design file list.
- Why: synthesis and lint would read class-based verification code, and the design source set would stop being a clean synthesizable set.
- Check: manual or lint - the design file list contains no verification path.

### R-111 Record the tool baseline
MUST record the simulator, reference models, operating system, compile/run options and each tool actually used. Record UVM/VIP versions only when used, otherwise record N/A and the no-VIP environment contract.
- Why: a lightweight environment must be reproducible without pretending it contains a VIP or UVM.
- Check: the run manifest identifies every dependency and its version or hash.

### R-112 One evidence bundle per run
MUST save one evidence bundle per run with logs, assertions, applicable coverage/reports, `resource_usage.json` and hashes. Apply the waveform capture policy in R-278 and record its status and scope, or the reason no waveform was captured; a missing waveform is not permitted for the tests required by R-283.
- Why: per-run evidence must remain auditable while avoiding large, low-value waveform dumps.
- Check: `scripts/vlsit_verify_evidence.py check` verifies listed files and hashes; manual - `resource_usage.json` records measured or explicitly unavailable resource data, and waveform status follows R-278.

### R-113 Human gates
MUST stop at each gate of G0 to G6 that applies to the selected level (reference/vlsit_level_profiles.md section 4) and obtain a named human approval before continuing.
- Why: each gate covers a decision that a tool cannot make, such as scope, architecture, waivers and residual risk.
- Check: manual - each gate record in `sim/docs/00_plan/signoff.md` names the approver, the date and the decision.

### R-114 Report by rule ID
MUST report every rule as passed, failed, waived, manual or not run, using its rule ID.
- Why: a rule-ID table shows exactly what was checked and what was skipped, which a prose summary hides.
- Check: manual - the final report contains one row per applicable rule ID.

### R-115 Waiver records
MUST record every scope or requirement waiver with its reason, approver, scope and expiry.
- Why: a waiver without an owner and an expiry becomes a permanent hole that nobody reviews.
- Check: `scripts/vlsit_verify_plan.py check` reports no waiver with a missing field or an expired date.

### R-116 Re-run after change
MUST re-run the affected checks and regression after any change to RTL, VIP, testbench, plan or tool version.
- Why: an unchanged test result is not evidence that a changed artifact still works.
- Check: manual - the change record names the re-run suite and the new evidence bundle.

### R-117 Label AI-generated artifacts
MUST label every AI-generated artifact in the evidence bundle as AI-generated and keep it separate from tool-produced evidence.
- Why: a reviewer must know which artifacts a model wrote before judging whether the evidence is independent.
- Check: `scripts/vlsit_verify_evidence.py check` finds the AI label and the provenance link for every labelled artifact.

### R-118 Attach AI provenance to the bundle
MUST attach the AI provenance record defined in R-234 to the evidence bundle of every run that used AI.
- Why: provenance kept outside the bundle is lost when the bundle is archived or handed to another team.
- Check: `scripts/vlsit_verify_evidence.py check` fails when `ai.used` is true and `ai/provenance.json` is absent.

### R-119 Approval before external AI
MUST obtain approval before sending specification, RTL, VIP or verification data to an external AI service.
- Why: proprietary or restricted data sent without approval can violate confidentiality, export control or a customer contract.
- Check: manual - the data-classification record names the approver, the data class and the approved service.

## Component rules (R-120–R-129)

### R-120 UVM standard APIs
MUST use the project-selected compatible IEEE 1800.2/UVM APIs, factory registration and standard phases when UVM is selected. Plain SystemVerilog/C++/Python components follow their reviewed API contract without UVM-specific obligations.
- Why: vendor-specific or private APIs make the component unusable on another simulator and hard to maintain.
- Check: manual - compile the component against the pinned UVM library and review the registration and phase methods.

### R-121 Component contract
MUST document the component contract with its purpose, transaction type, TLM ports, configuration keys, clock and reset, role, error behaviour, coverage hooks and assertions.
- Why: an undocumented contract turns every integration into trial and error and hides the component's limits.
- Check: manual - the component specification contains every contract field.

### R-122 Typed configuration
MUST configure the component through typed `uvm_config_db` keys without hard-coded hierarchical paths inside it.
- Why: string paths break when the hierarchy changes, and untyped keys hide configuration mistakes until run time.
- Check: manual - review the component source for typed `uvm_config_db` keys and for hard-coded hierarchical paths.

### R-123 Race-free driving
MUST drive stimulus on a clocking block or an equivalent race-free sampling convention that honours reset and backpressure.
- Why: driving on raw clock edges races with the DUT and produces failures that depend on the simulator scheduler.
- Check: static review and a simulation that exercises reset and backpressure.

### R-124 Passive monitors
MUST keep every monitor passive so that it observes, samples and publishes without driving stimulus or modifying DUT signals.
- Why: a monitor that drives changes the behaviour it is supposed to observe and can mask a DUT bug.
- Check: static review of every monitor for driver assignments or DUT signal writes.

### R-125 Independent scoreboard
MUST build each scoreboard on an independent reference model or a specification-derived predictor, never on expected values copied from the RTL.
- Why: an RTL-derived scoreboard has the same defect as the RTL and passes both the correct and the faulty design.
- Check: manual - the predictor derivation is documented, and a mutation test shows that the scoreboard rejects at least one specification-relevant fault.

### R-126 Linked coverage bins
MUST link every covergroup bin to a requirement or protocol clause, including an illegal bin where the protocol defines one.
- Why: an unlinked bin measures activity rather than intent, and a missing illegal bin lets an illegal transfer pass unobserved.
- Check: manual - the component contract lists each bin with its requirement or clause, and `scripts/vlsit_verify_plan.py check` reports no unlinked bin.

### R-127 Objections and timeouts
MUST give every test and transaction a finite timeout; when UVM is selected, also manage sequence objections so no sequence hangs or ends the test prematurely.
- Why: a missing objection ends a test early, and a missing timeout turns a deadlock into a hung regression job.
- Check: static review for objection raise and drop pairs and for a finite timeout in every test.

### R-128 Component self-test and mutation
MUST provide a self-test for each component and a mutation report for its checker.
- Why: a component that was never exercised in isolation cannot be qualified, and an unmutated checker may be too weak to detect a fault.
- Check: the component evidence bundle contains the self-test log and `mutation/report.md`.

### R-129 Naming and limitations
MUST follow the naming and file layout of this skill and document every known limitation of the component.
- Why: inconsistent names break discovery and reuse, and an undocumented limitation becomes an integration surprise.
- Check: static review against `reference/vlsit_level_profiles.md` and the component specification.

## VIP rules (R-140–R-149)

### R-140 VIP manifest
MUST ship a machine-readable VIP manifest with its name, version, protocol, roles, parameters, files, dependencies, tests, coverage, license and owner.
- Why: without a manifest a block cannot tell which VIP version it uses, what it supports or what it is licensed to do.
- Check: manual - review the manifest against `reference/templates/vlsit_vip_manifest.json.tpl`.

### R-141 Protocol clause table
MUST maintain a protocol clause table that maps every implemented behaviour and assertion to its standard clause.
- Why: the clause table is the evidence that the VIP implements the standard rather than a remembered approximation of it.
- Check: manual - every row names a clause, an implementation item, an assertion and a test.

### R-142 Declared configuration support
MUST implement exactly the roles, widths and parameters declared in the manifest and reject every unsupported configuration with a clear error.
- Why: a VIP that silently accepts an unsupported width or role produces invalid traffic in every block that uses it.
- Check: configuration tests cover every declared variant and at least one unsupported variant.

### R-143 Protocol compliance suite
MUST provide and run a protocol compliance suite that covers legal transfers, illegal and error cases, reset, backpressure and timing.
- Why: a VIP that only exercises the happy path hides protocol violations in every block that reuses it.
- Check: the VIP regression report lists every compliance test and its result.

### R-144 Robustness fault campaign
MUST provide a repeatable fault campaign for error injection, reset in the middle of a transfer and sustained backpressure, with a checker for each case.
- Why: protocol errors and resets rarely happen in directed happy-path tests but are common in a real system.
- Check: the VIP evidence bundle contains the fault-campaign log, seeds and checker results.

### R-145 VIP qualification
MUST qualify the VIP with a self-testbench, a reference protocol checker and a mutation campaign before release.
- Why: a VIP is reused many times, so a defect in it multiplies across every block and SoC that instantiates it.
- Check: the VIP qualification report contains the self-test result, the reference-checker result and the mutation score; gate G2 records the approval.

### R-146 Protocol and feature coverage
MUST provide protocol coverage for every clause in the clause table and functional coverage for the VIP's own features.
- Why: protocol coverage is the only systematic evidence that the VIP exercised the standard it claims to implement.
- Check: manual - each clause and feature maps to at least one coverage model, and the coverage report shows the closed bins.

### R-147 Scoreboard integration hooks
MUST provide scoreboard and predictor hooks that let a block integrate its own checking.
- Why: a VIP that only checks itself cannot prove that the block's data path is correct end to end.
- Check: manual - the API is documented and exercised by at least one block-level test.

### R-148 Semantic versioning
MUST version the VIP API semantically and document changes, deprecations and known limitations.
- Why: an unversioned API change silently breaks every block that pins the VIP.
- Check: the manifest contains a semantic version and the release notes list the API changes.

### R-149 Portability and license evidence
MUST record portability evidence on every supported simulator and the license and provenance of every third-party file.
- Why: a VIP that works on one simulator may fail on another, and an unrecorded license can block the project later.
- Check: the regression matrix and the license record are part of the VIP evidence bundle.

## Block rules (R-160–R-169)

### R-160 Block vplan
MUST derive the block verification plan from the block specification, covering features, scenarios, checks, coverage and assertions.
- Why: a block plan copied from a previous project misses the features and corner cases that are new in this block.
- Check: `scripts/vlsit_verify_plan.py check` reports no error, and gate G3 records the approval.

### R-161 Topology review
MUST review the environment topology, including interfaces, VIP roles, clocks, resets and memory map, before coding.
- Why: a topology mistake found after coding forces a rewrite of the environment and its tests.
- Check: manual - the topology diagram and the review record are in `03_block/<block>/`.

### R-162 Pinned VIP versions
MUST pin each VIP to an exact released version and change the pin only through a reviewed update.
- Why: an unpinned VIP can change under the block and turn a known-good regression into an unreproducible failure.
- Check: the block manifest records an exact version for every VIP instance, and every pin change has a review record.

### R-163 Explicit multi-VIP coordination
MUST coordinate multi-VIP scenarios through a virtual sequencer or an equivalent explicit scheduler without hidden cross-agent calls.
- Why: hidden cross-agent calls make the test order dependent on scheduling and almost impossible to reproduce.
- Check: code review and at least one virtual-sequence test that exercises two VIPs.

### R-164 Block reference model
MUST provide a block reference model or specification-derived predictor for end-to-end checking and document its assumptions.
- Why: per-interface VIP checks do not prove that data and control are correct across the block.
- Check: manual - the model derivation and assumptions are reviewed at G3, and the block scoreboard rejects at least one injected end-to-end fault.

### R-165 End-to-end checks
MUST check data integrity, ordering, response codes, backpressure and error propagation end to end.
- Why: a block can pass every interface check and still corrupt, reorder or drop data between its interfaces.
- Check: the testlist and the scoreboard coverage name each end-to-end check.

### R-166 Block coverage
MUST provide block functional and assertion coverage linked to requirements.
- Why: block coverage shows which specification features were exercised, not merely which lines ran.
- Check: manual - review the block coverage report against the block vplan.

### R-167 Formal and performance evidence
MUST prove with formal the block properties that simulation cannot exhaust and measure the block performance targets.
- Why: simulation rarely proves absence of deadlock across all states, and a performance target needs its own measurement.
- Check: the block evidence bundle contains the formal results and the performance comparison, or an approved statement that the block specification requires neither.

### R-168 Block regression and triage
MUST run the block regression suite selected by the testlist and triage every failure.
- Why: an untriaged failure blocks the next integration and hides whether the DUT or the testbench is wrong.
- Check: the block regression report lists every failure with a triage record.

### R-169 Block sign-off
MUST complete the block sign-off checklist and documentation before declaring closure.
- Why: an informal closure leaves coverage, waivers and open bugs without an accountable decision.
- Check: manual - gate G6 (sign-off) records the checklist result and the approver.

## SoC rules (R-180–R-189)

### R-180 SoC use-case plan
MUST derive the SoC use-case plan from the system specification, covering boot, DMA, interrupts, power, security, concurrency and performance.
- Why: a SoC that only passes block-level tests can still fail the system scenarios that the product needs.
- Check: `scripts/vlsit_verify_plan.py check` reports no error, and gate G4 records the approval.

### R-181 Processor and firmware models
MUST provide the processor or accelerator models and the firmware and test payloads that the use cases require.
- Why: a system use case cannot run without a credible processor model and the software that drives it.
- Check: the build and boot logs show the model and firmware versions and a successful boot.

### R-182 Memory map consistency
MUST keep the memory map, RAL model, firmware headers and interconnect address decoding consistent.
- Why: a single address mismatch sends a write to the wrong register and produces a failure that looks like a DUT bug.
- Check: the map check compares the memory map, RAL model, firmware headers and interconnect decoding and reports no mismatch.

### R-183 Interconnect verification
MUST verify interconnect addressing, ordering, QoS, exclusives, error responses and deadlock freedom.
- Why: the interconnect is where many system-level failures appear, and a block-level test cannot observe them.
- Check: system tests and assertions cover each interconnect behaviour named by the specification.

### R-184 System scoreboard
MUST provide a system scoreboard or independent reference model for end-to-end data and control checking.
- Why: without a system oracle, a use-case test proves only that the system did not hang.
- Check: manual - the model review and at least one end-to-end test show that the scoreboard detects an injected fault.

### R-185 Boot and firmware flows
MUST verify boot and firmware-driven flows, including interrupt and exception paths.
- Why: boot is the first system use case and the most common source of integration failures.
- Check: boot logs and use-case tests cover the normal path and the interrupt and exception paths.

### R-186 Concurrency and deadlock
MUST verify multi-block concurrency and deadlock and livelock scenarios.
- Why: concurrency bugs appear only when several blocks and software agents run together.
- Check: directed and stress tests plus assertions cover the specified concurrency scenarios.

### R-187 Power, clock, reset and security
MUST verify the power, clock, reset and security or access-control scenarios that the specification requires.
- Why: these scenarios cross block boundaries and are rarely covered by block-level tests.
- Check: the power and security test report lists each scenario and its result.

### R-188 Performance and portability
MUST verify performance, bandwidth and latency targets and demonstrate emulation or FPGA portability where required.
- Why: a functionally correct SoC that misses its performance target is not shippable.
- Check: the performance report compares measured results with the targets, and the portability log records the platforms used.

### R-189 SoC sign-off and post-silicon plan
MUST complete SoC sign-off and define the post-silicon correlation plan.
- Why: sign-off without a post-silicon plan leaves the first silicon bring-up without a way to compare pre-silicon and measured behaviour.
- Check: manual - gate G6 records the sign-off and the post-silicon plan.

## Test design and reporting rules (R-250–R-259)

### R-250 Combined-function tests
MUST select legal combined-function scenarios where shared resources, timing or state create relevant interaction risk, preserving per-function and interaction checkers. Do not require every possible feature combination; R-246 records the combinations in the functional verification matrix and fixes their priority, and R-247 requires the description of each combined test.
- Why: purposeful combinations expose interaction defects while controlling run count and debug cost.
- Check: each selected combination names distinct functions and its interaction rationale.

### R-251 Constrained-random stimulus
MUST define random stimulus domains, exclusions, distributions, boundary samples and seeds from the verification contract. Full-range random data is allowed when its entire domain is legal; negative tests deliberately violate a named rule and check the specified error response.
- Why: legal traffic and intentional negative traffic need different expectations; overconstraints also hide bugs.
- Check: stimulus constraints and negative-test expectations cite requirements or protocol clauses.

### R-252 Coverage-efficient tests
MUST select tests using measured incremental coverage, runtime, interaction risk, checker diversity and retained bug regressions. Keep high-risk directed tests, distinct fault-detection tests and required stress even when they add no unique bin; record the reason.
- Why: equal bin sets do not imply equal bug-detection capability.
- Check: the test-selection record lists gain, cost and retained-test reasons before removing or merging a test.

### R-253 Fault-injection tests
MUST add a fault-injection test for every safety mechanism and error path named by the specification, including a DCLS comparison error when the design implements dual-core lock-step.
- Why: a safety mechanism that is never exercised can be present, connected and still fail to detect the fault it exists for.
- Check: manual - the vplan lists each safety mechanism, its injected fault, its checker and the expected error response.

### R-254 Reuse existing VIP
MUST use an existing qualified VIP instead of writing new agent components when that VIP supports the required protocol, role and configuration; the self-written verification model of R-320 is still required beside it.
- Why: a new component duplicates qualification cost and introduces a second implementation of the same protocol.
- Check: manual - the block or SoC plan names the VIP and version used, or states why no existing VIP fits.

### R-255 Protocol deviations
MUST verify against the protocol standard and record every intentional design deviation from that standard, with its clause, reason and verification impact, in the verification report.
- Why: an undocumented deviation looks like a DUT bug, and a testbench that silently follows the deviation certifies non-compliant behaviour.
- Check: manual - the verification report has a deviation table, and each row names the clause, the design limit and the approved reason.

### R-256 VIP creation or update report
MUST report to the user before creating a new VIP or changing an existing VIP, with the reason, scope, version impact and affected blocks.
- Why: a new or changed VIP changes the verification baseline and may invalidate evidence produced with the previous version.
- Check: manual - the report records the user's decision and the affected evidence bundles.

### R-257 Detailed exclusion report
MUST record each coverage exclusion in the uncovered-point audit and exclusion ledger of `coverage/coverage_report.md` with its metric, point identity and scope, requirement or clause, technical reason, evidence, alternative coverage, owner and expiry.
- Why: an exclusion without evidence is indistinguishable from a coverage hole, and a short reason cannot be reviewed later.
- Check: manual - `coverage/coverage_report.md` contains every field for every exclusion.

### R-258 Force prohibition
MUST drive coverage scenarios through the declared DUT top module's documented inputs and interfaces (R-298), using legal transactions, clocks, resets and configuration. MUST NOT reach a coverage target by forcing an internal DUT signal or by using a hierarchical write, deposit or simulator API to override internal DUT state. Read-only observation of internal signals for assertions, coverage and debug is allowed.

If an internal override appears unavoidable for diagnosis or a specification-required fault injection, analyze the affected requirement, why top-level stimulus cannot exercise it, alternatives tried or ruled out, the signal and value, the activation and release window, affected checkers and coverage, owner and removal plan. Present the analysis and ask the user to decide before adding, enabling or running the override. Continue with top-level stimulus or leave the gap open while approval is pending or if it is denied.

MUST isolate an approved override in a diagnostic or fault-injection run. Report its results and approval separately. Do not import coverage from that run into closure or use it as evidence that the state is reachable through the DUT interfaces.

- Why: internal overrides bypass the behavior under test and can hide real defects or create unreachable states.
- Check: `scripts/vlsit_verify_closure.py` checks hashed sources, receipt stimulus scripts and run commands, requires prior approval for detected or declared overrides, and rejects approved exception runs in coverage totals or passing vplan evidence. Manually trace stimulus through the top-level interfaces and review indirect or tool-specific overrides that static scanning cannot resolve.

### R-259 Single verification report
MUST deliver one verification report file that contains the test results, testcase quality and human-review status, bug and fix records, coverage, exclusions, waivers, protocol deviations, VIP changes, force report, rule-ID table and residual risk, with a reason for every exception.
- Why: scattered reports go out of sync, and a reviewer cannot see the whole verification state in one place.
- Check: manual - the report contains every section named by `reference/templates/vlsit_verification_report.md.tpl`.

## Coverage rules (R-200–R-208)

### R-200 Coverage plan
MUST approve a coverage contract before stimulus, with an authoritative requirement inventory, configurations, unique obligations, explicit bins, assertion kinds, separate metric denominators/targets, scope and exclusions.
- Why: targets and denominators chosen after a run can hide verification gaps.
- Check: vlsit_verify_plan.py check with --spec-index and vlsit_verify_closure.py validate the respective plan and measured closure inputs.

### R-201 Code coverage is not enough
MUST treat code coverage as necessary but not sufficient for sign-off.
- Why: code coverage shows that a line ran, not that its result was checked or that the specification was met.
- Check: the closure report shows functional, assertion and mutation evidence alongside code coverage.

### R-202 Coverage credit
MUST credit coverage from accepted source-bound runs only, using approved bin catalogs and a set union by bin identity/configuration. Reconcile aggregate counts, bin IDs and contributing run IDs exactly; a high self-reported percentage is not evidence.
Exclude diagnostic and fault-injection runs that use internal overrides (R-258).
- Why: summed seeds, unrelated reports and invented denominators inflate coverage.
- Check: schema v2 closure recomputes metrics and rejects mismatched catalogs/counters/sources.

### R-203 Assertion non-vacuity
MUST require explicit per-property status and failure/activity counters. Simulation properties need accounted attempts, completions, pending, disabled, cancellations and implication antecedents; missing fields are unknown. Formal properties need unbounded proof/non-vacuity results with reviewed, source-bound assumptions and proof artifacts.
- Why: default-zero failures and contradictory counters permit false closure.
- Check: closure rejects not_run properties, inconsistent counters, absent assumptions and incomplete evaluations.

### R-204 Mutation coverage
MUST measure mutation coverage for checkers at the level's target.
- Why: mutation testing shows whether the checkers can distinguish faulty RTL from correct RTL, which coverage alone cannot show.
- Check: the mutation report lists injected, killed, equivalent and survived mutants and the resulting score.

### R-205 Coverage exclusions
MUST obtain a named approver for every coverage exclusion before it is credited.
- Why: an exclusion without an approver is a silent coverage hole that nobody owns.
- Check: manual - `coverage/coverage_report.md` names an approver for every exclusion.

### R-206 Coverage merging
MUST merge compatible coverage across tests and seeds by point identity and document the calculation in `coverage/coverage_report.md`. Show raw hit/total and adjusted (raw hit minus approved excluded hits)/(raw total minus approved exclusions) with counts and rates per metric and scope. Use N/A for a zero denominator and retain the original measurements.
- Why: an average hides the weakest metric and makes a partially covered design look closed.
- Check: the coverage report shows each metric separately with its own covered and coverable counts.

### R-207 Closure report
MUST publish the coverage closure in `coverage/coverage_report.md` with covered and coverable counts, waivers, residual risk, and a related-files table giving each path and its purpose. Link this report from the verification report.
- Why: a single percentage cannot show what remains uncovered or who accepted the risk.
- Check: manual - gate G5 records the closure report and the residual-risk decision.

### R-208 Code-coverage report reviewed by an engineer
MUST produce a unified `coverage/coverage_report.md` for the final regression round with every metric the simulator supports (line or statement, branch, condition or expression, toggle, FSM), merged and per instance, with covered and coverable counts, and every uncovered item analyzed as reachable with the planned test, unreachable with the specification or parameter reason, or excluded under R-205; present it to a human verification engineer and record the engineer's decision on the coverage level (accepted, or more tests required with the items) with name, date and comment, never filling in that decision; when the simulator cannot measure coverage, stop and ask for one that can, and do not report the coverage step as done.
- Why: a coverage level is a risk decision that an accountable engineer makes on the full list of holes, and a report that is optional, partial or approved by the agent itself hides untested logic.
- Check: manual - the coverage report of the final round lists every supported metric and every uncovered item with its analysis, and gate G5 records the engineer's decision, name and date.

## Regression rules (R-215–R-222)

### R-215 One testlist
MUST keep one testlist as the source of regression scope so that tests outside it do not run in sign-off.
- Why: several testlists drift apart, and a test that runs outside the signed testlist has no owner or acceptance criterion.
- Check: manual - compare the testlist with the regression command and the sign-off test set.

### R-216 Reproducible runs
MUST re-run any recorded test from its manifest and obtain the same result, without relying on undocumented environment state.
- Why: a result that depends on an unrecorded environment variable or file cannot be defended in review or reproduced by another engineer.
- Check: `scripts/vlsit_verify_evidence.py check` verifies the manifest fields that a replay needs.

### R-217 Regression tiers
MUST define smoke, nightly and full tiers with timeouts and pass criteria.
- Why: without tiers every change triggers either too little or too much regression, and the schedule collapses.
- Check: manual - the testlist assigns every test to a tier and the tier definitions state a timeout and a pass criterion.

### R-218 Failure triage
MUST triage every failure as a DUT, testbench, specification, environment or tool, or known-issue failure.
- Why: an untriaged failure is repeatedly re-debugged and may be wrongly waived as a testbench problem.
- Check: the triage record names one category, the evidence and the owner.

### R-219 Quarantine policy
MUST quarantine a test only with a bug ID, owner and expiry, and never permanently.
- Why: a permanently quarantined test silently removes coverage and is forgotten.
- Check: manual - review the quarantine list for a bug ID, owner and expiry.

### R-220 Flaky tests
MUST detect and report flaky tests and treat a flaky test as a defect, not a pass.
- Why: a test that passes and fails on the same code destroys trust in the whole regression result.
- Check: the regression history records the pass and fail pattern and the seed for each flaky test.

### R-221 Regression metrics
MUST track pass rate, coverage trend and bug curve for every regression.
- Why: a single run says little about whether the verification is improving or regressing.
- Check: the regression dashboard or report shows the three trends against the previous baseline.

### R-222 Clean regression for sign-off
MUST require a clean regression and an approved residual-risk list for sign-off.
- Why: a sign-off with unexplained failures transfers an unknown risk to silicon.
- Check: manual - gate G6 records the clean regression result and the approved residual-risk list.

## AI rules (R-230–R-239)

### R-230 No AI sign-off
MUST NOT let an AI model sign off a gate or replace a named human approver.
- Why: an AI model cannot carry the accountability that a gate decision requires.
- Check: manual - every gate record names a human approver.

### R-231 Candidate artifacts
MUST keep every AI-generated code, assertion, coverage, test or diagnosis as a candidate until it passes the level's deterministic checks and a named human review.
- Why: AI output can be plausible, compilable and still semantically wrong, so tool acceptance and human judgement are separate safeguards.
- Check: the evidence bundle contains the AI provenance record, the tool results and the reviewer approval.

### R-232 Specification-only AI authoring context
MUST exclude DUT RTL and RTL-derived artifacts from any AI context used to write the verification plan, testcase, expected values or checks. If the current context contains such material, use a clean authoring context and supply the approved specification and incorporated clauses under R-103.
- Why: implementation behavior and interface assumptions extracted from RTL can bias independent verification.
- Check: the authoring input record identifies the approved sources and confirms the absence of RTL and RTL-derived inputs.

### R-233 Grounded prompts
MUST ground every AI prompt in specification IDs, protocol clauses and the target level's contract.
- Why: an ungrounded prompt lets the model invent requirements and protocol rules that the design never had.
- Check: the prompt record lists the requirement IDs and protocol clauses used.

### R-234 Provenance record
MUST record AI provenance with the model, version, prompt hash, context hashes, output hash, tool runs and reviewer.
- Why: without provenance an AI-assisted artifact cannot be audited, reproduced or separated from tool-produced evidence.
- Check: manual - review `ai/provenance.json` against `reference/templates/vlsit_ai_provenance.json.tpl`.

### R-235 Assertion acceptance gate
MUST validate every AI-generated assertion with compile, non-vacuity, mutation detection and a semantic-alignment review against the specification.
- Why: formal proof against the RTL shows consistency with the implementation, not fidelity to the specification, and weak or vacuous properties can pass.
- Check: the assertion validation report lists the compile result, per-property activity/non-vacuity, mutation kills and the reviewer's alignment decision.

### R-236 Reject trivial AI coverage bins
MUST reject an AI-generated coverage bin that is reachable but does not represent a specification scenario, even when it is linked to a requirement.
- Why: an easy or invented bin raises the coverage percentage without increasing confidence.
- Check: the coverage review records a justification for every AI-generated bin and rejects the trivial ones.

### R-237 Test validation against mutants
MUST validate every AI-generated test against mutants or known bugs, not only against golden RTL.
- Why: a test that passes on the golden RTL may still be unable to detect the bug it was written for.
- Check: the test evidence contains the golden result and at least one mutant or known-bug result that the test detects.

### R-238 Evidence-backed debug hypotheses
MUST require every AI debug hypothesis to cite log lines, waveform times or assertion IDs, and a human must confirm the root cause.
- Why: a plausible diagnosis without evidence can send the debug effort in the wrong direction and hide the real defect.
- Check: the triage record contains the citations and the human root-cause decision.

### R-239 AI governance checklist
MUST apply data classification, model-version pinning, license review and prompt-injection defenses before AI use.
- Why: unclassified data, a silently upgraded model and an injected instruction can each invalidate the result or leak the design.
- Check: the AI governance checklist is part of the run record and names the data class, model version, license decision and prompt-injection review.

## Verification strategy rules (R-240–R-249)

These rules fix the order and the method of the work. The principles behind them and the ordered workflow are explained in `reference/vlsit_verification_strategy.md`.

### R-240 Method allocation per obligation
MUST assign each vplan obligation a verification method (`formal`, `simulation`, `formal+simulation`, `emulation` or `review`) with a one-line reason, using formal first for control logic with a bounded state space and simulation for data paths, long sequences, performance and system use cases.
- Why: a control-logic corner case that random simulation may never reach is exhaustive for a formal engine, while a long data-path scenario is cheaper and more convincing in simulation.
- Check: `scripts/vlsit_verify_plan.py check` validates the `method` column vocabulary; manual - the plan document states the reason for each method choice.

### R-241 Always-on checkers
MUST run every test with every checker, assertion and scoreboard that applies to the active configuration enabled; a disabled checker is recorded with its scope, reason, owner and approver.
- Why: a checker that is enabled only in its own test lets every other test pass while it violates that rule, and a test checks many functions only when all of their checkers watch it.
- Check: manual - the environment configuration enables all applicable checkers by default, and the verification report lists every disabled checker with its record.

### R-242 Failure-mode list
MUST derive a failure-mode list from the specification for each feature and map every failure mode to a scenario, a checker and a coverage bin or a reasoned not-applicable entry.
- Why: corner-case bugs live in the ways a feature can fail, and a list that is written down can be reviewed for omissions, while random stimulus only reaches them by chance.
- Check: manual - every row of the failure-mode table in the plan document names a vplan obligation, or a reason and an approver for not applicable.

### R-243 No verdict tampering
MUST NOT change a checker, expected value, assertion, coverage bin, constraint, exclusion or waiver to turn a failing or missing result into a passing one unless a triage record classifies the failure as a testbench or specification fault and a named human approves the change.
- Why: weakening the oracle is the cheapest way for a person or an AI agent to make a regression green, and it hides exactly the bug the oracle was built to find.
- Check: manual - every oracle change made after the first failing run of the affected test links a triage record (R-218) and an approval, and the verification report lists it.

### R-244 Reviewed report rows
MUST give every test result and every failure-analysis row of the verification report a review record with the reviewer identity (engineer name, or AI agent and model version), a verdict (`agree`, `disagree` or `needs-info`), a comment and the author's response. Testcase source and associated waveform review additionally require a hardware verification engineer under R-284; AI review is advisory only.
- Why: a second reader catches wrong verdicts and weak root-cause claims, and recording the exchange keeps the disagreement and its resolution auditable.
- Check: manual - no review cell is empty; a review by an AI agent is labelled as advisory and never replaces the human approval of R-113 and R-230; an open `disagree` or `needs-info` blocks the gate that uses the row.

### R-245 Verification plan document
MUST write the verification plan document from `reference/templates/vlsit_verification_plan.md.tpl` beside the machine-readable vplan, with the scope, the feature-to-requirement map, the method allocation, a summary of the selected environment that links to the design verification specification (R-248), the always-on checkers, the test plan, the coverage model, the failure-mode list, the functional verification matrix (R-246), the closure criteria and the risks, and keep the two consistent.
- Why: the CSV holds the traceability that scripts check, but a reviewer approves strategy, architecture and closure criteria only from a readable document.
- Check: manual - every test and obligation in the document exists in the vplan and the reverse, and gate G0 records the approval of both.

### R-246 Functional verification matrix
MUST record a functional verification matrix, generated from the vplan with `scripts/vlsit_verify_plan.py matrix`, in the verification plan document (the function inventory of section 3 and the test plan of section 6) and in the verification report; it lists for every test the features and functions it exercises (the feature of its row and every function in `combines`) with their requirements, and for every feature and function the combined tests and the single-function tests that exercise it.
- Priority: complete the configuration-basic gate under R-304 first. Within each phase, write, schedule and run tests in defect-risk order. Assign each test a priority based on the likelihood and consequence of the targeted bug. When risk priorities tie, run combined tests before single-function tests and wider combinations first. Keep directed single-function tests for high-risk corner cases, bug reproduction, bring-up, debug, or functions without a legal combination. Use `combine_na=<reason>` when no legal combined test exists.
- Why: a reviewer can see from one table which functions each test combines and which functions are only ever tested alone, and running the highest-risk tests first finds consequential defects early while the single-function tests still isolate them.
- Check: `scripts/vlsit_verify_plan.py matrix` writes both tables and `check` reports no `WARN` of R-246, or each warned function has its reason; manual - the matrix in the plan document and in the report equals the generated one, and the testlist uses the matrix order within each phase and runs the basic phase before extended cases.

### R-247 Combined-test description
MUST describe every combined test with the exact functions it combines and the interaction it checks: the vplan row names every function in `combines` and states the interaction in `interaction` (which functions run together, the shared resource, timing or state that couples them, and the failure the combination can expose), and the test-plan row, the testlist entry and the report row repeat the same function list.
- Why: a combined test whose functions are not named cannot be reviewed for completeness or debugged, because a failure cannot be traced to one function or to their interaction.
- Check: `scripts/vlsit_verify_plan.py check` reports an `ERROR` for a combined row with an empty `interaction` and a `WARN` for a vplan without the column; manual - the function list is identical in the vplan, the test plan, the testlist and the report.

### R-248 Design verification specification
MUST write a design verification specification from `reference/templates/vlsit_dv_spec.md.tpl` after G0 and before any environment code, and obtain its approval at gate G1; it specifies the selected environment with a layered block diagram kept as an editable source, the layers and components with their reuse class, the configuration, the methodology (stimulus layering, directed, random and fault-injection mix, reference-model coupling, formal share, reset handling, end of test, error-injection hooks), the reuse design and the method for writing a testcase with the scenario API, a template and a worked combined-test example; it is written section by section with `reference/vlsit_dv_spec_guide.md`, first as the design issue approved at G1 and then as the as-built issue after each regression (R-290 to R-295).
- Why: the verification plan says what to verify, but reviewers and the engineers who write tests need one document that says how the environment is built and how to extend it, before code makes the structure expensive to change.
- Check: `scripts/vlsit_dv_spec_check.py --issue design` passes; manual - `sim/docs/00_plan/dv_spec.md` has every section of the template filled, the block diagram source exists, the G1 record in `signoff.md` names the approver, and the plan document section 5 summarizes the same selected option.

### R-249 Environment options and the user's choice
MUST propose in the design verification specification at least two environment options that fit the verification goals, each with a block diagram, its methodology, what it reuses and how a new testcase is written, compare them in one table on reuse across tests, vertical and horizontal reuse, effort per new testcase, environment build effort, simulation speed, random and coverage support, model integration, debug, tools and licenses, learning curve, main risk and fit for the DUT, recommend at most one with the reason, offer an open choice, and record the user's choice and reason verbatim before building the environment.
- Why: the environment is the costliest verification decision to reverse, and the right choice depends on the team, the tools and the reuse targets that only the user knows.
- Check: manual - section 3 of the design verification specification has two or more options, a filled comparison table, at most one recommendation and a recorded choice dated before the first environment file.

## Scalable verification rules (R-260–R-280)

### R-260 Complete requirement inventory
MUST reconcile the approved in-scope inventory, including protocol clauses, with the vplan in both directions. Represent out-of-scope items in the reviewed scope record; never silently remove them from the specification.
- Why: A partial plan cannot establish completeness.
- Check: vlsit_verify_plan.py check --spec-index reports missing and unknown IDs.

### R-261 DUT boundary and applicability
MUST choose level from the DUT boundary and verification purpose, not CPU/accelerator/memory-map keywords. Apply VIP release rules only to released VIP packages; record the applicability of inherited rules for local BFMs.
- Why: Block verification should not acquire unnecessary SoC/UVM infrastructure.
- Check: The scope record names the DUT boundary, applicable rules, configurations and abstraction layers.

### R-262 Verification without a VIP
MUST inventory reusable agents first; when none fits, define a project-local BFM, passive monitor, independent checker, assertions and coverage for the supported interface subset. Do not label a local BFM a qualified full-protocol VIP.
- Why: A scoped environment can verify an IP without claiming unsupported compliance.
- Check: The no-VIP contract states supported roles, standard revisions, timing, unsupported features and agent self-tests.

### R-263 Independent executable models
MUST independently derive and qualify C/C++/Python models and their scoreboards, recording actual source hashes, numeric/state/reset/error semantics, limits and reviewed known-answer, boundary, negative, reset and fault-detection evidence. A data checker must reference its qualified model and show positive reconciled comparisons with no mismatches or pending work.
- Why: an unqualified or idle scoreboard can label untested behavior passing.
- Check: schema v2 validates model/checker qualification, source files and per-run comparison counters.

### R-264 Model coupling and speed
MUST choose the least complex available model coupling that meets feedback/timing needs: batch vectors first, transaction streams next, in-process DPI/C++ or existing Python simulation bindings when needed. Keep cycle/protocol checks outside untimed functional models.
- Why: A functional model does not verify cycle timing or a physical link.
- Check: The integration record explains the coupling, simulator support, backpressure, concurrency and replay behavior.

### R-265 Required scenario dimensions
MUST maintain a reviewed scenario matrix assigning each in-scope requirement/configuration to normal, boundary, error, recovery, reset, backpressure and concurrency obligations or justified N/A entries. Include additional dimensions required by the selected architecture/profile.
MUST extract a reviewed parameter inventory from the approved specification independently of the test matrix. List every legal enumerated option and both values of feature switches. For large numeric ranges record default, minimum, maximum, transition boundaries and representative equivalence classes with specification references. Include extra configurations for required interactions. Use the inventory to form a basic test matrix that covers every listed option under a legal build, with test and check IDs for the option's observable behavior.
- Why: requirement ID presence alone cannot establish scenario completeness.
- Check: closure reconciles the matrix, inventory, configurations and every vplan obligation.

### R-266 Measured coverage closure
MUST iterate measured gaps through triage, targeted stimulus or formal analysis, rerun and updated evidence. Distinguish unreachable, illegal, unimplemented checker, missing stimulus and tool limitation. A coverage plateau triggers analysis rather than automatic closure.
- Why: More seeds alone do not establish completeness.
- Check: The gap log records classification, next action, runtime budget and measured change.

### R-267 Baseline and result integrity
MUST re-hash every actual RTL, include, filelist, verification, model and build dependency listed in the reviewed build manifest. Bind source receipts to actual compiled inputs/top/parameters/defines/options, configuration/tool identity, contract and baseline. Use qualified result producers and hash-verified raw logs; normalized results must exactly match receipt payloads.
- Why: hashing an opaque manifest or a log does not bind measured behavior to the current DUT.
- Check: schema v2 rejects changed inputs, mismatched receipts, unqualified producers and recognized raw failure markers; review producer/dependency-export trust separately.

### R-268 Requirement closure
MUST close each requirement only after all matrix obligations/configurations have source-bound measured results or explicit current waivers. Reconcile vplan status and evidence IDs before closure. Require every metric family to be measured or explicitly declared N/A with a reviewed reason; applicable functional/assertion obligations cannot suppress their coverage family.
- Why: one normal-path pass or an inconsistent plan cannot establish complete verification.
- Check: closure validates the complete matrix/policy and outputs measured/waived/unmet counts separately.

### R-269 Scalable IP profiles
MUST select and adapt a processor, packet/interconnect, compute-accelerator or codec profile to the actual supported architecture and standard revision. Record physical-layer and system-level exclusions.
- Why: Large IP families need different oracles and abstractions.
- Check: The profile decisions are recorded using reference/vlsit_large_ip_verification.md.

### R-270 Honest execution and sign-off
MUST distinguish plan/artifact validation, measured closure, conditional closure and human sign-off. Default CI exit 0 is reserved for MET without waivers; MET_WITH_WAIVERS returns 3 unless an explicit allow-waivers policy is selected. A campaign with no accepted run cannot close. Preserve unknowns and trust limitations.
- Why: a shared success code or a fully waived unexecuted campaign can be mistaken for verified hardware.
- Check: machine-readable closure verdicts, explicit waiver approval artifacts and regression tests enforce the distinction.

### R-271 Bounded regression complexity
MUST define compile reuse, simulation/runtime budgets, deterministic seeds, failure replay, stimulus reduction and resource limits under R-277 to R-280. Prefer one harness and shared transaction APIs; introduce UVM/PSS or extra model dependencies only when justified by project needs and available tools.
- Why: Infrastructure and unconstrained cross products can cost more than the verification they enable.
- Check: The plan records environment size, tiers, retained-test rationale and measured coverage per runtime.

### R-272 Independent simulation workspace
MUST create a separate sim/ workspace outside the original design RTL tree for every new simulation project, following reference/vlsit_sim_workspace.md. Record a compatibility map for existing layouts and preserve original evidence. Keep design inputs separate from per-run build outputs; never reuse a run directory for a fresh execution.
- Why: mixing generated outputs with design sources or reusing stale builds undermines handoff and clean replay.
- Check: init rejects overlapping/nonempty trees; execute/replay refuse existing run IDs; package checks verify retained structure.

### R-273 Retained replay inputs
MUST retain every build/runtime dependency, complete environment/testbench, model, vector, generated source, root build file, configuration and required coverage artifact. Reconcile a reviewed transitive compiler/runtime dependency export with actual retained inputs; unresolved discovery cannot support a completeness or replay claim. Maintain a catalog of all baseline snapshots and complete failed/passing run inventories; preserve and back up the entire package. Do not automatically delete or overwrite history.
- Why: hashes of an incomplete input set or only the selected baseline cannot reveal missing dependencies or deleted historical evidence.
- Check: schema 2 validates dependency closure, runner, literal includes and explicit filelists; all registered runs/snapshots and root/coverage files are checked. Missing catalog/history blocks resealing even with --force. Review exporter completeness and actual compiled-input evidence under R-267.

### R-274 Exact commands and environment records
MUST retain actual setup/build/compile/simulation/coverage commands, argv, working directories, tool versions, seeds, timeouts, exit codes and logs. Record relevant variable values, source, setup order and overrides; execute cold replay with an isolated declared environment. An empty declaration needs a reason. Provision secrets externally by name without retained values. Preserve nested tool commands and review generated files before sharing.
- Why: handwritten command metadata and an uncontrolled inherited shell can hide dependencies and reproduce a different build.
- Check: project instructions and per-run execution receipts agree; the runner captures actual subprocesses/version output and public environment configuration. Secret argv is rejected and captured output is redacted for provisioned secret values; other files require review.

### R-275 Detailed handoff and cold replay
MUST deliver a detailed bilingual sim/README.md and state the exact replay case/configuration/seed/observable scope. Never accept handwritten cold_replay=pass. Require a fresh snapshot-bound build and simulation, actual successful command receipts, new build/result artifacts, completed checked cases, matching tool versions and an explicit comparison with a registered original execution of the same baseline before claiming replay success. Qualify result producers; report unavailable replay as not_run and failures as fail. Keep package integrity, executed replay, measured closure and human sign-off separate.
- Why: stale logs, exit code zero, unchecked results or one smoke case cannot prove campaign reproducibility.
- Check: execute/replay use retained helper/runner, fresh run IDs and isolated variables; check reconciles receipts, case scope and exact normalized results. The self-tests cover missing history/dependencies, false replay metadata and actual subprocess success/failure. Hashes/receipts do not authenticate an untrusted producer or prove exhaustive hardware correctness.


### R-276 Reusable verification generators
MUST when creating a reusable simulation environment, provide retained project generator script(s) that generate specification/vplan-linked testcases and the applicable reusable environment components from reviewed configuration/templates. Include the testcase generator and environment-component generator functions, whether in one script or separate scripts. Store generators, source configuration, templates, generated outputs, exact regeneration commands and a generation manifest under sim/; generation must be deterministic for fixed inputs, refuse silent overwrite, and support an explicit check/diff or regeneration review. Generated code/data require normal review and qualification before execution or closure.
- Why: hand-authored one-off tests and environment code are difficult to reproduce, extend or reuse consistently.
- Check: the dependency export includes generator scripts/configuration/templates/outputs; the manifest binds generator version/hash, input hashes, command, output paths/hashes and linked requirement/scenario IDs. Re-running on a clean copy produces the recorded output set or a reviewed diff; reviewers confirm tests and components implement the approved contract.

### R-277 RAM budget and bounded concurrency
MUST define a reviewed campaign resource budget in `sim/env/resource_budget.json` before simulation, including observed host RAM, reserved RAM headroom, a simulation RAM budget or explicit `not_measured` reason, and maximum concurrent jobs. Default to one concurrent simulation job; increase concurrency only when measured peak memory for the relevant job class shows that the selected count fits the reviewed RAM budget and headroom. If one-job peak memory is unknown, use a bounded pilot under an available limit or pause for a reviewed alternative. Stream or batch large vectors/model data instead of loading unbounded datasets into memory. Record per-run peak RAM and its measurement method in `resource_usage.json`; mark unavailable measurements explicitly and never present estimates as measured values.
- Why: evidence-based concurrency and bounded data handling prevent simulation workers or large model inputs from exhausting host memory.
- Check: the reviewed resource budget and each run's `resource_usage.json` are present and hashed; the job limit follows measured peak memory, or defaults to one when peak memory is unavailable.

### R-278 Tiered waveform capture
MUST define a reviewed waveform capture policy in `sim/env/resource_budget.json`, avoid full-chip/full-duration dumps by default, and capture only the signals and time windows required by a planned verification or diagnostic need. In addition, capture one separate, run-bound waveform for each of the ten highest-priority testcases in the campaign, or for every testcase when the campaign contains fewer than ten (R-283). Preserve the original run when a targeted diagnostic capture is needed and use a new run with the same configuration and seed. Record waveform status, scope, time window and any omitted-capture reason in `resource_usage.json`, then include and hash that file in the evidence manifest.
- Why: compact, targeted waveforms control storage while the mandatory high-risk sample remains directly inspectable by an engineer.
- Check: each run records `captured` or `not_captured`, its reason and scope; the risk-ranked testcase list identifies the required waveform set, each required test has its own waveform in its evidence bundle, and failures that need extra detail have a targeted waveform in a new run.

### R-279 Disk budget and run admission
MUST define the observed free disk, a reviewed minimum-free-space stop threshold and a conservative per-run output estimate with its basis in `sim/env/resource_budget.json`. Before each run, ensure the expected outputs of all admitted concurrent jobs fit above the threshold; if output size cannot be credibly estimated, first perform a bounded pilot under a reviewed size limit or pause for a reviewed alternative. Record free disk before/after, expected output bytes and actual run output size in `resource_usage.json`. If a safe free-space measurement cannot be obtained, mark it `not_measured`, disclose the limitation and pause the campaign until a reviewed alternative is available.
- Why: a preflight disk gate prevents a regression from exhausting the workspace and corrupting evidence or unrelated work.
- Check: each launched run has measured free disk and a credible output estimate; the run plan shows the aggregate expected output for concurrent jobs fits above the threshold. If safe free-space measurement is unavailable, no run launches until a reviewed alternative is in place.

### R-280 Lossless evidence storage
MUST preserve the exact contents of retained RTL, testbench, environment, logs, coverage, snapshots, runs and evidence. Lossless compression is allowed only when the decompressed bytes match the original SHA-256 and the run manifest/retention catalog are updated and checked; deleting or overwriting retained artifacts to meet a resource limit is prohibited.
- Why: space savings must not erase the replay basis or audit history.
- Check: compressed artifacts have original/archive hashes and a successful round-trip result; manifests/catalogs validate and all original bytes remain recoverable.

## Testcase quality and human-review rules (R-281–R-287)

### R-281 Testcase source header and software flow
MUST put a completed, structured header at the beginning of every testcase source. It identifies the test ID and priority; purpose; requirement and feature IDs; DUT configuration and preconditions; the ordered software-visible flow or a justified `N/A`; stimulus; named checkpoints with trigger and expected result; checker/oracle; targeted failure mode; seed and exact replay command; and the waveform ID or reason it is outside the required waveform set. Describe software initialization, configuration writes, start, polling/interrupt/data handling and shutdown when applicable. A protocol-level testcase without software interaction records `N/A` with a reason and describes its full transaction sequence instead. Do not leave placeholders in an executable testcase.
- Why: reviewers must be able to understand what a testcase intends to prove and when it should detect a defect without guessing from stimulus code.
- Check: manual - every testcase source has all applicable fields from `reference/templates/vlsit_testcase_header.md.tpl`, and the recorded sequence/checkpoints agree with its vplan row and specification.

### R-282 Testcase quality and demonstrated detection
MUST assess every testcase for requirement traceability, meaningful stimulus, an independent expected result, active checker coverage, reached checkpoints, bounded completion and reproducibility. Do not credit a testcase as effective from a simulator exit code, a `PASS` string, code coverage or assertion inactivity alone. For each highest-priority testcase, name at least one plausible defect/fault it targets and show that the qualified checker detects an applicable injected fault or mutation; if injection is technically inapplicable, record why and provide an equivalent known-bad oracle/checker qualification, otherwise leave detection effectiveness unqualified. Report valid, killed, survived, equivalent and invalid mutants separately.
- Why: a passing test can be vacuous, exercise the wrong path or use an ineffective oracle.
- Check: the testcase-quality report shows source review, execution/checkpoint evidence, checker activity, targeted defect classes and fault-detection results per testcase; survivors and unqualified detection remain open findings, not PASS evidence.

### R-283 Mandatory priority-test waveforms
MUST select the ten highest-priority testcases from a risk-ranked campaign list and save one separate waveform artifact for each selected testcase; if fewer than ten testcases are in the campaign, save a waveform for every testcase. Bind each waveform to the test ID, actual run ID, configuration, seed and source/build hashes. Capture enough named signals and a bounded time window to show the relevant setup, software/transaction flow, checkpoints and observed response. Store and hash the waveform in the run evidence bundle; a screenshot, waveform plan or shared multi-test dump without per-test separation does not satisfy this rule.
- Why: a human engineer needs observable, source-bound evidence for the tests most likely to expose consequential defects.
- Check: the priority list, testlist, run manifests and waveform index agree; each required testcase has a distinct waveform file with a valid manifest hash and the listed checkpoint signals.

### R-284 Per-test engineer review
MUST require a named hardware verification engineer to inspect every testcase source and its actual result, and every waveform artifact produced for the campaign, before testcase quality or the campaign is described as human-reviewed. Record per-test source and waveform hashes, reviewer name/role, date, disposition, findings and response using `reference/templates/vlsit_testcase_review.csv.tpl`. The review of tests without a waveform records the approved `N/A` reason. AI review may assist but cannot fill, infer or substitute the engineer's disposition.
- Why: automatic checks cannot reliably establish that a human-readable testcase and waveform match the intended behavior.
- Check: each test has a completed engineer review record; every waveform artifact has an explicit reviewed disposition; pending, rejected or disputed rows block human-approved sign-off.

### R-285 False-PASS integrity response
MUST treat any demonstrated false PASS, vacuous PASS, fabricated evidence or misrepresented human review as an `INTEGRITY_HOLD`, an AI-verification integrity failure and dishonest/misleading verification behavior. Immediately retract affected PASS, mutation, coverage and closure claims; preserve the original sources, logs, waveforms and hashes; stop success reporting; identify all affected tests and runs; acknowledge plainly that the prior claim was false and the earlier conclusion unreliable; and require root-cause correction plus fresh, source-bound reruns and engineer review before restoring any verdict. Never silently edit the result or characterize a confirmed false PASS as a minor documentation issue. Do not claim deliberate intent unless evidence establishes it.
- Why: a false PASS can hide a design defect and destroys trust in dependent coverage and closure claims.
- Check: the report records the integrity incident, retracted claims, affected evidence, root cause, corrective action, fresh run IDs and engineer review; no affected old run is relabeled as passing.

### R-286 Minimum functional checks per testcase
MUST plan and implement at least five distinct executable functional checks per testcase, in any combination of checkpoints with an active checker and assertions. For each check, document a stable ID, specification requirement or clause, trigger, expected observation, checker or assertion ID, deadline or timeout, and explicit failure condition in the source header. Different observations of the same requirement may count when they check distinct specification-defined behaviors or phases. Count a checkpoint and its backing assertion once. Exclude repeated hits, duplicate predicates, printed markers, and checks without a specification reference. If fewer than five meaningful checks can be derived, record the gap and revise the scenario or ask the specification owner before accepting the case.
- Why: a testcase should check multiple concrete observations, including intermediate behavior when the specification defines it.
- Check: reconcile the five or more unique planned IDs with the source and recorded outcome per ID. A test cannot receive PASS or coverage credit when a required check did not run, was vacuous, or lacked evidence. Record early termination as the actual non-passing result and show any checks not reached.

### R-287 Reusable environment and fast testcase authoring
MUST build the environment so that a new testcase is a test-layer file derived from the base test that only selects a configuration and composes scenarios of the scenario library, with no edit of the environment layer; a test that needs an environment change records the reason in the design verification specification, and the change is made in the reusable scenario, configuration or component layer, never inside the test.
- Why: an environment that must be edited for each test slows every new test, spreads copies of the same logic and lets one test weaken a checker that every other test relies on.
- Check: manual - the environment files are unchanged across the testlist (compare their hashes in the run records), every test source derives from the base test and uses the scenario API, and every environment change is listed in section 6 of the design verification specification.

## Design verification specification rules (R-290–R-305)

### R-290 Evidence rule for human review
MUST write the design verification specification for a human verification engineer who has not seen the code: a document control table (version, issue, date, a status that says it is a draft for engineering review and not a sign-off, author, companion documents, editable diagram source), a "How to read this document" paragraph, every number and fact with its source file as `path:line` and the date it was read, "unknown", "not measured" or "not implemented" wherever no file shows the fact, results taken only from run records, and no change to the RTL or the tests made to write it.
- Why: a reviewer can approve only what can be checked, and a plausible value without a source, or a planned criterion that reads like a result, leads the approver to sign off verification that was never done.
- Check: `scripts/vlsit_dv_spec_check.py` checks the control table, the status wording and the paragraph, and warns when no `path:line` is cited; manual - the approver samples the cited sources (checklist of `reference/vlsit_dv_spec_guide.md`).

### R-291 Strategy, scope and method allocation
MUST state in the design verification specification the in-scope and out-of-scope items with the reason for each exclusion, numbered checkable goals each naming the kind of oracle that judges it, one row per verification level with its scope, location, tool and oracle, the principles that make the results trustworthy with how each is enforced, and a method allocation table with one row per feature group of the specification, the level and checker that cover it, and a status of planned, measured, runs and fails, not measured or not implemented.
- Why: the method allocation table is where a reviewer finds the feature that no level verifies; without it an untested feature is invisible.
- Check: `scripts/vlsit_dv_spec_check.py` checks the out-of-scope list, the numbered goals, the level rows and a status in every allocation row.

### R-292 Architecture, file map and component description
MUST give in the design verification specification the block diagrams of the environment with an editable source and a caption (the system environment, and the levels with their oracles and the verdict flow when there are several), the clocks and resets with their values and the deliberate differences between instances, a file map with the role of every environment file, every configuration knob with its range, default and effect, and one description per component with its purpose, parameters, ports, clocks and reset, behaviour with source lines, API, the printed observations that the pass rule does not read, and its limitations.
- Why: the reviewer judges the environment from this section alone, and the limitations and unchecked observations are exactly where a defect passes unnoticed.
- Check: `scripts/vlsit_dv_spec_check.py` checks a figure, a file-map row and a purpose and a limitation for every component.

### R-293 Test-writing guide
MUST give in the design verification specification a complete copyable test file template whose header holds the fields of R-281, every build-time macro or define a test may set, the environment API with what each call checks and its timeout, numbered rules for a test specific to this environment (every expected value checked by a check call, expected values from the standard or the specification and never from a DUT waveform, declared and time-limited deliberate violations, listed hierarchical DUT writes, the time budget, registration in the testlist and the specification), a worked combined test, the run commands and a review checklist for a new or changed test.
- Why: a new engineer writes correct tests only when the rules are written down, and a reviewer checks a test only against a stated checklist.
- Check: `scripts/vlsit_dv_spec_check.py` checks the template header fields, three or more rules, a run command and five or more checklist questions.

### R-294 How correctness is ensured
MUST explain in the design verification specification why a passing test means a correct DUT: one row per oracle with the source of its expected behaviour, what it reads, what it detects and what it cannot detect; the qualification of every oracle before it is trusted, preferably without the DUT, with known-bad inputs, deliberate faults or mutants and their counts; the rule for excusing deliberate protocol violations; the machine-checked pass rule with the script line that implements it; the evidence each run keeps; the fail-before and pass-after evidence for bug fixes; and the residual risk of the method.
- Why: an oracle whose blind spots are not stated, or that was never shown to fail on a known-bad input, can label a defective DUT as passing, and the approver cannot see it.
- Check: `scripts/vlsit_dv_spec_check.py` fails an oracle without a "cannot detect" entry, an empty qualification table, a missing pass rule or a missing residual risk.

### R-295 As-built issue after a regression
MUST issue an updated version of the design verification specification after each regression that changes the verification picture, filling from the run records the test inventory with the purpose, checks, requirements, disturbance, waveform and result of every test, the results per campaign with pass, fail and not-evidenced counts and the first failure line of each failing test, the coverage and assertion status stated plainly, every inconsistency found between the specification, the plan, the tests and the results with both locations, the gaps of the method with their effect, the recommendations ordered by the risk they remove with an owner, and the reproduction commands; the earlier issue is kept.
- Why: a design issue says what was intended, and only the as-built issue shows the reviewer what was actually verified, what failed and what is still unknown.
- Check: `scripts/vlsit_dv_spec_check.py --issue as-built` fails a design-issue placeholder left in sections 10 and 11, an empty inventory, results, coverage, gaps or recommendation section, and results that cite no run record.

### R-296 Environment and testbench structure diagrams
MUST draw in the design verification specification at least two figures, each an editable draw.io file (no Mermaid, LaTeX/TikZ, Graphviz, PlantUML or ASCII art): the environment (DUT instances, agents or BFMs, reference model, monitors, scoreboards, assertions and coverage with the direction of every connection) and the testbench structure (the hierarchy from the top module through the clock and reset generators, interfaces, DUT wrapper, bind files and environment instance to where the test layer plugs in), plus an internal diagram for every complex component; every figure labels each block with its name in the code and the file map, labels each connection with its interface or signal group and direction, distinguishes active from passive blocks, marks a checker that reads a signal inside the DUT, draws the DUT boundary and has a legend, and every component of the component description appears in at least one figure.
- Why: a reviewer understands the environment from its pictures first, and a figure with generic boxes, unnamed connections or missing components hides exactly the structure the reviewer must approve.
- Check: `scripts/vlsit_dv_spec_check.py` fails when section 4.1 lacks the environment figure, the testbench structure figure or the legend, when the diagram source is missing or is not a `.drawio` file, when a Mermaid or other text-diagram block is used, and warns for a section 5 component that no diagram source names; manual - the approver compares the figures with the file map.

### R-297 One design verification specification file
MUST keep the whole description of the verification environment of one DUT in one file, `sim/docs/00_plan/dv_spec.md`: scope and DUT boundary, environment diagrams, components and interfaces, build flow, testcase structure and writing, assertions and checkers, scoreboard and reference model, coverage strategy, regression, traceability, inventory and results; the machine-readable companions (`vplan.csv`, the testlist, run records, the bug report) are referenced from it, never repeated as separate narrative documents; when the project already has scattered verification documents (test plans, result notes, coverage plans, defect sections inside result files), the specification lists each one in a supersession table with the section that now replaces it.
- Why: a reviewer who must open five documents to understand one environment misses the contradictions between them, and an engineer who extends the environment cannot know which document is current.
- Check: `scripts/vlsit_dv_spec_check.py` fails a missing section of the template and warns when the supersession table of 1.6 is empty while the companion row names other narrative documents; manual - no other narrative document of the environment exists in `sim/docs/` outside the supersession table.

### R-298 DUT boundary and interface signals
MUST state the DUT boundary (top module, parameters, what lies inside and what the environment models) and describe every interface between the environment and the DUT, and between environment components, with its signals: name, width, direction seen from the DUT, clock, reset, protocol and revision, and the components that drive and observe it.
- Why: a checker or a driver that is connected to the wrong signal, clock or reset still compiles, and only a signal-level interface table lets a reviewer see it before the first test runs.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the boundary table of 1.5 or the interface table of 4.6 has no row or a row without a signal, a direction or a clock.

### R-299 Independent build flow
MUST build and run the environment from its own retained filelists inside `sim/`, with paths relative to one root variable, without any path into a scratch, temporary or personal folder and without the build output of another project, and with one documented command per configuration that builds and runs a test from a clean checkout; the specification lists each filelist, the root variable, the supported simulators and the command per configuration.
- Why: an environment that builds only on its author's machine or from another project's scratch folder cannot be rerun by a reviewer, a regression server or the next project, so its results cannot be reproduced.
- Check: `scripts/vlsit_dv_spec_check.py` fails when section 4.7 has no build row with a filelist and a command, and when a filelist or command names an absolute, temporary or user-home path; manual - one configuration is built from a fresh clone with only the documented command.

### R-300 Testcase structure, randomization and self-checking
MUST describe how a testcase is structured and written so that it reuses the scenario library: the base test and the phases every test follows, the reusable sequences or tasks and their parameters, the constraint and seed policy (every random value drawn from one seed that the log prints and the replay command accepts), and the self-checking rule (every expected value is compared by a checker or a check call during the run, never by comparing a log or a waveform after it).
- Why: a test that hides its own random choices cannot be replayed, and a test that only prints values passes whatever the DUT does.
- Check: `scripts/vlsit_dv_spec_check.py` fails when section 7.8 lacks the seed policy, the replay of a seed or the self-checking rule.

### R-301 Assertion and checker architecture
MUST design the assertions and checkers as reusable, bind-able units: one checker module or interface per protocol or interface, parameterized and attached with `bind` (or the tool's equivalent) without editing the DUT source, each assertion with an ID traced to a requirement, an explicit reset and disable condition, and a `cover` or hit counter; the regression report gives the hit count of every assertion and checker, and an assertion or checker that was never exercised in the regression is reported as a failure of the regression or as a recorded gap, never as a pass.
- Why: an assertion that never fires its antecedent passes vacuously, and an assertion written inside the RTL or copied per project cannot be reused or reviewed as a set.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the checker table of 8.8 has no row, a row without bind target, requirement or hit-count method, or when 8.8 does not state the rule for unexercised checkers.

### R-302 Scoreboard and reference model
MUST specify every scoreboard and reference model: the transactions it compares, where each side is sampled, the matching key and the ordering rule (in order, out of order by key, or associative), how expected values are produced (independent model, prediction or table), the end-of-test check that every queue is empty and every expected item was matched, and the error count that the pass rule reads.
- Why: a scoreboard that silently drops unmatched items, or that never checks its queues at the end, reports a pass for a DUT that lost data.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the table of 8.9 has no row or a row without a matching rule or an end-of-test check.

### R-303 Coverage strategy
MUST state the coverage strategy before the regression: the metrics (code coverage types, functional covergroups and their bins, assertion cover, requirement coverage), the target of each metric, how coverage of several configurations and seeds is merged, the exclusion and waiver policy with the approver and the file that records each exclusion (R-205), and the tactics for fast closure (test grading and ranking, coverage-directed random, formal proof of unreachable bins, removal of redundant tests from the fast tier).
During closure, use uncovered points to identify plausible defects or untested boundary conditions. A testcase added for coverage MUST name the specification-derived failure mode or bug hypothesis, exercise the relevant corner case, judge it with an active checker or assertion, and map the run to a named functional coverage bin, cross, or assertion activation point. Require evidence that the check ran and that the target was reached. A code-coverage-only run or a functional hit without a correctness check is exploratory and earns no verification closure credit. Keep raw coverage counts and identify such runs when reporting credited evidence going into closure.
MUST report option status and coverage per build configuration. Show the parameter values, applicable metrics with hit/total and target, basic verdict, and evidence or gap. Merge compatible seeds within a configuration. A campaign-wide summary cannot supply missing evidence for an option or another configuration.
- Why: coverage targets set after the results are seen bend to the results, and a merge or an exclusion policy that nobody wrote down makes the reported number impossible to reproduce or trust.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the metric table of 6.3 has no row or no target, and when 6.3 names no merge method, waiver policy or closure tactic.

### R-304 Regression tiers and branches
MUST record in the specification the regression tiers of R-217 with their tests, seed counts and time budget, and define the branches that rerun the suite under different conditions where they apply - the RTL branch, the synthesized or gate-level netlist branch, the metastability branch that randomizes synchronizer delays with its own seeds, and any X-propagation, low-power or other variant - each with its command, its seeds and the defects it can expose; a branch that does not apply is listed with the reason.
MUST run the basic option tests first and pass the configuration gate before starting extended directed or random regression, interaction sweeps, or coverage-driven proof runs. Each selected basic build runs checked normal and applicable reset behavior, including how disabled options behave, with named functional bins and source-bound evidence. A failed, missing, waived, or unchecked basic test cannot open the gate. Retain unrelated environment qualification checks as preparation. Run the remaining tests in defect-risk order (R-246).
- Why: an RTL-only regression with fixed seeds cannot expose synthesis mismatches or clock-domain crossings that fail only when a synchronizer resolves late.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the tier table of 6.4 has no row with seeds and a budget, or when the branch table of 6.4 does not list the RTL, netlist and metastability branches with a command or a reason.

### R-305 Traceability from requirement to check
MUST give the traceability from every requirement to the testcases that exercise it, the checks (assertion IDs, scoreboard, check calls) that judge it, the coverage bins that show it was reached and the latest result, generated from `vplan.csv` and the run records rather than typed by hand, with every requirement that has no test, no check or no bin listed as a gap.
- Why: a requirement that is exercised but never checked, or checked but never reached, looks covered in a test list and is the usual place where a defect escapes.
- Check: `scripts/vlsit_dv_spec_check.py` fails when the table of 2.6 has no row or no generation command; `scripts/vlsit_verify_plan.py check` reports the missing edges.

## Bug report rules (R-310–R-312)

### R-310 One unified bug report
MUST record every defect found at any level, by any test, checker, review or tool run of the verification, in `bug_report/vlsit_<ip>_verification.md` below the IP root, the format being `reference/vlsit_bug_report_standard.md`, and update `spec/VLSIT_<IP>_BUG_REPORT.md` with `scripts/vlsit_bug_report.py summary` at the end of every run, also when no bug was found; the step report is written from `reference/templates/vlsit_bug_report.md.tpl`: an index table with one row per bug and one table per bug with its ID, title, level, testcase, seed, log and line, symptom, root-cause analysis, evidence, classification, severity, proposed action, conclusion and the engineer columns; defects are never kept only as prose sections of a results file, the verification report or the design verification specification, which refer to the bug IDs instead.
- Why: defects scattered across result notes and review sections are counted twice or not at all, and nobody can see which ones are still waiting for a decision.
- Check: `scripts/vlsit_bug_report.py check` fails a bug without a table, an index row or a required field, and an index that disagrees with the bug tables.

### R-311 Bug analysis and evidence
MUST analyse every bug before proposing an action: the reproduction (test, seed, configuration, exact command and the first failing log line), the expected behaviour with its specification or standard reference, the observed behaviour, the root cause traced to a `file:line` of the RTL, the testbench, the specification or the tool, the evidence (waveform file with signals and time window, probe or assertion output), the classification (RTL defect, specification defect or ambiguity, constraint defect, testbench defect, tool or flow issue, not a defect) with a confidence of fact or inference, and the proposed action with the test that will prove the fix (fail before, pass after).
- Why: an action proposed without a traced root cause fixes the symptom, and a conclusion without evidence cannot be checked by the engineer who must decide.
- Check: `scripts/vlsit_bug_report.py check` fails a bug whose reproduction, root cause, evidence, classification or proposed action is empty, whose classification is outside the list, or whose root cause names no `file:line` while the classification is a defect.

### R-312 Engineer confirmation of each bug
MUST give every bug the columns `Engineer Confirmation`, `Engineer`, `Date` and `Resolution`; the AI writes `Pending` and never fills the other three; only the named engineer sets the decision to `Fix RTL`, `Fix SDC`, `Fix setup`, `Update document`, `Waive` or `Need more info` with a name and a `YYYY-MM-DD` date; a bug is closed only when the decision is set and its resolution is recorded - the commit and the fail-before and pass-after runs for `Fix RTL`, the document and revision for `Update document`, the waiver ID with its reason and risk for `Waive` - and `Need more info` keeps the bug open with the question in the resolution.
- Why: the AI can analyse a bug but cannot decide whether the RTL, the document or the test is wrong for the product; a decision without a name, a date or a resolution cannot be audited.
- Check: `scripts/vlsit_bug_report.py check` fails a decision outside the list, a decision without a name or an ISO date, and a closed bug without its resolution; `--require-confirmation` fails while any bug is `Pending` (sign-off).

## Independent verification model and official device model rules (R-320–R-325)

### R-320 Self-written model for every link
MUST build into every test environment at least one self-written verification model, derived from the protocol standard or the specification, that computes the expected behaviour and is compared with the RTL on every DUT interface and end-to-end function, at every level. An environment in which two RTL designs, or two instances of one design, only exchange traffic with each other is not accepted as verification, and its runs earn no pass.
- Why: two designs that share a misunderstanding of the standard agree with each other perfectly, so their traffic passes while both are wrong.
- Check: `scripts/vlsit_model_check.py check` fails a link without a model and an environment without a self-written model; `scripts/vlsit_dv_spec_check.py` fails a missing or unfilled table in 8.10.

### R-321 Model shares nothing with the design
MUST NOT instantiate, import, include, copy or translate RTL of the DUT or of its peer in the verification model, or read internal DUT signals to form an expected value.
- Why: shared code carries the same defect to both sides of the comparison and the difference disappears.
- Check: `scripts/vlsit_model_check.py check` reports RTL files, copies, instances, packages and headers used by a model; manual - the review of R-263 looks for a hand-made translation and for hierarchical references.

### R-322 Undecided differences go to the user
MUST record every difference between model and RTL, and when the specification does not clearly decide which side is right, keep both unchanged and give the user an analysis with the first difference, both behaviours, the specification text, the arguments for each side, and the change and impact of fixing the RTL and of fixing the model; the user chooses.
- Why: whoever quietly adapts one side to the other removes the only evidence of a possible defect in the design, the model or the specification.
- Check: `scripts/vlsit_model_check.py check` rejects an incomplete analysis, a verdict against an unclear specification and a decision without engineer, date and reason; `--sign-off` fails while a difference is open.

### R-323 Search for the official model first
MUST search, before writing a model of an external device that the DUT connects to, for the simulation model published by the manufacturer of that device or by the body that owns its standard, and record the part number, every source searched, its date and its result in the register.
- Why: the manufacturer knows the command set, the timing and the corner cases of the part, and a hand-written device model repeats the author's misreading of the datasheet.
- Check: `scripts/vlsit_model_check.py check` fails a device without a part number or a search record, and a device without an official model whose record has no manufacturer search; `--sign-off` fails a register without a device list and a device that was not searched.

### R-324 Integrate the official model
MUST integrate a usable official model as the device that the DUT talks to, unmodified, with its own timing checks enabled and with the speed grade and configuration of the target part; an unusable or missing model is recorded with the reason and the replacement.
- Why: an edited model, or one with its timing checks switched off, no longer shows whether the DUT works with the real part.
- Check: `scripts/vlsit_model_check.py check` fails an official model that no link uses, that was modified, whose file hash changed or whose timing checks are off without a reason; manual - the run log shows the configuration and speed grade.

### R-325 Permission and license of a third-party model
MUST NOT download a third-party model, accept its terms, or place its files in a repository or in a delivery without the user's agreement and a license that allows it.
- Why: many manufacturer models are free to simulate with but not to redistribute, or are under a non-disclosure agreement, and a file that was pushed once cannot be called back.
- Check: `scripts/vlsit_model_check.py check` fails a third-party model without source, version, license, approval and redistribution status; manual - `git ls-files` shows no file whose `redistribution` is `not_allowed` or `unknown`.
