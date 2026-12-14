# Terminology for vlsit-soc-clock-reset-info

Read before applying this workflow. In generated prose use Full term (ABBR) at first use. Resolve ambiguous terms from the project specification or ask; preserve identifiers.

| Term | Full term | Meaning and limits in this skill |
|---|---|---|
| AON | Always-On | Clock or power domain that is never gated while the chip is powered |
| AXI | Advanced eXtensible Interface | Arm AMBA bus protocol; AXI4-Lite is its register-access subset |
| APB | Advanced Peripheral Bus | Arm AMBA low-speed register bus; PCLK is its clock |
| CDC | Clock Domain Crossing | A signal path between asynchronous clocks; needs a synchroniser or an asynchronous FIFO |
| CRM | Clock and Reset Manager | Per-block unit that generates, gates and divides clocks and sequences resets |
| CTS | Clock Tree Synthesis | Physical-design step that balances a clock tree; synchronous clocks share balanced trees |
| DFS | Dynamic Frequency Scaling | Changing a clock frequency at run time |
| DFT | Design For Test | Scan, built-in self-test and test clocks; state whether the project has it |
| Fmax | Maximum frequency | The highest frequency a clock must reach; the only frequency column of the clock table |
| FIFO | First-In First-Out buffer | Queue; an asynchronous FIFO crosses clock domains |
| ICG | Integrated Clock Gating cell | Glitch-free clock gate |
| IP | Intellectual Property (hardware IP) | A reusable hardware block |
| JSON | JavaScript Object Notation | Format of the data file |
| ODIV | Output Divider | PLL post-divider; its allowed values come from the PLL datasheet |
| OSC | Oscillator | Crystal oscillator clock, the reference of the PLLs and the clock of the CRMs |
| PHY | Physical layer | Analog interface block (DDR, MIPI, USB); may generate its own clocks |
| PLL | Phase-Locked Loop | Frequency synthesizer; integer-N when VCO / reference must be an integer |
| RTL | Register-Transfer Level | Hardware description; source of pin names |
| SoC | System-on-Chip | The chip whose clocks are listed |
| TBD | To Be Decided | No source yet |
| VCO | Voltage-Controlled Oscillator | PLL core oscillator; its frequency must stay inside the datasheet range |
