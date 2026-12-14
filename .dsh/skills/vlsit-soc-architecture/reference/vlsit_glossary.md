# Glossary

| Abbreviation | Full name | Meaning in this skill |
|---|---|---|
| AXI4 | Advanced eXtensible Interface 4 | Bus protocol of the block-to-block bridges |
| AXI4-Lite | AXI4 Lite | Register access protocol, used for `<block>CSR` |
| BLK | Block | Prefix of a physical block label, for example BLKCPU |
| CLINT | Core Local Interruptor | Timer and software interrupts of RISC-V harts |
| CRM | Clock and Reset Manager | Generates the clocks and resets of one block |
| CSR | Control and Status Registers | Register block of one physical block, with the IRQ combiner |
| DC | Design Compiler | Synthesis tool whose `report_area` gives the std-cell area |
| GE | Gate Equivalent | Area of one NAND2 X1 cell; kGE = 1000 GE |
| IP | Intellectual Property block | A reusable design unit inside a block |
| IRQ | Interrupt Request | Level interrupt line |
| NAPOT | Naturally Aligned Power Of Two | Window whose base is a multiple of its power-of-two size |
| P | Pipeline stage | Register slice on a bridge |
| PD | Physical Design | Floorplan, place and route team |
| PFD | Phase-Frequency Detector | PLL input comparison frequency = reference / NDIV |
| PLIC | Platform-Level Interrupt Controller | RISC-V external interrupt controller |
| PLL | Phase-Locked Loop | Clock multiplier |
| RSYNC | Reset Synchroniser | Asynchronous assertion, synchronous de-assertion |
| SoC | System-on-Chip | The chip being defined |
| SRAM | Static Random-Access Memory | On-chip memory macro |
| VCO | Voltage-Controlled Oscillator | PLL core frequency = PFD x MDIV |
