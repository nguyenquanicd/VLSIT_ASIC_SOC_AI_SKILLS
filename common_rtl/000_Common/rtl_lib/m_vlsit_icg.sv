/*
 * Project      : VLSIT Common RTL library
 * Author       : Nguyen Quan and Claude (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-18
 * Description  : Wrapper of the technology integrated clock gate with test enable. o_gclk is
 *                i_clk gated by the enable latched while i_clk = 0: o_gclk = i_clk & latch(i_en |
 *                i_test_en). i_test_en forces the gate open, so that every gated clock runs during
 *                scan shift and capture (connect it to the scan enable or the scan mode of the
 *                IP; tie it to 0 when the product has no scan). With the flow macro
 *                VLSIT_SYNTHESIS it instantiates the library cell VLSIT_CELL_ICG, named
 *                u_dont_touch_icg, so that the clock-gating checks and the dont_touch attribute
 *                apply (HIE-07, CLK-02). Without the macro it contains the simulation model of
 *                the same cell (latch transparent while the clock is low and an AND gate). The
 *                simulation branch is excluded from the RTL rules by rule R-027.
 */
`timescale 1ns/1ps

module m_vlsit_icg (
  // Clock and enables
  input  wire  i_clk,
  input  wire  i_en,
  input  wire  i_test_en,

  // Gated clock
  output logic o_gclk
);

`ifdef VLSIT_SYNTHESIS
  // Library integrated clock gate cell.
  VLSIT_CELL_ICG u_dont_touch_icg (.CK (i_clk), .E (i_en), .TE (i_test_en), .Q (o_gclk));
`else
  // Simulation model: enable latch transparent while the clock is low, then AND with the clock,
  // so that the gated clock cannot glitch while i_clk = 1.
  logic sim_en_lat;

  always_latch begin : p_sim_lat
    if (!i_clk)
      sim_en_lat <= i_en | i_test_en;
  end

  assign o_gclk = i_clk & sim_en_lat;
`endif

endmodule
