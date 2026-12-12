# Glossary

Scoped to this skill. Identifiers such as BLKSEC or MAILBOXSC_0 are design names and are
kept exactly as the source writes them.

| Term | Meaning |
|---|---|
| SoC | System-on-Chip |
| Physical block | a separately implemented part of the SoC with its own clock, joined to others at the top level |
| AXI4 | Advanced eXtensible Interface 4, the main memory-mapped bus |
| AXI4-Lite | the simplified AXI4 variant, used here only for CSR access |
| APB | Advanced Peripheral Bus |
| CSR | Control and Status Register |
| BLKBUS | the physical block that holds the system BUS |
| BLKCSR, `<block>CSR` | the CSR file of a block, named after the block (R-014) |
| BLKCRM, `<block>CRM` | the Clock and Reset Manager of a block, named after the block (R-014) |
| `<block>SBUS`, `<block>CFGBUS`, `<block>PBUS` | the main data bus, the configuration bus to the CSR and the peripheral bus of a block |
| CRM | Clock and Reset Manager |
| PLL | Phase-Locked Loop |
| P | pipeline stage on a bus lane, depth set by a parameter |
| Async bridge | a clock-domain-crossing bridge split into a BUS-clock half and a block-clock half |
| Manager / subordinate | the side that starts a bus transaction / the side that answers it |
| Mailbox | a pair of message registers with interrupts between two CPUs in different blocks |
| INTMAP | interrupt mapping block in front of a CPU |
| SYSDBG | system debug block |
| TBD | to be decided |
