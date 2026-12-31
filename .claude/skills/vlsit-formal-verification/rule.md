# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Inputs and scope | R-003 .. R-038 | 5 |
| Specification review | R-035 .. R-037 | 3 |
| Industry standards | R-007 .. R-011 | 5 |
| Test plan | R-012 .. R-043 | 6 |
| Writing the SVA | R-017 .. R-050 | 17 |
| Approval and execution | R-028 .. R-041 | 11 |
| Language and terms | R-034 | 1 |
| Bug report | R-051 | 1 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or installed only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST ask the user before overwriting or deleting a file that this skill did not create in the current run.
- Why: the user may have edited the file by hand, and a silent overwrite destroys that work.
- Check: manual - no existing file changed without a recorded yes from the user.

## Inputs and scope

### R-003 The specification is the only source of design behavior
MUST take every statement about what the design does from the design specification the user supplies, and treat any RTL the user also supplies only as the place where signals are bound and as the input of the tool profile check (R-038) and of the fault injection (R-041), never as the source of expected behavior.
- Why: a property derived from the RTL proves that the RTL equals itself, so only the specification can define what is correct.
- Check: manual - every property of the inventory cites a specification locator (section, table or requirement ID) and none cites an RTL file.

### R-004 Ask about gaps with options
MUST ask the user, with options that each carry an explanation and an open choice, about every question that the specification review (R-035) raises, and record the answer as a decision.
- Why: guessing an expected value turns a specification hole into a proof of the wrong thing.
- Check: manual - the plan lists each question, the options offered and the user's answer, and no property rests on an unanswered question.

### R-005 Extract the specification facts first
MUST extract from the specification, before writing any property, the functions, the interfaces and ports with direction and width, the clocks and resets, the parameters, the requirement IDs, the stated limitations and the standards the design claims to follow, each with its specification locator.
- Why: a property written without the full fact base misses interfaces, resets and limits that change what can be proven.
- Check: `scripts/vlsit_formal_spec.py extract <spec>` lists the facts and the plan section 2 carries them; manual - compare with the specification.

### R-006 Respect the stated limitations
MUST record each limitation that the specification states as an excluded item with its specification locator, and write no property that checks behavior outside a limitation.
- Why: a limitation is a design decision, and a property against it produces a false failure.
- Check: manual - the exclusion table of the plan lists every limitation with its locator and no property covers one.

### R-038 Check the tool profile against the RTL before planning
MUST run the text scan of `scripts/vlsit_formal_rtl_profile.py` (without `--exe`, which runs the tool and falls under R-028) on the RTL before the test plan is written, when the user has supplied RTL and the tool profile lists RTL constructs, and record in the plan the profile it names (or that no profile accepts the design) and the constructs that limit that choice.
- Why: only some profiles can load a given design and the profile limits the keywords of the properties, so a wrong choice shows only at the run, after the plan was approved.
- Check: manual - the formal configuration section of the plan holds the command, the profile and the limiting constructs, or states that no RTL was supplied.

## Specification review

### R-035 Review the specification in depth before planning
MUST review the specification in depth for what an exact SVA needs (clocks and resets with their values, interface protocol rules, cycle-level timing, data semantics, parameters, states, error handling, concurrency, standards claims, limitations and testable wording), write the findings in a specification review report, and give it to the user before the test plan is written.
- Why: a property is only as exact as the sentence it formalizes, and a gap found after the proof costs a rerun and may already have produced a false conclusion.
- Check: `scripts/vlsit_spec_review.py scan <spec>` lists the candidates and `check <report>` passes; manual - the report covers each category of `reference/vlsit_spec_review_guide.md` or states why a category does not apply.

### R-036 Each finding gives the reason, the risk, the request and the owner
MUST give each finding its locator, what is missing or ambiguous, why it matters for the SVA (which property it blocks or distorts), the risk if the specification is not updated (the wrong result that follows), the information requested, the owner who can supply it (`spec`, `rtl` or `engineer`), a suggested specification text, the interim handling and a severity of Blocker, Major or Minor.
- Why: the designer updates the specification only when the request shows its cost, and a request without a reason, a risk or an owner is easy to postpone.
- Check: `scripts/vlsit_spec_review.py check <report>` reports every finding with all fields, a known owner, a reason and a risk of real length and no hole; manual - the reason and the risk name this design's signals and properties, not only a general statement.

