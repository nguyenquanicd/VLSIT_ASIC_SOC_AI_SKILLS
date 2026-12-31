# Formal diagnostic exception (R-053)

Use the specification's port facts for the formal top or wrapper. Confirm the
port mapping in the plan and keep the same facts for load and run. The checker
accepts documented inputs and parameters. Outputs may be read in the antecedent
of an environment assumption under R-014. Unresolved aliases, hierarchical
references below the formal boundary and indirect constraints require review.
If an assumption uses a named sequence or function the static checker cannot
resolve, expose the supported input-only expression for checking.

List every used tool constraint file with repeatable `--constraint-source`
when it is not already read from the project. For a custom tool use
`--constraint-top` with the formal boundary name and list every SVA file with
`--sva`. Tool-specific script syntax and indirect writes need manual review.
Keep any exception proposal separate from the sign-off property set.

Before applying an exception, present its purpose, affected requirement,
signal and condition, legal alternatives, effect on proof and cover, and
diagnostic scope. Ask the user for approval and wait for the decision. If
approved, record a JSON object with the following fields:

- `decision` with value `approved`, `approved_by`, and `approved_at` as an ISO
  timestamp with timezone
- `evidence` referring to the actual user decision
- `reason`, `alternatives`, `impact`, and `scope` with the requirement, property,
  signal, configuration and intended diagnostic
- `sites`, the approved location records from the preflight JSON (absolute
  `file`, `line`, and `sha256`). Record the attempted operation in `scope`
  for a manually found constraint outside the scanner's syntax.

Use the approved JSON with `--constraint-exception` at compile, load, approve
and run for the diagnostic project. If any detected site changes, ask again
before rerunning. The plan approval binds the exception file by digest. An
approval cannot add unsupported syntax to the selected tool's profile.

Write the diagnostic results to a separate folder. A diagnostic property's
`status` is `DIAGNOSTIC`, while `diagnostic_status` and `tool_status` retain
the normalized and raw tool outcomes. Process this file only with the
diagnostic report workflow and keep it out of requirement and coverage closure.
