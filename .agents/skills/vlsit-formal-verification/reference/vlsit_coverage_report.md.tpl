# Coverage report

Use this as the single human-readable coverage report. Carry forward the
applicable coverage analysis and exclusion decisions from earlier reports.
Preserve historical reports, raw measurements, machine-readable inventories
and approval records as evidence. Link the files that exist in this campaign.

| Field | Value |
|---|---|
| Design and revision | <DUT, source digest and specification revision> |
| Formal scope | <tool/version, profile, engine, bound, start state, assumptions and inventory> |
| Exclusion decision | <review status, engineer, date and scope> |

## Calculation method

For each metric and scope, define the measured point identity and inclusion criteria.
Record the tool/version, baseline, inventory, configuration, evidence paths and input
hashes. Merge hits by point identity across compatible runs. A point contributes at
most one hit per scope. Keep incompatible baselines apart and retain the raw tool data.

- Before exclusions: `hit / total × 100%`, using the unfiltered measurement.
- After exclusions: `(hit − excluded_hit) / (total − excluded_total) × 100%`,
  using only approved exclusions within the same metric and scope. For a ledger
  limited to unreachable points, `excluded_hit = 0`. Reconcile any hit that
  contradicts an unreachability claim before crediting it.
- A zero denominator is `N/A (0 measured points)` or `N/A (0 eligible points)`,
  as applicable. A metric without measurement is `not measured` with its reason.
  Keep metrics separate and calculate merged percentages from counts, without
  averaging the individual percentages.

For formal cover reachability, the denominator is the in-scope cover-goal
inventory and the numerator is the set of goals reached under the declared
setup. Apply the activation rules from R-039 and R-044. Retain not-run,
inconclusive and bounded-unreached goals in the inventory. Unreached within a
bound, timeout and resource limit require further evidence for unreachability.
For each approved unreachability exclusion, bind the proof to the matching
source, configuration, start state and assumptions. Report assertion verdicts
and simulation coverage separately from formal goal reachability. When a
simulation campaign already has a coverage report, add the formal results and
proof references to that report.

## Coverage before and after exclusions

| Metric | Scope | Raw hit / raw total | Raw % | Approved excluded hit / total | Adjusted hit / adjusted total | Adjusted % | Target and status | Evidence |
|---|---|---:|---:|---:|---:|---:|---|---|
| <metric> | <merged, configuration, instance or property group> | <H/N> | <% or N/A> | <EH/E> | <(H-EH)/(N-E)> | <% or N/A> | <target and result> | <source link> |

## Uncovered goals and exclusion decisions

Record every uncovered item or point group with exact identities in a linked
machine-readable inventory. Include the requirement, evidence, legal scope
and the next test or proof for open items. Flag pending exclusions as
candidates. Only approved exclusions reduce the adjusted denominator.

| Point ID(s) and scope | Metric | Requirement or clause | Disposition and reason | Evidence and proof limits | Planned test or alternative coverage | Owner | Expiry | Approver, date and decision |
|---|---|---|---|---|---|---|---|---|
| <IDs or linked inventory> | <metric> | <REQ> | <open, unreachable, candidate or approved; reason> | <proof, audit or run> | <test/check or N/A with reason> | <owner> | <date> | <approval or pending> |

## Related files

| File or path | Purpose |
|---|---|
| <formal report link> | Property and requirement verdicts, counterexamples and limits |
| <property inventory and plan links> | In-scope cover goals and specification traceability |
| <results.json and property logs links> | Raw tool statuses, reachability, witnesses and proof evidence |
| <tool project, load record and source manifest links> | Replay setup, source hashes, assumptions and start state |
| <point-level audit and approval links> | Exact excluded identities, proof scope and named approval |
| <raw simulation coverage link if applicable> | Original simulator counts and point IDs |

## Evidence from coverage-driven scenarios

Record the planned failure mode, requirement, targeted corner case, executed checker or assertion, named functional coverage or activation point, and evidence for both the hit and the check. Use the same configuration and run context for the link. Record raw coverage and exploratory runs separately from credited verification evidence. An unchecked hit remains a verification gap. Record actual defects by bug ID and keep injected-fault results separate.

| Requirement / failure mode | Corner case and configuration | Checker / SVA and result | Functional bin / activation cover and hit | Evidence | Closure decision / bug ID |
|---|---|---|---|---|---|
| <REQ / possible defect> | <scenario and setup> | <ID, result, activation> | <ID and hit> | <run / waveform / witness> | <credit, gap, or BUG ID> |
