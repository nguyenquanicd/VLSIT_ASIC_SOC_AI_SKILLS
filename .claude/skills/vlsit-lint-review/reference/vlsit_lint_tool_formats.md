# Lint tool formats

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-007 to R-010, R-021). Read it when a report is not recognized, when a tool is not in the list, or when the parsed total differs from the summary of the tool.

## Supported formats

`vlsit_lint_parse.py formats` prints the same list with the evidence each parser was built from. The Verilator parser was tested on a real run of Verilator 5.053 (fixture `tests/fixtures/vlsit_verilator_real.log`, including its note, source and help continuation lines). No licensed commercial tool was available: the other parsers were built from the documented message format and tested on fixtures in `tests/fixtures/`. Confirm the first report of a new tool version against its own summary (R-021).

| `--tool` | Tool | Line or block parsed | Severity source |
|---|---|---|---|
| `spyglass` | SpyGlass Lint `moresimple.rpt` | `[ID] Rule Alias Severity File Line Weight Message` | column |
| `vcspyglass` | VC SpyGlass `report_lint -verbose` | blocks of `Tag :`, `Severity :`, `FileName :`, `LineNumber :`, `Description :` | `Severity` key |
| `verilator` | Verilator `--lint-only` log (tested on 5.053) | `%Warning-CODE: file:line:col: message`, `%Error: file:line:col: message` | prefix |
| `verible` | `verible-verilog-lint` output | `file:line:col: message [Style: ...] [rule-name]`; a syntax error has no rule | always warning; syntax error is error |
| `questa` | Questa `vlog -lint`, `vopt`, Questa Lint text | `** Warning: file(line): (code) message` | prefix; Note is info |
| `hal` | Cadence HAL / Superlint log | `SEVERITY (RULE): file line: message` | prefix |
| `generic` | any other tool | regex with named groups, or a CSV column map | group `severity` or `default_severity` |

## Generic configuration

Write the configuration with the user, from three or four real lines of their report.

```json
{"tool": "mytool",
 "regex": "^(?P<severity>ERR|WRN)\\s+(?P<rule>\\w+)\\s+(?P<file>\\S+):(?P<line>\\d+)\\s+(?P<message>.*)$",
 "default_severity": "warning"}
```

```json
{"tool": "mytool", "csv": {"rule": "Rule", "severity": "Severity", "file": "File", "line": "Line", "message": "Message", "object": "Signal"}}
```

Severity words are normalized: fatal; error/err; warning/warn; info/note.

## Fingerprint

`tool | rule | file name (no folder) | object | message template`, where the template replaces every digit run with `#` and lowercases the text. The object is the first quoted identifier of the message. The line number is not part of it, so a violation keeps its ID when code above it moves. Two identical violations in one file keep separate IDs by order of appearance.

## Log scan classes

| Class | Categories | Effect on the phase |
|---|---|---|
| BLOCKING | license, crash, missing-file, syntax, elaboration, fatal | the counts are invalid; report the setup fix first |
| DEGRADING | black-box, unresolved, message-limit, ignored, setup | the counts are a lower bound; name what is missing |
| INFO | summary, version, runtime | used for the run record and the count reconciliation |

Many lint tools (Verilator among them) exit non-zero when any violation exists; a non-zero exit code without a blocking line is recorded, not treated as a failure.

## Command templates

`reference/vlsit_lint_tools.json` holds the templates that `build-cmd` uses when the user gives only the tool. The SpyGlass, VC SpyGlass and HAL templates write a Tcl file or a log in the phase folder. They follow the vendor documentation and were not run here; show them to the user before running (R-008).
