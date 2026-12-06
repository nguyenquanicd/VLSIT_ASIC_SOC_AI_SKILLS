<!-- Example kept by vlsit-verification-generator. Source: 016_CAN_Controller/spec/VLSIT_CAN_FD_CONTROLLER_DV_SPEC.md of the VLSIT open IP core collection, version 0.1 of 2026-12-04, copied unchanged except the figure paths. -->

> **About this example.** This is the as-built issue of a design verification specification for a CAN FD controller, written after a regression. Use it as the reference for the depth, the evidence rule (`path:line`, "unknown", "not measured"), the component descriptions, the test-writing rules, the oracle table with what each oracle cannot detect, the honest results and the list of gaps and inconsistencies. Its section numbers differ from `templates/vlsit_dv_spec.md.tpl`: the mapping is in `vlsit_dv_spec_guide.md`. The paths it cites refer to the CAN FD IP tree, not to this skill. The environment-options section is not in this example because the environment existed before the document was written; a new project writes it at gate G1 (R-249).

# VLSIT CAN FD Controller - Design Verification Specification

| Item | Value |
|---|---|
| Document | VLSIT_CAN_FD_CONTROLLER_DV_SPEC.md |
| IP | CAN FD controller, top module `m_canfd_top` (folder `016_CAN_Controller`) |
| Version | 0.1 (first issue) |
| Date | 2026-12-04 |
| Status | Draft for engineering review. No part of this document is a sign-off. |
| Companion documents | `spec/VLSIT_CAN_FD_CONTROLLER_HDS.md` (design specification, "HDS"), `spec/VLSIT_CAN_FD_CONTROLLER_BUG_REPORT.md` (RTL bug findings and verification of the fixes), `spec/VLSIT_CAN_FD_CONTROLLER_BUG_FIX_REPORT.md` (confirmation and fix of each bug) |
| Diagram source | `spec/vlsit_can_fd_dv_env_diagram.drawio` (3 pages), written by `verification/env/tools/make_dv_env_diagram.py` |

**How to read this document.** Every number in this document was read from a file of the IP tree on 2026-12-04. File references use the form `path:line`, with paths relative to the IP root `016_CAN_Controller/` (or to `verification/` where the context makes this clear). Where no file shows a fact, the document says "unknown" or "not measured". Sections 1 to 6 describe the environment and the method. Sections 7 to 9 give the test inventory, the latest results and the coverage status. Section 10 lists the gaps and inconsistencies found while writing this document, and section 11 gives recommendations. No RTL or test file was changed to write this document.

---

## 1. Introduction

### 1.1 Purpose

This document describes how the CAN FD controller IP is verified: the simulation environment, its components, how a test is written, how the environment ensures that a passing test means a correct DUT, the complete list of tests with their latest results, and the coverage status. Its aim is a deep review of the environment and the method by a verification engineer who has not seen the code.

### 1.2 Scope

In scope:

- the RTL of `rtl/` as listed in `rtl/filelist.f`, top `m_canfd_top`, including the build options selected by defines (time-triggered CAN, safety mechanisms, timestamp width, interrupt injection, Tx handler pipeline stages);
- the verification assets in `verification/`: independent models, unit testbenches, oracle qualification benches, the Tx handler pipeline bench, the system environment with three DUT nodes, the reference node, the passive bus monitor and the bus scoreboard;
- the results stored in `verification/sim/` up to 2026-12-03.

Out of scope (not done for this IP; see section 10):

- formal verification and SystemVerilog assertions (none exist in the code, section 9.2);
- gate-level simulation, power-aware simulation, X-propagation checks;
- measured code or functional coverage (scripts exist, no result exists, section 9.1).

### 1.3 References

| Key | Document |
|---|---|
| ISO | ISO 11898-1:2024, Road vehicles - Controller area network (CAN) - Part 1: Data link layer and physical coding sublayer |
| HDS | `spec/VLSIT_CAN_FD_CONTROLLER_HDS.md`, design specification; section 15 is the verification chapter, section 19 the requirement trace |
| BUG | `spec/VLSIT_CAN_FD_CONTROLLER_BUG_REPORT.md`, RTL bug findings by phase and verification of the fixes |
| BUGFIX | `spec/VLSIT_CAN_FD_CONTROLLER_BUG_FIX_REPORT.md`, confirmation and fix of each RTL bug |
| CMP | `research/tbd076_pre_fix/regression_compare_20261203.md`, 62-build regression before and after DEC-173 |

### 1.4 Abbreviations

| Term | Meaning |
|---|---|
| BFM | Bus functional model; here the reference node `can_bfm` |
| BRS, ESI, FDF, DLC | Bit rate switch, error state indicator, FD format, data length code (ISO fields) |
| BUSMON | The passive bus monitor `can_bus_monitor`; also the prefix of its log lines |
| DUT | Design under test, one instance of `m_canfd_top` |
| SB | The bus scoreboard in `sys_env.svh`; log prefix `BUSMON-SB` |
| SYS-C-nn / SYS-F-nn | Scenario IDs of the system test tables in HDS 15.5.4 |
| TDC | Transmitter delay compensation (ISO 7.3.2) |
| TT | Time-triggered CAN (ISO 11898-4 based option of the IP) |
| tq, tn | Time quantum; nominal bit time |
| TEST-nnn, REQ-xxx-nnn, DEC-nnn, TBD-nnn | Test, requirement, decision and open-item rows of the HDS |

---

## 2. Verification strategy

### 2.1 Goals

1. Every frame that a DUT puts on the wire follows ISO 11898-1:2024 coding and timing, judged by a checker that never reads a DUT signal.
2. Every frame on the wire is one that software asked for (or is declared as built by hardware).
3. Every DUT receives, stores, acknowledges and signals the frames of the other nodes and of an independent reference node as the HDS register and memory map defines.
4. The error, fault-confinement, mode, power, time-triggered, timestamp, DMA, interrupt and safety features behave as the HDS states, under the disturbances the HDS names.
5. Each RTL bug fix comes with a test that fails on the RTL before the fix and passes after it (applied from fix phase P8 on; see BUG section 2.3 and section 6.6 below).

### 2.2 Levels

The work is done at four levels. Page 2 of the diagram (Figure 2) shows the oracle of each level and how it is qualified.

| Level | Scope | Location | Simulator | Oracle |
|---|---|---|---|---|
| 0 Models | Independent Python models written from ISO and the HDS | `verification/models/` | Python | Self-tests; reference vectors for levels 1 and 3 |
| Qualification | The oracles themselves, without any DUT | `verification/tests/env_qual/`, `run_busmon_qual.py`, `run_txh_functions.py` | Verilator, iverilog | Model vectors, deliberate faults, package mutants |
| 1 Unit | One module or a small cluster (bit timing, stuffing, protocol engine, CDC, TT, interrupt, wake) | `verification/tests/unit/`, `run_regression.py` | Verilator | Pass pattern per test; model co-simulation for the protocol engine |
| 2 Block | Tx handler arbitration pipeline with RAM and CDC | `verification/tests/txh_pipeline/` | iverilog | Self-checking bench with a checker qualification |
| 3 System | Three complete DUT nodes, a reference node, a bus model, a passive monitor and a scoreboard | `verification/env/system/`, `verification/tests/system/` | Verilator | Test checks + monitor + scoreboard (section 6) |

### 2.3 Principles

- **Independent oracles.** The checker of the wire (monitor) and the reference node are written from ISO only and share no code with the RTL. Their common coding package `can_iso_pkg` is qualified against the independent model `can_frame_model.py` before it is trusted (section 6.2).
- **The tools judge, not the author.** A system run passes only on the five machine-checked conditions of `run_system.py` (section 6.4). No result is entered by hand.
- **Fail before, pass after.** A fix is accepted with a test that detects the old RTL (BUG section 2.3; levels E2 and E3).
- **Evidence is kept.** Each run folder keeps `run.log`, `build.log`, `receipt.json`, `command.json`, `input_hashes.json` and `tool_versions.json` (section 4.10); build intermediates are deleted after each run.
- **Time budget.** One test, build plus run, must finish within 30 minutes. On 2026-12-03 the longest run was `tb_sys_bfm` with 603.6 s, and the longest build of the 62-build regression was `tb_sys_fifo` with 603.1 s (section 8).

### 2.4 Method allocation

| Feature group (HDS) | Unit level | System level | Reference node | Monitor checks | Status of the method |
|---|---|---|---|---|---|
| Frame coding (Classic, FD, CRC, stuffing, stuff count) | bsp_frame_tx / rx co-simulation, bsp_iso_rx, bsp_rand, stuf_fixed_form | fd, fd5, arb, smoke and every other test | B1, B2 | 4, 6, 13, 15 | Measured |
| Bit timing, synchronisation, oscillator tolerance, TDC | btl_* (22 rows), tdc_* | fd5, lbkfd5 (TDC), clock offsets ±0.3 % in all tests | B1-B3 (clock ±0.3 %) | 1, 2 | Measured |
| Arbitration, join at SOF (TBD-076) | - | arb | B3, B8 (join counters) | 1, 4 | Measured |
| Error detection, error frames, fault confinement, bus-off | bsp_events_*, bsp_ack_tolerance | err, boff, delerr, fderr, fdrep, ovl, integ, esi | B4-B7 | 3, 7-12 | Measured; TEC / REC not modelled in the reference node |
| Operating modes (monitoring, restricted, loopback) | - | mode, monitor, lbkfd, lbkfd5 | - | all | Measured |
| Rx filtering, FIFOs, Tx handler | rxh_nd_pair | flt, fifo, tout, txh pipeline bench | B1 | - | Measured |
| Interrupts, timestamps, DMA | irq_event_map | irq, rvinj, ts, tsx, tsx16, dma | - | - | Measured |
| Power, wake-up, partial networking | wake_faddr, pwr_eml_dec112 | pwr, pnwake, rv | - | - | Measured |
| Time-triggered CAN | tt_cmd_done, tt_extsync* | tt, ttb, ttg, ttm, ttn, ttr, ttw, trgp, txcp, san | - | all | Runs; 11 builds fail on the scoreboard (section 8.2) |
| Safety mechanisms SM-03 ... SM-16 | init_pnf, wprot_init_hold, cdc_cmd_stop | saf*, safev, clkm, regp, fsmc, dcls*, e2e, dma, trgp, txcp, san, rvstop, prot, lock, srst | - | all | Runs; e2e, dcls, rvstop, san fail (section 8.2) |
| Parameter configurations | param_elab (35 configurations) | defines of system_tests.txt | - | - | Elaboration result not retained |
| Code and functional coverage | run_bsp_coverage.py | run_sys_coverage.py | - | - | Not measured |
| Assertions (SVA) | - | - | - | - | Not implemented |

---

## 3. Environment architecture

### 3.1 System environment

![Figure 1 - System simulation environment](vlsit_can_fd_dv_env_p1_system.svg)

*Figure 1 - System simulation environment (page 1 of `dv_env_diagram.drawio`).*

One system test is one SystemVerilog module `tb_sys_NAME` in `verification/tests/system/`. It includes `sys_env.svh`, which instantiates:

- three DUT nodes `n0`, `n1`, `n2` (`can_node`, each one complete `m_canfd_top` with its own clocks, reset, APB driver and message RAM model);
- one reference node `bfm` (`can_bfm`), connected to bus port 3;
- one bus model `bus` (`can_bus`), which instantiates the passive monitor `bus.mon` (`can_bus_monitor`).

The bus scoreboard is code inside `sys_env.svh`. Tests of the error and receive groups also include `sys_err_env.svh` (SOF-counted injector) and `sys_rx_env.svh` (filters and FIFOs).

The node clocks differ on purpose: the CAN clock half periods are 12.5375 / 12.5 / 12.4625 ns (40 MHz ±0.3 %) unless a test sets the macros `CAN_HALF_N0..2` (43 of 62 sources use 12.5 ns for all three nodes; inventory in section 7.1.1). The CAN resets are released 0 / 37 / 81 ns after the bus reset, so the nodes never start in phase.

### 3.2 Verification levels and oracles

![Figure 2 - Verification levels and oracles](vlsit_can_fd_dv_env_p2_levels.svg)

*Figure 2 - Verification levels, the oracle of each level, and the status of 2026-12-03 (page 2).*

### 3.3 Verdict flow

![Figure 3 - Verdict of a run](vlsit_can_fd_dv_env_p3_verdict.svg)

*Figure 3 - How a run and a suite get their verdict (page 3).*

### 3.4 File map

| File | Lines | Role |
|---|---|---|
| `verification/env/system/sys_env.svh` | 305 | Instances, verdict bookkeeping, node wrappers, frame helpers, bus scoreboard |
| `verification/env/system/can_node.sv` | 327 | One DUT node: clocks, reset, APB driver, RAM model, knobs, watches |
| `verification/env/system/can_bus.sv` | 93 | Wired AND, per-port delay, forcing, edge recorder, monitor instance |
| `verification/env/system/can_bus_monitor.sv` | 427 | Passive ISO monitor, 15 checks, excuse rule, frame records |
| `verification/env/system/can_bfm.sv` | 335 | Reference node (ISO BFM) |
| `verification/env/system/can_iso_pkg.sv` | 365 | ISO coding package: encoder, CRC, stuffing, streaming decoder |
| `verification/env/system/sys_err_env.svh` | 62 | Error injector and helpers |
| `verification/env/system/sys_rx_env.svh` | 69 | Filter and FIFO helpers |
| `verification/env/system/dcls_wave.svh`, `e2e_wave.svh` | 50, 89 | Optional VCD windows (`VCD_N=1`) |
| `verification/env/run_system.py` | 125 | One-test runner and pass rule |
| `verification/env/run_system_suite.py` | 48 | Serial suite runner |
| `verification/env/system_tests.txt` | 66 | 62 build entries of the system regression |
| `verification/env/run_regression.py` | 219 | Unit regression (51 rows) |
| `verification/env/run_busmon_qual.py` | 129 | Qualification of the package and the monitor |
| `verification/tests/env_qual/tb_iso_pkg_qual.sv`, `tb_busmon_qual.sv` | 119, 201 | Qualification benches |
| `verification/models/can_frame_model.py` | 253 | Independent ISO frame model |
| `verification/env/run_sys_coverage.py`, `run_bsp_coverage.py` | 148, 108 | Coverage scripts (no result exists) |

Make targets (`Makefile:25-80`): `make verify` (unit regression), `make system TB=tb_sys_NAME`, `make system-suite SYSTEM_TESTS=...`, `make system-all`, `make txh-pipeline`, `make txh-baseline`, `make txh-negative`, `make txh-functions`, `make lint`, `make rule`, `make elaborate`, `make dead-reg`.

---

## 4. Component description

The sub-sections follow the files. Each lists the purpose, the interface, the behaviour, and the limitations that the file itself states.

### 4.1 can_node.sv: one DUT node

`verification/env/system/can_node.sv`

**Purpose.** One `m_canfd_top` with its own clocks and reset, an APB driver with the software flows, and a message RAM model (:30-32).

**Defines.** TS_W_N (32), TS_EXT_N (0), TT_EN_N (0), SAF_LOCK_N (0), SAF_MASK_N (0), IRQ_INJ_N (1), DCLS_HELD_N (0) (:2-29). Mapping to the DUT parameters is at :83-91. LOCK is `SAF_LOCK_N | SAF_MASK_N bit 3`.

**Parameters.** NODE_ID, TXH_PIPE_STAGES, CAN_HALF_NS (12.5), CAN_RST_DLY, MAX_WAIT (3, random RAM wait states 0..3) (:33-39).

**Ports.** o_can_tx, i_can_rx, o_irq_0, o_irq_1, i_clk_stop_req, o_clk_stop_ack, i_trcv_wake (:40-47).

**Clocks and reset.**

- clk_bus has a 10 ns period, gated by `bus_clk_en`; it stops low.
- clk_can uses CAN_HALF_NS.
- Reset: the bus reset is released at 100 ns, the CAN reset CAN_RST_DLY later (:49-52, 136-143).

**DUT ties.**

- pstrb F, pprot 0.
- i_can_rx_b 1.
- DMA acks rx1, tx and txe tied 0.
- i_tt_swatch_trig 0 (:92-109).

**Message RAM model.**

- 16K × 32 words.
- Request, then a random wait of 0..MAX_WAIT plus `ram_extra` clocks, then a one-clock ack.
- Byte-enable writes. ram_reads and ram_writes are counted (:61-72, 111-134).

**Test knobs** (variables written by tests): bus_clk_en, ram_extra, ts_ext, tt_evt, saf_inj, dma_ack_rx0, mram_err_cor, mram_err_unc (:50, 70, 77-81).

**Tasks.**

| Task | What it does |
|---|---|
| `apb_write` / `apb_read` | APB transfer that waits for pready (:146-165) |
| `poll_sts(bit, val, max)` | Polls cfd_sts; prints a TIMEOUT line (:187-199) |
| `configure(opts, data_mbit, tdco)` | Waits for init_ack. Sets 500 kbit/s with 80 tq and SP 70 tq. Data 2 Mbit/s: 20 tq, dsjw 4. Data 5 Mbit/s: 8 tq, dsjw 2. Sets tdco, 64-byte elements, no filters, Rx FIFO 0 of 16 with watermark 8, 8 Tx buffers, Tx event FIFO of 16, GFC 0, IRQs off, then leaves INIT (:201-236) |
| `put_tx` | Writes a Tx element directly into the RAM model (:239-247) |
| `tx_request` | Writes TXB_REQ (:249-252) |
| `rx0_fill` | Reads the Rx FIFO 0 fill level (:255-259) |
| `rx0_pop` | Reads the element from the RAM model and acks it (:261-275) |
| `wait_tx_done` | Polls TXB_DONE every 1 µs and clears it (:277-288) |
| `read_ecnt` | Reads TEC and REC (:290-295) |

**Watches** (printed in `final`, not checked).

- `DCLS_WATCH node n: k clocks with a difference`, only when k ≠ 0 (:296-300).
- `HELD_WATCH node n: takes … bundle changed inside the shift window k times` (:301-325).
- Neither watch is a pass criterion: run_system.py only fails on "TB FAIL" and the summaries.

### 4.2 can_bus.sv: bus model

