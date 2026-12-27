# Safety analysis from RTL

Guidance only; the mandatory requirements are in [rule.md](../rule.md). Read this when the input contains Register-Transfer Level (RTL) code, alone or together with a specification.

## What changes when the input is RTL

| Topic | From a specification | From RTL |
|---|---|---|
| Blocks and hierarchy | as described | every instance below the top module, from the scan |
| Sizes | estimate | flops and memory bits counted; gates estimated or from synthesis |
| Mechanisms | chosen | first what the RTL contains, then what is missing |
| Configurations | proposals | `as_built` plus proposals |
| Result | which design to build | what the design reaches today, and which changes close the gap |

The specification still gives the function, the safety goals and the intended behavior. The RTL shows only what was built. When both exist and differ, record the difference as an open issue: one of them is wrong, and the user decides which.

## Order of work

1. **Scan.** Give the filelist or folder, the shared libraries, the macros and the top parameters of the configuration that is analysed. A different parameter set is a different design: scan it separately.
2. **Clear the scan.** `Not resolved` in the inventory should be empty. A generate condition that was not evaluated, a missing include or a module without RTL means that a part of the design is not analysed. Look at the macros that are not defined as well: one of them may remove safety logic.
3. **Read the RTL.** Go through the modules from the top down, for all blocks of the draft. Write for each block its function, its safety-relevant outputs, and how a wrong output reaches the boundary. For a large design split the reading by block; the inventory tells where the state is.
4. **Answer the candidates.** The scan lists names that hint at a mechanism. Open each one and answer with a mechanism ID, or with the reason why it is none. Protocol CRC, a software timeout or a debug lock often look like a safety mechanism and are not one for the goal in question.
5. **Answer the findings.** Each one becomes a recommendation, a dependent failure entry, an open issue, or a reason why it does not matter.
6. **Complete the draft** `<top>_safety_draft.json` to a full model, then run `check` and `verify`.

## Questions for each mechanism in the RTL

| Question | Typical trap |
|---|---|
| Which signals does it really cover? | parity over the data but not over the byte enables or the address |
| Is it switched on? | parameter default 0, enable bit reset to 0, enable bit without protection |
| Where is the code generated and where is it checked? | generated after the first register, checked before the last one |
| What happens on an error? | the flag ends in a status bit that nobody reads, or in an open port |
| Does the event survive? | a one-cycle pulse into another clock domain without a synchroniser |
| What do both copies share? | clock gate, reset synchroniser, configuration register, comparator |
| Can synthesis remove it? | duplicated flops merged by the tool without a keep constraint |
| Can software test the mechanism in silicon? | no error injection, or one that sets only the alarm bit, so a dead checker stays unnoticed |
| Can the injection act by accident? | control without lock, not cleared after use, or active during functional transfers |

Set `rtl_status` to `implemented` when it works in the analysed configuration, `partial` when a question above has a bad answer, and `absent` when the hardware does not exist. Give `rtl_evidence` as `file:line` of the generation, the check and the alarm. A comment, a module name or a document is not evidence.

Enter the state of the error injection separately in `injection`: a mechanism can be implemented while its injection is absent. The scan reports `no error injection` for each module that looks like a mechanism and contains no name of an injection control; an injection with another name, or one placed in a neighbour module, is found only by reading.

A clock or reset monitor that is not in the RTL is no gap of the IP: enter it with `location` set to `integration` and `rtl_status` set to `external` (R-028). When the RTL does contain one, describe it as built.

## Sizes

Flops and memory bits come from the declarations and assignments, so they are close to synthesis. The scan does not remove unused logic; synthesis does. Arrays from `--mem-threshold` bits upwards without a reset count as memory, smaller ones as flops. Check large arrays by hand: whether they become a macro is a decision of the implementation.

Gates are a coarse estimate in two-input NAND equivalents: 6 for a flop, 5 for an adder bit, 12 for a comparison, 2 to 2.5 for a multiplexer or XOR bit, 1.2 for other gate bits, 1.5 for each bit of a variable selection. Expect errors of tens of percent for a block, and more for wide arithmetic, ROM tables and XOR trees; the scan says so when an estimate is not plausible. Supply `--sizes` when a hierarchical synthesis report exists: a CSV with `instance,gates,flops,mem_bits`, one row for each measured instance with everything below it. These blocks then count as `measured`.

## The draft

- `rtl` of a block names what it contains: `top.u_a` is the logic written directly in that instance, `top.u_a/**` is the instance with everything below.
- Instances below `--merge-below` gates join the own logic of the parent. Lower the value when a small instance is a mechanism, so that it gets its own block (R-009). `--depth` limits the hierarchy of a large SoC; start with a low value to see the whole, then scan a subsystem alone.
- Connections come from the ports. A bus that is driven in parts shows more connections than really exist; delete those that the RTL does not contain. In a design with more than 40 connections the draft draws only the widest input and output of each block and marks the others with `draw` false. Set `draw` to true on every connection that carries a safety-relevant signal or an alarm, and group small blocks when a tab is still hard to read.
- The failure mode rows are a frame with `TODO`. `check` refuses them until they are completed.
- The shares of logic blocks are a proposal with `share_basis` `cone`: flops (transient) and gates (permanent) are assigned to the data, control and alarm outputs whose logic cone contains them, and logic that several kinds use is divided equally. The share of the control outputs is divided equally between omission, commission and timing. Correct the kind of an output when its name misled the scan. The cone of a large `always` block is too wide, because every condition counts for every signal in it.
- A row `without a path to an output` is a hint: unused logic, state that only software reads, or simulation code that the scan read as hardware. The last case means that a synthesis macro is missing; scan again with `--define`.
- Memories get the memory classes without shares, because these depend on the failure rates.
- Blocks can be merged or split. `verify` accepts any grouping as long as each instance is counted once.
- Hardware that a recommendation adds is a block with `planned` set to true, its `sm`, an estimated size and no `rtl`.

## Rewriting an earlier analysis

When a safety analysis already exists, treat it as a claim, not as an input:

1. Keep the IDs of goals, requirements and mechanisms that are still valid, so that links from other documents survive. Never reuse the ID of something that was removed.
2. Take blocks, sizes, mechanism states and coverages again from the RTL.
3. Raise `meta.version`, write a new file, and run `compare` against the earlier model. Put the result with the reason for each change into `sections.scope`.
4. List each claim that the RTL does not support as a recommendation or an open issue.

If the earlier analysis is a document without a model, compare goal by goal and mechanism by mechanism by hand.

## Recommendations

`suggest` adds each mechanism of the model to the as-built configuration, alone and as the cheapest path that was found, until all gates pass. So enter the possible mechanisms as `absent` with their planned hardware first. Then write one entry in `recommendations` for each useful step:

| Field | Content |
|---|---|
| `id`, `priority` | `must`: a gate fails or a goal is violated without it; `should`: a weakness without a failed gate; `could`: an improvement |
| `finding` | what is wrong today, with `file:line` |
| `change` | what to add or change, in which module, precise enough for an RTL change request |
| `mechanisms`, `blocks` | what it adds or improves, where |
| `alternative` | the next best solution and why it was not chosen |
| `verification` | how to show that it works, normally with a fault injection |
| `status` | proposed, accepted, rejected, done |

The cheapest path is not always the best design. Consider also latency, timing, area, software effort and reuse, and say where you deviate from `suggest` and why. A weakness without an effect on the metrics (an open alarm, a shared reset, a missing error injection) still needs a recommendation. This skill never changes the RTL; an accepted recommendation is handed over as a change request.