### R-037 No property rests on an open blocker
MUST NOT write a property whose behavior depends on a Blocker finding that is still open, until the user answers it or accepts its interim assumption, and record the resolution in the review report.
- Why: a property built on a guess makes the proof answer a question the specification never asked.
- Check: `scripts/vlsit_spec_review.py status <report>` reports no open Blocker, and `scripts/vlsit_formal_inventory.py check <inventory> --review <report>` reports no property that cites an open Blocker.

## Industry standards

### R-007 Identify the standards the design follows
MUST identify every industry standard, protocol or specification that the design claims to comply with, with its name and revision, and ask the user for the revision when the specification names only the standard.
- Why: protocol rules differ between revisions, so a property against the wrong revision is wrong.
- Check: manual - the compliance matrix of the plan names each standard with its revision and the specification locator of the claim.

### R-008 Standard documents come from the user first
MUST ask the user to provide the document of each identified standard, and when the user has none, propose a download that states the file, the source, the size and the licence, and download only after the user agrees.
- Why: the user may hold a licensed copy that must not be replaced by an unverified one, and a download needs the user's consent.
- Check: manual - the plan records for each standard the document provided or the approved download, and no download preceded the approval.

### R-009 Compliance is verified unless the specification limits it
MUST write properties for the checkable rules of every claimed standard, except the rules that a limitation of the specification excludes, and record an excluded rule as `Not verified` with that limitation's locator.
- Why: a design that claims compliance must be checked against the standard, and only an explicit limitation can reduce that claim.
- Check: manual - every rule of the standard that is checkable in the profile has a property or a `Not verified` row with a locator.

### R-010 Cite the standard clause
MUST cite the document, the revision and the clause for every property derived from a standard, and keep the property's wording tied to that clause rather than to a paraphrase.
- Why: a reviewer can check a cited clause and cannot check a paraphrase.
- Check: manual - the compliance matrix and the property inventory give the clause of each standard-derived property.

### R-011 Keep licensed standards in the workspace
MUST keep a standard document in the user's research workspace and quote only the short passages that a clause citation needs.
- Why: a licensed standard may not be redistributed, and a citation does not need the whole text.
- Check: manual - no standard text beyond a short quotation appears in the plan, the SVA or the report.

## Test plan

### R-012 Test plan structure
MUST write the test plan with these sections: summary, specification facts, specification review, standards and compliance matrix, formal configuration, environment assumptions, property plan, cover plan, proof strategy, acceptance criteria, open questions and the approval record.
- Why: the user approves the plan, and a missing section hides a decision from the approval.
- Check: `scripts/vlsit_formal_inventory.py check-plan <plan>` reports every section present; manual - the content of each section.

### R-013 Every requirement is planned or excluded
MUST give every requirement that can be expressed as a finite single-clock behavior at least one property, and give every other requirement a line `Not required (confirmed by user, YYYY-MM-DD): reason`.
- Prioritize properties by the likelihood and impact of real design failures. Plan each high-risk corner or interaction as a spec-linked violation hypothesis, an assertion and an activation scenario.
- Why: a requirement without a property or a reason is a silent coverage hole.
- Check: `scripts/vlsit_formal_inventory.py check <inventory> --requirements <ids>` reports no uncovered requirement.

### R-014 Environment assumptions are limited and sourced
MUST limit `assume property` to constraints on design inputs that the specification or a standard states, with design outputs read only in the antecedent, give each assumption its source and the reason it is legal, and, when the block that drives those inputs is part of the design the user supplied, plan an assertion of the same rule on that block.
- Why: an assumption that constrains an output or invents an input rule removes the behavior that the proof should find, and a rule assumed on one side of an internal interface is proven by nobody until the other side asserts it.
- Check: manual - each assumption row names its source and either the assertion that guarantees it or why its driver is outside the design, and the lint reports no assumption that constrains a design output.

