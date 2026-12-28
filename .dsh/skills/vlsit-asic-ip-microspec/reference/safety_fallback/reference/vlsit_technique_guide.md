# Which technique, for which block, with the least hardware

Guidance only; the mandatory requirements are in [rule.md](../rule.md). Coverage classes and what each mechanism misses are in the [mechanism catalog](vlsit_safety_mechanism_catalog.md). The sizes here are rules of thumb for the first round; replace them with synthesis results.

## Order of choice

Go through this list for each failure mode and stop at the first technique that reaches the target.

| Step | Technique | Why it comes here |
|---:|---|---|
| 1 | Remove the fault: take unused or debug logic out of the safety path, isolate it, or make its failure safe | no hardware, and fewer rows |
| 2 | Reuse what exists: protocol CRC, parity of the bus, response checks, a timeout, the plausibility check of software | almost no hardware |
| 3 | One end-to-end code from the source to the consumer | one generator and one checker cover all buffers, FIFOs, multiplexers and memories between them |
| 4 | Protect only the state: parity or a code on registers, legal state check, shadow copy | small, but the logic between the registers stays open |
| 5 | Use the function: check the result with an inverse or a residue operation, count beats, compare totals | fits arithmetic and counters |
| 6 | Duplicate only the small control part and compare its outputs | full coverage where codes do not work |
| 7 | Duplicate the whole block with delayed lockstep | expensive; right when most of the block is control |
| 8 | Correct (SECDED, majority voter) | only when availability is needed; detection alone reaches the metrics |

Two effects decide the cost:

- **Failure rate, not size, sets the priority.** The metrics count FIT. Protect memories and wide state first. `optimize` lists for each mechanism the FIT that it removes for each kilogate.
- **Overlap is wasted.** Several mechanisms on one row count only with the highest coverage. A second one is useful only for the rows that the first one misses.

## By block

| Block | First choice | Added hardware, about | Next step when it is not enough |
|---|---|---|---|
| FIFO, pipeline, width converter, DMA data path | end-to-end EDC with a sequence number or beat count | code bits of the storage, a few hundred gates for each end | EDC with more distance; split at each block that changes the data |
| SRAM | SECDED or EDC over data and address | 7 bits for 32, 8 for 64; interleaving in the macro | read-back or a write counter for lost writes; scrubbing when upsets accumulate |
| Small register file | parity for each byte with the address in the code | 12 % of the bits | EDC, or put it under the end-to-end code |
| Configuration registers | parity or CRC over all static registers, checked all the time | one bit for each byte, or one CRC engine that scans | shadow copy with compare when a single write must be checked too |
| State machine, sequencer | legal state check with a sparse code and a timeout | 1 to 3 flops and some gates | duplicate the state machine only, compare next state and outputs |
| Arbiter, credit and pointer logic | invariant checks: one grant only, credits in range, pointers against the count | tens to hundreds of gates | duplicate it; it is small |
| Protocol engine with serial interface | protocol CRC, read-back of the pin, timeout | mostly existing | delayed lockstep of the protocol engine |
| Arithmetic, cipher, hash | duplicate in time, residue, known-answer test for latent faults | small to moderate | lockstep of the control and duplicate of the data path |
| Address decoder, response multiplexer | response check in the initiator, address in the end-to-end code | almost none | duplicate the select signals |
| Interrupt and wake-up | level interrupt with a status that software reads, timeout in software | none | duplicate the last stage and compare |
| Alarm collector | two-rail or duplicated alarm, start-up injection through each mechanism | small | heartbeat to the fault manager |
| Clock and reset | monitor at integration (R-028) | none in the IP | - |

## Pattern for each ASIL

| ASIL | Usual pattern for an IP | Usual trap |
|---|---|---|
| B | end-to-end code on the data, parity on configuration, timeout, legal state check, start-up test through error injection | lockstep of the whole IP, although codes and a timeout already pass |
| C | as B, with the address in every code, duplicated small control blocks and an alarm path with two rails | transient faults of control flops left open |
| D | codes with high coverage on every data hop, lockstep of the control parts, a compared copy of configuration, periodic or start-up tests of every checker, each with evidence | everything duplicated, although the data path is cheaper under a code; one weak hand-over that decides the result |

## House rules

- Flops or library cells only, never latches.
- Lockstep stays inside one clock domain: both copies, the comparator and all their inputs and outputs use the same clock, without a synchroniser inside. Protect the crossing itself with an end-to-end code.
- Delay the second copy by one or two cycles, and keep synthesis from merging the copies (R-043, [how](vlsit_asic_implementation_guide.md)).
- Make each mechanism a parameter, so that ASIL B and D come from one RTL. The generated configuration is what the FMEDA describes.
- Clock and reset monitors are at integration.
- Register the comparator result before it leaves the block; the detection time grows by a cycle, and the timing path stays short.

## Using the search

`optimize` looks for the set with the smallest added area that passes every gate of every goal. Up to its limit it tests all useful combinations and prints `proven minimum`; otherwise it prints `best found`.

| Input | Effect |
|---|---|
| more candidate mechanisms, `absent` or in no configuration | more freedom; the search can only choose from the model |
| block of a mechanism with its size | the cost; without it the mechanism looks free |
| `requires`, `excludes` | combinations that make sense |
| `dfa` entry with `applies_to` and `mechanisms` | a redundancy is taken only together with its measures |
| `optimize.must` | purpose outside the metrics: availability, debug, customer requirement |
| `optimize.margin` | keep a part of every allowance free, for example 0.25 while the inputs are estimates |
| `optimize.min_block_spfm` | no block may stay below this value |
| `optimize.max_latency_cycles` | limit of the summed latency |

Take the smallest design only when the critical coverages have evidence. While they are assumed, propose the balanced one: a design at 1 % margin fails with the first measured value that is lower. The alarm collector is always kept, because no detection has an effect without it.
