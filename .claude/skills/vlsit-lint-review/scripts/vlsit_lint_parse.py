#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lint_parse.py
# Function : Parse a lint report or log of a supported tool into normalized violations (JSON)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Parse a lint report or log of a supported tool into normalized violations.

Every parser returns the same record: rule, severity (fatal, error, warning,
info), file, line, object, message, plus a fingerprint that does not depend on
the line number, so that the same violation can be matched across phases.

Actions:
  formats                       list the supported formats and the evidence each parser was built from
  parse REPORT --tool T         parse REPORT; T is auto or one of the formats
        [--config CFG.json]     required for --tool generic (regex or csv column map)
        [--out violations.json] write the records; without it print a summary only
        [--force]               overwrite --out

Exit codes: 0 parsed (possibly zero violations), 1 error, 2 the format was not
recognized (auto) or no line matched although the file is not empty.

Standard library only; all files are read and written as UTF-8.

Examples:
  vlsit_lint_parse.py parse phase_01/moresimple.rpt --tool auto --out phase_01/violations.json
  vlsit_lint_parse.py parse lint.log --tool generic --config my_tool.json --out v.json
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

SEVERITIES = ("fatal", "error", "warning", "info")

SEV_MAP = {
    "fatal": "fatal", "f": "fatal",
    "error": "error", "err": "error", "e": "error",
    "warning": "warning", "warn": "warning", "w": "warning",
    "info": "info", "information": "info", "note": "info", "i": "info",
}

# name -> (evidence the parser was built from, short description)
FORMATS = {
    "spyglass": ("tool documentation and public examples of moresimple.rpt; no licensed run here",
                 "SpyGlass Lint moresimple/simple report: [ID] Rule Alias Severity File Line Weight Message"),
    "vcspyglass": ("tool documentation (report_lint -verbose key/value blocks); no licensed run here",
                   "VC SpyGlass Lint report blocks with Tag, Severity, FileName, LineNumber, Description"),
    "verilator": ("real run of Verilator 5.053 (OSS CAD Suite, Windows) on 2026-12-04",
                  "Verilator --lint-only: %Warning-CODE: file:line:col: message"),
    "verible": ("verible-verilog-lint documented output; not run here",
                "Verible lint: file:line:col: message [Style: ...] [rule-name]"),
    "questa": ("Questa documented message format; no licensed run here",
               "Questa vlog/vopt and Questa Lint text messages: ** Warning: file(line): (code) message"),
    "hal": ("Cadence HAL documented log format; no licensed run here",
            "Cadence HAL / Superlint: SEVERITY (RULE): file line: message"),
    "generic": ("user configuration", "any tool, described by a regex with named groups or a CSV column map"),
}


def norm_sev(text):
    key = (text or "").strip().lower()
    return SEV_MAP.get(key, "warning" if key else "info")


def first_object(message):
    m = re.search(r"['\"`]([A-Za-z_][\w$.\[\]:]*)['\"`]", message)
    return m.group(1) if m else ""


def template(message):
    text = re.sub(r"\d+", "#", message)
    return re.sub(r"\s+", " ", text).strip().lower()


def fingerprint(rec):
    base = Path(rec["file"].replace("\\", "/")).name if rec["file"] else ""
    key = "|".join([rec["tool"], rec["rule"].lower(), base.lower(), rec["object"], template(rec["message"])])
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:16]


def make(tool, rule, sev, file, line, message, obj=None):
    message = (message or "").strip()
    rec = {
        "tool": tool, "rule": (rule or "UNKNOWN").strip(), "severity": norm_sev(sev),
        "file": (file or "").strip(), "line": int(line) if str(line or "").isdigit() else 0,
        "object": obj if obj is not None else first_object(message), "message": message,
    }
    rec["fingerprint"] = fingerprint(rec)
    return rec


# ---------------------------------------------------------------- parsers --

SPY_RE = re.compile(r"^\s*\[([\w]+)\]\s+(\S+)\s+(\S+)\s+(Fatal|Error|Warning|Info)\s+(\S+)\s+(\d+)\s+(\d+)\s+(.*)$", re.I)