### R-053 Preserve the DUT boundary for proof and cover
MUST make activation and correctness follow from the documented DUT interfaces, legal environment assumptions (R-014), and the specified start state. MUST NOT use `force`, deposits, cut points, `assume`, or equivalent tool constraints to set or constrain an internal DUT signal to obtain a proof or cover. Observe internal state in assertions or diagnostic traces where the plan and profile allow it. An assumption on a separately verified block's actual input still needs the upstream obligation of R-014 when that driver is part of the supplied design.

If a diagnostic needs an internal override, MUST first record the requirement, exact signal/condition, why interface-driven checks are insufficient, alternatives tried, and the impact on reachability, vacuity and proof scope. Present that analysis and ask the user for an explicit decision before applying or running the exception, including compile checks that exercise properties on a stub. An approval records the exact source locations and digests, decision, approver, time and evidence. The regular plan approval of R-028 also applies.

MUST run an approved exception in a separate diagnostic folder. Preserve raw tool statuses and mark the run and each property as diagnostic. Its proof and cover results cannot close a requirement, count as activation or configuration coverage, update the sign-off inventory, or serve as the mutation baseline.

- Check: `vlsit_formal_constraints.py` reports explicit overrides and unresolved assumption references. The compile, load and run scripts enforce prior documented approval for exceptions. Inventory, configuration and report checks keep the diagnostic results out of sign-off. Review indirect constraints and tool-specific syntax manually.

### R-015 Every checked behavior has a cover
MUST pair every behavior that an assertion checks with a cover property that shows the antecedent can occur, or record on the assertion why no cover is possible (`cover_na=<reason>` in the inventory notes).
- Why: an assertion whose antecedent never occurs passes without checking anything.
- Check: `scripts/vlsit_formal_inventory.py check` reports an assertion without a paired cover or a reasoned exception.

### R-016 State the claim of each property
MUST state for each property the formal configuration (parameter values), the engine, the bound or the unbounded claim, what a pass means and which behavior the configuration leaves unchecked, keeping a bounded pass separate from an unbounded proof.
- Why: a bounded pass says nothing about longer behavior, and a configuration narrowed to make a proof finish says nothing about the values it dropped.
- Check: manual - each property row of the plan has configuration, engine, bound and claim, no bounded row says proven, and each narrowed parameter names what is not checked.

### R-043 A bounded result needs a justified depth
MUST NOT report a bounded result of an assertion as passing unless the depth that its behavior needs (`required_depth`) is derived from the specification with its reason and the bound reaches that depth.
- Why: a bounded run that stops before the behavior can happen passes a wrong design, and a depth chosen from how far the tool got proves nothing about the requirement.
- Check: `scripts/vlsit_formal_inventory.py check` reports a bounded assertion without `required_depth` and `depth_reason` or with a smaller bound, and the report gives `BOUND SHORT`; manual - the reason follows from the specification.

### R-052 Formal checks for every legal parameter option
MUST inventory every configurable parameter and its legal options from the specification, with source locators. Plan legal elaborations so every option appears in at least one configuration, including disabled modes and specification-required combinations. Record the legal domain and obligations for ranged parameters. A sampling plan may guide defect discovery, but unsampled legal values remain open unless the verified scope is explicitly narrowed and reported. Use a default configuration with an empty parameter map for a design without configurable parameters.

MUST run the applicable assertions and activation covers for each planned configuration and profile group after its project and plan are approved. Run the basic specified behavior first, including applicable reset and disabled-mode behavior, and prioritize boundary and interaction checks by defect risk. Record actual tool results for each configuration. An unsupported option or a missing run is a gap. A failure, inconclusive result, bounded pass or unactivated assertion retains its own verdict.

- Check: before approval, run `scripts/vlsit_formal_config.py <matrix>`. After execution, run it with `--out <report>` and require exit 0 for execution completeness. It flags missing options, missing runs or properties, and evidence with mismatched project parameter settings. Review the inventory and scope against the specification and use the per-configuration requirement verdicts for formal sign-off.

