# Coverage report

Use this as the single human-readable coverage report. Carry forward the
applicable coverage analysis and exclusion decisions from earlier reports.
Preserve historical reports, raw measurements, machine-readable inventories
and approval records as evidence. Link the files that exist in this campaign.

| Field | Value |
|---|---|
| Design and revision | <DUT, source digest and specification revision> |
| Campaign and scope | <tool/version, configs, instances, run IDs and inventory> |
| Decision | <G5 status, engineer, date and comment> |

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

For simulation, list the instrumented code metrics and the functional and
assertion bin catalogues used. Record the test and seed selection, hit threshold
and aggregation grain. Keep code, functional and assertion measurements
distinct. Report each measured metric merged and per instance and identify
relevant configurations. Keep mutation measurements distinct from coverage.

## Coverage before and after exclusions

| Metric | Scope | Raw hit / raw total | Raw % | Approved excluded hit / total | Adjusted hit / adjusted total | Adjusted % | Target and status | Evidence |
|---|---|---:|---:|---:|---:|---:|---|---|
| <metric> | <merged, configuration, instance or property group> | <H/N> | <% or N/A> | <EH/E> | <(H-EH)/(N-E)> | <% or N/A> | <target and result> | <source link> |

## Uncovered points and exclusion decisions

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
| <verification report link> | Verification overview, regression results and limitations |
| <raw coverage DB and tool report links> | Original point IDs, counts and per-instance measurements |
| <audit inventory link> | Point-level reasons and exact approved exclusion identities |
| <functional bins and vplan links> | Approved functional scope, per-bin evidence and traceability |
| <run matrix, logs and manifests links> | Replay configuration, evidence and baseline integrity |
| <G5 decision link> | Named coverage decision and approval of exclusions |
| <formal proof links if used> | Evidence for unreachable points with configuration and limits |

## Evidence from coverage-driven scenarios

Record the planned failure mode, requirement, targeted corner case, executed checker or assertion, named functional coverage or activation point, and evidence for both the hit and the check. Use the same configuration and run context for the link. Record raw coverage and exploratory runs separately from credited verification evidence. An unchecked hit remains a verification gap. Record actual defects by bug ID and keep injected-fault results separate.

| Requirement / failure mode | Corner case and configuration | Checker / SVA and result | Functional bin / activation cover and hit | Evidence | Closure decision / bug ID |
|---|---|---|---|---|---|
| <REQ / possible defect> | <scenario and setup> | <ID, result, activation> | <ID and hit> | <run / waveform / witness> | <credit, gap, or BUG ID> |

## Configuration coverage and basic gate

Give each selected configuration its own metric denominator and result. Show basic status for each parameter option mapped to its supporting configuration. Record seeds or run IDs and list failed, not-run and inapplicable items explicitly.

| Configuration and parameter values | Basic checks / evidence | Metric family | Hit / total and target | Unmet options or gaps |
|---|---|---|---|---|
| <configured values> | <result and receipt> | <functional, code, assertion or mutation> | <counts and target> | <gap or none> |
