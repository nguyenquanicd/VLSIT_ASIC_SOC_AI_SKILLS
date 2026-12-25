{
  "ip": "<ip>",
  "spec_revision": "<revision>",
  "rtl": [
    "<rtl folder, file or filelist of the DUT and of every peer design>"
  ],
  "models": [
    {
      "id": "MDL-01",
      "name": "<name>",
      "language": "<C, C++, Python or SystemVerilog>",
      "origin": "self-written",
      "sources": [
        "<models/...>"
      ],
      "derived_from": [
        "<standard clause or specification section>"
      ],
      "requirements": [
        "<REQ-...>"
      ],
      "qualification": "<model qualification record (R-263)>"
    }
  ],
  "links": [
    {
      "id": "LNK-01",
      "function": "<interface or end-to-end function>",
      "dut": "<instance>",
      "peer": "<instance or none>",
      "peer_kind": "<model, bfm, vip, rtl or none>",
      "models": [
        "MDL-01"
      ],
      "compared": "<values and timing>",
      "sampled_at": "<monitor and interface>"
    }
  ],
  "discrepancies": [
    {
      "id": "DIS-001",
      "model": "MDL-01",
      "test": "<test>",
      "seed": "<seed>",
      "first_difference": "<time, signal or field, log:line>",
      "rtl_behaviour": "<observed>",
      "model_behaviour": "<expected by the model>",
      "spec_reference": "<clause and what it says>",
      "spec_status": "<clear, ambiguous, silent or conflicting>",
      "analysis": "<why the two differ>",
      "verdict": "<rtl_wrong, model_wrong or undecided>",
      "argument_for_rtl": "<why the RTL may be right>",
      "argument_for_model": "<why the model may be right>",
      "options": [
        {
          "choice": "fix_rtl",
          "change": "<file and change>",
          "impact": "<function, timing, area, software, reuse>"
        },
        {
          "choice": "fix_model",
          "change": "<file and change>",
          "impact": "<results that must be run again>"
        },
        {
          "choice": "clarify_spec",
          "change": "<text to add>",
          "impact": "<who has to agree>"
        }
      ],
      "recommendation": "<choice and reason>",
      "decision": {
        "choice": "pending",
        "by": "",
        "date": "",
        "reason": ""
      },
      "bug": "<BUG-NNN when the RTL or the specification changes>",
      "closure": ""
    }
  ]
}
