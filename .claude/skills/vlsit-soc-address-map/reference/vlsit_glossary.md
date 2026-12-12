# Glossary

Scoped to this skill. Identifiers such as BUSNSBUS or PERIPBUS0 are design names and are kept exactly as the source writes them.

| Term | Meaning |
|---|---|
| SoC | System-on-Chip |
| RTL | Register-Transfer Level |
| Physical block | a separately implemented part of the SoC, joined to others at the top level |
| AXI4, AXI4-Lite | Advanced eXtensible Interface 4 and its simplified variant |
| APB | Advanced Peripheral Bus |
| AHB-Lite | Advanced High-performance Bus, single-manager variant |
| CSR | Control and Status Register |
| DMA | Direct Memory Access |
| NPU | Neural Processing Unit |
| NAPOT | naturally aligned power-of-two window: size 2^n and base a multiple of the size |
| MSB | most significant bit |
| DECERR, SLVERR | AXI decode error and subordinate error responses |
| System BUS | a BUS that decodes the whole system map |
| Local BUS | a BUS inside a physical block that decodes one window |
| Slice | cut by keeping the low address bits (NAPOT window) |
| Sub | cut by subtracting the window base (non-NAPOT window) |
| Keep | pass the full address unchanged |
| Master view | the address map as seen by one CPU or master interface |
| pulp-platform/axi | open-source SystemVerilog AXI library (axi_xbar, axi_modify_address, axi_to_apb) |
