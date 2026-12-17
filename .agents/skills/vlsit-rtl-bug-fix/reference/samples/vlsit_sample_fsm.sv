// Sample write reset FSM for the self-test of vlsit_rtl_bug_fix.py.
module vlsit_sample_fsm #(parameter int PARA_RETIME = 0) (
  input  logic i_clk,
  input  logic i_rst_n,
  input  logic i_rst_n_sw,
  input  logic i_ack,
  output logic o_busy
);
  typedef enum logic [1:0] {ST_RUN, ST_REQ, ST_HOLD, ST_REL} state_t;
  state_t reg_state, w_state_nxt;
  logic   reg_busy;
  logic   w_ack_v;

  if (PARA_RETIME != 0) begin : g_retime
    logic reg_ack_s;
    always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_ack_s
      if (!i_rst_n) reg_ack_s <= 1'b0;
      else          reg_ack_s <= i_ack;
    end
    assign w_ack_v = reg_ack_s;
  end else begin : g_direct
    assign w_ack_v = i_ack;  // reg_busy here is only a comment
  end

  always_comb begin : p_com_nxt
    w_state_nxt = reg_state;
    case (reg_state)
      ST_RUN:  if (!i_rst_n_sw) w_state_nxt = ST_REQ;
      ST_REQ:  if (w_ack_v)     w_state_nxt = ST_HOLD;
      ST_HOLD: if (i_rst_n_sw)  w_state_nxt = ST_REL;
      ST_REL:  if (!w_ack_v)    w_state_nxt = ST_RUN;
      default:                  w_state_nxt = ST_RUN;
    endcase
  end

  always_ff @(posedge i_clk, negedge i_rst_n) begin : p_ff_state
    if (!i_rst_n) begin
      reg_state <= ST_RUN;
      reg_busy  <= 1'b0;
    end else begin
      reg_state <= w_state_nxt;
      reg_busy  <= (w_state_nxt != ST_RUN);
    end
  end

  /* reg_busy <= 1'b1; inside a block comment */
  assign o_busy = reg_busy;
endmodule
