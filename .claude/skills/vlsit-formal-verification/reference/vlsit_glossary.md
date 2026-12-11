# Glossary

Expand these terms at first use in a plan, an SVA comment or a report. Preserve identifiers, signal names, tool names and standard names exactly.

| Abbreviation | Full term | Meaning in this skill |
|---|---|---|
| ASIC | Application-Specific Integrated Circuit | Integrated circuit for a specific application. |
| APB | Advanced Peripheral Bus | AMBA peripheral bus; state the revision (for example IHI 0024D). |
| AXI | Advanced eXtensible Interface | AMBA interface family; state the version and profile (AXI4, AXI4-Lite, AXI-Stream). |
| BMC | Bounded Model Checking | Formal search up to a number of frames; a pass is `BOUNDED_PASS`, not a proof. |
| CNF | Conjunctive Normal Form | SAT input form that the tool builds from the design model. |
| DRAT | Deletion Resolution Asymmetric Tautology | Proof format that an independent checker verifies. |
| DUT | Design Under Test | The design that the properties check. |
| FSM | Finite-State Machine | State register and next-state logic. |
| IP | Intellectual Property (hardware IP) | A reusable hardware design block. |
| PDR | Property Directed Reachability | Engine that can prove a property for all depths. |
| RTL | Register-Transfer Level | Hardware description level that the tool reads. |
| SAT | Boolean Satisfiability | Solver problem behind BMC and PDR. |
| SVA | SystemVerilog Assertions | The assertion language; only the profile subset is used. |
| vplan | Verification plan (CSV) | Table that `vlsit-verification-generator` checks; `to-vplan` exports the formal rows to it. |
| assertion | assert property | A property the design must satisfy. |
| assumption | assume property | A constraint on the design inputs. |
| cover | cover property | A reachability goal that shows the antecedent can occur. |
| profile | tool keyword profile | The set of SVA keywords a tool accepts, in groups allowed, opt-in and forbidden. |
| opt-in | development profile keyword | A keyword usable only with a named development profile of the tool and the user's confirmation. |
| bound | frame or step limit | The depth to which a bounded result holds. |
| counterexample | failing trace | Input sequence that violates an assertion. |
| witness | covering trace | Input sequence that reaches a cover. |
| vacuous | never triggered | An assertion whose antecedent cannot occur passes without checking anything. |
| activation cover | paired cover | A cover with the same plan ID that shows the assertion was really exercised. |
| start state | reset or initial directive | Where the runs of the tool begin; without it the tool starts from any state. |
| reference model | auxiliary monitor logic | Registers added for the properties that remember what the specification requires, driven from ports. |
| run record | build, profile, digests, start state | What identifies the run that produced a result. |
| wrapper | top module around the design | Instantiates the design and holds the reference models and properties; the top of the formal project. |
| stub | empty design | A module with the specified ports and no behavior, used only to compile the property code. |
| mutant | injected fault | A copy of the RTL with one small change, used to see whether any property notices. |
