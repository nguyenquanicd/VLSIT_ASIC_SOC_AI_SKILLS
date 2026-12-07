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
| Test plan | R-012 .. R-016 | 5 |
| Writing the SVA | R-017 .. R-027 | 11 |
| Approval and execution | R-028 .. R-033 | 6 |
| Language and terms | R-034 | 1 |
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
MUST take every statement about what the design does from the design specification the user supplies, and treat any RTL the user also supplies only as the place where signals are bound and as the input of the tool profile check (R-038), never as the source of expected behavior.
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

### R-036 Each finding gives the reason, the risk and the request
MUST give each finding its locator, what is missing or ambiguous, why it matters for the SVA (which property it blocks or distorts), the risk if the specification is not updated (the wrong result that follows), the information requested, a suggested specification text, the interim handling and a severity of Blocker, Major or Minor.
- Why: the designer updates the specification only when the request shows its cost, and a request without a reason or a risk is easy to postpone.
- Check: `scripts/vlsit_spec_review.py check <report>` reports every finding with all fields, a reason and a risk of real length and no hole; manual - the reason and the risk name this design's signals and properties, not only a general statement.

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
- Why: a requirement without a property or a reason is a silent coverage hole.
- Check: `scripts/vlsit_formal_inventory.py check <inventory> --requirements <ids>` reports no uncovered requirement.

### R-014 Environment assumptions are limited and sourced
MUST limit `assume property` to constraints on design inputs that the specification or a standard states, with design outputs read only in the antecedent, and give each assumption its source and the reason it is legal.
- Why: an assumption that constrains an output or invents an input rule removes the behavior that the proof should find.
- Check: manual - each assumption row names its source and the lint reports no assumption that constrains a design output.

### R-015 Every checked behavior has a cover
MUST pair every behavior that an assertion checks with a cover property that shows the antecedent can occur.
- Why: an assertion whose antecedent never occurs passes without checking anything.
- Check: `scripts/vlsit_formal_inventory.py check` reports an assertion without a paired cover or a reasoned exception.

### R-016 State the claim of each property
MUST state for each property the formal configuration (parameter values), the engine, the bound or the unbounded claim, and what a pass means, keeping a bounded pass separate from an unbounded proof.
- Why: a bounded pass says nothing about longer behavior, and the user must not read it as a proof.
- Check: manual - each property row of the plan has configuration, engine, bound and claim, and no bounded row says proven.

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

### R-022 Reset behavior is written as explicit conditions
MUST write the reset behavior of a property as explicit conditions on the reset signal in the antecedent or the consequent, or start the proof after a declared reset sequence (manifest `reset ... cycles N`), whenever the confirmed profile does not admit `disable iff` for that property.
- Why: dropping `disable iff` without replacing it makes a property fail during reset, and reinterpreting it silently changes the semantics.
- Check: manual - each property that spans a reset names the reset condition, or the plan names the manifest reset sequence it relies on, and the sampled reset values of the profile.

### R-023 Integrate each behavior into one long property
MUST write one property per specified behavior that chains all of its conditions (the trigger, every timing step and every checked effect) in the longest single sequence or implication that the profile accepts, instead of a separate small property for each signal.
- Why: a property that follows the whole behavior checks the relations between its parts, uses fewer proof runs and keeps the plan short.
- Check: the lint reports `SMALL` for a property with fewer terms than `--min-terms`; manual - each split has a recorded reason.

### R-024 Split a property only for a recorded reason
MUST record the reason for splitting a behavior into several properties, which is a tool limit, a different clock or reset scope, or the separation of assert, assume and cover.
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
MUST name signals in the SVA as the specification names its ports, bound through the path `$root.<top>.<port>`, and ask the user for a mapping table when the RTL uses other names.
- Why: the SVA stays tied to the specification, and a mapping table makes the binding reviewable.
- Check: manual - every signal in the SVA appears in the port table of the plan or in the mapping table.

## Approval and execution

### R-028 Nothing runs on the design before the plan is approved
MUST NOT run a formal tool until the user has approved the test plan in this conversation and the approval, with its date, is recorded in the plan, except the build probe (`scripts/vlsit_formal_run.py probe` with the probe files of this skill, on the tool the user chose).
- Why: the plan decides what is claimed, and the user must approve it before results on their design depend on it; the build probe reads only the small sample designs of this skill and tells which keywords the plan may use.
- Check: `scripts/vlsit_formal_run.py run` refuses to run without the approval record; manual - the approval is dated after the final plan, and no tool command before it read the user's RTL or SVA.

### R-029 The tool comes from the user
MUST ask the user which formal tool to run, accept any tool the user provides, suggest Q3AFORMAL with its GitHub link when the user has none, and download or install a tool only after the user agrees to the stated file, source, size and licence.
- Why: the choice of tool belongs to the user, and an unrequested download or install changes the user's machine.
- Check: manual - the report names the tool and its version, and the approval of any download or install precedes it.

### R-030 Report results exactly as the tool gives them
MUST report each property result with the status, the exit code and the evidence path that the tool produced, label an unfinished or bounded result as such and a property that was not run as `NOT_RUN`.
- Why: a bounded pass or a missing run reported as proven misleads the decision that follows.
- Check: `scripts/vlsit_formal_report.py check <report>` finds every property with its tool status; manual - no bounded or missing result is called proven.

### R-031 The detailed report
MUST write a detailed report that gives, for every property, the result and the evidence, for every requirement the verdict, for every standard the compliance conclusion, and for every failure the counterexample trace and a classified likely cause.
- Why: the user decides from the report, and a summary without evidence cannot be audited.
- Check: manual - the report has the sections of `reference/vlsit_report_template.md` and every failed property has its trace and cause class.

### R-032 A failing property is not silently changed
MUST NOT weaken, delete or reclassify a failing property, or loosen an assumption, to turn a failure into a pass unless the user approves the change after seeing the cause.
- Why: changing the check to fit the result hides the bug that the check found.
- Check: manual - each property edited after its first failing run has the cause, the approval and the old text in the inventory notes.

### R-033 Do not modify the design
MUST NOT modify the RTL or the specification, and report a suspected design or specification error as a finding for the user.
- Why: this skill verifies the design, and changing it would invalidate the evidence.
- Check: manual - no RTL or specification file changed in the run.

## Language and terms

### R-034 Language and abbreviations
MUST write the plan, the SVA comments and the report in English, reply to the user in the language they use, and expand every domain abbreviation at its first use with a scoped glossary.
- Why: the artifacts are reused by readers of one language, and an unexpanded abbreviation can mean several things.
- Check: manual - read the first occurrence of each abbreviation and the glossary `reference/vlsit_glossary.md`.
