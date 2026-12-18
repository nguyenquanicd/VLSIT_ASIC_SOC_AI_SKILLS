/*
 * Project      : VLSIT Common RTL library
 * Author       : Nguyen Quan and Claude (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-18
 * Description  : Reset synchronizer with scan bypass, active-low. It is m_vlsit_rst_sync
 *                (asynchronous assertion, synchronous de-assertion, same PARA_RST_SYNC_TYPE)
 *                followed by a 2-to-1 multiplexer controlled by i_scan_mode: with
 *                i_scan_mode = 0 the output is the synchronized reset; with i_scan_mode = 1 the
 *                output is i_rst_n_src itself, so that the internal reset of the IP is directly
 *                controllable by automatic test pattern generation and the synchronizer flops are
 *                scanned as normal cells. i_scan_mode is a static test-mode signal (tie it to 0
 *                when the product has no scan); it must not change in function mode. With the
 *                flow macro VLSIT_SYNTHESIS the multiplexer is the library cell VLSIT_CELL_MUX2,
 *                named u_dont_touch_scan_mux, so that synthesis keeps it as one cell on the reset
 *                tree (HIE-07). Without the macro it contains the simulation model of the same
 *                cell. The existing m_vlsit_rst_sync is reused unchanged. The simulation branch
 *                is excluded from the RTL rules by rule R-027.
 */
`timescale 1ns/1ps

module m_vlsit_rst_sync_scan #(
  // Parameter Description: depth selection of the synchronizer, passed to m_vlsit_rst_sync.
  // 1 = two D flip-flop cells in series, 2 = one 2-FF cell, 3 = one 3-FF cell, 4 = one 4-FF
  // cell. The number of stages is 2, 2, 3, 4.
  // Parameter values: 1, 2, 3, or 4; default is 2.
  // Parameter unit: none
  parameter logic [31:0] PARA_RST_SYNC_TYPE = 2
) (
  // Destination clock, source reset and scan mode
  input  wire  i_clk_dst,
  input  wire  i_rst_n_src,
  input  wire  i_scan_mode,

  // Synchronized reset, i_rst_n_src in scan mode
  output logic o_rst_n_dst
);

  logic w_rst_n_sync;

  // Reset synchronizer of the library, unchanged.
  m_vlsit_rst_sync #(
    .PARA_RST_SYNC_TYPE (PARA_RST_SYNC_TYPE)
  ) u_rst_sync (
    .i_clk_dst   (i_clk_dst),
    .i_rst_n_src (i_rst_n_src),
    .o_rst_n_dst (w_rst_n_sync)
  );

`ifdef VLSIT_SYNTHESIS
  // Scan bypass multiplexer cell: I1 (source reset) selected when i_scan_mode = 1.
  VLSIT_CELL_MUX2 u_dont_touch_scan_mux (.I0 (w_rst_n_sync), .I1 (i_rst_n_src), .S (i_scan_mode),
                                         .Z (o_rst_n_dst));
`else
  // Simulation model of the multiplexer cell.
  assign o_rst_n_dst = i_scan_mode ? i_rst_n_src : w_rst_n_sync;
`endif

endmodule
