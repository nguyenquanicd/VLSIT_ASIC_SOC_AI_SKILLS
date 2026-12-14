# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-003 | 3 |
| Skill-specific | R-004 .. R-010 | 7 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or generated only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST NOT overwrite an existing workbook, data file or extraction file unless `--force` is given, and a workbook is replaced only after a time-stamped backup of it.
- Why: the user may have edited the workbook by hand, and a silent overwrite destroys that work.
- Check: `vlsit_clock_reset_generate.py` and `vlsit_clock_reset_extract.py` refuse an existing output without `--force`; the generate report names the backup.

### R-003 Leave the sources untouched
MUST NOT modify any specification, RTL file or architecture document that the skill reads.
- Why: the sources belong to their owners, and the workbook must be traceable to the version that was read.
- Check: manual - only the data file, the extraction files and the workbook were written.

## Skill-specific

### R-004 Give every value a source status
MUST give every clock, reset, PLL and reset-sequence row one status (Spec, RTL, Decision, Proposal or TBD) and an evidence reference, so that no frequency, pin or ratio appears without a source or a stated reasoning.
- Why: the workbook drives the CRM design, and an unsourced number looks exactly like a confirmed one.
- Check: `vlsit_clock_reset_check.py` - status in the allowed set and evidence present on every row that is not TBD.

### R-005 List Fmax with its reason
MUST give each clock row one Fmax in MHz (or TBD) and a description that states the clock's function and why this Fmax is needed, citing the throughput, protocol or timing limit behind it.
- Why: the user asked for Fmax only, and an Fmax without its reason cannot be reviewed or traded off.
- Check: `vlsit_clock_reset_check.py` for Fmax and description presence; manual for the reason inside the description.

### R-006 Keep the design names
MUST use clock, reset and pin names exactly as the design documents, the RTL or the specification write them, without a naming convention of this skill.
- Why: the workbook is read next to the RTL and the CRM spec, and renamed signals cannot be traced.
- Check: manual - every consumer pin in the workbook appears in the cited spec or in the `vlsit_clock_reset_extract.py` output.

### R-007 Cover each block completely
MUST give each physical block a sheet with a clock table, a reset table and a clock relationship matrix, whose consumer columns list every IP clock or reset pin that each CRM output drives.
- Why: the CRM designer builds from this sheet, and a missing pin becomes a missing clock in silicon.
- Check: `vlsit_clock_reset_check.py` for presence and consumers; manual against the `extract` output for completeness.

### R-008 Analyse interfaces of high-performance blocks
MUST mark a block whose clocks are set by throughput as `high_perf` and give it an interface table with the peer, the clocks on both sides, the crossing, the required bandwidth, the bandwidth at Fmax and the margin.
- Why: the Fmax of such a block is only justified by the traffic it exchanges with its neighbours.
- Check: `vlsit_clock_reset_check.py` - a `high_perf` block without interfaces fails.

### R-009 Keep PLL ratios legal
MUST pass `vlsit_clock_reset_check.py` before the workbook is generated, with the limits of the real PLL datasheet (VCO range, PFD range, output divider set, integer-N) entered in the data file whenever they are known.
- Why: a clock plan that the PLL cannot produce is invalid however good the rest of the workbook is.
- Check: `vlsit_clock_reset_check.py` prints `RESULT: PASS`.

### R-010 Record conflicts instead of choosing silently
MUST record every conflict between sources, and every value chosen without a source, as a row of Open_Issues with the finding and the proposal.
- Why: the user decides between conflicting documents; a silent choice hides the decision from review.
- Check: manual - each Proposal or TBD that resolves a conflict has an Open_Issues row.
