# Example specification: DEMO_SRAMC

A synthetic design made for this skill; not a real product. It is the input that [vlsit_example_safety.json](vlsit_example_safety.json) analyses for ASIL D.

- **Function.** AXI4 subordinate that stores data in a 512 Kbit on-chip SRAM.
- **Data.** Write: `u_axi_slv`, `u_dp/u_wpipe`, `u_dp/u_ecc_enc`, `u_sram`. Read: `u_sram`, `u_dp/u_ecc_dec`, `u_dp/u_rpipe`, `u_axi_slv`.
- **Control.** `u_ctrl/u_fsm` turns commands into addresses and write enables. An optional second copy with a comparator sits in `u_ctrl/u_lockstep`.
- **Configuration.** `u_csr` sets the mode and the address region. `u_perf` counts transfers for debug software.
- **Errors.** `u_fault` collects alarms and drives `fault_o`; `u_timeout` supervises the AXI handshake.
- **Clock and reset.** One clock and one asynchronous reset from the SoC.
- **Sizes.** Not given; the example estimates them.
