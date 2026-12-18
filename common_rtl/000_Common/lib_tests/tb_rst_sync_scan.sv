`timescale 1ns/1ps
// Test of m_vlsit_rst_sync_scan in both flows (with and without +define+VLSIT_SYNTHESIS) and for
// every PARA_RST_SYNC_TYPE. Verification code.
// Checks: function mode: assertion immediate (no clock), de-assertion after 1 to 5 clock edges,
// never immediate; scan mode: the output follows i_rst_n_src in both directions without a clock
// edge; switching back to function mode with the source released keeps the output released.
module tb_rst_sync_scan;
  integer errors = 0;
  logic clk = 1'b0, rst_n = 1'b0, scan = 1'b0;
  wire  [3:0] rst_n_dst;

  genvar t;
  for (t = 1; t <= 4; t++) begin : gen_dut
    m_vlsit_rst_sync_scan #(.PARA_RST_SYNC_TYPE (t)) u_dut (
      .i_clk_dst (clk), .i_rst_n_src (rst_n), .i_scan_mode (scan), .o_rst_n_dst (rst_n_dst[t-1]));
  end

  always #5 clk = ~clk;

  task automatic check(input logic [3:0] exp, input string what);
    if (rst_n_dst !== exp) begin
      errors++;
      $display("ERROR t=%0t %s: got %b expected %b", $time, what, rst_n_dst, exp);
    end
  endtask

  integer k, n;
  initial begin
    // function mode: reset held, then released
    #22 check(4'b0000, "held in reset");
    rst_n = 1'b1; #0.1 check(4'b0000, "no immediate release");
    for (n = 0; n < 6 && rst_n_dst !== 4'b1111; n++) @(posedge clk) #0.1;
    if (rst_n_dst !== 4'b1111) begin errors++; $display("ERROR release not seen after 6 edges"); end
    // asynchronous assertion between clock edges
    @(posedge clk) #2 rst_n = 1'b0; #0.1 check(4'b0000, "asynchronous assertion");
    // scan mode: direct control, no clock edge involved
    scan = 1'b1; #0.1 check(4'b0000, "scan mode, reset low");
    @(posedge clk) #2 rst_n = 1'b1; #0.1 check(4'b1111, "scan mode, direct release");
    #1 rst_n = 1'b0; #0.1 check(4'b0000, "scan mode, direct assertion");
    for (k = 0; k < 20; k++) begin #3.3 rst_n = $random; #0.1 check({4{rst_n}}, "scan mode, random"); end
    // back to function mode after the synchronizer has settled with the source released
    rst_n = 1'b1; repeat (6) @(posedge clk); #0.1;
    scan = 1'b0; #0.1 check(4'b1111, "function mode after scan");
    if (errors == 0) $display("PASS tb_rst_sync_scan");
    else $display("FAIL tb_rst_sync_scan: %0d errors", errors);
    $finish;
  end
endmodule
