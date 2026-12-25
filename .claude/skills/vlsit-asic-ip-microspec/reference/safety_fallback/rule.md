# Rules

These rules are mandatory every time this skill runs. When this file, vlsit_safety_workflow.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other. `check`, `score`, `suggest`, `compare` and `all` are actions of `scripts/vlsit_functional_safety_analysis.py`; `scan` and `verify` are actions of `scripts/vlsit_fusa_rtl.py`. Terms are in [reference/vlsit_glossary.md](reference/vlsit_glossary.md).

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Inputs and assumptions | R-003 .. R-005 | 3 |
| Analysis | R-006 .. R-012 | 10 |
| Analysis from RTL | R-019 .. R-025 | 6 |
| Verdict and output | R-023 .. R-018 | 7 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, computed or reviewed only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST ask the user before overwriting or deleting a file that this skill did not create in the current run.
- Why: the user may have edited the file by hand, and a silent overwrite destroys that work.
- Check: the script stops with exit code 1 when an output exists; manual - `--force` was used only with consent.

## Inputs and assumptions

### R-003 Assumed safety goals
MUST mark a safety goal as `assumed` and add an Assumption of Use for its confirmation, unless the user supplied the goal from the item level.
- Why: safety goals come from the hazard analysis of the vehicle item, which an IP specification does not contain.
- Check: `check` rejects a goal without a status; manual - each assumed goal is named in an Assumption of Use.

### R-004 No invented design facts
MUST take every block, interface, size and behaviour from the specification, the RTL or the user, and record each remaining gap as an assumption or an open issue.
- Why: an invented detail becomes a protected block or a failure rate that does not exist.
- Check: manual - trace each block and route to a place in the specification or the RTL, or to an assumption ID.

### R-005 Source for every number
MUST give every failure rate, size, safe fraction and coverage a source and a confidence of `measured`, `supplier`, `literature` or `assumed`.
- Why: the metrics are only as good as their inputs, and the reader must see which inputs are weak.
- Check: `check` rejects missing sources and prints the evidence level.

## Analysis

### R-006 Two approval stops
MUST wait for the approval of the user after the safety goals and again after the mechanism list and configurations, before continuing.
- Why: all later work is derived from these two results, so a late correction repeats it.
- Check: manual - both approvals are in the conversation before the next step started.

### R-007 Complete failure modes
MUST give every safety-related leaf block failure modes for each fault type with a failure rate, with shares that add up to 1, and give a reason for every block excluded as not safety related.
- Why: a missing failure mode raises the metrics without any improvement of the design.
- Check: `check`.

### R-008 Mechanism hardware counts
MUST model the hardware of each on-chip mechanism as its own block with failure rows, or state in `effects` where that hardware is counted.
- Why: a mechanism adds failure rate, latent faults and area, and leaving them out flatters the result.
- Check: `check` warns about a mechanism without `effects`; manual - compare the mechanism list with the blocks.

### R-026 Error injection for every mechanism
MUST decide for every mechanism of the element how software injects an error in silicon and observes the alarm, record it in `injection` with a hardware requirement, and give a reason when injection is not applicable or a recommendation when it is absent or partial.
- Why: without an injection path nobody can show on the real chip that a detector still works, and a dead detector stays a latent fault.
- Check: `check` rejects a mechanism without a complete `injection` entry, requirement, reason or recommendation; manual - each reason names the test that replaces the injection.

### R-027 Real and guarded injection
MUST place the injected error before the detector so that the detector itself raises the alarm, protect the injection against unintended activation, and count its hardware and the failure mode of an unintended injection.
- Why: forcing the alarm proves only the alarm wire, and an unprotected injection control is a new way to violate the safety goal.
- Check: `check` accepts scope `alarm` only as partial and rejects an empty `guard` or `hardware`; manual - an unintended injection has a failure row or an argument in `guard`.

### R-028 Clock and reset monitors at integration
MUST treat the clock monitor and the reset monitor of an IP as mechanisms that the integrator implements outside the IP: credit them in metrics, score and verdict with `location` set to `integration`, name the Assumption of Use, and report the credit and the result of the IP alone wherever the verdict is given.
- Why: a monitor inside the IP shares the clock and reset it has to watch, while a silent credit lets the integrator believe that the IP already contains it.
- Check: `check` rejects a clock or reset monitor without location, Assumption of Use or reason, and warns when a configuration passes only with it; the script writes the note; manual - the report to the user repeats it.

### R-009 Real hierarchy
MUST place each mechanism and failure mode at the module where it is located, at any depth, instead of lifting it to the parent block.
- Why: the diagrams open a tab for each level that contains protection, so a lifted mechanism hides where the protection really is.
- Check: `all` lists the generated tabs; manual - compare them with the hierarchy.