`verification/env/system/can_bus.sv`

**Parameters.** D0..D3: one-way delay in ns per port (:6-11).

**Ports.** tx0..2 and rx0..2 for the DUT nodes, tx3 and rx3 for the reference node, inj_dom, inj_rec, rxd0..2, bus_level (:12-20).

**Function.**

- `bus = ((tx0_d & tx1_d & tx2_d & tx3_d) | inj_rec) & ~inj_dom`.
- `rxN = bus & ~rxdN`, delayed per port. rx3 has no rxd input (:21-32).

**Monitor.** It instantiates `can_bus_monitor #(.D_MAX(max D))` as `mon` (:35-38).

**Edge recorder.**

- Frames are separated by 18 µs recessive (FRAME_GAP_NS).
- `frame_count` is unbounded. Edge arrays hold the last 256 frames × 4096 edges (:40-92).
- `frames_on_bus()` in sys_env returns `bus.frame_count` (sys_env.svh:303-305).
- Comment limitation: a count that stopped at MAX_FRAMES-1 was the former bug (:43).
- tb_sys_fdrep.sv:11-12 notes that the recorder does not count frames that follow an error frame with a gap under 15 µs.

### 4.3 can_bus_monitor.sv: passive ISO monitor

`verification/env/system/can_bus_monitor.sv`

**Purpose.** Reads only the bus and the injector controls, never a DUT signal. Written from ISO 11898-1:2024 (:2-20).

**Parameter.** D_MAX (:21-23). **Inputs.** bus, inj_dom, inj_rec, rxd0..2 (:24-26).

**Timing configuration.**

- tq 25 ns.
- Nominal: tn 2000, spn 1750 (header text says SP at 70 tq), sjwn 250.
- Data: 2 Mbit/s td 500, spd 400, sjwd 100; 5 Mbit/s td 200, spd 150, sjwd 50.
- clk_dev (:30-34, 68-80).

**Configuration functions** (called by sys_env).

| Function | Effect |
|---|---|
| `cfg_node(n, opts, data_mbit)` | Data rate and niso per node. The data timing is global: the last call wins, and a NOTE is printed when nodes differ (:68-77) |
| `cfg_clock(dev)` | clk_dev = dev + 0.0005 (:78-80). sys_env passes the largest node deviation (sys_env.svh:74-83) |
| `allow(on, why)` | Allowance that excuses coding findings (:81-84) |

**Other knobs.**

- `quiet` (:37): after 5 failures the per-violation lines are no longer printed.
- `fail_tag` (:38).
- `allow_txconf` (:45).
- Plusargs `+BUSMON_TRACE_T0/T1` for a sample and edge trace (:115-122).

**Decoders.**

- `iso_rx rx` (ISO) and `rxn` (non-ISO, used while any node is niso).
- The decoder that stays violation-free is kept (:97-100, 216-225).

**State machine.** M_INTEG, M_IDLE, M_SOF, M_FRAME, M_EF, M_IFS (:95).

**Sampling.**

- Edge-driven: `advance(t)` takes the samples at bs+tsp up to t. A periodic `advance` runs every 1 µs (:124-127, 344-351).
- SOF hard sync from IDLE.
- Hard sync on edges in the IFS.
- First SOF only after 11 nominal recessive bits in INTEG (:378-386).
- Resync limited by SJW after a recessive sample (:398-407).

**Checks**, each with its report kind. "Structural" findings are excused only while the bus is forced; coding findings are excused during an injection episode or an allowance.

| # | Check | Rule and tolerance | Kind | Line |
|---|---|---|---|---|
| 1 | Edge phase | Tolerance = (data phase ? 1 tq : 3 tq + 2·D_MAX) + 2 ns + clk_dev·(te − anchor). Not checked in the FD ACK field or in an error frame started in the data phase | structural | :353-370, :400, :409 |
| 2 | Data-phase off-grid falling edge | Held as "pend". Fails if no violation follows within 7 samples or the frame leaves the data phase ("…and no error follows") | structural | :129-136, :330-333, :362-365 |
| 3 | F-16 flag position | After a pending data-phase edge, the flag edge must be Phase_Seg2(N) after a data sample point, within −1 tq−2 ns .. +3 tq+2 ns | structural, flag | :175-186 |
| 4 | Frame coding | Stuff, fixed stuff bit, form (SOF, CRC delimiter, ACK delimiter, EOF bits 1-6), CRC 15/17/21, stuff count via iso_rx | coding | :236-238 |
| 5 | ACK error | Counted in n_ackerr; **not** a failure | – | :237 |
| 6 | Transmitter conformance | SRR dominant, r1/r0 recessive, res recessive, RRS recessive | coding (unless allow_txconf) | :234; can_iso_pkg.sv:244-247 |
| 7 | Error flag too short (nominal) | Dominant run after the error < ef_need (6, or 5 when the flag starts at the violating bit) nominal bits | structural, flag | :282-285 |
| 8 | Error flag duration with the violation inside the run | Dominant run < 6·tn − (3 tq + 2·D_MAX + 2 + clk_dev·6·tn) | structural, flag | :391-397 |
| 9 | Dominant run too long | ef_post > 12 or ef_pre + ef_post > 17 bits | structural | :286-287 |
| 10 | Late flag start | Flag starts more than 6 recessive bits after the error | structural | :276-277 |
| 11 | Dominant bit in the error or overload delimiter | Bit 8: "overload flag at the last delimiter bit". Other bits: "dominant bit k of the … delimiter" | coding | :262-275 |
| 12 | Overload in intermission bits 1-2 | "overload flag in intermission bit k" | coding | :295-301 |
| 13 | Overload after a valid frame | Dominant 7th EOF bit: "overload flag after a valid frame" | coding | :252-255 |
| 14 | Glitch | Dominant shorter than the sample point at SOF is counted in n_glitch, not failed | – | :322 |
| 15 | Bit rate switch | At the sample point of a recessive BRS, back at the CRC delimiter; F-16 switch to nominal after an error in the data phase. Implicit: a wrong rate fails checks 1 and 4 | – | :188, :244-245 |

**Excuse rule** (:145-155).

- Structural findings are excused when `forced_now()` is true, meaning inj_dom or inj_rec is active or released less than 2 tn ago (:139-141), or when the error frame began under force.
- Coding findings are excused while an `episode` is open or an allowance is set.
- An episode opens on any injector input, including rxdN (:87-92). It closes at bus idle after 3 intermission bits with no injector (:309-312).
- Excused findings increment n_excused. Others increment n_fail and print `<fail_tag> … (t=…)`.

**Counters** (:41-43): n_frames, n_valid, n_fd, n_brs, n_ackerr, n_ef, n_ovl, n_glitch, n_fail, n_fail_flag, n_excused, n_edges, n_edges_chk, max_e_nom, max_e_dat, n_niso_frames.

**Records for the scoreboard.** `rec_t` with id29, xtd, rtr, fdf, brs, esi, dlc, data, crc_ok, valid, acked, excused, t_sof, t_end. A record is pushed when the CRC matches (:227-233). `valid`, `acked`, `t_end` and `excused` are completed at EOF or at a violation (:194-200). `get_rec()` gives access (:60-65).

**Summary line** (final, :421-426):

`BUSMON SUMMARY: frames= valid= fd= brs= ack_errors= error_frames= overloads= glitches= edges= checked= max_phase_nom= max_phase_data= niso_decoded= excused= fail=`

Other printed lines: `BUSMON NOTE: …` for different data rates and for allowances.

**Limitations in comments.**

- Coding is excused while an injection episode is open. Structure and timing are excused only for a forced bus (:14-18).
- The non-ISO decoder is "as recalled, NOT from ISO 11898-1:2024 and not qualified" (can_iso_pkg.sv:160-162).
- HDS:3857 adds: the monitor checks the wire, not node state, and does not judge which node had to flag.

### 4.4 can_bfm.sv: reference node

`verification/env/system/can_bfm.sv`

**Purpose.** An ISO 11898-1:2024 bus functional model, not the DUT. It shares only can_iso_pkg with the monitor (:2-17).

**Parameters.** TQ_NS (25.0), DEV (0.0: relative clock deviation, positive = slower) (:18-21). **Ports.** tx, rx.

**Bit timing.**

- Nominal 80 tq, SP 70, SJW 10.
- Data 20/16/4 (2 Mbit/s) or 8/6/2 (5 Mbit/s).
- The clock runs only after `configure` (:27-38, 80-86).

**Knobs.**

- ack_en, err_en, err_passive, max_tx_tries (16), early_sof (:39-42, 73-76).
- Qualification-only faults: fault_flag_data_rate, force_bit_error_at (:43-45).

**Tasks and functions.**

| Name | What it does |
|---|---|
| `configure(data_mbit)` | Sets timing, starts the clock and bus integration |
| `analyse` | Marks stuff bits and finds the end of the arbitration field (:88-105) |
| `send(fd, ext, id29, rtr, dlc, data, brs, esi, flip)` | Encodes, logs to `tx_log` for the scoreboard, optionally flips one wire bit (:107-120) |
| `stuff_index` | Finds the next stuff bit (:122-126) |
| `wait_done(timeout, ok)` | Waits for the transmission result (:128-133) |
| `pop_rx` | Returns a received frame (:135-138) |

**Engine.**

- Arbitration lost on non-stuff arbitration bits; bit error elsewhere.
- Receiver ACK when the CRC matches; ACK error with retransmission.
- CRC-error flag position: Classic at the first EOF bit, FD at the 4th bit after the CRC delimiter (:212-218).
- Flags at the nominal rate after a data-phase error unless `fault_flag_data_rate` (:146-150).
- Delimiter form error or overload; IFS overload; SOF in IFS bit 3; resync (:241-330).

**Statistics** (final): `BFM SUMMARY: tx_ok= tx_err= arb_lost= rx_ok= rx_err= flags= ack_errors= overloads=` (:332-334).

**Limitations stated in comments.**

- No transmitter delay compensation: the loop delay must stay below the data sample point (:13).
- Not modelled: error counters, the error-passive state (the test chooses err_passive), bus-off, overload requests (:17).

### 4.5 can_iso_pkg.sv: ISO coding package

`verification/env/system/can_iso_pkg.sv`

**Scope.** CRC, frame layouts, dynamic and fixed stuffing, stuff count, ACK and EOF. Written from the standard; qualified against can_frame_model.py (:2-7).

**Functions.**

- `dlc_len`.
- `sbc_code`: Gray code with parity.
- `crc_poly` / `crc_init`: CRC15 0x4599 init 0; CRC17 0x1685B init 0x10000; CRC21 0x102899 init 0x100000.
- `crc_step`, `push_val`.
- `encode(fd, ext, id29, rtr, dlc, data, brs, esi, ack, rrs)`: wire bits SOF..EOF (:21-133).

**Decoder.**

- Event masks: EV_BRS, EV_NOM, EV_VIOL, EV_DONE, EV_OVL, EV_CRCOK, EV_ACKF, EV_DATA (:135-143).
- Violation kinds: V_STUFF, V_FORM, V_CRC, V_SBC, V_ACK (:145).
- Class `iso_rx`: streaming `push(b)`.
- The FD CRC delimiter may be 2 bits; the FD ACK may be 2 bits; a dominant EOF bit 7 is an overload (:331-355).
- `niso_mode` is the non-ISO variant, unqualified (:160-163).

### 4.6 sys_env.svh: common environment and bus scoreboard

`verification/env/system/sys_env.svh`, included inside each test module.

**Instances.**

- n0, n1, n2: can_node, with TXH_PIPE and CAN_HALF macros and CAN_RST_DLY 0/37/81.
- bfm: can_bfm with DEV = `BFM_DEV`, default 0.0.
- bus: can_bus, D0..D3 (:23-53).

**Test signals.** inj_dom, inj_rec, rxd0..2, stop_req0..2, trcv_wake0..2 (:24-29).

**Verdict bookkeeping.**

- `case_begin(id, title)` prints `---- id: title (t=…)`.
- `chk(cond, what)` counts checks and errors and prints `FAIL [case] what`.
- `case_end()` (:55-71).
- Each test prints its own `TB PASS|TB FAIL: N checks, E errors`.

**Monitor set-up.** Clock deviation from the macros (:73-83). `n_configure` also calls `bus.mon.cfg_node` (:154-161).

**Scoreboard algorithm** (:85-151).

1. On every increase of `bus.mon.rec_n` (:146), and once more in `final` after `bus.mon.advance($realtime)` (:147-151), `sb_process()` takes each new monitor record. A record exists for every frame whose CRC field matched.
2. For each record it searches nodes 0..2 and **every** RAM word address a in [0, 2^14 − 18) for an element where `sb_elem_at` holds (:102-116):
   - w0[28:0] = id29, w0[30] = xtd, and for Classic frames w0[29] = rtr;
   - w1[21] = fdf, w1[19:16] = dlc, and for FD frames w1[20] = brs;
   - data bytes from word a+2 up to `dlc_bytes` (0 for a Classic remote frame).
3. If no element matches, it searches `bfm.tx_log` with the same field rules (:129-135).
4. The result is matched, declared (when `sb_allow` is non-empty, set by `sb_allow_unmatched(why)`, :91-94) or unmatched. An unmatched record prints `TB FAIL [BUSMON-SB] frame on the wire (SOF …, id …, …, valid|not acknowledged) is not a Tx element of any node` (:138-142).
5. Final line: `BUSMON-SB SUMMARY: frames= matched= declared= unmatched=` (:150).

Stated rationale: "The RAM is the testbench model, so the check does not read the controller" (:86-87).

**Wrappers and helpers.**

- n_configure, n_put_tx, n_tx_request, n_apb_write/read, n_rx0_pop, n_wait_tx_done, n_ecnt (:153-213).
- frame_t, dlc_bytes, rand_data (:216-241).
- `check_rx`: compares id, XTD, RTR, FDF, BRS (FD), DLC and data bytes up to the DLC. Word w2 is not compared (:243-256).
- `send_frame`: put, request, wait up to 3 ms, chk (:258-265).
- `expect_rx`, `expect_rx_empty` (:267-283).
- mk_std, mk_ext, mk_fd (:285-300).
- `frames_on_bus()` (:303-305).

### 4.7 sys_err_env.svh: error injection environment

`verification/env/system/sys_err_env.svh`

**Purpose.** Error-injection environment of SYS-C-09..13 (:1-2).

**Constants.** `OPTS = 0x00080000` (init_bo_en). Register offsets R_CTRL, R_STS, R_LEC, R_IRQ, R_TXB_CANCEL, R_TXB_DONE, R_TXB_FAIL (:3-5).

**Injector** (:7-41).

- Knobs: `inj_kind` (0 off, 1 force recessive, 2 force dominant, 3 flip the level at the bit centre), `inj_left` (frames to corrupt, −1 = every frame), `inj_off` (ns from SOF to the bit centre), `inj_len` (400 ns).
- SOF detection: a falling bus edge after more than 15 µs recessive, and later than 5 µs.
- `do_inject` waits off+500 ns, then asserts inj_rec or inj_dom for inj_len.
- `tx0_falls` counts falling edges of tx0.

**Helpers.**

- `rd`, `set_ctrl`.
- `reopen(n, old, new)`: INIT/CCE sequence plus 30 µs integration wait.
- `pat(id, dlc)`: a 0x55 data pattern (:43-62).

### 4.8 sys_rx_env.svh: receive-side environment

`verification/env/system/sys_rx_env.svh`

**Purpose.** Receive-side environment for SYS-C-14 and SYS-C-15 (:1-3).

**Constants.** Register offsets for CTRL, IRQ, IRQ_EN, IRQ_GEN, GFC, XIDAM, SF, EF, F0, F1, F0/F1 STS and ACK. RAM map: standard filters at 0, extended filters at 0x10, FIFO 0 at 0x40, FIFO 1 at 0x400, element 19 words (:4-8).

**Functions.**

| Name | What it does |
|---|---|
| `mem_rd`, `mem_wr` | Direct access to the node RAM models |
| `sf_elem` | Builds a standard filter element: action 0-3, type 0-3 |
| `put_sf`, `put_ef` | Write standard and extended filter elements |
| `cfg_rx(n, opts, sf_num, ef_num, anfs, anfe, f0_num, f0_wm, f0_ovw, f1_num, f1_wm, f1_ovw)` | Opens the configuration, programs the lists and FIFOs, closes it, waits 30 µs |
| `pop_fifo(n, fifo, …)` | Reads and acks the oldest element of FIFO 0 or 1 (:54-69) |

### 4.9 Waveform helpers dcls_wave.svh and e2e_wave.svh

`dcls_wave.svh` and `e2e_wave.svh` write a small VCD (dcls.vcd or e2e.vcd) of listed probes during windows. They are active only with `-DVCD_N=1` (dcls_wave.svh:1-3, e2e_wave.svh:1-3). No entry of system_tests.txt sets VCD_N.

### 4.10 run_system.py: one-test runner

`verification/env/run_system.py`

**Input.**

- argv[1] must match `tb_sys_[A-Za-z0-9_]+` and exist in tests/system. Default `tb_sys_smoke` (:17-22).
- Further argv entries, e.g. `+define+X=1`, are appended to the Verilator command (:41).

**Run folder.** `verification/sim/<top>_<UTC stamp>/`, created with exist_ok=False (:23-25). The run aborts if less than 2 GiB of disk is free (:27-29).

**Build command.**

- `verilator --binary --timing -Wno-fatal -Wno-lint -Wno-style`.
- Coverage flags if `VLSIT_COV=1`.
- `-MAKEFLAGS -j$VLSIT_MAKE_JOBS (4) OPT_FAST/OPT_GLOBAL=$VLSIT_OPT (-O2)`.
- `-f filelist.f` (cwd rtl/), `-I env/system -I tests/system`.
- Sources: can_iso_pkg, can_bus_monitor, can_bfm, can_node, can_bus, then the test (:30-41).
- Build timeout 1200 s (:75).

**Simulation.**

- Timeout `VLSIT_SIM_TIMEOUT_S` (1800) (:44-46).
- Run arguments from `VLSIT_RUN_ARGS`, plus the coverage file when `VLSIT_COV=1` (:91-93).

**Pass rule** (:110-117). All of these must hold:

