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
      "peer_kind": "<model, bfm, vip, device_model, rtl or none>",
      "models": [
        "MDL-01"
      ],
      "compared": "<values and timing>",
      "sampled_at": "<monitor and interface>"
    }
  ],
  "no_external_device": "<reason when the DUT connects to no external device; otherwise leave empty>",
  "devices": [
    {
      "id": "DEV-01",
      "function": "<NOR flash, camera sensor, PHY, ...>",
      "manufacturer": "<manufacturer>",
      "part_number": "<full part number>",
      "search": [
        {
          "source_kind": "<project, manufacturer, standards_body, tool_vendor or open_source>",
          "source": "<page, contact or folder>",
          "date": "<YYYY-MM-DD>",
          "result": "<what was found or not found>"
        }
      ],
      "outcome": "<official, third_party, not_usable, none_found or not_searched>",
      "reason": "<why it is not an official model>",
      "replacement": "<model used instead>",
      "links": [
        "LNK-01"
      ],
      "model": {
        "name": "<name>",
        "source": "<page or contact it came from>",
        "version": "<model revision and datasheet revision>",
        "license": "<license or terms>",
        "redistribution": "<allowed, not_allowed or unknown>",
        "approved_by": "<user who agreed to the download and the terms>",
        "approved_on": "<YYYY-MM-DD>",
        "files": [
          {
            "path": "<path; ${VARIABLE} for files outside the repository>",
            "sha256": "<hash of the received file>"
          }
        ],
        "modified": "no",
        "configuration": "<density, speed grade, options>",
        "timing_checks": "<on, or off: reason>",
        "limitations": "<unsupported commands, shortened times or none known>"
      }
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
