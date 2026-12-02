/*
 * Project      : VLSI Technology - AI RTL generator
 * Author       : Nguyen Quan and Claude (user)
 * AI Flow      : VLSIT RTL Generator AI Automation Flow
 * AI Flow Page : https://github.com/nguyenquanicd/VLSIT_RTL_Generator_AI_Model
 * Date         : 2026-12-02
 * Description  : Example of registers that have a load path in every build (R-100, R-101): a
 *                command level applied once at its rising edge with a one-clock done pulse, an
 *                optional counter that loads its reset value when its feature parameter is off, and
 *                a sticky status with its clear condition. See reference/vlsit_latch_examples.md
 *                for the forbidden forms.
 */
`timescale 1ns/1ps

module m_cmd_pulse_example #(
  // Parameter Description: 1 builds the command, 0 leaves the command without effect.
  // Parameter values: 0 or 1; default is 0.
  // Parameter unit: none
  parameter logic [31:0] PARA_CMD_EN = 32'd0,
  // Parameter Description: 1 builds the free-running event counter, 0 holds it at 0.
  // Parameter values: 0 or 1; default is 1.
  // Parameter unit: none
  parameter logic [31:0] PARA_CNT_EN = 32'd1
) (
  // Clock and reset
  input  wire        i_clk_core,
  input  wire        i_rst_n_core,

  // Command level from a register bit, cleared by the done pulse
  input  wire        i_cmd,
  input  wire  [7:0] i_cmd_value,

  // Counted event and stuck-input monitor
  input  wire        i_event,
  input  wire        i_line,

  // Results
  output logic       o_cmd_done,
  output logic [7:0] o_value,
  output logic [7:0] o_count,
  output logic       o_line_stuck
);

  // Internal signal declarations
  logic       reg_cmd_done;
  logic       reg_cmd_level_d;
  logic [7:0] reg_value;
  logic [7:0] reg_count;
  logic [3:0] reg_low_count;
  logic       reg_line_stuck;
  logic       w_cmd_rise;

  // The command is a level that stays high until its done pulse has cleared the register bit: it
  // is applied once, at its rising edge.
  assign w_cmd_rise = i_cmd & ~reg_cmd_level_d;

  // Command: the done register is a pulse, so it gets a default of 0 in every clock before its
  // conditional set (a set-only register would stick at 1, and without PARA_CMD_EN it would have
  // no load at all: a latch for Design Compiler, ELAB-395).
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_cmd
    if (!i_rst_n_core) begin
      reg_cmd_done <= 1'b0;
      reg_cmd_level_d <= 1'b0;
      reg_value <= '0;
    end else begin
      reg_cmd_done <= 1'b0;
      reg_cmd_level_d <= i_cmd;
      // Without PARA_CMD_EN the value register loads its reset value (a load in every build).
      if (PARA_CMD_EN != 32'd1)
        reg_value <= '0;
      if ((PARA_CMD_EN == 32'd1) && w_cmd_rise) begin
        reg_value <= i_cmd_value;
        reg_cmd_done <= 1'b1;
      end
    end
  end

  // Optional counter: when the feature is off the register loads its reset value in every clock,
  // so it stays a flip-flop with a constant input that synthesis removes, never a reset-only
  // register.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_count
    if (!i_rst_n_core) begin
      reg_count <= '0;
    end else begin
      if (PARA_CNT_EN != 32'd1)
        reg_count <= '0;
      if ((PARA_CNT_EN == 32'd1) && i_event)
        reg_count <= reg_count + 8'd1;
    end
  end

  // Sticky status with its clear: the line is stuck after 15 low samples, and the status clears
  // at the first high sample.
  always_ff @(posedge i_clk_core, negedge i_rst_n_core) begin : p_ff_stuck
    if (!i_rst_n_core) begin
      reg_low_count <= '0;
      reg_line_stuck <= 1'b0;
    end else begin
      if (i_line) begin
        reg_low_count <= '0;
        reg_line_stuck <= 1'b0;
      end else begin
        if (reg_low_count != 4'hF)
          reg_low_count <= reg_low_count + 4'd1;
        if (reg_low_count == 4'hE)
          reg_line_stuck <= 1'b1;
      end
    end
  end

  // Drive the outputs from their registers.
  assign o_cmd_done = reg_cmd_done;
  assign o_value = reg_value;
  assign o_count = reg_count;
  assign o_line_stuck = reg_line_stuck;

endmodule