## Writing the SVA

### R-017 Write only the active tool profile
MUST write the SVA only with keywords that the active tool profile (`reference/vlsit_tool_profile_<tool>.json`) permits, which are its allowed keywords and, under R-019, its confirmed opt-in keywords, and run the lint of `scripts/vlsit_sva_lint.py` against that profile before showing the SVA.
- Why: a keyword outside the tool's supported subset is rejected or silently reinterpreted, so the proof would not mean what the property says.
- Check: `scripts/vlsit_sva_lint.py check <sva> --profile <profile>` reports PASS.

### R-018 Forbidden keywords are never used
MUST NOT use a keyword or construct that the active profile lists as forbidden, such as `accept_on` or `reject_on`, goto or nonconsecutive repetition, unbounded repetition, local variables or an unlisted system function, and no opt-in construct (such as `disable iff`, a second clock or a falling edge) outside the profile that admits it.
- Why: the tool rejects these constructs, and a workaround that reinterprets them changes the meaning of the property.
- Check: the lint reports no `FORBIDDEN` finding.

### R-019 Opt-in keywords need the user's confirmation
MUST NOT use a keyword that the active profile lists as opt-in until the user has confirmed that the tool build supports the named profile, and record that confirmation in the plan.
- Why: a development profile exists only in a build with its flag, and its results are not those of the released profile.
- Check: the lint reports `OPT-IN` findings only with `--allow-profile <name>`, and the plan holds the confirmation.

### R-020 An unlisted keyword is forbidden
MUST treat a keyword that is in no group of the profile as forbidden until the tool's documentation or the tool itself confirms it and the user approves adding it.
- Why: the profile lists what is known to work, and an unknown construct has no evidence.
- Check: the lint reports `UNLISTED` for an unknown system function or operator; manual - a promoted keyword has its source, date and the user's approval in the profile.

### R-021 Another tool needs its own profile
MUST build a keyword profile for a tool other than Q3AFORMAL from that tool's documentation, supplied by the user, and use it only after the user has confirmed it.
- Why: SVA subsets differ between tools, so the Q3AFORMAL profile says nothing about another tool.
- Check: manual - the profile file names the tool, its version, its documentation source and the user's confirmation.

### R-022 Reset effects are written as explicit conditions
MUST write every obligation that a reset cancels or changes with explicit conditions on the reset signal in the antecedent or the consequent, whenever the confirmed profile does not admit `disable iff` for that property.
- Why: a declared start state covers only the start-up reset, the reset stays a free input afterwards, and dropping `disable iff` without replacing it changes what the property means.
- Check: manual - each property whose obligation a reset can cancel names the reset condition.

### R-023 Integrate each behavior into one long property
MUST write one property per specified behavior that chains all of its conditions (the trigger, every timing step and every checked effect) in the longest single sequence or implication that the profile accepts, instead of a separate small property for each signal.
- Why: a property that follows the whole behavior checks the relations between its parts, uses fewer proof runs and keeps the plan short.
- Check: the lint reports `SMALL` for a property with fewer terms than `--min-terms`; manual - each split has a recorded reason.

### R-024 Split a property only for a recorded reason
MUST record the reason for splitting a behavior into several properties, which is a tool limit, a different clock or reset scope, the separation of assert, assume and cover, or an obligation that the specification states as its own requirement or clause and that needs its own verdict.
- Why: unrecorded splitting brings back the small properties that R-023 avoids.
- Check: manual - every group of properties that share a requirement has a split reason in the inventory.

### R-025 One explicit clock per property
MUST give every property exactly one explicit clock event, on a rising edge and on the same clock for every property, unless the user confirmed a profile that admits a common falling edge (four-state or Event Mask) or one clock per property across several clocks (Event Mask), and never mix rising and falling edges.
- Why: an implicit or second clock has no defined meaning outside the profile that admits it, and the tool does not reject properties of mixed edges, so the plan and the lint must.
- Check: the lint reports no property without a clock event, no property with two clock events, no mixture of edges, a falling edge only with `--allow-profile` of a four-state or Event Mask profile, and several clocks only with `--allow-profile Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT`.

