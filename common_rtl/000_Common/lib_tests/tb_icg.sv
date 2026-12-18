`timescale 1ns/1ps
// Test of m_vlsit_icg in both flows (with and without +define+VLSIT_SYNTHESIS). Verification code.
// Checks: o_gclk equals i_clk AND the enable sampled at the last falling edge of i_clk; a change
// of i_en or i_test_en while i_clk = 1 never changes o_gclk (no glitch); i_test_en = 1 opens the
// gate whatever i_en is; random sequence of 2000 half periods.
module tb_icg;
  integer errors = 0;
  integer pulses = 0;
  logic clk = 1'b0, en = 1'b0, te = 1'b0;
  logic ref_en = 1'b0;
  wire  gclk;

  m_vlsit_icg u_dut (.i_clk (clk), .i_en (en), .i_test_en (te), .o_gclk (gclk));

  // Reference: enable captured while the clock is low.
  always @(*) if (!clk) ref_en = en | te;

  // Compare continuously (after every event settles).
  always @(clk or en or te or gclk) begin
    #0.01;
    if (gclk !== (clk & ref_en)) begin
      errors++;
      if (errors < 10) $display("ERROR t=%0t clk=%b en=%b te=%b gclk=%b ref=%b", $time, clk, en, te, gclk, clk & ref_en);
    end
  end
  always @(posedge gclk) pulses++;

  integer seed = 7;
  initial begin
    // directed: test enable forces the gate open with en = 0
    te = 1'b1; en = 1'b0;
    repeat (4) begin #5 clk = ~clk; end
    te = 1'b0;
    // random: enables change at random points of both clock phases
    repeat (2000) begin
      #1 if ($random(seed) % 3 == 0) en = $random(seed);
      #1 if ($random(seed) % 5 == 0) te = $random(seed);
      #3 clk = ~clk;
    end
    if (errors == 0 && pulses > 100) $display("PASS tb_icg (%0d gated pulses)", pulses);
    else $display("FAIL tb_icg: %0d errors, %0d pulses", errors, pulses);
    $finish;
  end
endmodule
