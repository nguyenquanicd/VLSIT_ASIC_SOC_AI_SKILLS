# From specification to requirements

Guidance only; the mandatory requirements are in [rule.md](../rule.md). References to ISO 26262 name the part, not the clause; confirm wording and clause numbers in the user's own copy of the standard.

## What an IP specification can and cannot give

The hazard analysis (HARA, Part 3) rates vehicle situations, so the ASIL and the safety goals belong to the item. An IP is analysed as an SEooC (Part 10 and Part 11): assume the goals, develop against them, and list what the integrator must confirm.

## Malfunctions

Apply each guide word to each function that the specification describes.

| Guide word | Example for a memory controller |
|---|---|
| no | the transfer never completes |
| incorrect | returned data differs from written data |
| unintended | a location changes without a request |
| too late, too early | data arrives after the deadline |
| stuck | the same data is returned for every address |
| more, less | too many or too few beats |

Keep a malfunction only if its effect at the boundary of the IP can matter to safety. Record the others with the reason.

## Safety goals

Write the goal as the hazard to avoid, not as a solution: "shall not deliver wrong data without an indication", not "shall use ECC". Merge malfunctions with the same safe state. Each goal needs an ASIL, a safe state that the IP can really reach by itself, and an FTTI. The IP normally gets only a part of the FTTI of the item.

## Requirement levels

| Level | Question it answers | Example |
|---|---|---|
| FSR | What must be detected, controlled or indicated? | Wrong data shall be indicated within the FTTI |
| TSR | With which technical principle, in which element? | Data shall carry a code from the manager to the array |
| HSR | What exactly does the hardware do, how is it verified? | SECDED ECC shall cover data and address of every word |

One requirement, one testable statement. Include requirements for the mechanisms themselves: error injection by software and its guard, self-test, alarm, configuration protection and behaviour in reset and test mode.

## ASIL decomposition

Decompose only when two sufficiently independent elements each satisfy the requirement, and record the pair in the notation of Part 9, for example ASIL B(D) + ASIL B(D). Hardware metric targets stay those of the original ASIL. Without an independence argument in the dependent failure analysis there is no decomposition.

## Dependent failures

| Initiator | Look for | Usual measure |
|---|---|---|
| Clock | a shared clock root or gate | delay between copies, clock monitor at integration |
| Reset | one reset flop for both copies | separate synchronisers, reset monitor at integration |
| Supply, temperature | one supply for function and monitor | voltage and temperature monitor in another domain |
| Placement | copies next to each other, shared well | spacing, guard ring, different orientation |
| Shared logic | a comparator, bus or CSR used by both | duplicate it, or test it |
| Test logic | scan or BIST active in operation | locked test mode, monitor of the test enable |
| Systematic | the same RTL error in both copies | diversity, verification effort |

The classes that must be examined and the order of work are in [vlsit_evidence_guide.md](vlsit_evidence_guide.md).