### R-026 Traceable labels
MUST label every property with a unique name that has the prefix `as_` (assert), `am_` (assume) or `c_` (cover), give it a plan ID, and record its requirement and clause in the property inventory.
- Why: a failure must lead back to the requirement and the plan row in one step.
- Check: `scripts/vlsit_formal_inventory.py check` reports no unlabeled property, duplicate label or property without a plan ID and requirement.

### R-027 Use the specification's signal names
MUST name design signals in the property code as the specification names its ports, reached through `$root.<top>.<port>` in a standalone property file or through a port of the same name of a monitor or wrapper around the design, and ask the user for a mapping table when the RTL uses other names.
- Why: the SVA stays tied to the specification, and a mapping table makes the binding reviewable.
- Check: manual - every design signal in the property code appears in the port table of the plan or in the mapping table.

### R-040 A cover shows that something happens
MUST write each cover as events that happen together or in sequence, without an implication operator or a negated alternative such as `!a || b`, give each behavior that has covers at least one cover that reads a design output or a reference model, and write a scenario that must never happen as an assertion instead of a cover.
- A coverage-driven scenario MUST target a stated failure mode and link to an assertion or checker that would reject the wrong outcome. Record the specification source, the boundary or event combination, the required or forbidden outcome, and the matching assertion and cover IDs. Standalone reachability probes are exploratory and receive no correctness or closure credit.
- Why: an implication or a negated alternative is reached by traces in which nothing of interest occurs, and a cover of inputs alone shows only that the assumptions admit the stimulus.
- Check: the lint reports `COVER-SHAPE` as an error and `INPUT-ONLY` as a warning; manual - each behavior has a cover that reads an output or a model.

### R-042 Reference models are declared and driven from the interface
MUST list each reference model (an auxiliary register or logic added for the properties) in the plan with the specification locator of the rule it encodes, drive it only from design ports, parameters and other reference models, and start it from the same start state as the design.
- Why: a model that reads internal design state compares the design with itself, and a model that starts elsewhere fails a correct design.
- Check: manual - the plan lists every model with its locator, and no model reads an internal signal of the design.

### R-046 Property code is compiled before it is called ready
MUST NOT describe property code as ready, or run it, unless a Q3AFORMAL build has compiled every one of its properties, on a stub of the design before the approval; for another tool, or when no build is available, state that the code is not compiled.
- Why: the lint reads text and does not know widths or types, one rejected property stops the whole file from loading, and a user who approves code that cannot run has approved nothing.
- Check: `scripts/vlsit_formal_sva.py compile` reports PASS, `scripts/vlsit_formal_run.py approve` refuses without that record (or records `--not-compiled`, which `run` refuses for Q3AFORMAL), and `run` loads the real project before any proof.

### R-047 Properties live in a wrapper around the design
MUST write the properties and reference models in a wrapper module that instantiates the design, unless the start state needs the design as the top (`initial` on a design register) or the user confirmed another form, which R-046 then compiles too.
- Why: the wrapper is the one form that every Q3AFORMAL profile reads, and it leaves the RTL untouched.
- Check: manual - the compile output names the wrapper as the top, or the plan states why another form is used.

### R-049 A bounded Event Mask check fits in one cycle
MUST write every assertion that a bounded Event Mask check runs, and every assumption of such a run, as a check of one clock cycle, holding what happened in earlier cycles in reference registers that are reset like the design; covers may span several cycles, and where this rule applies the behavior of R-023 is integrated through those registers.
- Why: with `|=>` or `##` anywhere in an assertion or an assumption, `dev-check-events` finds an obligation still open at the bound and answers `BOUNDED_INCOMPLETE` or `WITNESS_PENDING_ASSUMPTION`, so a correct design can never pass.
- Check: `scripts/vlsit_formal_sva.py compile` reports FAIL for a multi-cycle assertion of a bounded `events` row and for a multi-cycle assumption of such a run.

