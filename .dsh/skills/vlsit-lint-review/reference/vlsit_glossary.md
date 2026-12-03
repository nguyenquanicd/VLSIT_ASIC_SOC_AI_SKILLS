# Terminology for vlsit-lint-review

Read before applying this workflow. In generated prose use Full term (ABBR) at first use. Resolve ambiguous terms from the project specification or ask; preserve identifiers.

| Term | Full term | Meaning and limits in this skill |
|---|---|---|
| CSV | Comma-Separated Values | Format of the violation ledger `lint_violations.csv`. |
| FSM | Finite State Machine | Sequential control logic; lint rules on encodings and unused states apply. |
| HAL | HDL Analysis and Lint | Cadence lint tool name; keep it as the product name. |
| JSON | JavaScript Object Notation | Format of the phase state and the script outputs. |
| Lint | Static rule check of RTL source | Finds coding, structure and synthesis-risk issues without simulation; a clean lint run does not prove function. |
| RTL | Register-Transfer Level | Hardware description at register and combinational-transfer level; the input of this skill, read-only. |
| SV | SystemVerilog | IEEE 1800 hardware description and verification language. |
| VC | Verification Compiler | Synopsys product family prefix in "VC SpyGlass"; keep it as part of the product name. |
| X | Unknown logic value | Four-state value; X assignments can make simulation and synthesis disagree. |

## Context and result vocabulary

- Phase: one lint run on one RTL revision with its analysis; it closes when the designer submits revised RTL.
- Fingerprint: for the RTL, the SHA-256 over all file hashes of the revision; for a violation, the line-independent key of `vlsit_lint_parse.py`.
- New, remaining, reopened, fixed: the status of a violation compared with the previous phase.
- Waiver: a tool directive that hides a violation; in this skill always a proposal, never written to a file.
- Keep tool names (SpyGlass, VC SpyGlass, Verilator, Verible, Questa, Xcelium) and rule names verbatim.
- PASS of `vlsit_lint_check.py` means the report is consistent and complete; it is not a lint sign-off of the design.
