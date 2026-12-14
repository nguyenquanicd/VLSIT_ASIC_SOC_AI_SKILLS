# Clock and reset conventions (reference)

Typical conventions of a multi-physical-block SoC with one Clock and Reset Manager (CRM) per block. Use them as defaults only when the project documents say nothing; record each default as a Proposal and, if it matters, as an open issue. Project documents always win.

## Topology

- A root CRM (usually in the secure or always-on block) owns the oscillator and the root PLL and feeds every block CRM; a block with its own PLL (CPU, DRAM, NPU, multimedia) has a local PLL in its CRM.
- Each block CRM runs on the oscillator clock so it works before any PLL locks, and switches functional clocks with a glitch-free mux between the oscillator and the PLL.
- Clocks of different physical blocks are asynchronous; blocks talk through two-half asynchronous bridges (AXI4 / AXI4-Lite clock-domain-crossing FIFOs). Inside a block, clocks from one source with an integer ratio may be synchronous and balanced by clock tree synthesis.

## Clocks

- One clock gate per IP (integrated clock gating cell), controlled by the CRM registers; always-on clocks are not gated.
- Dynamic frequency scaling, when needed, by PLL re-lock or by a glitch-free divider change while the consumers are idle.
- Check the ratio constraints of each IP: some bridges need PCLK = ACLK, some cores need core >= 2 x bus.
- Fmax comes from the throughput the block must sustain plus a margin, bounded by the timing the process can close.

## Resets

- Active-low, asynchronous assert, synchronous de-assert with a reset synchroniser on the consumer clock.
- One software reset per IP plus the block reset; reset requests (power-on, watchdog, software, debug) are captured in the oscillator domain and the reason is kept in a register.
- Both halves of an asynchronous bridge are reset together, or the port is first isolated (for example `axi_isolate`) so that no transaction is lost.
- Release order: always-on and CRM first, then the bus fabric, then memory controllers, then masters (CPUs last, after boot code is in place).

## Typical open items

- PLL datasheet limits (VCO range, output dividers, jitter, spread spectrum).
- Clocks generated inside a PHY (DDR CK, MIPI byte clock) are not CRM outputs; list them with the PHY as source.
- Debug and test clocks (JTAG TCK, scan) and whether design-for-test exists at all.