def parse_spyglass(lines):
    out = []
    for ln in lines:
        m = SPY_RE.match(ln)
        if m:
            out.append(make("spyglass", m.group(2), m.group(4), m.group(5), m.group(6), m.group(8)))
    return out


VC_KEYS = {"tag": "rule", "severity": "severity", "filename": "file", "file": "file",
           "linenumber": "line", "line": "line", "description": "message", "message": "message",
           "signal": "object", "net": "object"}


def parse_vcspyglass(lines):
    out, cur = [], {}

    def flush():
        if cur.get("rule"):
            out.append(make("vcspyglass", cur.get("rule"), cur.get("severity", "warning"), cur.get("file"),
                            cur.get("line"), cur.get("message", ""), cur.get("object")))
        cur.clear()

    for ln in lines:
        m = re.match(r"^\s*([A-Za-z]+)\s*:\s*(.*)$", ln)
        if not m:
            if not ln.strip():
                flush()
            continue
        key = VC_KEYS.get(m.group(1).lower())
        if key is None:
            continue
        if key == "rule" and cur.get("rule"):
            flush()
        cur[key] = m.group(2).strip()
    flush()
    return out


VERILATOR_RE = re.compile(r"^%(Error|Warning)(?:-([A-Z0-9_]+))?:\s*([^:\s][^:]*?):(\d+):(?:\d+:)?\s*(.*)$")


def parse_verilator(lines):
    out = []
    for ln in lines:
        m = VERILATOR_RE.match(ln.strip())
        if m:
            rule = m.group(2) or ("SYNTAX" if m.group(1) == "Error" else "WARNING")
            out.append(make("verilator", rule, m.group(1), m.group(3), m.group(4), m.group(5)))
    return out


VERIBLE_RE = re.compile(r"^(\S[^:]*?):(\d+):(\d+)(?:-\d+)?:\s*(.*?)\s*(?:\[([\w-]+)\])?\s*$")


def parse_verible(lines):
    out = []
    for ln in lines:
        m = VERIBLE_RE.match(ln.strip())
        if not m:
            continue
        msg, rule = m.group(4), m.group(5)
        if rule is None and "syntax error" in msg.lower():
            out.append(make("verible", "syntax-error", "error", m.group(1), m.group(2), msg))
        elif rule:
            msg = re.sub(r"\s*\[Style:[^\]]*\]\s*$", "", msg)
            out.append(make("verible", rule, "warning", m.group(1), m.group(2), msg))
    return out


QUESTA_RE = re.compile(r"^\*\*\s*(Fatal|Error|Warning|Note)(?:\s*\(suppressible\))?:\s*(?:\(([\w-]+)\)\s*)?"
                       r"(?:(\S+?)\((\d+)\):\s*)?(?:\(([\w-]+)\)\s*)?(.*)$", re.I)


def parse_questa(lines):
    out = []
    for ln in lines:
        m = QUESTA_RE.match(ln.strip())
        if not m:
            continue
        rule = m.group(5) or m.group(2) or "QUESTA"
        out.append(make("questa", rule, m.group(1), m.group(3), m.group(4), m.group(6)))
    return out


HAL_RE = re.compile(r"^\s*(ERROR|WARNING|NOTE|INFO|FATAL)\s*\(([\w.-]+)\)\s*:?\s*(\S+?)[\s,:(]+(\d+)\)?\s*[:,]?\s*(.*)$", re.I)


def parse_hal(lines):
    out = []
    for ln in lines:
        m = HAL_RE.match(ln)
        if m:
            out.append(make("hal", m.group(2), m.group(1), m.group(3), m.group(4), m.group(5)))
    return out


