# Evidence: rates, shares, campaigns, dependent and systematic faults

Guidance only; the mandatory requirements are in [rule.md](../rule.md). Topics follow ISO 26262-11 and ISO 26262-5; read the wording in the user's own copy of the standards.

## Base failure rates

Ask in this order: measured field or test data of the process, data of the foundry or memory supplier, a reliability handbook, an assumption. Never mix values with different conditions without scaling. `base_rate` records the conditions.

| Point | Watch for |
|---|---|
| Confidence level | supplier data at 60 %, a budget at 70 % or 90 %: scale or state it |
| Mission profile | failure rate for each operating hour or each calendar hour |
| Temperature | junction temperature, not ambient; include the self-heating of the block |
| Soft errors | altitude, alpha content of the package, supply voltage; do not lower the rate because the function is used for a short time, put that into `f_safe` with method `usage_time` |
| Package | its share belongs to the integrator unless the product is a complete device |
| Combinational transients | grow with the clock frequency; give a rate or a reason |

When the user has a handbook with a die model of the usual form (constants for each transistor type, a process constant, temperature phases), enter its constants in `base_rate.die_model`, and `check` compares the result with `fit_basis`:

```
rate = (sum(fit_per_transistor * transistors) * exp(-0.35 * years_since_1998) + process_fit)
       * sum(pi_t * hours) / (operating hours + off_hours)
pi_t = exp(arrhenius_k * (1/reference_k - 1/(273 + tj_c)))
```

Fields: `result_key` (the `fit_basis` entry), `areas` (`fit_per_transistor`, `transistors`), `years_since_1998`, `process_fit`, `arrhenius_k`, `reference_k` (default 328), `phases` (`tj_c`, `hours`), `off_hours`. The skill ships no constants.

## Failure modes and shares

Classes for logic: omission, commission, timing, value. Split `value` for each group of outputs that has its own mechanism. For a memory use cells up to two bits, more bits, address decoder, control (a lost or unintended write) and output. The code generator, the checker and the check bits are blocks of the mechanism.

| `share_basis` | When | Quality |
|---|---|---|
| `uniform` | nothing is known yet | placeholder; read the sensitivity |
| `expert` | architecture round | explain large shares in `subpart` or `mode` |
| `cone` | RTL exists; the scan proposes it | flops and gates behind each kind of output |
| `netlist` | after synthesis | the same with real cells |

ECC detail: a code for 32 data and 7 check bits finds every one-bit and two-bit error. Of the errors with more bits it miscorrects a part; with random patterns about 1 - 40/128, so 69 %, is found. Interleaving lowers the share of this row, not its coverage. An address fault is found only when the address is part of the code.

## Coverage

| `dc_method` | Needs |
|---|---|
| `deterministic` | an argument that holds for every fault of the mode, for example the distance of the code |
| `formula` | the formula with its numbers |
| `fault_injection` | a finished campaign; the claim may not exceed the lower bound |
| `expert` | class of the catalog, at most 99 % |

Latent coverage counts only for faults that somebody sees: an alarm, a test result or a counter of corrected errors, and an Assumption of Use that says what happens then.

## Fault injection campaign

1. **Choose** the mechanisms that decide the verdict (`sensitivity`), then those above 99 %.
2. **Level.** Bit flips of flops and memory cells at RTL. Stuck-at faults in the netlist, because RTL does not have the gates; otherwise give the argument.
3. **Fault list.** All flops or all cell pins of the protected block and of the mechanism, without those that cannot influence an output. Its size is `population`.
4. **Sample.** Random. `check` computes the size from `population`, `confidence` and `error_margin`. For a claim of 99 % the lower bound matters: with no undetected fault about 660 dangerous faults are needed at 99 % confidence.
5. **Workload.** Shows that the block really works: report its coverage, and reach every output group.
6. **Points.** Observation points are the outputs that can violate the goal, diagnostic points the alarms. The window is FDTI plus reserve.
7. **Classes.** Detected; dangerous and undetected; safe (no effect in the window). A fault without an effect is not a detected fault.
8. **Feed back.** Enter `result`, lower the claim when the bound is lower, and explain each undetected fault.

A campaign for a clock or reset disturbance shows how the redundancy behaves; it does not give a coverage for the FMEDA.

## Dependent failures

1. List each redundancy and each pair of function and monitor.
2. For each pair go through all classes: clock, clock glitch, reset, supply, test and debug, shared bus or resource, common configuration, short circuit, latch-up. A class that cannot occur gets `not_applicable` with a reason.
3. Describe the coupling: what is shared, and why both sides fail in the same way.
4. Prefer to avoid the coupling. Otherwise control it with a mechanism, and enter it in `mechanisms`.
5. Ask whether the same initiator also defeats the new measure (`recheck`). A clock monitor on the monitored clock does not see that clock stop.
6. Name the verification: analysis of the connections, simulation with a disturbed net, or a layout check.
7. Record the result. An open result is an open issue. A dependent failure that stays gets its own FMEDA row.

## Systematic faults

`systematic` lists the activities. `done` needs evidence that you opened: a report with version and result. When these skills are installed, use them: `vlsit-lint-review`, `vlsit-cdc-review`, `vlsit-rdc-review`, `vlsit-lec-review`, `vlsit-sdc-timing-review`, `vlsit-verification-generator`, `vlsit-formal-verification`. For the equivalence check look for safety logic that the tool removed or merged.

Interference: when a block without safety relevance or with a lower ASIL shares the element, ask for each kind whether it can overwrite data (memory), delay an access (time) or feed a wrong or late value (information). Without a measure the block gets the highest ASIL.

## Safety manual

The manual is written for somebody who will not read the FMEDA. Each Assumption of Use has a `check` that can be done and passed: a measurement, a test or a named document. `port_failures` describes what the integrator sees at the boundary, not the cause inside. Rates of ports overlap, so they are upper bounds for each goal and are not added.
