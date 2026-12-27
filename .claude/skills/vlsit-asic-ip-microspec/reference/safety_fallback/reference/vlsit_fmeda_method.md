# FMEDA method, gates and score

<!-- VLSIT_TOC_START -->
**Contents**

- [Failure rate of a block](#failure-rate-of-a-block)
- [One FMEDA row](#one-fmeda-row)
- [Metrics and gates](#metrics-and-gates)
- [One verdict for each safety goal](#one-verdict-for-each-safety-goal)
- [Blocks and sensitivity](#blocks-and-sensitivity)
- [Score](#score)
- [Mechanisms at integration](#mechanisms-at-integration)
- [Evidence level](#evidence-level)
- [Workbook](#workbook)
- [Credible coverage](#credible-coverage)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md). The formulas are those of `scripts/vlsit_fusa_model.py`, and the workbook repeats them as live formulas.

## Failure rate of a block

```
permanent = gates/1e6 * logic_permanent_per_mgate + mem_bits/2^20 * memory_permanent_per_mbit
transient = flops/1e6 * flop_transient_per_mflop + mem_bits/2^20 * memory_transient_per_mbit
```

`gates` includes the flops as gate equivalents. The four base values are inputs with a source. The skill ships none, because they depend on process, supply, temperature and mission profile: ask the foundry or memory supplier, or state an assumption. Transients of combinational logic are counted when `fit_basis.logic_transient_per_mgate` is given (`gates/1e6 *` this value); otherwise `base_rate.set_reason` explains why they are left out.

## One FMEDA row

```
lambda  = block failure rate * share
notsafe = lambda * (1 - f_safe)
rf      = notsafe * (1 - DC_RF)              violation "single"
rf      = 0                                  violation "multiple" (hardware of a mechanism)
latent  = (notsafe - rf) * (1 - DC_L)        permanent faults only
```

- When several mechanisms cover a row, the highest coverage counts. Coverages are not multiplied, because that needs proof of independence.
- `rf` covers both cases: a single-point fault (no mechanism, DC_RF = 0) and a residual fault.
- Transient faults are left out of the latent metric, since they do not persist until a second fault.
- A block with `sm` exists only in configurations that contain this mechanism.
- Permanent and transient faults can have different coverages. A mechanism that runs only at start-up or on demand has none against transient faults.
- A test at start-up lowers the latent faults, not the residual ones: its detection time is longer than the FTTI.

## Metrics and gates

```
SPFM = 1 - sum(rf) / sum(lambda)             separately for permanent and transient faults
LFM  = 1 - sum(latent) / (sum(lambda) - sum(rf))
PMHF = sum(rf permanent) + sum(rf transient) + dual
dual = sum(latent) * sum(notsafe) * lifetime_h * 1e-9
```

`dual` is an upper bound: it lets every latent fault combine with every dangerous fault for the whole life. Replace it with a fault tree if it dominates.

| Gate | ASIL B | ASIL C | ASIL D |
|---|---|---|---|
| SPFM, permanent and transient each | >= 90 % | >= 97 % | >= 99 % |
| LFM | >= 60 % | >= 80 % | >= 90 % |
| PMHF, item target times `pmhf_share` | < 100 FIT | < 100 FIT | < 10 FIT |
| FTTI | FDTI + FRTI <= FTTI for every mechanism against single-point faults | same | same |

ASIL A has no quantitative target in the standard; only the FTTI gate applies. Requiring the SPFM for each fault type is stricter than one combined figure; it stops a large, well protected memory from hiding unprotected logic. A combined figure is the user's decision.

## One verdict for each safety goal

The metrics are computed for each goal, with the ASIL of that goal, and the weakest goal decides. For one goal:

- the blocks that have at least one failure mode with this goal are its hardware elements, and all their failure modes count in `lambda`;
- a mode that does not name the goal is a safe fault of that element;
- `goal_view` of a row gives a different safe fraction or violation for one goal.

The safe faults raise the metric of a goal that needs only a small part of large blocks. This follows the definition of the metric, but it can hide weak logic, so the goal table also shows `Own modes controlled`: the same metric without the modes that do not name the goal. `check` warns when a goal passes only because of them. `Unused allowance` is the smallest free part of the three limits; 0 % means exactly at a limit.

The line `all goals together` in the workbook is information only. Earlier versions of this skill used it for the verdict.

## Blocks and sensitivity

A total hides a small block without protection. The block table lists the metric of each block and its part of the residual rate. `sensitivity` computes the verdict again with equal shares, without safe faults and with doubled base rates, and finds for each mechanism how much of its coverage may be lost. Below 10 % the mechanism decides the verdict: give it evidence first, or add margin.

## Score

| Part | Points | Full points when |
|---|---:|---|
| SPFM | 30 | the lower of the two values reaches the target |
| LFM | 20 | target reached |
| PMHF | 30 | below the limit |
| FTTI | 10 | no mechanism is too slow; 0 without any mechanism |
| Area | 10 | within `area_overhead_limit` |

Below the target the points fall as allowed miss divided by actual miss: 98 % SPFM against 99 % gives half. The verdict comes from the gates alone. A score of 95 with one failed gate is a FAIL. A design without mechanisms has no controlled faults, so its LFM is 100 % and has no meaning.

## Mechanisms at integration

The clock and the reset monitor are implemented by the integrator, outside the IP (R-028). They enter the formulas like every other mechanism, so SPFM, PMHF, FTTI gate, score and verdict include them. Three limits keep the credit honest:

- Credit them only on failure modes that they can observe: clock stopped, wrong frequency, reset stuck or unintended. Give these their own rows; never add the monitor to a row for wrong data or wrong control.
- Their hardware, failure rate, latent faults and area are not in this FMEDA; they belong to the FMEDA of the integrator.
- The Assumption of Use states the coverage, the detection time and the start-up test that were assumed.

The score table shows them in `At integration` and the result without them in `Element alone`; `check` warns when a configuration passes only with them.

## Evidence level

`ESTIMATE` as long as any base failure rate, block size or coverage is `assumed` or `literature`; `EVIDENCED` when all are `supplier` or `measured`. Numbers in an estimate compare configurations. They are not sign-off evidence.

## Workbook

| Sheet | Content |
|---|---|
| Summary | identification, evidence level, verdict of each configuration |
| Assumptions | numeric inputs (yellow) with source, assumptions of use |
| Block_FIT | size and failure rates of each leaf block |
| SM_Catalog | coverage, timing, basis, and the matrix that switches a mechanism in a configuration (1 or 0) |
| Error_Injection | how software tests each mechanism in silicon |
| FMEDA_Permanent, FMEDA_Transient | one row for each failure mode; common columns, then one column group for each configuration, the selected one first |
| Goals | metrics, limits, gates and margin of each goal in each configuration |
| Config_Compare | metrics of the weakest goal, totals over all goals, gates, points, score, verdict, mechanisms credited at integration, result of the element alone |
| Traceability | malfunction to hardware requirement |
| Blocks, Sensitivity, Base_FIT, DC_Evidence, Fault_Injection, DFA, Cost, Systematic | values of the time of generation, without formulas; run `all` again after a change |

FMEDA columns: ID, block, sub-part, failure mode, local effect, effect on the safety goal, goals, violation, block FIT, share, lambda, F_safe and its basis, mechanisms against single-point and latent faults; for each configuration lambda, DC_RF, lambda SPF/RF, DC_L, lambda MPF,L and lambda not safe.

## Credible coverage

- Start from the class in the [mechanism catalog](vlsit_safety_mechanism_catalog.md). Going above it, or above 99 %, needs an `argument`: code distance, exhaustive analysis or fault injection.
- Ask what the mechanism misses: address faults under data-only ECC, faults between two codes, faults in the shared comparator, multi-bit upsets without interleaving.
- Plan a fault injection campaign for each value that decides a gate; `sensitivity` names them, and [vlsit_evidence_guide.md](vlsit_evidence_guide.md) tells how.
