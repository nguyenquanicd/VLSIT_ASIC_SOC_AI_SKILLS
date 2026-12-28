# Glossary

| Term | Meaning |
|---|---|
| AoU | Assumption of Use: a condition the integrator of an SEooC must confirm |
| ASIL | Automotive Safety Integrity Level, A (lowest) to D (highest) |
| BIST, LBIST, MBIST | Built-In Self-Test, for logic and for memory |
| CSR | Control and Status Register |
| Cone | All logic and flops that can influence an output |
| DFT, DRC, LVS | Design For Test; Design Rule Check; Layout Versus Schematic |
| DC | Diagnostic Coverage: share of dangerous faults that a mechanism controls |
| DFA, DFI | Dependent Failure Analysis, Dependent Failure Initiator |
| E2E | End-to-end protection, from the source of the data to its consumer |
| ECC, SECDED | Error-Correcting Code; Single Error Correction, Double Error Detection |
| EDC, CRC | Error Detecting Code; Cyclic Redundancy Check |
| Element | The design that is analysed, here the IP or SoC; everything outside it belongs to the integration |
| Error injection | Hardware that lets software make a controlled error in the chip to test a mechanism; not the simulation campaign called fault injection |
| FFI | Freedom From Interference: a less critical part cannot disturb a safety related one |
| FDTI, FRTI, FTTI | Fault Detection, Fault Reaction and Fault Tolerant Time Interval |
| FIT | Failures In Time: one failure per 1e9 hours |
| FMEDA | Failure Modes, Effects and Diagnostic Analysis |
| FSR, TSR, HSR | Functional, Technical and Hardware Safety Requirement |
| HARA | Hazard Analysis and Risk Assessment, done for the vehicle item |
| Item | The vehicle-level system to which ISO 26262 is applied |
| Latent fault | A fault in a mechanism, or a controlled fault, that nobody notices until a second fault occurs |
| March test | Memory test that writes and reads all cells in fixed orders to find stuck, address and coupling faults |
| LEC, RDC, SDC | Logic Equivalence Check; Reset Domain Crossing; Synopsys Design Constraints |
| LFM, SPFM | Latent Fault Metric, Single-Point Fault Metric |
| MPF | Multiple-Point Fault |
| MPFDI | Multiple-Point Fault Detection Interval: time within which a latent fault must be found |
| PMHF | Probabilistic Metric for random Hardware Failures |
| Residual fault (RF) | The part of a fault that a mechanism misses and that can violate a safety goal |
| Route, span | In this skill: the path of data through blocks, and the part of it covered by one mechanism |
| SEooC | Safety Element out of Context: developed on assumptions, without a specific item |
| SET, SEU | Single Event Transient in logic; Single Event Upset of a flop or memory cell |
| SM | Safety Mechanism |
| SPF | Single-Point Fault: a fault without any mechanism that directly violates a safety goal |
