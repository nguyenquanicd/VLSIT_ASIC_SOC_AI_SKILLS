# Question bank

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); SystemVerilog Assertions (SVA). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-004, R-019, R-029). Every question has options, each with what it means and its trade-off, one recommended option at most, and an open choice ("Other: write your own idea"). Ask only what the specification and the conversation do not answer, at most four questions per message.

## Q1 Inputs

- Where is the design specification, and which revision? (file path)
- Where is the output folder? (a new folder; existing files are never replaced, R-002)
- Is RTL available for binding? Options: A, no RTL yet (SVA is written against the specification's port names; recommended); B, RTL given (used to bind signal names and to choose the tool profile, never for expected behavior; R-003, R-038); C, other.

## Q2 Tool and profile

- Which formal tool will run the proofs? Options: A, Q3AFORMAL (found by `vlsit_formal_run.py find-tool`, or the user gives the path); B, another tool (the user gives its documentation so that a profile is built, R-021); C, decide later (the skill writes the plan and the SVA now and runs nothing).
- If Q3AFORMAL is not installed: offer the GitHub link and ask whether the user wants the skill to download and install it (state the file, source, size, licence; R-029).
- Which development profiles does the installed build support? Options: A, baseline only (recommended), plus `Q3A-P0-R0.10` when properties need `* / % **`, reductions, `>>>`, casts or `===` (no special build); B, also the sampled-value profile; C, also four-state (a common falling edge, sequence operators) or liveness; D, the Event Mask profile for several clock domains, asynchronous reset, a common falling edge and `disable iff` inside a module (R151 development build). C and D use other commands, so they form separate groups. The answer is recorded as the confirmation of R-019.

## Q3 Standards

- For each standard found in the specification: revision? Document available? (R-007, R-008). Options when the user has no document: A, the user will supply it; B, the skill proposes a download (the user approves each file); C, the specification's limitation excludes it (the user cites the locator).

## Q4 Gaps in the specification

For a finding of the specification review (R-035) such as a missing or contradictory behavior (a timeout value, a reset value, an error response): offer the plausible readings as options, say which property each would produce, add the open choice, and record the answer as a decision (R-004).

## Q5 Formal configuration

- Which parameter values should the proof use? Options: A, the smallest configuration that shows every behavior (recommended; state why it is enough); B, the default configuration; C, several configurations (more runs, wider claim).
- Bounded or unbounded claim? Options: A, unbounded proof with PDR where the tool allows it (recommended); B, bounded check up to N frames (faster, weaker claim); C, both.

## Q6 After the plan

- Does the user approve the test plan? Options: A, approved as written; B, approved with changes (listed); C, not approved (the skill revises it). Only A or B-after-revision opens the run (R-028).