def parse_generic(path, lines, cfg):
    out = []
    tool = cfg.get("tool", "generic")
    if cfg.get("csv"):
        cmap = cfg["csv"]
        with open(path, encoding="utf-8", errors="replace", newline="") as fh:
            for row in csv.DictReader(fh, delimiter=cfg.get("delimiter", ",")):
                g = {k: row.get(v, "") for k, v in cmap.items()}
                out.append(make(tool, g.get("rule"), g.get("severity") or cfg.get("default_severity", "warning"),
                                g.get("file"), g.get("line"), g.get("message"), g.get("object") or None))
        return out
    rx = re.compile(cfg["regex"])
    for ln in lines:
        m = rx.search(ln)
        if m:
            g = m.groupdict()
            out.append(make(tool, g.get("rule"), g.get("severity") or cfg.get("default_severity", "warning"),
                            g.get("file"), g.get("line"), g.get("message"), g.get("object") or None))
    return out


PARSERS = {"spyglass": parse_spyglass, "vcspyglass": parse_vcspyglass, "verilator": parse_verilator,
           "verible": parse_verible, "questa": parse_questa, "hal": parse_hal}


def detect(lines):
    head = "\n".join(lines[:400])
    if re.search(r"^%(Warning|Error)", head, re.M):
        return "verilator"
    if re.search(r"^\*\*\s*(Error|Warning|Note|Fatal)", head, re.M):
        return "questa"
    if re.search(r"^\s*Tag\s*:", head, re.M) and re.search(r"FileName\s*:", head):
        return "vcspyglass"
    if any(SPY_RE.match(x) for x in lines[:400]):
        return "spyglass"
    if any(HAL_RE.match(x) for x in lines[:400]):
        return "hal"
    if any(VERIBLE_RE.match(x.strip()) and re.search(r"\[[\w-]+\]\s*$", x) for x in lines[:400]):
        return "verible"
    return None


def parse_file(path, tool, cfg=None):
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    if tool == "auto":
        tool = detect(lines)
        if tool is None:
            return None, [], lines
    if tool == "generic":
        return tool, parse_generic(path, lines, cfg or {}), lines
    return tool, PARSERS[tool](lines), lines


def summary(recs):
    counts = {s: 0 for s in SEVERITIES}
    for r in recs:
        counts[r["severity"]] += 1
    return "total %d (%s)" % (len(recs), ", ".join("%s %d" % (s, counts[s]) for s in SEVERITIES))


def action_formats(_args):
    for name, (evidence, desc) in FORMATS.items():
        print("%-11s %s  [built from: %s]" % (name, desc, evidence))
    return 0


def action_parse(args):
    rpt = Path(args.report)
    if not rpt.is_file():
        print("ERROR: report not found: %s" % rpt)
        return 1
    cfg = None
    if args.tool == "generic":
        if not args.config:
            print("ERROR: --tool generic needs --config with a 'regex' or a 'csv' column map")
            return 1
        cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    tool, recs, lines = parse_file(rpt, args.tool, cfg)
    if tool is None:
        print("ERROR: format not recognized; pass --tool or use --tool generic with --config")
        return 2
    if not recs and any(ln.strip() for ln in lines) and args.tool != "auto":
        print("WARN: no line matched the %s format in %s; check the format or the report file" % (tool, rpt))
    if args.out:
        out = Path(args.out)
        if out.exists() and not args.force:
            print("ERROR: %s already exists; pass --force to overwrite it" % out)
            return 1
        out.parent.mkdir(parents=True, exist_ok=True)
        data = {"report": str(rpt), "tool": tool, "parser_evidence": FORMATS[tool][0], "violations": recs}
        out.write_text(json.dumps(data, indent=1), encoding="utf-8")
        print("OK: %s parser, %s -> %s" % (tool, summary(recs), out))
    else:
        print("OK: %s parser, %s" % (tool, summary(recs)))
    return 0 if recs or not any(ln.strip() for ln in lines) else 2


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("formats", help="list the supported formats")
    p = sub.add_parser("parse", help="parse a report")
    p.add_argument("report")
    p.add_argument("--tool", default="auto", choices=["auto"] + list(FORMATS))
    p.add_argument("--config")
    p.add_argument("--out")
    p.add_argument("--force", action="store_true")
    args = ap.parse_args()
    return {"formats": action_formats, "parse": action_parse}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
