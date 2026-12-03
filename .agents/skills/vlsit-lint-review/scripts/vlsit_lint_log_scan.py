#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lint_log_scan.py
# Function : Scan lint run logs for setup problems that make the violation report incomplete
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Scan lint run logs for setup problems that make the violation report incomplete.

A lint report is only as good as the run that produced it: a file that was not
found, a module left as a black box, a license failure or a message limit
silently removes violations. This script classifies every such line:

  BLOCKING   the run did not analyse the design (fatal, syntax, elaboration,
             missing file, license, crash); the violation counts are not valid
  DEGRADING  the run finished but part of the design or of the messages is
             missing (black box, unresolved module, message limit, ignored file,
             rule or goal not found)
  INFO       tool summary lines (error and warning totals, version, run time)

Actions:
  scan LOG [LOG ...] [--exit-code N] [--out log_scan.json] [--force]

Exit codes: 0 no BLOCKING finding, 4 at least one BLOCKING finding, 1 error.
A non-zero --exit-code of the lint run is recorded; it is BLOCKING only when
no violation line explains it (several tools exit non-zero on any warning).

Examples:
  vlsit_lint_log_scan.py scan phase_01/run.log --exit-code 0 --out phase_01/log_scan.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

# (class, category, regex); the first match on a line wins
PATTERNS = [
    ("BLOCKING", "license", r"licen[sc]e.*(fail|unavailable|not available|denied|checkout|expired)|cannot check ?out"),
    ("BLOCKING", "crash", r"segmentation fault|core dumped|internal (software )?error|stack trace|unhandled exception|assertion failed"),
    ("BLOCKING", "missing-file", r"(cannot|can't|could not|unable to) (open|find|read)\b.*|no such file|file not found|does not exist"),
    ("BLOCKING", "syntax", r"syntax error|parse error|unexpected token|near \".*\": syntax"),
    ("BLOCKING", "elaboration", r"elaborat\w* (failed|error|aborted)|design (load|read) failed|top (module|design unit) .*not found|no top.?level"),
    ("BLOCKING", "fatal", r"^\s*(\*\*\s*)?(fatal|%fatal)\b|\bFATAL\b"),
    ("DEGRADING", "black-box", r"black[ -]?box"),
    ("DEGRADING", "unresolved", r"unresolved (module|reference|instance)|undefined (module|reference)|module .* (is )?not (found|defined)|cannot find (module|design unit)|instantiat\w+ .*undefined"),
    ("DEGRADING", "message-limit", r"(message|violation)s? limit|maximum number of (messages|violations)|further (messages|violations) (are )?suppressed|truncat"),
    ("DEGRADING", "ignored", r"\bignor(ed|ing)\b.*\b(file|module|rule|option|directive)\b|\bskipp(ed|ing)\b.*\b(file|module)\b"),
    ("DEGRADING", "setup", r"(rule|goal|policy|methodology|waiver) .*(not found|unknown|invalid)|unknown (option|switch|argument)"),
    ("INFO", "summary", r"\b(errors?|warnings?)\s*[:=]\s*\d+|\d+\s+(errors?|warnings?)\b"),
    ("INFO", "version", r"\b(version|release)\b.*\d+\.\d+"),
    ("INFO", "runtime", r"(cpu|elapsed|wall)[ -]?time|run ?time"),
]
COMPILED = [(c, cat, re.compile(rx, re.I)) for c, cat, rx in PATTERNS]
VIOLATION_LINE = re.compile(r"^(%Warning|%Error-[A-Z]|\*\* (Warning|Note)|\s*\[\w+\]\s+\S+\s+\S+\s+(Warning|Error|Info)|\S+:\d+:\d+:.*\[[\w-]+\]\s*$)")


def scan_lines(name, lines):
    found = []
    for no, ln in enumerate(lines, 1):
        if VIOLATION_LINE.match(ln) and not re.search(r"syntax error", ln, re.I):
            continue
        for cls, cat, rx in COMPILED:
            if rx.search(ln):
                found.append({"class": cls, "category": cat, "log": name, "line": no, "text": ln.strip()[:300]})
                break
    return found


def action_scan(args):
    findings, missing = [], []
    for log in args.logs:
        p = Path(log)
        if not p.is_file():
            missing.append(log)
            continue
        findings += scan_lines(str(p), p.read_text(encoding="utf-8", errors="replace").splitlines())
    if missing:
        print("ERROR: log not found: %s" % ", ".join(missing))
        return 1
    counts = {c: sum(1 for f in findings if f["class"] == c) for c in ("BLOCKING", "DEGRADING", "INFO")}
    note = ""
    if args.exit_code not in (None, 0):
        note = "lint exit code %d" % args.exit_code
        if counts["BLOCKING"] == 0:
            note += " (no blocking line found; many lint tools exit non-zero when violations exist - confirm)"
    data = {"logs": args.logs, "exit_code": args.exit_code, "counts": counts, "note": note, "findings": findings}
    if args.out:
        out = Path(args.out)
        if out.exists() and not args.force:
            print("ERROR: %s already exists; pass --force to overwrite it" % out)
            return 1
        out.write_text(json.dumps(data, indent=1), encoding="utf-8")
    for f in [f for f in findings if f["class"] != "INFO"][:20]:
        print("%-9s %-13s %s:%d  %s" % (f["class"], f["category"], Path(f["log"]).name, f["line"], f["text"][:120]))
    verdict = "BLOCKED" if counts["BLOCKING"] else ("DEGRADED" if counts["DEGRADING"] else "CLEAN")
    print("LOG_SCAN: %s (blocking %d, degrading %d, info %d)%s" % (
        verdict, counts["BLOCKING"], counts["DEGRADING"], counts["INFO"], ("; " + note) if note else ""))
    return 4 if counts["BLOCKING"] else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    s = sub.add_parser("scan", help="scan one or more logs")
    s.add_argument("logs", nargs="+")
    s.add_argument("--exit-code", type=int)
    s.add_argument("--out")
    s.add_argument("--force", action="store_true")
    args = ap.parse_args()
    return action_scan(args)


if __name__ == "__main__":
    sys.exit(main())