1. Exit code 0.
2. `TB PASS:\s*(\d+) checks,\s*0 errors` with N > 0.
3. No "TB FAIL" anywhere in run.log.
4. A `BUSMON SUMMARY:.*fail=0` line.
5. A `BUSMON-SB SUMMARY:.*unmatched=0` line.

**Status values.** pass, simulation_failed, build_failed, build_timeout, simulation_timeout (:76-86, 100-104, 118).

**Files written.**

- command.json (:42).
- input_hashes.json: SHA-256 of every RTL file in filelist.f, every env/system/*.sv*, every tests/system/*.sv (:47-53).
- tool_versions.json: python, verilator, g++, make, shell (:54-59).
- build.log, run.log.
- receipt.json.

**receipt.json fields.**

- run_id, top, cwd, build_argv.
- environment (PATH, SHELL, MAKESHELL, VERILATOR_ROOT).
- test_sha256, filelist_sha256.
- simulation_timeout_s, build_timeout_s, status, build_exit_code, build_elapsed_s.
- run_argv, run_cwd, run_exit_code, simulation_elapsed_s.
- busmon (the summary line), busmon_sb, checks.
- elapsed_s.
- resource_usage: disk_free_before/after, run_bytes, concurrent_jobs 1, `peak_ram: 'not_measured'`, `waveform: 'not_captured: existing test has no dump instrumentation'`. The waveform value is a constant string (:60-70, 81-82, 94-95, 108-109, 114-115, 118-120).

**Console output.** The last 2500 characters of run.log, the BUSMON lines, and `RESULT: <top> <status> checks= <n> run= <id>` (:105-107, 121).

### 4.11 run_system_suite.py: serial suite runner

`verification/env/run_system_suite.py`

**Input.**

- Arguments `test[,DEFINE=v…]`, or a single `@file` (comments with `#`).
- Default set: smoke, arb, fd, irq (:13-17 in the file, i.e. the docstring and args lines).
- Names must match `tb_sys_*` (:20-21).

**Execution.**

- Suite folder `verification/sim/system_suite_<stamp>/` (:22-24).
- For each entry it runs run_system.py serially. The log goes to `<tag>.log`, where tag = test plus `_DEFINEvalue` per define (:26-33).
- It reads the run's receipt.json through the `RUN:` line (:34-36).
- After each run it deletes every file of the run folder whose suffix is not .log, .json, .vcd, .fst, .dat, .svg or .txt, unless `VLSIT_KEEP_BUILD=1` (:37-42).

**summary.json.** One row per build with test, defines, argv, exit_code, status (receipt status or `runner_failed`), checks, run_id and elapsed_s. It is rewritten after every build (:43-46).

**Exit.** `SUITE: <path>`. Exit 0 only if every row is pass with exit code 0 (:47-48).

**Makefile targets.**

- `make system-all` runs `@verification/env/system_tests.txt` (Makefile:62-63).
- `make system-suite SYSTEM_TESTS=…` (Makefile:21, 59-60).

---

## 5. How to write a system test

### 5.1 File template

Each test is one file `verification/tests/system/tb_sys_NAME.sv` with one module of the same name. The file starts with a header comment that the review uses as the test contract. `tb_sys_esi.sv:1-19` is a complete example:

```systemverilog
`timescale 1ns/1ps
// ---------------------------------------------------------------------------------------------------------------
// Testcase  : tb_sys_esi (SYS-F-ESI, review finding F-7)
// Purpose   : what behaviour is checked and why it matters
// Priority  : high / medium / low, with the reason (which defect it would let through)
// Config    : nodes, options, bit rates, TDC, clocks
// Flow      : A ..., B ..., C ...   (the software-visible sequence of each case)
// Checks    : C1 ..., C2 ...         (one line per checkpoint, each mapped to chk() calls)
// Oracle    : ISO clause and HDS section that give the expected values
// Defect    : the RTL defect the test is designed to detect
// Replay    : python verification/env/run_system.py tb_sys_esi
// Waveform  : not captured / file name and window
// ---------------------------------------------------------------------------------------------------------------
`define BUS_D0 0            // optional macros before the include: bus delays, clock half periods, data rate
`define CAN_HALF_N0 12.5
module tb_sys_esi;
`include "sys_env.svh"      // plus "sys_err_env.svh" / "sys_rx_env.svh" when needed
  initial begin
    #2000;
    fork n_configure(0, 32'h000000C0, 2, 8'd0); n_configure(1, ...); n_configure(2, ...); join
    #40000;                                     // bus integration
    case_begin("SYS-F-ESI", "title");
    ...                                         // stimulus, then chk(cond, "what, expected value") per checkpoint
    case_end();
    $display("%s: %0d checks, %0d errors", errors == 0 ? "TB PASS" : "TB FAIL", checks, errors);
    $finish;
  end
  initial begin #100000000; $display("TB FAIL watchdog at %0t", $time); $finish; end   // test watchdog
endmodule
```

Not every existing file follows the template: `tb_sys_smoke` has no header, and several headers have no check list (section 7.1.2, column "Checks listed in header").

### 5.2 Build-time configuration

| Macro or define | Where | Effect |
|---|---|---|
| `BUS_D0..BUS_D3` | test file, before the include | One-way delay per bus port in ns (port 3 = reference node) |
| `CAN_HALF_N0..2` | test file | CAN clock half period per node; default ±0.3 % around 12.5 ns |
| `TXH_PIPE_N0..2` | test file or `+define+` | Tx handler pipeline stages per node (default 0) |
| `DATA_MBIT`, `FD_OPTS`, `FD_TDCO` | test file | Data rate 2 or 5 Mbit/s, FD options word, TDC offset |
| `BFM_DEV` | test file | Clock deviation of the reference node |
| `TT_EN_N`, `SAF_MASK_N`, `SAF_LOCK_N`, `TS_W_N`, `TS_EXT_N`, `IRQ_INJ_N`, `DCLS_HELD_N` | `system_tests.txt` entry `test,DEFINE=value` | DUT build parameters (decoded in `can_node.sv:2-29`; `SAF_MASK_N` bit map in section 7.1.1) |
| `VCD_N` | `+define+VCD_N=1` | dcls and e2e write a small VCD |
| `RB_TRACE` | build define | rand_big may write a VCD window |

### 5.3 Environment API

| Call | Purpose |
|---|---|
| `case_begin(id, title)`, `chk(cond, what)`, `case_end()` | Verdict bookkeeping. `chk` counts a check and prints `FAIL [case] what` when `cond` is false |
| `n_configure(n, opts, data_mbit, tdco)` | Software initialisation of node n (bit timing, RAM sections, FIFO, Tx buffers); also tells the monitor the node options |
| `n_put_tx(n, buf, id29, xtd, rtr, fdf, brs, dlc, data, marker)`, `n_tx_request(n, mask)` | Write a Tx element into the RAM model and request it |
| `send_frame(s, b, f, marker)` | put + request + wait up to 3 ms + `chk` that the buffer completed |
| `n_wait_tx_done(n, b, timeout, ok)` | Poll TXB_DONE every 1 µs and clear it |
| `n_rx0_pop(n, got, w0, w1, w2, data)`, `expect_rx(r, who, f)`, `expect_rx_empty(r, who)` | Read and acknowledge the oldest Rx FIFO 0 element; compare it with a frame (`check_rx`: id, XTD, RTR, FDF, BRS, DLC, data up to the DLC) |
| `n_apb_write / n_apb_read`, `n_ecnt(n, tec, rec)` | Register access, error counters |
| `mk_std`, `mk_ext`, `mk_fd`, `rand_data`, `dlc_bytes` | Frame constructors (random data) |
| `frames_on_bus()` | Frame count of the bus edge recorder |
| `bfm.configure`, `bfm.send`, `bfm.wait_done`, `bfm.pop_rx`, `bfm.ack_en`, `bfm.err_passive`, `bfm.early_sof` | Reference node control |
| `bus.mon.allow(on, why)` | Excuse monitor coding findings for a deliberate violation (must state why) |
| `sb_allow_unmatched(why)` | Declare frames on the wire that are built by hardware (TT reference message) |
| `inj_kind`, `inj_left`, `inj_off`, `inj_len` (sys_err_env) | SOF-counted bus disturbance |
| `inj_dom`, `inj_rec`, `rxd0..2` | Direct bus or receive-pin disturbance |
| `nK.ram_extra`, `nK.bus_clk_en`, `nK.saf_inj`, `nK.mram_err_cor / unc`, `nK.tt_evt`, `nK.ts_ext`, `stop_reqK`, `trcv_wakeK` | Node knobs |

### 5.4 Rules for a test

1. **Check every expected value with `chk`.** A printed value that is not passed to `chk` is not a check. Each header checkpoint must map to at least one `chk` call with the expected value in its message.
2. **Expected values come from ISO or the HDS, never from a waveform of the DUT.** The header names the clause (`Oracle` line).
3. **Count frames on the wire when the number matters** (`frames_on_bus()`), and check Rx FIFOs for single copies (`expect_rx_empty`), so a repeated or missing frame is detected.
4. **Declare every deliberate violation.** Use the injector or `inj_dom` / `inj_rec` / `rxdN` so that the monitor opens an injection episode, or call `bus.mon.allow(1, "why")` around a deliberate coding violation, and close it with `allow(0, ...)`. Never silence the monitor for a whole test.
5. **Declare hardware-built frames.** A test whose DUT builds frames itself (TT reference message) must call `sb_allow_unmatched("why")`. None of the current TT tests does (section 10, item 3).
6. **Hierarchical writes into the DUT** (for example `n1.dut.u_eml.reg_tec = 140` in `tb_sys_esi`) are fault injection, not stimulus. List them in the header, and do not use them to reach a state that the software flow can reach.
7. **Keep the test within 30 minutes** (build plus run). The runner stops the simulation after `VLSIT_SIM_TIMEOUT_S` (1800 s) and the build after 1200 s.
8. **Register the build** in `verification/env/system_tests.txt` (`tb_sys_NAME[,DEFINE=value...]`) and add or update its TEST row in the HDS.
9. **No debug copies in the regression.** A copy with debug prints and shortened waits (the case of `dmad`, `sand`, `ttx0`, section 7.1.3) must not be a build entry.

### 5.5 Running a test

```powershell
python verification/env/run_system.py tb_sys_esi
```

```powershell
python verification/env/run_system.py tb_sys_dcls +define+SAF_MASK_N=4096 +define+VCD_N=1
```

```powershell
python verification/env/run_system_suite.py @verification/env/system_tests.txt
```

The runner prints `RESULT: <top> <status> checks= <n> run= <id>` and writes `verification/sim/<top>_<UTC stamp>/`. Environment variables: `VLSIT_SIM_TIMEOUT_S`, `VLSIT_RUN_ARGS` (plusargs), `VLSIT_MAKE_JOBS`, `VLSIT_OPT`, `VLSIT_COV`, `VLSIT_KEEP_BUILD`.

### 5.6 Review checklist for a new or changed test

| # | Question |
|---|---|
| 1 | Does the header state purpose, configuration, flow, checks, oracle, defect and replay command? |
| 2 | Does every header checkpoint have a `chk` with the expected value? |
| 3 | Are the expected values traceable to ISO or the HDS, not to observed DUT behaviour? |
| 4 | Would the test fail if the targeted defect were present? (Ideally shown by a run on the old RTL or a mutant.) |
| 5 | Are monitor allowances and `sb_allow_unmatched` limited to the deliberate part and justified? |
| 6 | Are hierarchical DUT writes listed and necessary? |
| 7 | Does the run log show `BUSMON SUMMARY ... fail=0` and `BUSMON-SB SUMMARY ... unmatched=0` with a meaningful number of checked edges and matched frames? |
| 8 | Is the run under 30 minutes and is it in `system_tests.txt` with a TEST row? |

---

## 6. How correctness is ensured

### 6.1 Three oracles at the system level

A system run is judged by three oracles that use different sources (Figure 2, lower part):

| Oracle | Source of the expected behaviour | What it reads | What it detects | What it cannot detect |
|---|---|---|---|---|
| Test checks (`chk`) | HDS register and memory map, software flows, ISO clauses named in the header | DUT registers through APB, the RAM model | Wrong stored content, flags, counters, interrupts, state | Anything the author did not check |
| Bus monitor | ISO 11898-1:2024 only, through `can_iso_pkg` | The wire and the injector controls; never a DUT signal | Coding, timing, error-flag and delimiter violations by any node, including a node that the test does not look at | Which node had to flag; content that is coded correctly but is not what software asked for |
| Bus scoreboard | The Tx elements that software wrote (testbench RAM) and the reference node log | Monitor records and the testbench RAM | Frames on the wire that nobody requested (corruption with a matching CRC, spurious or duplicated transmission) | A requested frame that never appeared; frames built by hardware unless declared |

The reference node adds a fourth, independent party: in `tb_sys_bfm` / `tb_sys_bfm5` the DUTs must exchange frames with a node written from ISO, so two DUTs cannot agree on a shared misunderstanding of the standard (the "DUT-to-DUT" risk of an environment made only of copies of the same RTL).

### 6.2 Qualification of the oracles

Before the oracles were trusted they were qualified without any DUT (section 7.3 for the details):

| Oracle part | Qualification | Result (2026-12-03) |
|---|---|---|
| `can_iso_pkg` encoder | Wire bits equal to `can_frame_model.py` for 384 vector rows, with and without ACK (E1) | PASS |
| `can_iso_pkg` decoder | Reads back every row (D1), reports a missing ACK (D2), detects every single-bit flip between SOF+1 and the ACK delimiter (D3) | 77754 of 77754 flips detected |
| `can_iso_pkg` sensitivity | 10 hand-made mutants (CRC init and polynomial, SBC parity, stuffing, decoder checks) | 10 of 10 killed (per-mutant folders) |
| Monitor, positive | clean (2 Mbit/s), clean5 (5 Mbit/s), arb, noack, driven by reference-node instances only: no finding | fail=0 in all four |
| Monitor, negative | flip (one wire bit per frame), clkdev (2 % clock error), rate (wrong data rate), dlate (F-16 flag at the data rate) | Findings in all four (16, 983, 48, 2) |
| Monitor, control | dok: same bit error with a correct nominal flag | Exactly 1 finding, no flag finding |
| Tx handler functions | 294144 comparisons against the frozen baseline Tx handler; one mutant | 0 mismatches; mutant detected |
| Tx handler pipeline bench | Known-bad observation substituted once per case | 17 of 17 detected |
| Unit bit timing benches | Rows at 4x and 6x the ISO oscillator limit must produce wrong samples | 72, 240 and 482 wrong samples as required |

### 6.3 Excuse rule of the monitor

A disturbance test makes the bus violate ISO on purpose. The monitor must then not fail, yet it must still catch a DUT that reacts wrongly. The rule (`can_bus_monitor.sv:145-155`):

- A **structural** finding (timing, flag length, dominant run, late flag) is excused only while the bus is physically forced (`inj_dom` / `inj_rec` active, or released less than 2 nominal bits ago) or when the error frame began under force.
- A **coding** finding (stuff, form, CRC, delimiter, overload position) is excused while an injection episode is open (any injector input, including `rxdN`, until bus idle after 3 intermission bits) or while the test has set an allowance with `bus.mon.allow`.
- Excused findings are counted (`excused=` in the summary) and never disappear silently.

Consequence for review: the strength of a disturbance test depends on how long its episodes and allowances stay open. `tb_sys_bfm` declares allowances only in B4, B5 and B6 (`tb_sys_bfm.sv:283-343`) and reports `excused=3`.

### 6.4 Pass rule

`run_system.py:110-117` gives `pass` only if all five conditions hold: exit code 0; `TB PASS: N checks, 0 errors` with N > 0; no `TB FAIL` anywhere in `run.log`; `BUSMON SUMMARY ... fail=0`; `BUSMON-SB SUMMARY ... unmatched=0`. Any monitor or scoreboard finding is printed as `TB FAIL [BUSMON]` or `TB FAIL [BUSMON-SB]`, so condition 3 also catches findings that occur before the summary. A suite passes only if every build passes (`run_system_suite.py:47-48`).

### 6.5 Evidence and reproducibility

Each run writes `command.json` (build and run argv), `input_hashes.json` (SHA-256 of every RTL file of `filelist.f`, every environment file and every system test), `tool_versions.json` (Python, Verilator, g++, make, shell), `build.log`, `run.log` and `receipt.json` (status, exit codes, elapsed times, the two summary lines, the check count, disk use). Limits: the receipt field `waveform` is a constant string even when a VCD is written, and `peak_ram` is `not_measured` (section 10).

### 6.6 Fail-before / pass-after for bug fixes

BUG section 17 classifies the 101 RTL fixes by the strength of the evidence that the test detects the old RTL: 15 fixes have mutation or fix-undone evidence (E3), 18 a before / after measurement (E2), 54 only a first-run failure (E1) and 14 only static checks (E0). The latest fix, DEC-173 (TBD-076, join of arbitration at a foreign SOF), was checked by:

- new counters in `tb_sys_bfm` on the join signal `w_tx_join`: case B3 reports "node 0 joined 10 times (IDLE 10, INTERM 0) in 10 rounds" and checks `n_join0 > j0`; case B8 checks one join per round in INTERM;
- a full 62-build regression with the RTL before and after the fix: the same 44 builds pass and the same 18 builds fail with identical first failure lines (CMP).

### 6.7 Residual risk of the method

- Test checks are written by the same team as the RTL; a missing check is not visible to any tool except a mutation campaign, which has not been run on the DUT at the system level.
- The reference node does not model TDC, error counters, error-passive behaviour or bus-off, so these are judged only by DUT-to-DUT tests and the monitor.
- The monitor checks the wire, not which node had to react; a node that fails to flag while another node flags is not detected by the monitor.
- The scoreboard does not check that every requested frame appeared.
- No coverage is measured, so the completeness of the stimulus is not known (section 9).

---

## 7. Test inventory

### 7.1 System tests

#### 7.1.1 Build list

`verification/env/system_tests.txt` has 66 lines; 4 are comments, so it holds **62 build entries** (format `test[,DEFINE=value...]`, line 1). Groups: 29 default builds (lines 3-31), 21 feature and safety builds (lines 32-53), 12 time-triggered builds (lines 54-66). `tb_sys_bfm`, `tb_sys_bfm5` and `tb_sys_rand_big` are **not** in the list.

The suite runner turns each define into `+define+` (`verification/env/run_system_suite.py:19`). The defines are decoded in `verification/env/system/can_node.sv:2-29`:

- `SAF_MASK_N` bit map (can_node.sv:17-18): 0 RAM, 1 WDT, 2 REG, 3 LOCK, 4 CLK, 5 CNT, 6 FSM, 7 E2E, 8 TXC, 9 TRG, 10 DMA, 11 INJ, 12 DUP, 13 SAN.
- The other defines: `TT_EN_N`, `SAF_LOCK_N`, `TS_W_N`, `TS_EXT_N`, `IRQ_INJ_N` (default 1) and `DCLS_HELD_N`.

Test-level macros:

- `BUS_D0..3`: bus delay per port in ns.
- `CAN_HALF_N0..2`: CAN half period per node. The default is 12.5375 / 12.5 / 12.4625 ns (sys_env.svh:14-22).
- `TXH_PIPE_N0..2`: Tx pipeline stages. Default 0 (sys_env.svh:1-9).
- `DATA_MBIT`, `FD_OPTS`, `FD_TDCO`: data rate and FD options.
- `VCD_N`: when 1, dcls and e2e write a VCD.

43 of the 62 sources set all three CAN half periods to 12.5 ns. The 19 that do not are: bfm, bfm5, clkm, dma, dmad, e2e, fd5, fsmc, initx, lbkfd5, lock, regp, saf_a/b/c, smoke, tsx16, txcd, txcp. Some of these are wrappers that include a file which sets the macros (fd5 includes fd, lbkfd5 includes lbkfd, lock includes prot, saf_x includes saf, tsx16 includes tsx).

#### 7.1.2 Per-test table

Column meanings:

- **Reqs**: the HDS TEST row that names the file (HDS line), otherwise the requirement IDs of the SYS scenario table that the test claims.
- **Disturbance**: how the test disturbs the bus or the DUT.
  - `inj` = the SOF-counted injector of sys_err_env.svh (inj_kind 1 force recessive, 2 force dominant, 3 flip; sys_err_env.svh:8-41).
  - `inj_dom`/`rxdN` = direct drive of the can_bus inputs.
  - `DUT-flip` = a hierarchical write into a DUT flop.
  - `force` = a SystemVerilog force or release.
- **VCD**: "no" unless the file writes one.
- **Result**: result of 2026-12-03 (section 8).

| Build (defines) | SYS id(s) | Purpose (header) | Checks listed in header | Reqs | Env | Disturbance | VCD | Result 2026-12-03 |
|---|---|---|---|---|---|---|---|---|
| tb_sys_arb | SYS-C-04, 05, 06 (tb_sys_arb.sv:10) | Arbitration of 2 and 3 nodes; contenders request during a blocker frame so they share one SOF (:10-12) | No C-list; cases at :48 "SYS-C-04/05" and :85 "SYS-C-06" | No TEST row; HDS SYS-C-04..06 list REQ-FUNC-004, REQ-FUNC-016 (HDS:3889-3891) | E | none; equal clocks (:5-9) | no | pass, 360 checks |
| tb_sys_boff | SYS-C-12, SYS-C-13 (:9), case SYS-C-13b (:119) | Error states up to bus-off, recovery, recovery with glitches | No C-list | TEST-089 names its SYS-C-13b result (HDS:3691, REQ-BTL-010); SYS-C-12/13: REQ-ERR-002/003 (HDS:3897-3898) | E, ERR | inj kind 3 every frame; inj_dom pulses (:139-141) | no | pass, 60 |
| tb_sys_clkm (SAF_MASK_N=2064) | SYS-C-36 (:5) | Clock monitor SM-05 (:5-9) | No flag in a clean run; clk_err within two windows with the CAN clock forced low; stays clear after recovery and clear; no flag while the check is off (:8-9) | TEST-120 (HDS:3722) REQ-SAFE-004 | E, ERR | `force n0.clk_can = 0` (:26, :45) | no | pass, 5 |
| tb_sys_dcls (SAF_MASK_N=4096) and (…,DCLS_HELD_N=1) | SYS-C-38 (:9) | Dual-core lockstep SM-15 | Clean runs give no flag; D1 to D5 and D8 faults flag in N0; check off gives no flag (:12-21) | TEST-123 (HDS:3725) REQ-SAFE-010 | E, ERR, dcls_wave.svh | DUT-flip (:76, 161, 175, 190, 214, 243); inj kind 2 | optional `dcls.vcd` with -DVCD_N=1 (:10); not set in system_tests.txt | **fail** in both builds (177 checks, TB PASS; SB unmatched 1) |
| tb_sys_dcls_sync (4096) and (…,DCLS_HELD_N=1) | SYS-C-39 (:9) | Lockstep and the Rx level synchronizer (DEC-169) | C1 no flag or difference; D6 sync flop flip gives NO flag; C2 clean frame after D6 (:13-16) | TEST-124 (HDS:3726) REQ-SAFE-010 | E, ERR | DUT-flip of the sync flop | no | pass, 142 in both builds |
| tb_sys_delerr | SYS-F-DEL, review F-8 (:3) | Dominant bit in the error delimiter is a form error; dominant last bit gives an overload | C1-C7 (:13-21), C7 = dom_stk REQ-ERR-008 | No TEST row | E | inj_dom (:93-107, :164-170); DUT write (3 lines) | no ("bus edge record in the log", :27) | pass, 113 |
| tb_sys_dma (SAF_MASK_N=3072) | SYS-C-30 (:5) | Rx FIFO 0 DMA request and request watchdog SM-14 | (1)-(4) (:8-10) | TEST-116 (HDS:3718) REQ-SAFE-009, REQ-IF-008 | E, ERR | DMA ack driven by the test | no | pass, 10 |
| tb_sys_dmad (3072) | SYS-C-30 (header identical to dma, :5-10) | same as dma | same as dma | not named in any TEST row | E, ERR | same as dma | no | **fail**, 4 errors |
| tb_sys_e2e (SAF_MASK_N=128) | SYS-C-37 (:5) | End-to-end signature SM-08 | E1-E6 fault points; clean and enable-off runs (:9-15) | TEST-121 (HDS:3723) REQ-SAFE-004 | E, ERR, e2e_wave.svh | DUT-flip (:63, 105, 127, 167, 185, 203) | optional `e2e.vcd` with -DVCD_N=1 (:6); not set | **fail** (110 checks TB PASS; SB unmatched 3) |
| tb_sys_err | SYS-C-09, 11, 10 (:9) | Errors with retransmission, single shot, ACK error | No C-list | No TEST row; SYS-C-09..11 (HDS:3894-3896) | E, ERR | inj kind 3 | no | pass, 170 |
| tb_sys_esi | SYS-F-ESI, review F-7 (:3) | ESI of the Tx element and of the error state | C1-C5 (:11-15) | No TEST row; header oracle ISO 6.6.11.3 | E | DUT write (2 lines, TEC made 140 per :10) | no (:19) | pass, 159 |
| tb_sys_fd | SYS-C-03, SYS-F-01..03 (:2); cases SYS-C-03 (:83), SYS-F-02/03 (:101) | Extended and remote frames; FD frames of every DLC, with and without BRS, 2 Mbit/s, no TDC | No C-list | No TEST row; SYS-F-02/03 (HDS:3912-3913) | E | none; plusarg +TDCO (:73) | no | pass, 1171 |
| tb_sys_fd5 | SYS-F-03 at 5 Mbit/s (:2) | TDC on, bus delay 60 ns per port, tdco 6 (:2-12) | (as fd) | No TEST row | E (via fd) | none | no | pass, 1020 |
| tb_sys_fderr | SYS-F-ERR, review F-16 (:3) | Error in the FD data phase gives a nominal-rate flag, a repeat and one stored copy | C1-C6 (:13-18) | No TEST row | E | rxd0 or inj_dom for 4 us (:80-82) | no (:23) | pass, 404 |
| tb_sys_fdrep | TBD-043, DEC-131 (:8); case "SYS-C-fdrep" (:38) | FD frame damaged in the CRC field; the first repeat must be acknowledged | Header: frame count on the bus not checked (:11-12) | No TEST row | E, ERR | inj kind 3 | no | pass, 63 |
| tb_sys_fifo | SYS-C-15 (:8) | Rx FIFO 0 and 1 in blocking and overwrite mode | fill, full, lost, IRQ flags, o_irq_0, put and get index, generation at every step (:12-13) | No TEST row; SYS-C-15 (HDS:3900) | E, RX | none | no | pass, 1234 |
| tb_sys_flt | SYS-C-14 (:8) | Rx filtering of N1 | C1, C2 (:12-14); "Not checked": ACK of a rejected frame, dedicated Rx buffers, FIFO overflow (:15-17) | No TEST row; SYS-C-14 (HDS:3899) | E, RX | none | no | pass, 234 |
| tb_sys_fsmc (SAF_MASK_N=2112) | SYS-C-34 (:5) | Frame state compare SM-07 | Flag only while the check is on; clean run gives no flag (:7-8) | TEST-119 (HDS:3721) | E, ERR | DUT write (2 lines) | no | pass, 15 |
| tb_sys_initx | SYS-C-29 (:5) | INIT set in the middle of a transmission; the bus must recover | Pin recessive within 30 us; bus idle; other nodes keep communicating (:6-8) | TEST-115 (HDS:3717) REQ-ERR-007 | E | software INIT in mid-frame | no | **fail** (12 checks TB PASS; BUSMON fail=2) |
| tb_sys_integ | DEC-129 (:8); case "SYS-C-integ" (:57) | Bus integration count restart by a short synchronizing pulse | No C-list | TEST-089 (HDS:3691) REQ-BTL-010 | E, ERR | inj_dom 400 ns pulses (:33, :36) | no | pass, 3 |
| tb_sys_irq | SYS-C-16 (:12) | Interrupt flags, enables, line select, injection, W1C, real causes | No C-list | TEST-090 (HDS:3692) REQ-IF-004 | E, ERR | inj kind 3 | no | pass, 126 |
| tb_sys_lbkfd | SYS-C-18l (cases :55, 74, 88) | Internal and external loopback of FD frames with BRS (:22-24) | No C-list | TEST-101 (HDS:3703) REQ-FUNC-019 | E, ERR | none | no | pass, 221 |
| tb_sys_lbkfd5 | as lbkfd at 5 Mbit/s, TDC on, delay 60 ns (:1-9) | | | TEST-101 | E, ERR | none | no | pass, 221 |
| tb_sys_lock (SAF_LOCK_N=1) | wrapper of prot (:1-3) | Lock variant of tb_sys_prot | C5 of prot | TEST-098 (HDS:3700) REQ-SAFE-003 | E, ERR | none | no | pass, 124 |
| tb_sys_mode | SYS-C-18 (:8) | Bus monitoring N2, restricted N1, loopback N0 | C1-C4 (:10-19); "Not checked" (:20-22) | TEST-087 (HDS:3689) | E, ERR | inj kind 3 and kind 2 (12 us); plusarg +LBK=int/ext (:186) | no | pass, 168 |
| tb_sys_monitor | (ISO 6.6.20) cases "SYS-C-18m" (:56..129) | Bus monitoring mode of N2 (:8-11) | No C-list | TEST-095 (HDS:3697) | E, ERR | rxd2 (:32-34); inj kind 2 | no | pass, 337 |
| tb_sys_ovl | TBD-042, DEC-127 (:8); cases "SYS-C-ovl" | Frame count after an overload condition | No C-list | TEST-088 (HDS:3690) | E, ERR | inj kinds 3 and 2 | no | pass, 188 |
| tb_sys_pnwake | REQ-PN-001, REQ-PWR-005 (:8); cases "SYS-C-19p" | Wake-up by a matching frame | No C-list | TEST-099 (HDS:3701) | E, ERR | none | no | pass, 60 |
| tb_sys_prot | SYS-C-20 (:8) | Protected writes; software reset during traffic | C1-C5 (:11-20); "Not checked" (:21-23) | TEST-096 (HDS:3698) | E, ERR | none | no | pass, 112 |
| tb_sys_pwr | SYS-C-19 (:8) | Sleep, wake-up and clock stop of N2 | No C-list (8 cases :83-218) | TEST-094 (HDS:3696) | E, ERR | inj_dom 3 us and 6 us (:203, :208); trcv_wake2; stop_req2 | no | pass, 75 |
| tb_sys_regp (SAF_MASK_N=2052) | SYS-C-35 (:5) | Configuration register parity SM-03 | No flag for normal writes; flag on a flipped bit; set again after a clear; a rewrite clears it (:7-9) | TEST-119 (HDS:3721) | E, ERR | DUT write | no | pass, 16 |
| tb_sys_rv | SYS-C-40 (:8) | Integration review closure checks | A, B, C, E, F, G, H (:9-15); the code also has case C2 (:165) | TEST-125 (HDS:3727) | E, ERR | bus_clk_en, ram_extra=400, rxd2 650 ns, stop_req2, trcv_wake2 (:97-131, :301) | no | pass, 44 |
| tb_sys_rvinj (IRQ_INJ_N=1) and (IRQ_INJ_N=0) | SYS-C-41 (:8) | Interrupt injection build option | Header :9-11 | TEST-126 (HDS:3728) REQ-IF-004 | E, ERR | none | no | pass, 16 in each build |
| tb_sys_rvstop (SAF_MASK_N=4096) | SYS-C-42 (:8) | Stop reaction of a CAN-domain fault, also with the BUS clock stopped | Measured latencies (:11-14) | TEST-127 (HDS:3729) REQ-SAFE-006 | E, ERR | DUT-flip TEC (:40-42); bus_clk_en (:104-115) | no | **fail** (18 checks TB PASS; BUSMON fail=3) |
| tb_sys_saf (no define) | SYS-C-20s (:8) | Each safety flag forced only when its mechanism is built | C1 (:13); "Not checked" (:14-16) | TEST-100 names only _a/_b/_c (HDS:3702) | E, ERR | saf_inj pin (:50-65) | no | pass, 14 |
| tb_sys_saf_a / _b / _c (2056 / 2152 / 2192) | wrappers (:1-3) | as saf | as saf | TEST-100 REQ-SAFE-005 | E, ERR | as saf | no | pass, 14 each |
| tb_sys_safev (SAF_MASK_N=33) | SYS-C-20v (:8) | Counter compare and message RAM errors | C1-C4 (:12-16); "Not checked" (:17-20) | TEST-102 (HDS:3704) | E, ERR | mram_err_cor/unc (:97-121); DUT write TEC | no | pass, 24 |
| tb_sys_san (TT_EN_N=1, SAF_MASK_N=10240) | SYS-C-33 (:8) | Sanity checks SM-16, phases A-E | Phases A-E (:10-14) | TEST-118 (HDS:3720) REQ-SAFE-012 | E, ERR | force reg_dma_req (:152-154), force o_apb_pwrite (:162-164); DUT write | no | **fail** (8 checks TB PASS; SB unmatched 5) |
| tb_sys_sand (TT_EN_N=1, SAF_MASK_N=10240) | SYS-C-33 (header identical to san) | same as san | same as san | not named in any TEST row | E, ERR | same as san | no | **fail** (1 check error; SB unmatched 4) |
| tb_sys_smoke | "SMOKE" (:10) | Bring-up and one Classic frame (case title; the file has no header comment) | none in a header | No TEST row | E | none | no | pass, 22 |
| tb_sys_srst | SYS-C-20 (:8) | Flags cleared by the software reset | C1-C4 (:10-13); "Not checked" (:14-16) | TEST-097 (HDS:3699) | E, ERR | none | no | pass, 11 |
| tb_sys_susp | "SUSP" (:50, :85) | Suspend transmission after an error-passive transmitter. Header: "Review probe (2026-11-30), not part of the retained regression" (:8) | A, B (:11-14) | No TEST row | E, ERR | DUT write (1 line) | no | pass, 8 |
| tb_sys_tout | REQ-TS-003 (:8); cases "SYS-C-tout" | Timeout counter | No C-list | TEST-093 (HDS:3695) | E, ERR, RX | none | no | pass, 40 |
| tb_sys_ts | SYS-C-17 (:8) | Timestamp counter, Rx and Tx stamp, wrap | No C-list | TEST-091 (HDS:3693) | E, ERR | DUT write (1 line) | no | pass, 22 |
| tb_sys_tsx (TS_EXT_N=1) | SYS-C-17 second part (:8) | External timestamp vector | No C-list | TEST-092 (HDS:3694) | E, ERR | ts_ext driven | no | pass, 15 |
| tb_sys_tsx16 (TS_EXT_N=1, TS_W_N=16) | wrapper (:1-3) | 16-bit counter | | TEST-092 | E, ERR | | no | pass, 16 |
| tb_sys_tt (TT_EN_N=1) | SYS-C-21, SYS-C-22 (:8, case :196) | Time-triggered start-up and schedule; soft reset of the time master | No C-list | TEST-106, TEST-107 (HDS:3708-3709) | E, ERR | none | no | **fail** (21 checks TB PASS; SB unmatched 27) |
| tb_sys_ttb (TT_EN_N=1) | SYS-C-28 (:8) | Backup time master | Phases A, B (:13-15) | TEST-114 (HDS:3716) REQ-TT-003 | E, ERR | none | no | **fail** (9; SB unmatched 13) |
| tb_sys_ttg (TT_EN_N=1) | SYS-C-24 (:8) | Event-synchronised mode and gap | Phases A, B/C (:12-13) | TEST-109, TEST-111 (HDS:3711, 3708) | E, ERR | tt_evt pin | no | **fail** (16; SB unmatched 15) |
| tb_sys_ttm (TT_EN_N=1) | SYS-C-27 (:8) | Gap ended by the time mark `tmg` | No C-list | TEST-113 (HDS:3715) | E, ERR | none | no | **fail** (3; SB unmatched 8) |
| tb_sys_ttn (TT_EN_N=1) | SYS-C-26 (:8) | Gap commands nig and fgp | Phases 1, 2 (:10-12) | TEST-112 (HDS:3714) | E, ERR | none | no | **fail** (9; SB unmatched 13) |
| tb_sys_ttr (TT_EN_N=1) | SYS-C-25 (:8) | Rx triggers and miss flags | Expected miss and new-data bits (:17-19) | TEST-110 (HDS:3712) | E, ERR | none | no | **fail** (8; SB unmatched 12) |
| tb_sys_ttw (TT_EN_N=1) | SYS-C-23 (:8) | Arbitrating and merged windows | Expected order 0x104, 0x102, 0x105, 0x103 (:13-17) | TEST-108 (HDS:3710) | E, ERR | none | no | **fail** (6; SB unmatched 7) |
| tb_sys_ttx0 (TT_EN_N=1) | SYS-C-28 (header identical to ttb) | same as ttb | same as ttb | not named in any TEST row | E, ERR | none | no | **fail** (1 check error; SB unmatched 12; BUSMON fail=2) |
| tb_sys_trgp (TT_EN_N=1, SAF_MASK_N=2560) | SYS-C-31 (:8) | Trigger cache parity SM-13 | Phases A, B (:11-13) | TEST-117 (HDS:3719) REQ-SAFE-008 | E, ERR | DUT write (1 line) | no | **fail** (7; SB unmatched 10) |
| tb_sys_txcd (SAF_MASK_N=2304, no TT) | SYS-C-32 (:5) | Tx key cache parity with N1 holding the bus (:6-10) | txc_par set; buffer 0 never sent; buffer 1 sent after the frames of N1 and buffer 2; clean run has no flag (:8-10) | not named in any TEST row | E, ERR | DUT write (1 line) | no | **fail** (2 check errors; BUSMON fail=1) |
| tb_sys_txcp (TT_EN_N=1, SAF_MASK_N=2304) | SYS-C-32 (:5) | Tx key cache parity in TT configuration mode | Header :8-10 | TEST-117 (HDS:3719) | E, ERR | DUT write (2 lines) | no | pass, 7 |

#### 7.1.3 The four builds dmad, txcd, ttx0 and sand

**Is the "stale development draft" note in the repository?** No.

- No file in the IP tree outside `verification/sim` names these four tests except `verification/env/system_tests.txt` (lines 45, 49, 61, 63) and `research/tbd076_pre_fix/regression_compare_20261203.md` (lines 10, 15, 24, 25, 69-118, 269-282).
- A grep for "stale", "draft" and "canonical" in the *.md files finds no statement about these four tests.

**Do the 2026-12-01 records name them?**

- The paragraph "Regression record of 2026-12-01" (HDS:3968) lists 51 builds by name or mask:
  - The TT group is tt, ttb, ttg, ttm, ttn, ttr, ttw, san 10240, trgp 2560, txcp 2304.
  - The safety group includes 3072 and 2304 by mask only, where 2304 is named as txcp.
- The paragraph does **not** name dmad, txcd, ttx0 or sand. Counting its items gives exactly 51 builds with one build per mask. The 11 builds of system_tests.txt that are missing from it are:
  - dcls HELD and dcls_sync HELD;
  - dmad, txcd, ttx0, sand;
  - esi, delerr, fderr, susp, saf (default).
- No TEST row names any of the four (section 7.1.2, Reqs column).

**What the HDS says about them.** HDS:3970 lists them as the 4 builds that fail on checks of the test itself. It then says: "These four passed in the record of 2026-12-01; the difference between the two runs is the environment of DEC-172 … so the cause is not yet known." That contradicted HDS:3968, which does not name them. HDS 15.5.6 was corrected on 2026-12-04: it now states that no earlier passing run of the four is recorded.

**Do any documents call them canonical?**

- No document calls them canonical.
- They are in `system_tests.txt`. `make system-all` runs every line of that file (Makefile:62-63).
- `run_all_system_clean.ps1` runs every `tb_sys_*.sv` file (run_all_system_clean.ps1:6).

**Differences against the sibling files** (`diff`):

| Draft | Sibling | Differences |
|---|---|---|
| tb_sys_dmad.sv | tb_sys_dma.sv | (1) Identical header, including SYS-C-30. (2) Waits after INIT are shorter: `#10000` instead of `#60000` at dmad:33, which is dma:35 "bus integration after INIT". (3) An extra debug `$display` of RXF0_STS, dma_cfg and internal `n2.dut.w_cfd_rxf0_sts_fill` / `u_dma.i_level` (dmad:38). (4) The `n_rx0_pop` of the served element and the `#2000` before the watchdog enable are missing, as is a later `#60000` (dma:52-54, :59). The comment is changed to "enable the watchdog …, then pop the element and send two frames". |
| tb_sys_sand.sv | tb_sys_san.sv | (1) Identical header (SYS-C-33). (2) An extra debug `always` block that prints `DBG …` on `u_tt.reg_sched_idx` after 3.3 ms (sand:91). (3) The wait `while (n0.dut.u_tt.reg_sched_idx !== 0) #1000;` is missing (san:126). |
| tb_sys_ttx0.sv | tb_sys_ttb.sv | (1) Identical header (SYS-C-28). (2) Four extra debug blocks printing `DBG2`..`DBG5` (BSP state, init_can, tx0) (ttx0:84-87). (3) A shorter wait `#(5 * NTU_NS)` instead of `#(300 * NTU_NS)` "all messages of the cycle are done" (ttb:129). |
| tb_sys_txcd.sv | tb_sys_txcp.sv | (1) A **different header and scenario**: no TT build (`SAF_MASK_N=2304` only), N1 holds the bus with four id-0 frames, N0 buffer 2 (0x050) loses arbitration, buffers 0 and 1 wait in the key cache (txcd:5-10). txcp uses `tt_mode 1` with no trigger (txcp:32-33). (2) An extra debug `$display` "DBG … valid … state" (txcd:20). (3) Different checks: txcd counts received ids (4 of 0x000, 1 of 0x050, 1 of 0x101, 0 of 0x100). txcp checks `w_key_bad`, clear and re-set of txc_par, and a clear after the entry is repaired. Same SYS-C-32 id. |

What the evidence shows:

- dmad, sand and ttx0 are copies of their siblings with debug prints added and waits shortened or removed.
- txcd is not a copy of txcp. It is a different scenario (non-TT build) under the same SYS-C-32 id, and it also has a debug print.
- All eight files carry the same timestamp, 2026-12-02 07:37:55-56 +0700, so the dates do not order them.
- `research/tbd076_pre_fix/regression_compare_20261203.md:10, 15, 24, 25` shows the four failing the same way before and after DEC-173.

#### 7.1.4 Reference node tests tb_sys_bfm and tb_sys_bfm5

The header is at `verification/tests/system/tb_sys_bfm.sv:2-37`.

- **Purpose.** Check the DUT against an independent ISO 11898-1:2024 reference node (`can_bfm`), with the passive monitor always on (:4-5).
- **Requirements in the header.** ISO 6.6.10-6.6.13, 6.6.17, 6.6.21 (F-16) and 7.3 (:7-8).
- **Configuration.**
  - Three DUT nodes with fdoe and brse, nominal 500 kbit/s, data `DATA_MBIT`.
  - The reference node is on port 4.
  - Bus delays are 0. Node clocks are +0.3 %, 0 and -0.3 % (:9-10).

Cases and their checks (:12-31):

| Case | Content | Checks |
|---|---|---|
| B1 | Reference to DUT: 40 random frames (Classic and FD, base and extended, remote, every DLC, BRS 0 and 1) | Every DUT stores each frame (id, XTD, RTR, FDF, BRS, DLC, data); the reference node reports success; the monitor decodes each frame |
| B2 | DUT node 0 to the reference receiver: 40 random frames | Fields decoded by the reference node equal the request; N1 and N2 store each frame |
| B3 | Arbitration, 10 rounds, while N1 occupies the bus | Lower identifier is the next frame on the wire; both frames complete; every receiver stores both in order. The join path is counted (:99-105) and `chk(n_join0 > j0)` is checked (:226) |
| B8 | SOF in the third intermission bit (`early_sof`); runs after B3 | Node 0 takes it as SOF and wins with the lower identifier (ISO 6.6.8) |
| B4 | Inverted data bit (CRC or stuff error) by the reference node | No Rx element; REC incremented; error flag of at least 6 nominal bits; not excused |
| B5 | Stuff error in the FD data phase | The DUTs flag at the nominal rate after the sample point (F-16, checked by the monitor); no Rx element |
| B6 | Dominant CRC delimiter (form error) | No Rx element; error frame |
| B7 | Missing ACK: N1 and N2 in bus monitoring, reference node silent | ACK error; TEC +8 per attempt; then the reference node acknowledges and the frame completes |

Other properties:

- **Monitor allowances.** B4, B5 and B6 declare `bus.mon.allow` (tb_sys_bfm.sv:283-343).
- **Oracle.** can_bfm, can_bus_monitor and test-written expected values (:32).
- **Plusarg.** `+FROM_CASE=n` (:137).
- **Waveform.** Not captured (:36).
- **Variant.** `tb_sys_bfm5.sv:1-9` runs at `DATA_MBIT 5` with bus delays 0, because the reference node has no TDC.
- **TEST row.** TEST-128 (HDS:3730), REQ-FUNC-022 and REQ-FUNC-001.

#### 7.1.5 Constrained-random test tb_sys_rand_big

- **Purpose.** Large constrained-random system test `t_sys_rand_big` (tb_sys_rand_big.sv:8-16).
- **Scenarios.** Chosen by `sc = rnd()%10` (:279-283):
  - single (40 %)
  - contend (20 %)
  - burst (20 %)
  - fault (20 %): force dominant, force recessive or flip in the arbitration or control field.
- **Options.** Random `my_opts = 0xC0 | (25 % chance of 0x100 = niso)` (:266). Equal clocks (:5-7).
- **Plusargs.**
  - `+SEED=n`: rs = 0x2545F491 ^ (seed*0x9E3779B1). Default seed 1.
  - `+ITER=n`: default 40.
  - `+STOPERR`.
  - `+DUMPFROM=<ns>` and `+DUMPLEN=<ns>`: write `rand_big_window.vcd`, only in a build with `RB_TRACE` (:261-265, :297-310).
- **Prints.**
  - A per-iteration line, `ITER ...`.
  - `scenarios: single .. contend .. burst .. fault ..`.
  - `TB PASS/FAIL` (:285-290).
- **Seeds used by the coverage flow.** 1..8 with `--iter 120` by default (run_sys_coverage.py:91-93, 102, 110-115).
- **Retained results.** None: no `tb_sys_rand_big_*` folder exists in `verification/sim`. The fderr header mentions a failure found by "seed 5, iteration 85" (tb_sys_fderr.sv:7).

### 7.2 Unit tests

#### 7.2.1 Regression rows

`verification/env/run_regression.py` reports 51 rows: 7 model and elaboration checks plus the 44 rows of the `TESTS` table (:86-177).

The 7 checks run first (:184-203):

1. `frame_model_selftest`: can_frame_model.py selftest.
2. `osc_tolerance_selftest`.
3. `bit_timing_model_selftest`.
4. `frame_model_vectors`.
5. `frame_model_randvectors` (600 300 24 1).
6. `frame_model_isovectors`.
7. `param_elab`: `tools/dead_reg_check.py`, "yosys-slang elaboration of 35 parameter configurations"; passes on `RESULT: 0 findings`.

Pass rule per test: `check_pass(pattern)` needs the pattern and no "FAIL" anywhere in the output (:72-73). `check_offset(v)` needs every "sample N clocks" to equal v (:76-80). Sources are `-f filelist.f` (:64-65) plus the named files. Plusargs are listed where used.

| # | name | top | parameters (-G) | plusargs | description (line) |
|---|---|---|---|---|---|
| 1 | btl_sample_m1 | tb_btl_edge | NBRP=0 | – | BTL constant sample point, m=1 (F1); check_offset(13) (:88) |
| 2 | btl_sample_m2 | tb_btl_edge | NBRP=1 | – | m=2; check_offset(26) (:90) |
| 3 | btl_sample_641 | tb_btl_edge | NBRP=0 NPROP=383 NPHS1=127 NPHS2=127 | – | 641-tq nominal bit (F6); check_offset(513) (:92) |
| 4-7 | btl_efbi_m0/m1/m3/m7 | tb_btl_efbi | NBRP=0/1/3/7 | – | Edge filter counts nominal tq, m=1/2/4/8 (REQ-BTL-004, TBD-031) (:94-101) |
| 8 | btl_osc_n1p | tb_btl_osc | NBRP=0 NPROP=7 NPHS1=3 NPHS2=3 NSJW=0 DEV_PPM=5220 | – | n1 at 0.9 x limit df 0.0029, transmitter slower (TBD-030) (:102) |
| 9 | btl_osc_n1m | tb_btl_osc | same, DEV_PPM=-5220 | – | transmitter faster (:104) |
| 10 | btl_osc_n2p | tb_btl_osc | NBRP=1 NPROP=6 NPHS1=4 NPHS2=4 NSJW=1 DEV_PPM=10080 | – | n2 0.9 x df 0.0056 slower (:106) |
| 11 | btl_osc_n2m | tb_btl_osc | same, -10080 | – | faster (:108) |
| 12 | btl_osc_n3p | tb_btl_osc | NBRP=0 NPROP=3 NPHS1=7 NPHS2=6 NSJW=3 DEV_PPM=18000 | – | n3 0.9 x df 0.0100 slower (:110) |
| 13 | btl_osc_n3m | tb_btl_osc | same, -18000 | – | faster (:112) |
| 14 | btl_osc_n1_out_p | tb_btl_osc | n1 set, DEV_PPM=23200 WANT_ERR=1 | – | 4 x limit gives wrong samples (:114) |
| 15 | btl_osc_n1_out_m | tb_btl_osc | n1 set, -23200 WANT_ERR=1 | – | same (:116) |
| 16 | btl_oscfd_f1p | tb_btl_oscfd | NBRP=0 NPROP=7 NPHS1=7 NPHS2=7 NSJW=3 DBRP=0 DPROP=2 DPHS1=2 DPHS2=1 DSJW=1 DEV_PPM=8100 | – | FD with BRS f1 0.9 x df 0.0045 slower (:118) |
| 17 | btl_oscfd_f1m | tb_btl_oscfd | same, -8100 | – | faster (:120) |
| 18 | btl_oscfd_f2p | tb_btl_oscfd | NBRP=1 NPROP=6 NPHS1=4 NPHS2=4 NSJW=1 DBRP=0 DPROP=3 DPHS1=3 DPHS2=2 DSJW=2 DEV_PPM=10080 | – | f2 0.9 x df 0.0056 slower (:122) |
| 19 | btl_oscfd_f2m | tb_btl_oscfd | same, -10080 | – | faster (:124) |
| 20 | btl_oscfd_f3p | tb_btl_oscfd | NBRP=1 NPROP=11 NPHS1=7 NPHS2=6 NSJW=6 DBRP=1 DPROP=2 DPHS1=2 DPHS2=1 DSJW=1 DEV_PPM=7380 | – | f3 0.9 x df 0.0041 slower (:126) |
| 21 | btl_oscfd_f3m | tb_btl_oscfd | same, -7380 | – | faster (:128) |
| 22 | btl_oscfd_f1_out | tb_btl_oscfd | f1 set, DEV_PPM=54000 WANT_ERR=1 | – | 6 x limit gives wrong samples (:130) |
| 23 | btl_range | tb_btl_range | – | – | configuration ranges (F6) (:132) |
| 24 | stuf_fixed_form | tb_stuf_fixed_form | – (sources m_canfd_stuf.sv only) | – | fixed stuff violation is a form error (F3) (:134) |
| 25 | tdc_m1 | tb_tdc_unit | M=1 | – | TDC in tq.min (F5) (:136) |
| 26 | tdc_m2 | tb_tdc_unit | M=2 | – | (:138) |
| 27 | tdc_m2_d11 | tb_tdc_unit | M=2 DELAY=11 TDCO=4 | – | odd delay (:140) |
| 28 | bsp_ack_tolerance | tb_bsp_ack_tolerance | – | – | ISO FD ACK tolerances (F4) (:142) |
| 29 | irq_event_map | tb_irq_event_map | – | – | TT summary bits 26/25 and BUS event input (DEC-110) (:144) |
| 30 | init_pnf | tb_init_pnf | – | – | SAFE bus-off INIT and CDC PNF done pulse (DEC-110) (:146) |
| 31 | pwr_eml_dec112 | tb_pwr_eml_dec112 | – | – | PWR clock-stop INIT request, wake done; EML restart (DEC-112) (:148) |
| 32 | tt_cmd_done | tb_tt_cmd_done | – | – | one done pulse per command edge (DEC-112) (:150) |
| 33 | tt_extsync | tb_tt_extsync | EXT=1 | – | ECS and SGT done pulse, global time preset; pattern `TB PASS EXT=1` (:152) |
| 34 | tt_extsync_off | tb_tt_extsync | EXT=0 | – | without PARA_CANFD_TT_EXTSYNC_EN no effect (:154) |
| 35 | wprot_init_hold | tb_wprot_init_hold | – | – | INIT kept while the clock stop request is held (DEC-112) (:156) |
| 36 | cdc_cmd_stop | tb_cdc_cmd_stop | – | – | command levels, done word, clock stop handshake (DEC-112) (:158) |
| 37 | wake_faddr | tb_wake_faddr | – | – | WAKE detector, fault address select, EML bus-off pulse (DEC-113) (:160) |
| 38 | bsp_events_arb | tb_bsp_events_act | DATA_PH=0 | – | activity code and arbitration-phase error pulses (DEC-113) (:163) |
| 39 | bsp_events_dat | tb_bsp_events_act | DATA_PH=1 | – | data-phase error pulses (:165) |
| 40 | rxh_nd_pair | tb_rxh_nd_pair | – | – | Rx buffer new-data hardware load pair (DEC-113) (:167) |
| 41 | bsp_iso_rx | tb_bsp_iso_rx | – | +VECTORS=sim/iso_vectors.txt | ISO 11898-1 review probes (RRS, CRC error flag, FDF arbitration, bit error, suspend) (:169) |
| 42 | bsp_rand | tb_bsp_rand | – | +VECTORS=sim/rand_vectors.txt | combined constrained-random campaign of 924 cases (:171) |
| 43 | bsp_frame_tx | tb_bsp_frame_cosim | MODE=0 | +VECTORS=sim/vectors.txt | BSP transmit wire bits against the frame model; pattern `PASS MODE=0: \d+ frames` (:173) |
| 44 | bsp_frame_rx | tb_bsp_frame_cosim | MODE=1 | +VECTORS=sim/vectors.txt | BSP receive, ACK and content against the model (:175) |

#### 7.2.2 Unit testbench files

| File | Purpose (header) |
|---|---|
| tb_bsp_ack_tolerance.sv | Frame-level probe of the ISO FD ACK tolerances (6.6.11.5, 6.6.11.6) in m_canfd_bsp; the TB plays the bus with an ACK pattern (:2-4) |
| tb_bsp_events_act.sv | DEC-113: activity code o_sts_act and the error pulses o_evt_err_arb/dat; ACK-error frame and a frame start of another node (:2-5) |
| tb_bsp_frame_cosim.sv | Co-simulation of m_canfd_bsp with can_frame_model.py: MODE 0 transmit, MODE 1 receive (:2-6) |
| tb_bsp_iso_rx.sv | Frame-level ISO probes (rx_ok with recessive RRS, rx_crc flag position or passive flag, fdf arbitration loss, dombit bit error, …) (:2-9) |
| tb_bsp_rand.sv | Constrained-random campaign: R (rx with one corrupted bit), T (tx against ACK patterns or a forced bit), S (stress, drive invariants of ISO 6.6.19) (:2-9) |
| tb_btl_edge.sv | Sample point a constant number of clocks after each synchronized edge. No self-check: the verdict comes only from check_offset() (:2-9) |
| tb_btl_efbi.sv | REQ-BTL-004: the edge filter qualifies an edge after 2 nominal tq (measured in quanta) (:2-6) |
| tb_btl_osc.sv | TBD-030 oscillator tolerance sweep, ISO 7.3.6 formulas (3) and (4) (:2-5) |
| tb_btl_oscfd.sv | TBD-030 FD part with bit rate switch, formulas (3) to (7) (:2-7) |
| tb_btl_range.sv | F6 probe: CSR field maxima usable; cfg_fix for clamped or illegal tuples (:2-4) |
| tb_cdc_cmd_stop.sv | DEC-112 CDC: levels, done word pulses, clock stop request and ack, INIT request pulse (:2-3) |
| tb_init_pnf.sv | DEC-110: SAFE INIT from bus-off or stop; CDC PNF done pulse (:2-4) |
| tb_irq_event_map.sv | m_canfd_irq TT summary bits 26/25 and the BUS-domain event input (:2-3) |
| tb_pwr_eml_dec112.sv | DEC-112 PWR INIT request and wake done; EML restart on INIT fall (:2-4) |
| tb_rxh_nd_pair.sv | DEC-113 RXH new-data hardware load pair (:2-4) |
| tb_stuf_fixed_form.sv | Fixed stuff violation only on o_rx_fixed_err; sixth equal bit only on o_rx_stuff_err (:2-3) |
| tb_tdc_unit.sv | TDC unit (ISO 7.3.2, 7.3.4): tdcv = DELAY, SSP = DELAY+TDCO; flipped echo detected (:2-6) |
| tb_tt_cmd_done.sv | DEC-112 TT: one done pulse per rising command edge (:2-3) |
| tb_tt_extsync.sv | ECS/SGT one done pulse per command; no effect without EXTSYNC (:3-9) |
| tb_wake_faddr.sv | DEC-113/138 WAKE detector, fault address priority, EML bus-off pulse (:2-4) |
| tb_wprot_init_hold.sv | DEC-112 WPROT: INIT not clearable while the clock stop hold is high (:2-3) |

There are 21 unit testbench files. tb_bsp_frame_cosim, tb_btl_* and others are reused with several parameter sets.

### 7.3 Oracle qualification

#### 7.3.1 tb_busmon_qual.sv (no DUT)

Bench: `verification/tests/env_qual/tb_busmon_qual.sv`.

**Set-up.**

- Four `can_bfm` instances on `can_bus` (:23-29):
  - a: DEV 0
  - b: DEV 0.0003
  - c: DEV 0.02, used only by clkdev
  - e: DEV 0, used only by dlate and dok
- Seed `$urandom(32'h5EED)` (:80).
- The monitor gets `cfg_clock(0.0003)` and `cfg_node(0, 0xC0, mbit)` (:83-84).
- Negative scenarios rename the fail tag to `QUALNEG [BUSMON]` (:85), so their findings do not print "TB FAIL".

| Scenario | Stimulus | Pass condition (what it proves) |
|---|---|---|
| clean | A sends 60 random Classic and FD frames at 2 Mbit/s (every 7th frame all-0 or all-1) | Frames decoded by B and by the monitor equal the frames sent; n_valid = 60; n_fail = 0; n_brs > 0; edges checked ≥ 1000 (:97-116). Positive check of the monitor and the BFM |
| clean5 | same at 5 Mbit/s | same |
| arb | A (id 0x100+k) and B (0x0F0+k) start together, 12 rounds | Both succeed; A lost ≥ 12 times; n_fail = 0; n_valid = 24 (:117-134) |
| noack | B does not acknowledge; A max 3 tries | A not successful; monitor ack_errors ≥ 3 and error_frames ≥ 3; n_fail = 0 (legal ACK error) (:135-142) |
| flip | A inverts one wire bit per frame, 12 frames | Each frame raises n_fail (:143-155). Negative |
| clkdev | C at 2 % slow, 12 frames of zeros | n_fail > 0 (:156-163). Negative |
| rate | A at 5 Mbit/s while the monitor expects 2 | n_fail > 0 (:164-170). Negative |
| dlate | E with `fault_flag_data_rate=1` and `force_bit_error_at=40` | n_fail_flag > 0 and n_fail ≥ 2 (:171-181). Proves the F-16 flag-length check |
| dok | same bit error, nominal flag | n_fail_flag = 0, n_ef > 0, n_fail = 1 exactly (:182-193). Control of dlate |

#### 7.3.2 tb_iso_pkg_qual.sv

`verification/tests/env_qual/tb_iso_pkg_qual.sv:2-10`. For every row of `can_frame_model.py vectors`:

- **E1:** the SV encoder gives the model's wire bits, with and without ACK.
- **D1:** the decoder reads the acknowledged bits back with equal fields, CRC accepted, frame complete and no violation.
- **D2:** a missing ACK is reported as V_ACK.
- **D3:** every single-bit flip from the bit after SOF to the ACK delimiter is a violation. A flip in EOF bits 1-6 is a form error; a flip in EOF bit 7 is an overload and the frame stays valid.

The bench prints "QUAL PASS" or "QUAL FAIL".

#### 7.3.3 Runner `verification/env/run_busmon_qual.py`

**Steps** (:118-123):

| Step | What it runs |
|---|---|
| `iso_pkg` | Builds tb_iso_pkg_qual. Vectors from `can_frame_model.py vectors` for seeds 1-4, concatenated (:37-45). Pass pattern `QUAL PASS: \d+ rows` and no "FAIL" (:31) |
| `iso_pkg_mutants` | 10 mutants of can_iso_pkg.sv in a scratch copy `busmon_pkgsrc_<name>_<stamp>` (:49-60, 63-82). A mutant is killed when the qualification fails |
| `monitor` | One build, one run per scenario (:85-115). Pass = `QUAL PASS <scen>` and no QUAL FAIL or TB FAIL |

- **Mutants:** crc17_init0, crc21_poly, sbc_parity, fd_trailing_dyn, fsb_polarity, dec_stuff_check, dec_fsb_check, dec_crc_excl_stuff, dec_two_bit_ack, dec_eof_len.
- **Default selection:** without arguments it runs every step except `*_mutants` (:126).
- **Environment variables:** `PKGMUT` and `SCEN` select a subset.
- **Evidence folders:** `verification/sim/busmon_qual_<step>_<stamp>/` (:4).

#### 7.3.4 Latest results (2026-12-03)

**iso_pkg.**

- `busmon_qual_iso_pkg_20261203T145145_819061Z/run.log`: "QUAL SUMMARY: rows 384, flips 77754 detected 77754 (stuff 8556 form 22653 crc 42287 sbc 914 ack 384)" and "QUAL PASS: 384 rows".
- The earlier run `…T104437_332724Z` gives the same result.

**monitor.**

- `busmon_qual_monitor_20261203T144948_937874Z/command.json`: all 9 scenarios true.

| Scenario | BUSMON SUMMARY (run_<scen>.log) |
|---|---|
| clean | frames=60 valid=60 fd=31 brs=12 checked=4017 fail=0 |
| clean5 | frames=60 valid=60 fd=31 brs=12 checked=4017 fail=0 |
| arb | frames=24 valid=24 checked=1471 fail=0; BFM arb_lost=12 |
| noack | ack_errors=3 error_frames=3 fail=0 |
| flip | error_frames=12 fail=16 |
| clkdev | fail=983 (max_phase_nom=990.5ns) |
| rate | fail=48 (max_phase_data=212.2ns) |
| dlate | fail=2 |
| dok | fail=1 |

The earlier monitor runs `…T114135_812542Z` (clkdev fail=987) and `…T121807_065291Z` (clkdev 983) are also all pass.

**Package mutants.**

- Folders `busmon_qual_pkgmut_<name>_20261203T1045*`: each of the 10 mutants has a run with QUAL FAIL lines, so each is killed. Number of QUAL FAIL lines per mutant:

| Mutant | QUAL FAIL lines |
|---|---|
| crc17_init0 | 1937 |
| crc21_poly | 1500 |
| sbc_parity | 357 |
| fd_trailing_dyn | 21 |
| fsb_polarity | 545 |
| dec_stuff_check | 1258 |
| dec_fsb_check | 1975 |
| dec_crc_excl_stuff | 2598 |
| dec_two_bit_ack | 273 |
| dec_eof_len | 769 |

- Six mutants also have a second folder with the same stamp ±2 ms and no run.log.
- The aggregated log `verification/sim/busmon_pkgmut_rest.log:211-212` reads "PKG MUTANTS: 4 killed of 10" followed by "BUSMON QUAL: PASS {'iso_pkg_mutants': True}". With the current code (:81-82) that combination is impossible, so that log came from a partial run (`PKGMUT` subset of 4) under a different script version. This is unknown.
- HDS:3854 reports "10 of 10 killed".

### 7.4 Tx handler pipeline, tools and models

#### 7.4.1 Tx handler pipeline

| Asset | Content |
|---|---|
| `verification/tests/txh_pipeline/tb_txh_pipeline.sv` (400 lines) | "Approved HDS 10.12.12: port-driven TXH arbitration, flush and RAM/CDC integration"; 17 cases. A checker qualification substitutes a known-bad observation once per case, "not a claim of RTL mutation coverage" (:2-4, :229-230) |
| `tb_txh_functions.sv` (255 lines) | Template comparing the delivered FIFO-head and tree-selection functions with the frozen baseline functions |
| `m_canfd_txh_before_merge_b13f5a8.sv` (1464 lines) | Frozen baseline Tx handler, "before the merge of the VLSIT_BK timing change (commit b13f5a8, with SM-12)" (run_txh_functions.py:10) |
| `verification/env/run_txh_pipeline.py` | iverilog/vvp build of tb_txh_pipeline. `--baseline` uses the frozen RTL; `--mode 0/1/2` sets PIPE; `--negative` expects 17 detected cases. Receipt with hashes; "No coverage collection" (:1-36) |
| `verification/env/run_txh_functions.py` | Splices the RTL functions into the template and compares them with the baseline: "all 294144 simulated comparisons match … Not formal equivalence" (:1-31) |
| `verification/env/check_txh_pipeline.py` | Audits the VCDs of `txh_pipe_{before,after}_{0,1,2}`, compares mode-0 cycle samples before and after, and runs a 21-build slang matrix (buffers 1/2/3/7/16/31/32 × stages 0/1/2). It writes `review/reference/txh_pipeline_20261128/waveform_lint_results.json` (:1-86) |

Results present in `verification/sim`:

| Run | Result |
|---|---|
| txh_pipe_after_0 / after_1 / after_2_20261203T0031* | "TB PASS: 186 checks, 0 errors PIPE=0/1/2" |
| txh_pipe_NEGATIVE_2 | run_exit 1 with `negative_cases_detected` [1..17] |
| txh_functions_final_20261203T003812_658028Z | "HEAD PASS: 262144 …", "TREE PASS: 32000 …", "TB PASS: 294144 function comparisons, 0 mismatches" |
| txh_functions_MUTANT_no_key_bad_… | "TREE FAIL vector=31 old=25 new=20" (mutant detected) |

Gaps:

- No `txh_pipe_before_*` run exists, so `check_txh_pipeline.py` would fail its assert (:132).
- The folders `review/` and `lint/txh_pipeline_matrix` do not exist in the IP root.

#### 7.4.2 `verification/env/tools/*` (one line each, from the docstrings)

| Tool | Purpose |
|---|---|
| cdc_bundle_scan.py | Lists BUS producers that feed CAN modules and the reverse: candidate CDC bundle content (read-only) |
| cdc_bundle_table.py | Writes research/top_cdc_bundle_proposal_2026-11-11.md: bit tables of the CDC bundles |
| cdc_direct.py | Lists connections of m_canfd_top between CAN-only and BUS-only instances without a synchronizer (DEC-171) |
| check_top_equiv.py | Proves two versions of m_canfd_top.sv make the same connections |
| dcls_cdc_check.py | Checks that the duplicated lockstep logic holds no synchronizer (SM-15, DEC-169) |
| dead_reg_check.py | Finds registers never loaded in a parameter configuration (DC ELAB-395/97 risk) |
| make_cdc_overrides.py | Writes top_conn_cdc.txt and top_cdc_localparams.txt (DEC-111) |
| make_dcls.py | Generates rtl/m_canfd_dcls.sv and the instance text (SM-15) |
| make_hw_overrides.py | Writes top_conn_hw.txt (DEC-112) |
| make_irq_overrides.py | Writes top_conn_irq.txt (DEC-109) |
| make_misc_overrides.py | Writes top_conn_misc2.txt (DEC-112) |
| make_regpar_map.py | Writes rtl/m_canfd_regpar_map.svh for SM-03 |
| make_sys_tb_diagram.py | Writes spec/figures/sys_tb_block_diagram.drawio |
| propose_connections.py | Proposes connections for undriven child inputs (read-only) |
| rework_top.py | Reworks m_canfd_top.sv to rule v2 without changing a connection |
| saf_area_stat.py | Yosys+slang area estimate of the safety mechanisms per configuration |
| saf_param_check.py | Checks that each safety parameter adds or removes hardware (slang AST) |
| workbook_cdc_fields.py | DEC-110: adds the CDC command fields to the CSR workbook |

The `top_*.txt` files are connection or override data written by those tools: top_cdc_localparams, top_conn_cdc, top_conn_csr_const, top_conn_events, top_conn_hw, top_conn_init, top_conn_irq, top_conn_misc, top_conn_misc2, top_conn_reset, top_instances, top_tierA_connections.

Other env scripts:

| Script | Purpose |
|---|---|
| elaborate.py | slang outside the MSYS2 path |
| pack_sim_build.py | Lossless archive of build intermediates |
| probe_make_shell.py, probe_toolchain.py | AI-authored diagnostics |
| run_all_system_clean.ps1 | Runs every `tb_sys_*.sv` and removes its intermediates |
| system/build_sys.sh | Wrapper of run_system.py |

#### 7.4.3 `verification/models/*.py`

Users were found by grep in env/, tests/ and the Makefile.

| Model | What it models (docstring) | Used by |
|---|---|---|
| can_frame_model.py | Independent ISO 11898-1:2024 frame encoder (layout, CRC, dynamic and fixed stuffing, stuff count); vectors, isovectors, randvectors, selftest | run_regression.py (selftest, vectors), unit tb_bsp_frame_cosim / tb_bsp_iso_rx / tb_bsp_rand (vector files), run_bsp_coverage.py, run_busmon_qual.py and tb_iso_pkg_qual.sv; named in can_iso_pkg.sv and can_bfm.sv as the qualification reference |
| can_osc_tolerance.py | Oscillator tolerance df (ISO 7.3.6) and a sweep against the bit timing model | run_regression.py selftest; limits used by tb_btl_osc.sv and tb_btl_oscfd.sv |
| can_bit_timing_model.py | Cycle model of m_canfd_btl (synchronizer, prescaler, segments, synchronization, BRS) | run_regression.py selftest; HDS TEST-036 and TEST-103 |
| can_bit_timing_waves.py | WaveJSON WF-029..042 from the model | no test (spec figures) |
| can_rx_model.py | Section 10.11: filters, FIFOs, word budget; 15 checks | no test found |
| can_rx_waves.py | WF-044..046, Rx logic SVG | none |
| can_tx_model.py | Tx scheduler (priority, FIFO/queue, cancel, retry); 17 checks | none |
| can_tx_waves.py | WF-047..049 | none |
| can_tt_model.py | TTCAN at NTU level (REF-010); 22 checks | none |
| can_tt_waves.py | WF-053..058 | none |
| can_dma_model.py | DMA request with re-arm rule (DEC-041); 17 checks | none |
| can_dma_waves.py | WF-059..064 | none |
| can_pn_model.py | Bit-serial wake-up filter and power FSM; 16 checks | none |
| can_pn_waves.py | WF-065..068 | none |
| can_safety_model.py | Option resolution, cfd_saf_rct, FMEDA formula check (assumed inputs) | none (HDS:4234) |
| can_safety_fmeda_xlsx.py | Writes safety/CAN_FD_FMEDA_Worksheet.xlsx (assumptions) | none |
| can_logic_diagrams.py, can_module_diagrams.py | SVG diagrams from the spec | none |

The self-test counts above come from `verification/models/README.md`.

---

## 8. Results

### 8.1 Summary

| Campaign | Date | Builds or rows | Pass | Fail | Not evidenced |
|---|---|---|---|---|---|
| System regression (`system_tests.txt`) | 2026-12-03 | 62 | 44 | 18 | - |
| Reference node tests (bfm, bfm5) | 2026-12-03 | 2 | 2 (4446 checks each) | 0 | - |
| Unit regression (`run_regression.py`) | 2026-12-03 | 51 | 44 with logs | 0 | 7 (no stored log) |
| Package qualification | 2026-12-03 | 384 rows | PASS | - | - |
| Package mutants | 2026-12-03 | 10 | 10 killed | - | - |
| Monitor qualification | 2026-12-03 | 9 scenarios | 9 | 0 | - |
| Tx handler pipeline | 2026-12-03 | 3 modes + negative | PASS | - | - |
| tb_sys_rand_big | - | - | - | - | No retained run |
| Coverage | - | - | - | - | Not measured |

The 18 failing system builds fail identically with the RTL before DEC-173 (CMP), so none of them is caused by the latest fix. 14 fail only on the monitor or the scoreboard, 4 also fail their own checks. None of the 18 has been triaged to a root cause yet; the observations below are what the files show.

### 8.2 Suite totals

Counted from the `status` field of each suite's `verification/sim/<suite>/summary.json`:

| Suite | Builds | Pass | Fail |
|---|---|---|---|
| system_suite_20261203T150007_712419Z | 20 | 11 | 9 (initx, dcls HELD, rvstop, e2e, txcd, tt, ttm, ttw, sand) |
| system_suite_20261203T150007_803883Z | 21 | 17 | 4 (ttb, ttn, ttx0, trgp) |
| system_suite_20261203T150007_886354Z | 21 | 16 | 5 (dcls 4096, dmad, ttg, ttr, san) |
| **Total** | **62** | **44** | **18** |

This matches "44 pass, 18 fail" in HDS:3970 and in research/tbd076_pre_fix/regression_compare_20261203.md.

Per-build rows (from each `summary.json`; fields test, defines, status, checks, run_id, elapsed_s):

**Suite _712419Z** (20 rows):

| test | defines | status | checks | run_id | elapsed_s |
|---|---|---|---|---|---|
| tb_sys_delerr | – | pass | 113 | tb_sys_delerr_20261203T150007_907463Z | 217.391 |
| tb_sys_fd | – | pass | 1171 | tb_sys_fd_20261203T150345_438358Z | 420.594 |
| tb_sys_fdrep | – | pass | 63 | tb_sys_fdrep_20261203T151046_826449Z | 346.906 |
| tb_sys_initx | – | simulation_failed | 12 | tb_sys_initx_20261203T151642_251405Z | 340.328 |
| tb_sys_lbkfd | – | pass | 221 | tb_sys_lbkfd_20261203T152218_061935Z | 315.437 |
| tb_sys_monitor | – | pass | 337 | tb_sys_monitor_20261203T152728_804683Z | 356.891 |
| tb_sys_prot | – | pass | 112 | tb_sys_prot_20261203T153325_754864Z | 354.891 |
| tb_sys_saf | – | pass | 14 | tb_sys_saf_20261203T153920_831195Z | 252.359 |
| tb_sys_susp | – | pass | 8 | tb_sys_susp_20261203T154333_126165Z | 290.454 |
| tb_sys_lock | SAF_LOCK_N=1 | pass | 124 | tb_sys_lock_20261203T154823_338384Z | 378.125 |
| tb_sys_saf_c | SAF_MASK_N=2192 | pass | 14 | tb_sys_saf_c_20261203T155441_869134Z | 189.735 |
| tb_sys_tsx16 | TS_EXT_N=1 TS_W_N=16 | pass | 16 | tb_sys_tsx16_20261203T155751_112656Z | 216.39 |
| tb_sys_dcls | SAF_MASK_N=4096 DCLS_HELD_N=1 | simulation_failed | 177 | tb_sys_dcls_20261203T160127_809318Z | 319.641 |
| tb_sys_rvstop | SAF_MASK_N=4096 | simulation_failed | 18 | tb_sys_rvstop_20261203T160647_566894Z | 189.469 |
| tb_sys_e2e | SAF_MASK_N=128 | simulation_failed | 110 | tb_sys_e2e_20261203T160956_823898Z | 340.562 |
| tb_sys_txcd | SAF_MASK_N=2304 | simulation_failed | None | tb_sys_txcd_20261203T161537_157296Z | 187.125 |
| tb_sys_tt | TT_EN_N=1 | simulation_failed | 21 | tb_sys_tt_20261203T161844_411145Z | 536.641 |
| tb_sys_ttm | TT_EN_N=1 | simulation_failed | 3 | tb_sys_ttm_20261203T162740_946517Z | 248.234 |
| tb_sys_ttw | TT_EN_N=1 | simulation_failed | 6 | tb_sys_ttw_20261203T163149_105517Z | 242.734 |
| tb_sys_sand | TT_EN_N=1 SAF_MASK_N=10240 | simulation_failed | None | tb_sys_sand_20261203T163551_816455Z | 328.391 |

Suite _712419Z: 11 pass, 9 fail.

**Suite _803883Z** (21 rows):

| test | defines | status | checks | run_id | elapsed_s |
|---|---|---|---|---|---|
| tb_sys_arb | – | pass | 360 | tb_sys_arb_20261203T150007_966522Z | 247.609 |
| tb_sys_err | – | pass | 170 | tb_sys_err_20261203T150415_818007Z | 364.313 |
| tb_sys_fd5 | – | pass | 1020 | tb_sys_fd5_20261203T151020_720815Z | 434.015 |
| tb_sys_fifo | – | pass | 1234 | tb_sys_fifo_20261203T151735_113089Z | 603.141 |
| tb_sys_integ | – | pass | 3 | tb_sys_integ_20261203T152737_450717Z | 235.453 |
| tb_sys_lbkfd5 | – | pass | 221 | tb_sys_lbkfd5_20261203T153133_140666Z | 258.938 |
| tb_sys_ovl | – | pass | 188 | tb_sys_ovl_20261203T153551_986318Z | 566.375 |
| tb_sys_pwr | – | pass | 75 | tb_sys_pwr_20261203T154518_239120Z | 322.39 |
| tb_sys_smoke | – | pass | 22 | tb_sys_smoke_20261203T155040_874735Z | 270.204 |
| tb_sys_tout | – | pass | 40 | tb_sys_tout_20261203T155510_778858Z | 294.937 |
| tb_sys_saf_a | SAF_MASK_N=2056 | pass | 14 | tb_sys_saf_a_20261203T160005_996227Z | 251.297 |
| tb_sys_safev | SAF_MASK_N=33 | pass | 24 | tb_sys_safev_20261203T160419_384399Z | 252.375 |
| tb_sys_clkm | SAF_MASK_N=2064 | pass | 5 | tb_sys_clkm_20261203T160829_557460Z | 195.39 |
| tb_sys_dcls_sync | SAF_MASK_N=4096 | pass | 142 | tb_sys_dcls_sync_20261203T161144_725476Z | 185.735 |
| tb_sys_dma | SAF_MASK_N=3072 | pass | 10 | tb_sys_dma_20261203T161450_428752Z | 161.922 |
| tb_sys_fsmc | SAF_MASK_N=2112 | pass | 15 | tb_sys_fsmc_20261203T161732_424177Z | 161.234 |
| tb_sys_rvinj | IRQ_INJ_N=1 | pass | 16 | tb_sys_rvinj_20261203T162013_666694Z | 151.219 |
| tb_sys_ttb | TT_EN_N=1 | simulation_failed | 9 | tb_sys_ttb_20261203T162244_774786Z | 305.218 |
| tb_sys_ttn | TT_EN_N=1 | simulation_failed | 9 | tb_sys_ttn_20261203T162750_016567Z | 305.141 |
| tb_sys_ttx0 | TT_EN_N=1 | simulation_failed | None | tb_sys_ttx0_20261203T163255_131061Z | 288.344 |
| tb_sys_trgp | TT_EN_N=1 SAF_MASK_N=2560 | simulation_failed | 7 | tb_sys_trgp_20261203T163743_448547Z | 369.969 |

Suite _803883Z: 17 pass, 4 fail.

**Suite _886354Z** (21 rows):

| test | defines | status | checks | run_id | elapsed_s |
|---|---|---|---|---|---|
| tb_sys_boff | – | pass | 60 | tb_sys_boff_20261203T150008_044962Z | 596.453 |
| tb_sys_esi | – | pass | 159 | tb_sys_esi_20261203T151004_527172Z | 362.172 |
| tb_sys_fderr | – | pass | 404 | tb_sys_fderr_20261203T151607_309055Z | 390.11 |
| tb_sys_flt | – | pass | 234 | tb_sys_flt_20261203T152236_989168Z | 456.625 |
| tb_sys_irq | – | pass | 126 | tb_sys_irq_20261203T153015_464899Z | 359.593 |
| tb_sys_mode | – | pass | 168 | tb_sys_mode_20261203T153613_736315Z | 452.078 |
| tb_sys_pnwake | – | pass | 60 | tb_sys_pnwake_20261203T154345_358180Z | 311.157 |
| tb_sys_rv | – | pass | 44 | tb_sys_rv_20261203T154856_490081Z | 562.937 |
| tb_sys_srst | – | pass | 11 | tb_sys_srst_20261203T155819_237213Z | 208.844 |
| tb_sys_ts | – | pass | 22 | tb_sys_ts_20261203T160148_363004Z | 273.359 |
| tb_sys_saf_b | SAF_MASK_N=2152 | pass | 14 | tb_sys_saf_b_20261203T160621_571779Z | 184.047 |
| tb_sys_tsx | TS_EXT_N=1 | pass | 15 | tb_sys_tsx_20261203T160925_546882Z | 199.922 |
| tb_sys_dcls | SAF_MASK_N=4096 | simulation_failed | 177 | tb_sys_dcls_20261203T161245_504231Z | 227.891 |
| tb_sys_dcls_sync | SAF_MASK_N=4096 DCLS_HELD_N=1 | pass | 142 | tb_sys_dcls_sync_20261203T161633_799740Z | 192.844 |
| tb_sys_dmad | SAF_MASK_N=3072 | simulation_failed | None | tb_sys_dmad_20261203T161946_973950Z | 168.359 |
| tb_sys_regp | SAF_MASK_N=2052 | pass | 16 | tb_sys_regp_20261203T162234_583480Z | 142.5 |
| tb_sys_rvinj | IRQ_INJ_N=0 | pass | 16 | tb_sys_rvinj_20261203T162457_021704Z | 115.891 |
| tb_sys_ttg | TT_EN_N=1 | simulation_failed | 16 | tb_sys_ttg_20261203T162652_878234Z | 348.218 |
| tb_sys_ttr | TT_EN_N=1 | simulation_failed | 8 | tb_sys_ttr_20261203T163241_144776Z | 289.375 |
| tb_sys_san | TT_EN_N=1 SAF_MASK_N=10240 | simulation_failed | 8 | tb_sys_san_20261203T163730_497521Z | 368.859 |
| tb_sys_txcp | TT_EN_N=1 SAF_MASK_N=2304 | pass | 7 | tb_sys_txcp_20261203T164340_077972Z | 231.344 |

Suite _886354Z: 16 pass, 5 fail.

Final counts: _712419Z 11 pass / 9 fail; _803883Z 17 / 4; _886354Z 16 / 5; **total 44 pass / 18 fail of 62**.

### 8.3 Failing builds: first two FAIL lines and summaries (from `verification/sim/<run_id>/run.log`)

All 18 runs have `run_exit_code` 0 (receipt.json). They fail on the pass rule of run_system.py (section 4.10).

| Build | First two FAIL lines (run.log line) | BUSMON-SB SUMMARY | BUSMON SUMMARY (key fields) | Test verdict line |
|---|---|---|---|---|
| initx | :1079 `TB FAIL [BUSMON] edge dominant-to-recessive at 108265.6 ns has phase error 959.0 ns in the nominal phase (tolerance 87.4 ns, state M_FRAME)`; :1080 `TB FAIL [BUSMON] frame coding: six equal bits at wire bit 25 (frame from SOF at 67191.1 ns)` | frames=1 matched=1 declared=0 unmatched=0 | frames=2 valid=1 error_frames=1 edges=40 checked=36 max_phase_nom=959.0ns excused=0 fail=2 | TB PASS: 12 checks |
| dcls (4096, HELD=1) | :1079 `TB FAIL [BUSMON-SB] frame on the wire (SOF 2681787.5 ns, id 05180000 … dlc 8, not acknowledged) is not a Tx element of any node` (only 1) | frames=11 matched=10 unmatched=1 | frames=11 valid=11 fd=2 brs=2 error_frames=0 fail=0 | TB PASS: 177 |
| dcls (4096) | identical to the HELD build (:1079) | frames=11 matched=10 unmatched=1 | frames=11 valid=11 fail=0 | TB PASS: 177 |
| rvstop | :1079 `TB FAIL [BUSMON] edge dominant-to-recessive at 225362.5 ns has phase error 175.0 ns in the data phase (tolerance 27.3 ns, state M_FRAME)`; :1080 `TB FAIL [BUSMON] frame coding: six equal bits at wire bit 147 (frame from SOF at 127337.5 ns)` | frames=0 matched=0 unmatched=0 | frames=3 valid=0 brs=3 error_frames=2 max_phase_data=175.0ns fail=3 | TB PASS: 18 |
| e2e | :1079 and :1080 `TB FAIL [BUSMON-SB] frame on the wire (SOF 67191.1 ns, id 048c0000 … dlc 8, not acknowledged)…` and `(SOF 982339.8 ns, id 04c00000 …)` | frames=10 matched=7 unmatched=3 | frames=10 valid=10 fd=1 brs=1 fail=0 | TB PASS: 110 |
| txcd | :1090 `TB FAIL [BUSMON] frame coding: six equal bits at wire bit 11 (frame from SOF at 126987.5 ns)`; :1138 `FAIL [SYS-C-32] 0 frames 0x050 of buffer 2, expected 1` (also :1139 `1 frames 0x100 of the buffer with the wrong key, expected 0`) | frames=6 matched=6 unmatched=0 | frames=7 valid=6 error_frames=1 fail=1 | TB FAIL: 7 checks, 2 errors |
| tt | :1079, :1080 `TB FAIL [BUSMON-SB] frame on the wire (SOF 877612.5 ns / 1679762.5 ns, id 00040000 … dlc 1, not acknowledged)` | frames=58 matched=31 unmatched=27 | frames=58 valid=58 fail=0 | TB PASS: 21 |
| ttm | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=15 matched=7 unmatched=8 | frames=15 valid=15 fail=0 | TB PASS: 3 |
| ttw | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=13 matched=6 unmatched=7 | frames=13 valid=13 fail=0 | TB PASS: 6 |
| sand | :1079, :1080 SB lines, id 00040000 dlc 1; test check :1086 `FAIL [SYS-C-33] phase B: N0 san_err 0 after the trigger order was broken, expected 1` | frames=7 matched=3 unmatched=4 | frames=7 valid=7 fail=0 | TB FAIL: 8 checks, 1 errors |
| ttb | :1079, :1080 SB lines, id 00000000 dlc 1 | frames=31 matched=18 unmatched=13 | frames=31 valid=31 fail=0 | TB PASS: 9 |
| ttn | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=24 matched=11 unmatched=13 | frames=24 valid=24 fail=0 | TB PASS: 9 |
| ttx0 | :1101, :1116 SB lines, id 00000000 dlc 1. Also :1340 `TB FAIL [BUSMON] edge dominant-to-recessive at 5705987.5 ns has phase error 725.0 ns …`, :1341 `frame coding: six equal bits at wire bit 13`, :1363 `FAIL [SYS-C-28] phase B: N2 tt state 00001c22 in schedule, no wtr` | frames=28 matched=16 unmatched=12 | frames=29 valid=28 error_frames=1 max_phase_nom=725.0ns fail=2 | TB FAIL: 9 checks, 1 errors |
| trgp | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=14 matched=4 unmatched=10 | frames=14 valid=14 fail=0 | TB PASS: 7 |
| dmad | :1082 `FAIL [SYS-C-30] the request of Rx FIFO 0 rises when a frame is stored`; :1083 `FAIL [SYS-C-30] the request is kept without acknowledge` (also :1084 `dma_wdt 0 after the limit without acknowledge, expected 1`) | frames=2 matched=2 unmatched=0 | frames=2 valid=2 fail=0 | TB FAIL: 10 checks, 4 errors |
| ttg | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=28 matched=13 unmatched=15 | frames=28 valid=28 fail=0 | TB PASS: 16 |
| ttr | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=26 matched=14 unmatched=12 | frames=26 valid=26 fail=0 | TB PASS: 8 |
| san | :1079, :1080 SB lines, id 00040000 dlc 1 | frames=9 matched=4 unmatched=5 | frames=9 valid=9 fail=0 | TB PASS: 8 |

Observations from the files:

- **The unmatched TT frames are probably reference messages.**
  - They have identifier field `00040000`, which is base id 0x001, or `00000000`, which is 0x000 for ttb and ttx0. Both have dlc 1.
  - That matches the TT reference identifiers in the headers: tt 0x001 (tb_sys_tt.sv:10), ttb N0 0x000 and N1 0x001 (tb_sys_ttb.sv:10-11).
  - `sys_env.svh:85-88` says a test with hardware-built frames must call `sb_allow_unmatched`. **No test calls it.** A grep of tests/ and env/ finds only the comment at sys_env.svh:88.
- **The scoreboard runs too early to know the acknowledge.**
  - The scoreboard runs on every change of `bus.mon.rec_n` (sys_env.svh:146).
  - The monitor pushes a record when the CRC field matches, before EOF (can_bus_monitor.sv:227-233). `valid` is set later, in `finish_rec` (:194-200).
  - So the text "not acknowledged" in a scoreboard FAIL line printed during the run reflects the state at CRC time. It is not evidence that the frame was not acknowledged.
  - In every failing TT run BUSMON reports `valid` equal to `frames`.
- **The e2e and dcls tests flip bits on the transmit path.**
  - e2e flips bits on the N0 Tx path: CDC payload at tb_sys_e2e.sv:63 and :105, BSP Tx payload at :127.
  - dcls flips the Tx payload of m_canfd_bsp while it sends (tb_sys_dcls.sv:243).
  - A frame whose data differs from its Tx element cannot match. Whether these flips cause the unmatched frames was not checked; no file states it.

### 8.4 tb_sys_bfm and tb_sys_bfm5 (runs `tb_sys_bfm_20261203T144948_873722Z`, `tb_sys_bfm5_20261203T144948_917687Z`)

| Item | tb_sys_bfm | tb_sys_bfm5 |
|---|---|---|
| Case lines (run.log) | B1 :1078, B2 :1080, B3 :1082 (done :1186), B8 :1187 (done :1215), B4 :1216, B5 :1220, B6 :1224, B7 :1228; every case "0 errors so far" | B1 :1078, B2 :1080, B3 :1082 (done :1189), B8 :1190, B4 :1218, B5 :1222, B6 :1226, B7 :1230; all 0 errors |
| Join line | "B3 join path: node 0 joined 10 times (IDLE 10, INTERM 0) in 10 rounds" | same |
| Verdict | :1230 TB PASS: 4446 checks, 0 errors | :1232 TB PASS: 4446 checks |
| BUSMON-SB | frames=127 matched=127 declared=0 unmatched=0 | frames=128 matched=128 unmatched=0 |
| BUSMON | frames=129 valid=123 fd=66 brs=32 ack_errors=3 error_frames=6 overloads=0 edges=8382 checked=8178 max_phase_nom=134.8ns max_phase_data=13.7ns excused=3 fail=0 | frames=130 valid=123 fd=66 brs=33 ack_errors=4 error_frames=7 edges=8432 checked=8225 max_phase_nom=143.7ns max_phase_data=11.6ns excused=3 fail=0 |
| BFM SUMMARY | tx_ok=54 tx_err=3 arb_lost=9 rx_ok=69 rx_err=0 flags=3 ack_errors=0 overloads=0 | identical |
| receipt | status pass, elapsed_s 603.625 | status pass, elapsed_s 585.438 |

Cases run in the order B1, B2, B3, B8, B4, B5, B6, B7.

### 8.5 Unit regression evidence

**The 44 TESTS rows.** `verification/sim` holds 44 folders `regression_<name>_20261203T17*` (17:38 to 17:58 UTC). Each run.log ends with a pass line:

| Group | Pass line in run.log |
|---|---|
| btl_osc | "0 wrong of 660 samples" (in tolerance) |
| btl_osc *_out | "72 wrong" and "240 wrong of 660 samples (errors expected)" |
| btl_oscfd | "0 wrong of 768" |
| btl_oscfd f1_out | "482 wrong of 768 (errors expected)" |
| btl_efbi | 5 checks each |
| tt_extsync | 9 checks; tt_extsync_off: 7 checks |
| bsp_frame_tx and bsp_frame_rx | "96 frames, 0 failures" |
| bsp_rand | "924 cases, 0 failures" |
| btl_sample | "sample 13 / 26 / 513 clocks …" |

**The 7 non-TESTS rows.** No stored evidence was found:

- run_regression.py prints the summary `REGRESSION …: n of m passed` only to stdout (:210-214), and no file in `verification/sim` contains "REGRESSION".
- `verification/sim/param_elab/` holds 36 log files, all of size 0 bytes (dated 2026-12-04 00:34 local).

The claim "51 of 51" is therefore **verifiable from files for the 44 TESTS rows only**. For the other 7 it is unknown. HDS TEST-105 (HDS:3707) cites an older "unit regression 44 of 44".

---

## 9. Coverage and assertion status

### 9.1 Coverage scripts

**`verification/env/run_sys_coverage.py`** (docstring :2-13)

- Builds `tb_sys_rand_big` once with `VLSIT_COV=1`, which adds `--coverage-line --coverage-toggle` and a `cov.dat` per run (run_system.py:31, 92-93).
- Runs seeds 2..N in parallel from the same executable.
- Optionally builds `--extra` directed tests (with `,DEFINE` syntax, parallelism `VLSIT_COV_JOBS`, default 3).
- Merges with `verilator_coverage --write`, annotates line and toggle, and prints points, covered and % per `m_canfd_*` / `m_vlsit_csr*` file plus a TOTAL (:62-87, 136-142).
- Options: `--seeds` (default 8; 0 skips the random test), `--iter` (default 120), `--extra`.
- Output: `verification/sim/syscov_<stamp>/` with merged.dat, annotate_line/, annotate_toggle/ and uncovered_*.txt.
- A test is stopped after 30 minutes. Each build is deleted, except the logs, receipts and cov.dat (:34-47).

**`verification/env/run_bsp_coverage.py`** (docstring :2-8)

- Line and toggle coverage of m_canfd_bsp, m_canfd_stuf and m_canfd_crc only.
- Uses BSP unit tests: bsp_ack_tolerance, bsp_events_arb/dat, bsp_frame_tx/rx, bsp_iso_rx and bsp_rand, plus coverage-only bsp_rand_dm{8,12,16,20,24,32,48} with `+COVONLY` (:23-35).
- First regenerates `rand_vectors.txt` (env RAND_RX 600, RAND_TX 250, RAND_S 12, RAND_SEED 1) (:86).
- Optional test-name arguments.
- Output: `verification/sim/cov_bsp_<stamp>/`, kept.

**Measured results: none found.**

- No folder `syscov_*` or `cov_bsp_*`, and no `cov*.dat` or `.info`, exists anywhere in the IP tree.
- `find -iname '*cov*'` under the IP returns only the two scripts.
- No coverage percentage of the RTL appears in the HDS.
- **Latest coverage numbers: unknown.**

### 9.2 HDS coverage and assertion section (15.3, HDS:3753-3800)

- HDS:3755 states: "The acceptance criteria below describe future regression results; they are not recorded results. No regression has run for this package."
- **COV list:** COV-001..COV-013.
  - COV-001 is in the SVA-001 row (:3753). The others are at :3762-3767 and :3789-3794.
  - Criteria are "All hit" (COV-013 "Planned").
  - None is implemented: the rtl/ and verification/ trees contain no `covergroup` and no `cover property`.
- **HDS 15.5.5 (HDS:3957):** "Functional coverage … Not done as listed; line and toggle coverage of the RTL is measured separately (run_sys_coverage.py)". HDS:3959: "The coverage goals above are not part of the pass rule."
- **The only coverage-style counters in a test** are the join counters of tb_sys_bfm (:99-105, check :226), reported in TEST-128 (HDS:3730).
- **SVA list:** SVA-001..SVA-030 (HDS:3759-3794). States as written:
  - "Verification backlog / Not run": SVA-005, 008, 009, 025.
  - "Measured in TEST-127 (simulation checks, not a formal assertion)": SVA-030.
  - "Verification / No failure": the rest.
- **SVA in code: none.**
  - `grep 'assert property'` over rtl/ and verification/ gives 0 hits.
  - The IDs SVA-015 and SVA-030 appear only as comments in tb_sys_mode.sv:9 and tb_sys_rvstop.sv:8.
  - HDS 15.5.5 (HDS:3955): assertions in the bus model "Not as SVA"; "X check: Not done" (HDS:3956).
- **Section 19** (HDS:4263 onward) is the requirement-to-verification table (REQ → TEST/SVA/COV). Numbers of requirements checked, exercised or with none: **unknown**. No count is stated, and no test_req_map.csv exists.

### 9.3 Verification plan and traceability files

- `verification/docs/plan/README.md:5`: "No plan file was moved into this directory … This is a documentation gap".
- The directory holds only that README.
- No vplan, no traceability README and no `test_req_map.csv` exist anywhere in the IP tree (searched by file name).

### 9.4 Summary of the coverage position

- **Code coverage: not measured.** The scripts exist and would give line and toggle coverage per RTL file; no output exists.
- **Functional coverage: not implemented.** No covergroup or cover property exists. The only coverage-style counters are the join counters of `tb_sys_bfm`.
- **Assertions: not implemented.** The HDS SVA rows describe intended properties; none is in the code.
- **Requirement coverage: not counted.** HDS section 19 maps requirements to TEST / SVA / COV rows, but no count and no machine-readable map exist, and 18 system builds are named by no TEST row (section 10, item 11).

---

## 10. Known gaps and inconsistencies

The items below were found while collecting the facts for this document. They are listed so that the reviewer can judge them; none has been corrected in the test files.

### 10.1 Inconsistencies between files

1. **Build and source counts.**
   - HDS:3611 says "61 test sources" and "66 builds in system_tests.txt". There are 62 `tb_sys_*.sv` files, and system_tests.txt has 66 lines of which 62 are build entries.
   - HDS:3613 and HDS:3868 also say "43 of the 61 test sources". The count of 43 is right, of 62 files.
2. **HDS 15.5.6 contradicts itself on the four drafts.** HDS:3970 says dmad, txcd, ttx0 and sand "passed in the record of 2026-12-01". The record paragraph HDS:3968 does not name them, and its 51-build count leaves no room for them. Corrected in HDS 15.5.6 on 2026-12-04.
3. **Unmatched TT reference messages.** sys_env.svh:85-88 requires tests whose frames are built by hardware (TT reference message) to call `sb_allow_unmatched`. No TT test (tt, ttb, ttg, ttm, ttn, ttr, ttw, ttx0, san, sand, trgp, txcp) calls it. This matches the unmatched dlc-1 frames with id 0x001 or 0x000 in 11 failing builds. HDS:3970 said the cause was "not yet checked"; on 2026-12-04 HDS 15.5.6 was updated to name the missing `sb_allow_unmatched` call. The triage itself is still open.
4. **The scoreboard FAIL text says "not acknowledged".** The scoreboard runs when the monitor record is created at CRC time, before `valid` is set (sys_env.svh:146 vs can_bus_monitor.sv:227-233, 194-200). So the text is not evidence of a missing ACK, yet HDS:3970 reads the e2e and dcls cases as "frames that were not acknowledged". Corrected in HDS 15.5.6 on 2026-12-04.
5. **The scoreboard searches the whole RAM.** It matches against every 32-bit word address of the node RAM, not only the Tx buffer section (sys_env.svh:127). The comment and HDS:3827 say "a Tx element".
6. **Legal overload conditions count as findings.** The monitor reports a reactive overload after a valid frame, an overload in intermission bits 1-2, and a dominant last delimiter bit as non-structural findings (can_bus_monitor.sv:252-255, 267-269, 297-299). These fail unless an injection episode or an allowance is open. HDS:3845 says only that "overload frames are counted".
7. **The receipt always says no waveform.** run_system.py:69 writes `waveform: not_captured: existing test has no dump instrumentation` in every receipt, also for builds with `VCD_N=1` (dcls, e2e) or `RB_TRACE` (rand_big).
8. **TEST rows cite paths that do not exist.** These directories are missing:
   - `verification/sys/` (TEST-087..TEST-127);
   - `verification/tb/` (TEST-083..085, TEST-067, TEST-100..105);
   - `verification/model/can_frame_model.py` (HDS:3610, TEST-085; also verification/README.md and tb_bsp_frame_cosim.sv:2);
   - `verification/env/legacy_sys` (HDS:3968).
   HDS:3964 acknowledges the `sys` and `legacy_sys` renames only.
9. **TEST rows still say "Pass" for builds that failed on 2026-12-03** with the monitor and scoreboard: TEST-106/107 (tt), 108 (ttw), 109/111 (ttg), 110 (ttr), 112 (ttn), 113 (ttm), 114 (ttb), 115 (initx), 117 (trgp; txcp passes), 118 (san), 121 (e2e), 123 (dcls), 127 (rvstop). The new results are given only in 15.5.6.
10. **TEST-row check counts differ from 2026-12-03.**

    | Row | Test | Count in row | Count on 2026-12-03 |
    |---|---|---|---|
    | TEST-096 | prot | 104 | 112 |
    | TEST-098 | lock | 116 | 124 |
    | TEST-099 | pnwake | 53 | 60 |
    | TEST-106 | tt | "12 checks" | 21 (TEST-107 says 21 for the file) |

11. **Tests named by no TEST row** (arb, delerr, err, esi, fd, fd5, fderr, fdrep, fifo, flt, saf default build, smoke, susp, rand_big, dmad, txcd, ttx0, sand). They cover SYS-C/F scenarios only through the 15.5.4 tables, so their requirement coverage is not traced in 15.2 or section 19.
12. **tb_sys_susp** says "Review probe … not part of the retained regression" (tb_sys_susp.sv:8), but it is a default build in system_tests.txt (line 28) and runs in the suite.
13. **tb_sys_txcd is not a draft copy of txcp.** It is a different scenario (non-TT build, arbitration-based) under the same SYS-C-32 id, so it is a distinct test, not a duplicate.
14. **tb_sys_ttm** case title "gap commands nig and fgp" (tb_sys_ttm.sv:92) is copied from ttn. The header says the test is the gap end by the time mark `tmg` (:8).
15. **tb_sys_rv header** lists cases A, B, C, E, F, G, H (:9-15). The code also runs case C2 (:165).
16. **tb_sys_smoke has no header** (purpose, checks, requirements), unlike the template used by the other files.
17. **Coverage claims have no results.** HDS 15.5.5 (HDS:3957) says RTL line and toggle coverage "is measured separately (run_sys_coverage.py)". No coverage output (`syscov_*`, `cov_bsp_*`, `cov.dat`) exists in the IP tree. HDS:3755 also says "No regression has run for this package", which conflicts with 15.5.6, which records regressions.
18. **SVA rows marked "Verification / No failure"** (SVA-001..004, 006, 007, 010-024, 026-029) have no SVA in rtl/ or verification/. HDS:3755 calls the criteria "planned; not measured", but the column value "No failure" reads like a result.
19. **The unit regression "51 of 51" is evidenced for 44 rows only.** No stored summary exists for the 7 model and elaboration rows, and `sim/param_elab/*.log` are empty files. HDS TEST-105 still cites "unit regression 44 of 44".
20. **busmon_pkgmut_rest.log:211-212** prints "PKG MUTANTS: 4 killed of 10" followed by "BUSMON QUAL: PASS". The current run_busmon_qual.py:81-82 cannot produce that combination. HDS:3854 claims 10 of 10. The per-mutant folders do show all 10 killed.
21. **The clkdev finding count** in HDS:3855 is "987". The latest monitor qualification (`…T144948_937874Z`) gives 983; 987 is from `…T114135_812542Z`.
22. **check_txh_pipeline.py** needs `txh_pipe_before_0_*` runs and writes to `review/reference/...` and `lint/txh_pipeline_matrix`. None of these exists, so the script cannot pass with the retained evidence.
23. **The models README links a wrong path.** `verification/models/README.md` links `../VLSIT_CAN_FD_CONTROLLER_HDS.md`, which would be `verification/VLSIT_…`. The HDS is in `spec/`.
24. **tb_sys_fdrep** notes that the bus edge recorder does not count frames after an error frame with a gap under 15 µs (:11-12). `can_bus.sv` closes a frame after 18 µs recessive (FRAME_GAP_NS, :44), so the 15 µs in the comment and the 18 µs in the code differ.

### 10.2 Gaps of the method

| # | Gap | Effect |
|---|---|---|
| G1 | No measured code or functional coverage | Completeness of stimulus unknown |
| G2 | No SVA, no formal | Interface and FSM properties are checked only where a test looks |
| G3 | No system-level mutation campaign on the DUT | The strength of the test checks is unmeasured |
| G4 | Scoreboard does not report requested frames that never appeared | A lost transmission is caught only if a test checks it |
| G5 | Reference node lacks TDC, TEC / REC, error passive, bus-off | These are judged only DUT-to-DUT |
| G6 | `tb_sys_rand_big` has no retained run and is not in the regression | Constrained-random stimulus is not part of the evidence |
| G7 | Watches DCLS_WATCH / HELD_WATCH are printed, not judged | A lockstep difference outside a test check does not fail the run |
| G8 | Receipt field `waveform` is constant; no waveform evidence for the priority tests | Review of timing by waveform is not possible from the stored runs |
| G9 | 18 system builds fail and are not triaged | Their features (TT, e2e, dcls, rvstop, initx, txcd, dma variant, san variant) are not verified at the system level today |
| G10 | Unit regression rows 1-7 have no stored evidence | "51 of 51" is evidenced for 44 rows only |

---

## 11. Recommendations

Ordered by the risk they remove.

1. **Triage the 18 failing builds.** For the 11 TT builds, confirm that the unmatched dlc-1 frames are TT reference messages and declare them with `sb_allow_unmatched`, or better, teach the scoreboard to accept reference messages from the TT configuration of the node. For e2e and dcls, confirm whether the flipped Tx payload explains the unmatched frames and declare it. For initx and rvstop, decide whether a mid-frame stop must be declared to the monitor or is a DUT defect. For txcd, dmad, sand and ttx0, either remove the debug copies from `system_tests.txt` or fix them; txcd is a distinct scenario and needs a TEST row.
2. **Measure coverage.** Run `run_sys_coverage.py` and `run_bsp_coverage.py` within the 30-minute budget per build, keep the merged data, and record line and toggle numbers per module in the HDS.
3. **Add a requested-but-missing check to the scoreboard.** Track every TXB_REQ and every `bfm.send`, and fail at the end of the test for any request that neither completed nor was cancelled or declared.
4. **Run a system-level mutation campaign** on a small set of RTL mutants per feature group to measure the strength of the test checks.
5. **Add SVA** for the APB interface, the message RAM interface and the CDC handshakes, at least in simulation.
6. **Bring `tb_sys_rand_big` into the evidence**: a fixed seed list, retained logs, within 30 minutes per seed.
7. **Capture waveforms** for the ten highest-risk tests in a narrow window and record the file in the receipt.
8. **Clean up the HDS verification chapter**: counts, stale TEST rows, missing paths and the coverage wording listed in section 10.1.

---

## Appendix A - Reproduction

```powershell
make verify
```

```powershell
make system-all
```

```powershell
python verification/env/run_system.py tb_sys_bfm
```

```powershell
python verification/env/run_busmon_qual.py
```

```powershell
python verification/env/run_busmon_qual.py iso_pkg_mutants
```

```powershell
make txh-pipeline
```

```powershell
python verification/env/tools/make_dv_env_diagram.py
```

Run folders appear in `verification/sim/`. The regression of 2026-12-03 is in the three suite folders `verification/sim/system_suite_20261203T150007_*`.
