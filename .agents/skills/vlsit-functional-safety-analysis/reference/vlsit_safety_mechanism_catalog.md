# Safety mechanism catalog

Guidance only; the mandatory requirements are in [rule.md](../rule.md). Coverage classes follow the usual reading of ISO 26262-5 Annex D: low 60 %, medium 90 %, high 99 %. They are the typical maximum for a well designed mechanism, not a guaranteed value. Confirm the class in the user's own copy of the standard and record the basis.

## By element

| Element | Main failure modes | Mechanism | Typical class | What it misses |
|---|---|---|---|---|
| SRAM, register file | cell error, multi-bit upset, wrong row, stuck output | SECDED ECC over data and address, with interleaving | high | faults before encoding and after decoding |
| | | parity | low | even numbers of wrong bits, no correction |
| | | scrubbing | supports ECC | does not detect by itself |
| ROM, flash | cell error, wrong address | ECC; CRC or signature over the content | high | faults on the read path |
| Data path, FIFO, pipeline | wrong, lost, repeated or swapped word | end-to-end EDC or CRC with sequence number | medium to high, by code distance | faults before generation and after the check |
| | | byte parity | low | even numbers of wrong bits |
| Bus, network on chip | wrong data, address, ID; lost response | EDC on every channel, ID check, timeout | medium alone, high combined | wrong but consistent request |
| Control logic, FSM | wrong transition, illegal state, deadlock | lockstep copy with delay and comparator | high | common causes, comparator fault |
| | | state coding with illegal state detection | low to medium | wrong but legal transition |
| | | watchdog, timeout | medium | wrong result in time |
| Processor | any wrong execution | lockstep | high | common causes, systematic faults |
| | | software self-test library | medium | faults between runs |
| Arithmetic | wrong result | duplicate, residue code, inverse operation | medium to high | errors with the same residue |
| CSR | bit flip, unwanted write | shadow copy with compare, parity, write lock | high for a compared copy | wrong value written by software |
| Interrupt | lost, spurious, stuck | monitor, end-to-end check by software | medium | |
| Clock | stop, wrong frequency, glitch | monitor with an independent reference, implemented at integration outside the IP | medium to high | faults inside the clock tree of the IP that leave the monitored point healthy |
| Reset | stuck, glitch | monitor, implemented at integration outside the IP; readback, redundant reset | medium | reset faults behind the monitored point |
| Supply, temperature | out of range | monitor outside the monitored domain | medium to high | fast transients |
| Alarm path | alarm lost | dual-rail alarm, error injection at start-up | supports the latent metric | |
| Any logic, latent faults | stuck fault in a mechanism | LBIST, MBIST at start or periodically | by measured stuck-at coverage | transient faults |

Which of them to choose, in which order and for which ASIL is in [vlsit_technique_guide.md](vlsit_technique_guide.md). How software injects an error into each of these mechanisms is in [vlsit_error_injection.md](vlsit_error_injection.md).

## Memory, logic and interconnect in detail

The classes in this table are those that ISO 26262-11:2018, Tables 32 to 35, names as typically achievable for digital components.

| Mechanism | Class | Runs | Detects | Does not detect, or needs care |
|---|---|---|---|---|
| Parity bit | low | continuous | odd number of wrong bits | even numbers; address faults unless the address is in the parity |
| ECC, distance 4 or more | high | continuous | one and two wrong bits, a part of the larger errors | address faults unless the address is in the code; a write that did not happen: the old word is valid |
| Duplicated memory with compare | high | continuous | every difference between the copies | shared address, write enable and clock; store the second copy inverted and place it apart. Large area: only for small memories |
| Running checksum or CRC over a RAM block | high | periodic | changed content between two calculations | contents must not change during the calculation; polynomial must fit the block length; slow for transient faults |
| Memory signature (CRC over ROM or flash) | high | start-up or periodic | one-bit and most multi-bit errors | an 8-bit CRC is too short for more than about 4 k; a random error is missed with probability 2^-n |
| Modified checksum over ROM | low | start-up or periodic | single wrong bits | errors that cancel each other |
| RAM pattern test | medium | periodic, in the background | stuck and transition faults | address faults, coupled cells, soft errors; interrupts off for each location |
| RAM March test | high | start-up, usually MBIST | stuck, transition, address and coupling faults, by the order of its steps | soft errors; destroys the content, so normally not in operation |
| Self-test of logic by software | medium | start-up or periodic | permanent faults that the program reaches | transient faults; needs a measured coverage |
| Self-test of logic by hardware (LBIST) | medium, more with measured coverage | start-up | permanent faults | transient faults; judge the coverage on the netlist |
| Interconnect: one redundant line (parity) | low | continuous | odd number of wrong lines | even numbers |
| Interconnect: several redundant lines (EDC) | medium; high with data, address and control interleaved and the arbiter duplicated | continuous | errors up to the code distance | wrong routing with a valid code, unless address and ID are in the code |
| Interconnect: complete duplicate | high | continuous | every difference | common causes |
| Interconnect: test patterns | high, by pattern | start-up or on demand | permanent faults of lines and multiplexers | transient faults |

Self-tests give latent coverage and coverage of permanent faults only within their test interval (R-035). When the interval is longer than the FTTI, they do not count against single-point faults.

## Protection from A to B

For each route answer four questions, and enter the answers as spans:

1. Which block generates the code, and is the data already wrong before that?
2. Which block checks it, and what uses the data after the check?
3. Which blocks in between change the data (width converter, merge, byte strobe)? They must check and generate again.
4. Where two codes meet, is the new code generated **before** the old one is checked and removed? If not, the block is a handover with bare data.

## Common mistakes

- Redundant flops merged by synthesis; the equivalence check still passes (R-043).
- ECC over data only: a wrong row returns a valid code word.
- Corrected errors are not counted or reported: a permanent fault stays latent.
- Self-test or LBIST credited against transient faults.
- A write enable fault under ECC: the old word stays and its code is valid.
- One comparator, clock gate or reset flop shared by both lockstep copies.
- A mechanism enabled by an unprotected CSR bit.
- BIST claimed against single-point faults, although it runs once per drive cycle.
- A clock or reset monitor credited silently, although the IP does not contain it.
- An external clock monitor credited against wrong data in logic; it sees only faults of the clock itself.
- An error injection that sets the alarm bit and never exercises the detector.
- The alarm is raised, but no one can reach the safe state within the FTTI.