### R-010 Exact protection spans
MUST describe each safety-relevant path as a route with spans from the block that generates the code to the block that checks it, and explain every hop left without protection.
- Why: most coverage gaps sit where one code is removed and the next one is added.
- Check: `check` proves that a route follows real connections; manual - each `UNPROTECTED` hop in `DATA_ROUTES` has a reason.

### R-011 Dependent failures
MUST examine common clock, reset, supply, placement and shared logic for every pair of redundant or mutually monitoring elements.
- Why: redundancy has no value when one cause fails both sides.
- Check: `check` rejects an empty list; manual - each redundant pair has an entry.

### R-012 Comparable configurations
MUST evaluate at least three configurations, one of them without mechanisms.
- Why: the user needs to see which mechanism reaches the target and what it costs.
- Check: manual - count the configurations in the score table.

## Analysis from RTL

### R-019 Complete RTL
MUST analyse every instance below the top module when the input contains RTL, take blocks and sizes from the scan, and list each part that could not be resolved as not analysed.
- Why: the unprotected register in a small forgotten module decides the result as much as the large blocks.
- Check: `verify` ends with PASS; manual - each item under `Not resolved` is cleared or reported.

### R-020 Mechanisms proven in the code
MUST confirm each mechanism by reading its generation, check and alarm in the RTL, and answer every candidate and finding of the scan, before giving it a coverage.
- Why: a name such as `parity` or `safe` says nothing about what is covered or whether it is switched on.
- Check: `verify` rejects missing evidence and unanswered items; manual - open the cited lines of each mechanism.

### R-021 Rewritten from the RTL
MUST rewrite an earlier safety analysis from the RTL in a new version, keep the IDs that are still valid, and list every changed claim.
- Why: an analysis that was written before the RTL describes the intention, and reviewers need to see what changed.
- Check: `compare` against the earlier model, or a manual comparison when there is none; the list is in the specification.

### R-022 As built is separate
MUST keep one configuration with only the mechanisms that exist in the analysed RTL and those credited at integration (R-028), and mark all other mechanisms as `absent` or `partial`.
- Why: a proposal that is mixed with the existing design makes it look safer than it is.
- Check: `check` rejects an RTL model without this configuration or with an absent mechanism in it.

### R-024 RTL is only read
MUST NOT change the analysed RTL.
- Why: an analysis that edits its subject has no baseline, and an RTL change needs its own approval and verification.
- Check: `verify` compares the checksums of the files with the scan.

### R-025 Specification against RTL
MUST record each safety-relevant difference between the specification and the RTL as an open issue with both references.
- Why: one of the two is wrong, and only the designer knows which.
- Check: manual - each difference found while reading is in `open_issues`.

## Verdict and output

### R-023 Recommendations
MUST give a recommendation with priority, finding, change, alternative and verification for every failed gate, every unprotected route hop without an accepted reason and every absent or partial mechanism that the design needs.
- Why: the user needs to know what to do next, not only that the target is missed.
- Check: `check` rejects incomplete entries and, for RTL, mechanisms without a recommendation; manual - each failed gate is addressed.

### R-013 Gates decide
MUST derive pass or fail only from the gates computed by the script.
- Why: a high score can hide one violated target that the assessor will find.
- Check: manual - the reported verdict equals the script output.

### R-017 No tuned inputs
MUST NOT change a failure rate, share, safe fraction or coverage in order to reach a target.
- Why: a tuned input hides the weakness instead of removing it, and the first fault injection campaign exposes it.
- Check: manual - each input changed after the first `score` run has a new source or a design change behind it.

### R-014 Bilingual specification
MUST write the safety specification in English with a Vietnamese summary at the start, unless the user asks for another language.
- Why: customers and assessors read English, while the design team decides from the summary.
- Check: manual - `sections.summary_vi` is filled and states the verdict and the main risks.

### R-015 No certification claim
MUST NOT state that a design is certified, compliant or ready for sign-off, or give a verdict of an `ESTIMATE` model without that label.
- Why: compliance needs independent confirmation measures and evidence that this analysis cannot give.
- Check: the script adds the label; manual - search the report for such claims.

### R-016 Symbols explained
MUST keep the `LEGEND` tab in the draw.io file and extend `meta.abbreviations` with every design-specific abbreviation used in a label.
- Why: a protection diagram is read by people who did not make it.
- Check: `all` lists the `LEGEND` tab; manual - look up each abbreviation of the diagrams.

### R-018 Four diagram colours
MUST draw the draw.io file only in white, black, grey and light purple, and show each state by border, line pattern or text as well.
- Why: the user fixed this palette, and a diagram without signal colours must still be readable in print and by colour-blind readers.
- Check: `drawio` and `all` report any other colour as a layout defect.