### R-050 A clock-sampled assumption does not hold an asynchronous reset
MUST NOT state that an assumption keeps an asynchronous reset released in an Event Mask run; state in the plan that a reset pulse between two clock samples stays possible, and reset every reference model with the reset that resets the logic it watches.
- Why: the assumption is read at clock edges only, the tool offers no constraint between them, and a model that misses a pulse disagrees with the design and reports a false failure.
- Check: manual - the environment section of the plan states the limit, and each reference model has the asynchronous reset of its domain.

## Approval and execution

### R-028 Nothing runs on the design before the plan is approved
MUST NOT run a formal tool until the user has approved the test plan, the property code and the property inventory in this conversation and the approval, with its date, is recorded, except the build probe (`scripts/vlsit_formal_run.py probe` with the probe files of this skill), the compile check (`scripts/vlsit_formal_sva.py compile`) and the load check (`scripts/vlsit_formal_run.py load`), all on the tool the user chose, and ask for a new approval after the plan, the property code, the inventory or the project file changes.
- Why: the plan decides what is claimed and the property code and inventory decide what is checked, so a change to any of them after the approval is not what the user approved; the build probe reads only the small sample designs of this skill, the compile check reads the property files with a stub made from the specification's ports, and the load check elaborates the user's RTL without checking any property, so it gives no result about the design.
- Check: `scripts/vlsit_formal_run.py run` refuses without the approval record or when the plan, an approved property file, the planned columns of the inventory or the loaded project file differ from it; manual - no tool command before the approval, other than the load check, read the user's RTL.

### R-044 Every run starts from a declared state
MUST give every run on a design with state a declared start state through a directive that the active profile accepts (a startup reset sequence or initial state values), and where the profile accepts none, or the user approves a run from any state for a recorded reason, state that limit in the plan and the report and count no cover of that run as activation.
- Why: without it the tool starts from any state, so a correct property can fail and a cover can be reached from a state the design never enters.
- Check: `scripts/vlsit_formal_run.py run` refuses a project without a start-state directive for the proof and Event Mask commands unless `--no-state` (no state element) or `--any-start-state <reason>` is given, and records a four-state run as having no start state; the report gives `ACTIVATION UNCHECKED` for a pass whose cover comes from such a run; manual - the reason was approved and the limit is stated.

### R-048 The real project loads before the approval is asked
MUST load the project with `scripts/vlsit_formal_run.py load` before asking for the approval when RTL exists, record in the plan every difference between the loaded sources and the user's file list (added library or cell files, defines, parameters, edited copies), and edit only a copy, in a way that keeps the behavior of the design, such as naming an unconnected output.
- Why: the compile check uses a stub, so a missing file, simulation-only code or an omitted port shows only when the real design is loaded; found after the approval, it changes what was approved and forces a second one.
- Check: `approve` refuses without `--load` (or `--not-loaded REASON`) and `run` refuses a changed project file; manual - the formal configuration section lists the differences and no file of the user changed.

### R-029 The tool comes from the user
MUST ask the user which formal tool to run, accept any tool the user provides, suggest Q3AFORMAL with its GitHub link when the user has none, and download or install a tool only after the user agrees to the stated file, source, size and licence.
- Why: the choice of tool belongs to the user, and an unrequested download or install changes the user's machine.
- Check: manual - the report names the tool and its version, and the approval of any download or install precedes it.

### R-030 Report results exactly as the tool gives them
MUST report each property result with the status, the exit code, the evidence path and the run record (build, profile, source and project digests, start state) that the run produced, label an unfinished or bounded result as such and a property that was not run as `NOT_RUN`.
- Why: a bounded pass or a missing run reported as proven misleads the decision that follows, and a result that cannot be tied to a build and a source set cannot be repeated.
- Check: `scripts/vlsit_formal_report.py check <report> --results <file>` finds every property with its tool status; manual - no bounded or missing result is called proven.

