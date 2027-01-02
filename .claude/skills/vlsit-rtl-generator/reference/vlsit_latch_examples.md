# Forbidden RTL that makes a latch, and the correct form

<!-- VLSIT_TOC_START -->
**Contents**

- [1. Pulse register set only under a parameter (set-only)](#1-pulse-register-set-only-under-a-parameter-set-only)
- [2. Register of an optional feature, loaded only when the feature is on](#2-register-of-an-optional-feature-loaded-only-when-the-feature-is-on)
- [3. Module-level register written only in one generate branch](#3-module-level-register-written-only-in-one-generate-branch)
- [4. Sticky status that the specification clears, written without its clear](#4-sticky-status-that-the-specification-clears-written-without-its-clear)
- [5. Combinational latch (COM-07)](#5-combinational-latch-com-07)
- [Checklist before delivery](#checklist-before-delivery)
<!-- VLSIT_TOC_END -->

Read this file before writing any `always_ff` or `always_comb` (rules COM-07, R-100, R-101). Every forbidden form
below was found in delivered RTL. Each one passed Verilator lint, the yosys structural check and all simulations,
and then stopped Synopsys Design Compiler at elaboration:

```
Severe Error:  Latch inferred in design <module> read with 'hdlin_check_no_latch' (ELAB-395)
Warning:  <file>.sv:<line>: Netlist for always_ff block contains a latch. (ELAB-978)
```

Why the usual checks miss it: a register that has an asynchronous reset but no assignment outside the reset branch
keeps its reset value. Simulation shows that value. Verilator says nothing. yosys-slang silently replaces the register
by an undriven constant `x` (so a yosys "no latch" synthesis report is not evidence). Design Compiler sees a storage
element that only the reset can change and builds a latch on the reset pin. The defect appears only in the parameter
configuration where the loads disappear, so the default build used for lint and tests may not show it.

The two checks that find it:

- `vlsit_rtl_check.py check` (static, rule R-100): a register assigned only in reset, only under an elaboration-time
  condition, or only set to 1.
- `vlsit_param_elab_check.py` (elaboration, rule R-101): Use `--matrix` for reviewed legal parameter configurations
  and synthesis defines. The checker reports latches and never-loaded registers. Binary enable sampling alone does not establish coverage.

## 1. Pulse register set only under a parameter (set-only)

Found in a CAN FD controller TT module: the done pulse of the ECS and SGT commands.

Forbidden:

```systemverilog
always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ctrl
  if (!i_rst_n) begin
    reg_ecs_clear <= 1'b0;
  end else begin
    if ((PARA_EXTSYNC_EN == 32'd1) && i_ecs_cmd) begin
      reg_num_act   <= w_num_cfg;
      reg_ecs_clear <= 1'b1;            // set, never cleared
    end
  end
end
```

Two defects in one line:

- With `PARA_EXTSYNC_EN = 0` (the default build) the only load disappears: the register is reset-only, so DC builds a
  latch (ELAB-395).
- With `PARA_EXTSYNC_EN = 1` the register is set-only: after the first command it stays 1. The "one-clock done pulse"
  becomes a level, the clock-domain-crossing event synchronizer then sends a done event after every handshake, and the
  CSR command bit is cleared again and again. A later command can be lost.

Correct: a per-clock default of 0 before the conditional set. The register is loaded in every clock of every build.
A command that is a CSR level is also applied once, at its rising edge.

```systemverilog
assign w_ecs_rise = i_ecs_cmd & ~reg_ecs_level_d;

always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ctrl
  if (!i_rst_n) begin
    reg_ecs_clear   <= 1'b0;
    reg_ecs_level_d <= 1'b0;
  end else begin
    reg_ecs_clear   <= 1'b0;            // default: a one-clock pulse
    reg_ecs_level_d <= i_ecs_cmd;
    if ((PARA_EXTSYNC_EN == 32'd1) && w_ecs_rise) begin
      reg_num_act   <= w_num_cfg;
      reg_ecs_clear <= 1'b1;            // the later assignment wins in this clock
    end
  end
end
```

## 2. Register of an optional feature, loaded only when the feature is on

Found in the Tx handler (Tx event record, `PARA_TXEVT_EN = 0`) and in the timestamp counter (`PARA_TS_EN = 0`).

Forbidden:

```systemverilog
always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ts
  if (!i_rst_n) begin
    reg_ts_count <= '0;
  end else if ((PARA_TS_EN == 32'd1) && i_ts_enable) begin
    reg_ts_count <= reg_ts_count + 1'b1;
  end
end
```

With `PARA_TS_EN = 0` the register has no load: ELAB-395 in that build only.

Correct, either of:

```systemverilog
// a) load the reset value in every clock of the disabled build (synthesis removes the constant flip-flop)
always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ts
  if (!i_rst_n) begin
    reg_ts_count <= '0;
  end else begin
    if (PARA_TS_EN != 32'd1)
      reg_ts_count <= '0;
    if ((PARA_TS_EN == 32'd1) && i_ts_enable)
      reg_ts_count <= reg_ts_count + 1'b1;
  end
end

// b) build the register only with the feature: declare it inside the generate branch, and drive the outputs of the
//    disabled branch with constants
generate
  if (PARA_TS_EN == 32'd1) begin : gen_ts_on
    logic [PARA_TS_W-1:0] reg_ts_count;
    always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ts
      if (!i_rst_n)
        reg_ts_count <= '0;
      else if (i_ts_enable)
        reg_ts_count <= reg_ts_count + 1'b1;
    end
    assign o_ts_count = reg_ts_count;
  end else begin : gen_ts_off
    assign o_ts_count = '0;
  end
endgenerate
```

## 3. Module-level register written only in one generate branch

Found in the pretended-networking filter (`PARA_PN_EN = 0`): fifteen registers declared at module level and written
only in `gen_pn_enabled`. In the disabled build they have no driver at all (undriven nets, `x` in yosys).

Forbidden:

```systemverilog
logic reg_frame_active;                 // module level
generate
  if (PARA_PN_EN == 32'd1) begin : gen_pn_enabled
    always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_pn
      if (!i_rst_n) reg_frame_active <= 1'b0;
      else          reg_frame_active <= w_frame_active_nxt;
    end
  end else begin : gen_pn_disabled
    assign o_pnf_cfg_ready = 1'b1;     // reg_frame_active has no driver here
  end
endgenerate
```

Correct: declare the register inside the generate branch (form 2b), or hold it in the other branch with an
`always_ff` that loads its reset value in every clock. Never drive a `reg_` signal with `assign` (naming rule):

```systemverilog
  end else begin : gen_pn_disabled
    assign o_pnf_cfg_ready = 1'b1;
    always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_pn_off
      if (!i_rst_n) reg_frame_active <= 1'b0;
      else          reg_frame_active <= 1'b0;
    end
  end
```

## 4. Sticky status that the specification clears, written without its clear

Found in the frame engine: `dom_stk` (bus stuck dominant). The specification says it clears at the first recessive
sample; the RTL only set it. Not a latch (the register has a load), but the same pattern: the static check reports
it as set-only, and the correct form adds the clear condition from the specification. Never answer a set-only
finding with a waiver.

```systemverilog
if (i_sample) begin
  if (w_rx_wire_bit) begin
    reg_dom_count <= 8'd0;
    reg_dom_stk   <= 1'b0;              // specified clear
  end else if (w_dom_reached) begin
    reg_dom_stk   <= 1'b1;
  end
end
```

## 5. Combinational latch (COM-07)

Forbidden:

```systemverilog
always_comb begin : p_com_sel
  if (i_sel)
    w_data = i_a;                       // w_data keeps its value when i_sel = 0: latch
end
```

Correct: a default at the top of the process (COM-02), and a `default` in every `case` (COM-03).

```systemverilog
always_comb begin : p_com_sel
  w_data = '0;
  if (i_sel)
    w_data = i_a;
end
```

## Checklist before delivery

1. Every register in the reset branch of an `always_ff` has an assignment outside the reset branch that exists in
   every build (no assignment only under `PARA_` / `LPARA_` conditions, unless the complementary condition also
   assigns it).
2. Every pulse register has a per-clock default of 0; every sticky flag has its specified clear.
3. Every module-level register written in one generate branch is driven in the other branch, or declared inside it.
4. `vlsit_rtl_check.py check` reports no COM-07 or R-100 finding.
5. `vlsit_param_elab_check.py` reports `0 findings` for all configurations (or the report says it was not run and why).
