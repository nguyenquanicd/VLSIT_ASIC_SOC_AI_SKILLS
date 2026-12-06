# Item-by-item specification review and potential-bug hunt

Read this file at step 8b. It explains how to split the review into items, how to analyse the
behaviour the specification defines for each item and where the defects hide that would become
RTL bugs. Rules R-023 to R-026 are the authority.

## 1. Build the review item list

One review item (`RI-NN`) is one point a reviewer can answer with `pass`, `issue` or
`not-assessable`. Derive the items from the confirmed review list of step 5 (R-006):

| Source in the specification | Typical items |
|---|---|
| Each feature and function | one item per function, for example "write with partial strobe" |
| Each FSM | states, every transition and its condition, the reset state, illegal-state recovery |
| Each interface | handshake, back-pressure, ordering, error response, idle values, standard clause |
| Each CSR group | access type, reset value, side effects, reserved bits, the software flow |
| Each counter, FIFO and pointer | width, wrap, full and empty, overflow and underflow |
| Clock and reset | domains, reset values, every crossing and its mechanism |
| Each parameter | the minimum, maximum and default value of every legal range |
| Performance and timing | latency, throughput, frequency and combinational depth targets |
| Error handling | every error source, its report and its recovery |

## 2. Analyse the specified behaviour of an item

Read every section, table, figure and waveform that defines the item, and write the `Behaviour:`
field as a step-by-step walk-through of what the specification makes the design do, with the
cycle or the condition of each step. Walk through, where they apply:

1. Reset and the first transaction after reset.
2. The normal flow from the trigger to the result.
3. Back-pressure held for one cycle and for many cycles.
4. Simultaneous events: two requests, a request and an error, a request and a reset, software and
   hardware writing the same field in the same cycle.
5. Boundary values: zero, one, the maximum, the wrap point and every parameter extreme.
6. Error and abort paths and the state they return to.

At each step ask whether the specification decides the outcome. A step it leaves open is where
two designers would build two different circuits, and where an RTL bug starts.

## 3. Where potential bugs hide in a specification

| Category | What to look for |
|---|---|
| Missing case | a state, an input combination or an error with no defined response |
| Contradiction | two sections, a table and a waveform, or a requirement and the standard that disagree |
| Ambiguity | "shall respond quickly", an undefined priority, a cycle count without its reference edge |
| Deadlock and livelock | a handshake waiting on a condition that depends on itself, a retry without a limit |
| Width and range | a counter or field too narrow for the largest parameter, an unsized constant, a wrap not specified |
| Ordering | responses that can be reordered when the protocol forbids it, a write and a read race |
| Reset and clock | a register whose reset value is not stated, a crossing without a mechanism |
| CSR | a hardware update and a software write in the same cycle without a priority, a W1C race |
| Timing feasibility | a function that needs a combinational path deeper than the frequency target allows |
| Standard compliance | a behaviour the cited standard revision forbids or requires but the specification omits |

Each defect becomes a `PB-NN` with the scenario that triggers it, what the specification lets the
RTL do, what it should do, the consequence, the severity, the confidence and the review or test
that would confirm it (R-025).

## 4. Label the confidence

- `FACT`: the defect is shown by the text itself, for example two sections that state different
  values, quoted with their locators.
- `INFERENCE`: the defect is reasoned from the text; the `Confirm:` field names the question for
  the author, the standard clause to read or the test the verification plan should add.

## 5. Write it in the report

The final report `vlsit_spec_<YYYY-MM-DD>.md` holds, in order: the summary with the item and
potential-bug counts, section 2 "Review items" (one `### RI-NN` per item), section 3 "Potential
bugs" (one `### PB-NN` per bug, or the statement "No potential bug found" with the reason),
section 4 "Findings", section 5 "Actions" and section 6 "Limits". `vlsit_review_report.py check`
fails a report whose item has a behaviour analysis shorter than 150 characters, an issue without a
related PB or F ID, or a potential bug that no item refers to.