### R-039 A pass without activation is not evidence
MUST NOT count a passing assertion as evidence for a requirement unless it has a cover with the same plan ID (or the recorded `cover_na` reason for having none) and every such cover was reached in the same run setup (configuration, start state, assumptions and profile), and for a bounded pass reached by a bounded check at a bound no larger than that of the assertion.
- Why: an assertion whose trigger never occurs passes whatever its consequent says, and a trigger that occurs only beyond the bound was never checked.
- Check: `scripts/vlsit_formal_report.py generate` gives `VACUOUS`, `ACTIVATION UNCHECKED` or `INCONSISTENT ASSUMPTIONS` instead of a pass, and `check --inventory` rejects a verdict edited by hand; manual - an assertion without a cover has a recorded `cover_na` reason.

### R-045 Compare with the earlier run
MUST compare the new results with those of an earlier run of the same design, when such a file is available, and report every property that became weaker, disappeared or was checked with another engine, bound or profile.
- Why: a proof that silently turns into a bounded pass, or a property that is dropped, hides a regression behind an unchanged headline.
- Check: `scripts/vlsit_formal_report.py compare <old results> <new results>` lists the changes; manual - the report states them or says that no earlier result exists.

### R-031 The detailed report
MUST write a detailed report with per-property results and evidence, requirement verdicts, standard compliance and classified counterexamples. Link one `coverage/coverage_report.md` for the campaign with measurement scope and method, hit/total before exclusions, (hit minus approved excluded hits)/(total minus approved exclusions) after exclusions, the reachability audit and named approval for each credited exclusion. Both reports list related files and their purposes. Use N/A for a zero denominator and distinguish formal reachability from simulation code coverage.
- Why: the user decides from the report, and a summary without evidence cannot be audited.
- Check: manual - verify the report against `reference/vlsit_report_template.md` and the coverage report against `reference/vlsit_coverage_report.md.tpl`. Tie exclusions to exact goal identities and proof scope, and reconcile the counts with the unchanged tool results.

### R-032 A failing property is not silently changed
MUST NOT weaken, delete or reclassify a failing property, or loosen an assumption, to turn a failure into a pass unless the user approves the change after seeing the cause.
- Why: changing the check to fit the result hides the bug that the check found.
- Check: manual - each property edited after its first failing run has the cause, the approval and the old text in the inventory notes.

### R-033 Do not modify the design
MUST NOT modify the user's RTL or specification files, and report a suspected design or specification error as a finding for the user.
- Why: this skill verifies the design, and changing it would invalidate the evidence.
- Check: manual - no RTL or specification file changed in the run.

### R-041 Mutation works on copies and is not verification evidence
MUST confine fault injection, which measures the strength of the properties, to copies of the RTL after the approval of R-028, and report each surviving mutant as a candidate missing property or an equivalent mutant, never the mutation score as proof of the design.
- Why: a mutation shows what the properties would not notice, which is useful only while the real RTL stays untouched and nobody reads the score as correctness.
- Check: `scripts/vlsit_formal_mutate.py` writes only inside its new work folder; manual - the report keeps the mutation result apart from the verdicts.

## Language and terms

### R-034 Language and abbreviations
MUST write the plan, the SVA comments and the report in English, reply to the user in the language they use, and expand every domain abbreviation at its first use with a scoped glossary.
- Why: the artifacts are reused by readers of one language, and an unexpanded abbreviation can mean several things.
- Check: manual - read the first occurrence of each abbreviation and the glossary `reference/vlsit_glossary.md`.

## Bug report

### R-051 Bug report of the step and overall bug report
MUST record every bug the run found in `bug_report/vlsit_<ip>_formal_verification.md` below the IP root before the run is declared complete, in the format of `reference/vlsit_bug_report_standard.md`, or state there that no bug was found, and then update `spec/VLSIT_<IP>_BUG_REPORT.md` with `vlsit_bug_report.py summary`.
- Why: a bug that stays inside one report is missed when bugs are fixed and closed, and the overall report is the only place that shows the history of all steps.
- Check: `vlsit_bug_report.py check` and `vlsit_bug_report.py summary` print `RESULT: PASS`.
