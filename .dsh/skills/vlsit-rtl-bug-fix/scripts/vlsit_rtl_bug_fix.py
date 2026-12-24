#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_rtl_bug_fix.py
# Function : mechanical steps of one RTL bug fix - intake, cross-reference, similar-pattern
#            sweep, copy sync, lint diff, testcase ledger and closing check
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Mechanical steps of one Register-Transfer Level (RTL) bug fix.

Actions:
  check        report whether this machine is ready (read-only)
  intake       read one bug table of a step bug report and gate on the engineer decision
  xref         list where each signal is declared, assigned, read and connected
  similar      search RTL for a regex outside comments, grouped by file
  sync         compare an RTL file with its copies by SHA-256
  lint-diff    compare a baseline lint log with a new one; new warnings fail
  runs add     append one simulation run to the testcase ledger (at most 5 testcase IDs)
  runs check   check the ledger: budget, every after-fix run passes, fail-before/pass-after pair
  close-check  check that a bug may be closed: decision, ledger pair, commit and run IDs

Exit codes: 0 success, 1 check failed or error (the reason is printed), 2 usage error,
3 a prerequisite is missing, 4 a gate refused the step (decision not Fix RTL, budget used).

Standard library only. Text files are read and written as UTF-8.

Examples:
  vlsit_rtl_bug_fix.py intake bug_report/vlsit_demo_verification.md --bug BUG-002
  vlsit_rtl_bug_fix.py xref rtl --signal reg_sw_rst_pend --signal i_rst_n_sw
  vlsit_rtl_bug_fix.py similar rtl --pattern "ENUM_ST_REL"
  vlsit_rtl_bug_fix.py sync rtl/m_wr.sv sim/dut/m_wr.sv
  vlsit_rtl_bug_fix.py lint-diff lint_before.log lint_after.log
  vlsit_rtl_bug_fix.py runs add --ledger fix_runs.json --test TEST-010 --config CFG-BASE
      --seed 1 --rtl before --result FAIL --run-id r1
  vlsit_rtl_bug_fix.py close-check bug_report/vlsit_demo_verification.md --bug BUG-002 --ledger fix_runs.json
"""
import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

MAX_TESTS = 5
RTL_SUFFIXES = (".sv", ".v", ".svh", ".vh")
DECISIONS = ("Pending", "Fix RTL", "Fix SDC", "Fix setup", "Update document", "Waive", "Need more info",
             "Ignore (waive)")          # the last one is the older spelling of Waive
REQUIRED = ("ID", "Title", "Testcase", "Seed", "Reproduction", "Symptom", "Expected",
            "Root-cause analysis", "Classification", "Proposed action",
            "Engineer Confirmation", "Status")
FILE_LINE = re.compile(r"[\w./\\-]+\.\w+:\d+")
COMMIT = re.compile(r"\b[0-9a-f]{7,40}\b")


def read(path):
    return Path(path).read_text(encoding="utf-8")


# ----------------------------------------------------------------- bug report

def bug_table(text, bug):
    """Return the field dictionary of one '### BUG-NNN' table, or None."""
    head = re.search(r"^###\s+%s\b.*$" % re.escape(bug), text, re.M)
    if not head:
        return None
    body = text[head.end():]
    stop = re.search(r"^#{1,3}\s", body, re.M)
    body = body[:stop.start()] if stop else body
    fields = {}
    for line in body.splitlines():
        cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        if len(cells) >= 2 and cells[0] != "Field" and cells[0] and not set(cells[0]) <= set("-:"):
            fields[cells[0]] = "|".join(cells[1:]).strip()
    return fields


def index_row(text, bug):
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[0] == bug and len(cells) >= 7:
            return cells
    return None


def action_intake(args):
    text = read(args.report)
    fields = bug_table(text, args.bug)
    if fields is None:
        print("ERROR: no '### %s' table in %s" % (args.bug, args.report))
        return 1
    missing = [f for f in REQUIRED if not fields.get(f)]
    for name in ("Testcase", "Seed", "Reproduction", "Classification", "Engineer Confirmation", "Status"):
        print("%-22s %s" % (name + ":", fields.get(name, "")[:160]))
    refs = sorted(set(FILE_LINE.findall(fields.get("Root-cause analysis", ""))))
    print("%-22s %s" % ("Root-cause refs:", ", ".join(refs) if refs else "none"))
    if missing:
        print("ERROR: missing fields: %s" % ", ".join(missing))
        return 1
    decision = fields["Engineer Confirmation"]
    if decision not in DECISIONS:
        print("ERROR: unknown Engineer Confirmation '%s'" % decision)
        return 1
    if decision != "Fix RTL":
        print("GATE: decision is '%s'; RTL must not be edited for this bug" % decision)
        return 4
    print("RESULT: READY %s (Fix RTL)" % args.bug)
    return 0


# ----------------------------------------------------------------- RTL helpers

def strip_comments(text):
    """Blank comments but keep line numbers."""
    text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def rtl_files(paths):
    out = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out += sorted(f for f in p.rglob("*") if f.suffix in RTL_SUFFIXES)
        elif p.is_file():
            out.append(p)
    return out


BLOCK = re.compile(r"\b(always_ff|always_comb|always_latch|always|assign|initial)\b"
                   r"(?:.*?\bbegin\s*:\s*(\w+))?")
DECL = re.compile(r"^\s*(input|output|inout|logic|wire|reg|bit|localparam|parameter)\b")


def classify(line, sig):
    if DECL.match(line):
        return "decl"
    if re.search(r"\.\w+\s*\(\s*%s\b" % re.escape(sig), line):
        return "connect"
    lhs = re.search(r"(?:^|[;\s(])%s\s*(\[[^\]]*\])?\s*(<=|=)(?!=)" % re.escape(sig), line)
    if lhs and not re.match(r"\s*(if|else if|while|assert)\b", line):
        return "assign"
    return "read"


def action_xref(args):
    files = rtl_files(args.paths)
    if not files:
        print("ERROR: no RTL files under %s" % ", ".join(args.paths))
        return 1
    total = 0
    for sig in args.signal:
        pat = re.compile(r"(?<![\w$.])%s\b" % re.escape(sig))
        rows = []
        for f in files:
            block = "-"
            for num, line in enumerate(strip_comments(read(f)).splitlines(), 1):
                b = BLOCK.search(line)
                if b:
                    block = b.group(2) or b.group(1)
                if pat.search(line):
                    rows.append((f.name, num, classify(line, sig), block, line.strip()[:90]))
        total += len(rows)
        kinds = Counter(r[2] for r in rows)
        print("== %s: %s" % (sig, ", ".join("%s %d" % kv for kv in sorted(kinds.items())) or "not found"))
        for name, num, kind, block, src in rows:
            print("  %s:%d  %-7s %-24s %s" % (name, num, kind, block, src))
        if rows and not kinds.get("assign"):
            print("  NOTE: no assignment found; %s is an input or driven elsewhere" % sig)
    for f in files:
        params = [n for n, l in enumerate(strip_comments(read(f)).splitlines(), 1)
                  if re.search(r"\b(generate|if\s*\(\s*PARA_\w+|PARA_\w+\s*[!=]=)", l)]
        if params:
            print("== parameter branches in %s: lines %s" % (f.name, ", ".join(map(str, params[:20]))))
    print("RESULT: %d references in %d files" % (total, len(files)))
    return 0


def action_similar(args):
    files = rtl_files(args.paths)
    if not files:
        print("ERROR: no RTL files under %s" % ", ".join(args.paths))
        return 1
    pats = [re.compile(p) for p in args.pattern]
    hits = 0
    for f in files:
        found = [(n, l.strip()) for n, l in enumerate(strip_comments(read(f)).splitlines(), 1)
                 if any(p.search(l) for p in pats)]
        if found:
            print("== %s (%d)" % (f, len(found)))
            for n, src in found[:args.limit]:
                print("  %d: %s" % (n, src[:100]))
            hits += len(found)
    print("RESULT: %d hits in %d files" % (hits, len(files)))
    return 0


# ----------------------------------------------------------------- sync and lint

def sha(path):
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def action_sync(args):
    if not Path(args.source).is_file():
        print("ERROR: not found: %s" % args.source)
        return 1
    ref = sha(args.source)
    bad = 0
    for copy in args.copies:
        if not Path(copy).is_file():
            print("MISSING %s" % copy)
            bad += 1
        elif sha(copy) != ref:
            print("DIFFERS %s" % copy)
            bad += 1
        else:
            print("SAME    %s" % copy)
    print("RESULT: %s (%s %s)" % ("FAIL" if bad else "PASS", args.source, ref[:12]))
    return 1 if bad else 0


LINT = re.compile(r"%?(Warning|Error)(?:-(\w+))?:?\s*([\w./\\:-]+?\.\w+):\d+(?::\d+)?:?\s*(.*)", re.I)


def lint_keys(path):
    """Warnings keyed by severity, code, file name and message, ignoring line numbers."""
    keys = Counter()
    for line in read(path).splitlines():
        m = LINT.search(line)
        if not m or "Exiting due to" in line:
            continue
        sev, code, fname, msg = m.groups()
        msg = re.sub(r"\d+", "N", msg.strip())
        keys[(sev.capitalize(), code or "-", re.split(r"[\\/]", fname)[-1], msg)] += 1
    return keys


def action_lint_diff(args):
    for p in (args.baseline, args.new):
        if not Path(p).is_file():
            print("ERROR: not found: %s" % p)
            return 1
    old, new = lint_keys(args.baseline), lint_keys(args.new)
    added, fixed = new - old, old - new
    for key, n in sorted(added.items()):
        print("NEW     %s-%s %s: %s (x%d)" % (key + (n,)))
    for key, n in sorted(fixed.items()):
        print("FIXED   %s-%s %s: %s (x%d)" % (key + (n,)))
    print("RESULT: %s baseline=%d new=%d added=%d fixed=%d" % (
        "FAIL" if added else "PASS", sum(old.values()), sum(new.values()),
        sum(added.values()), sum(fixed.values())))
    return 1 if added else 0


# ----------------------------------------------------------------- ledger

def load_ledger(path):
    p = Path(path)
    return json.loads(read(p)) if p.is_file() else {"max_tests": MAX_TESTS, "runs": []}


def ledger_problems(ledger):
    runs = ledger["runs"]
    problems = []
    tests = sorted({r["test"] for r in runs})
    if len(tests) > MAX_TESTS:
        problems.append("%d testcase IDs exceed the budget of %d" % (len(tests), MAX_TESTS))
    failing = [r["run_id"] for r in runs if r["rtl"] == "after" and r["result"] != "PASS"]
    if failing:
        problems.append("after-fix runs not passing: %s" % ", ".join(failing))
    pairs = []
    for b in runs:
        if b["rtl"] == "before" and b["result"] == "FAIL":
            for a in runs:
                if a["rtl"] == "after" and a["result"] == "PASS" and \
                        (a["test"], a["config"], a["seed"]) == (b["test"], b["config"], b["seed"]):
                    pairs.append((b, a))
    if not pairs:
        problems.append("no fail-before/pass-after pair on the same test, config and seed")
    return tests, pairs, problems


def action_runs(args):
    ledger = load_ledger(args.ledger)
    if args.runs_action == "add":
        if any(r["run_id"] == args.run_id for r in ledger["runs"]):
            print("ERROR: run ID %s is already in the ledger" % args.run_id)
            return 1
        tests = {r["test"] for r in ledger["runs"]}
        if args.test not in tests and len(tests) >= MAX_TESTS:
            print("GATE: budget of %d testcase IDs used (%s); no large regression" % (
                MAX_TESTS, ", ".join(sorted(tests))))
            return 4
        ledger["runs"].append({"run_id": args.run_id, "test": args.test, "config": args.config,
                               "seed": str(args.seed), "rtl": args.rtl, "result": args.result})
        Path(args.ledger).write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
        print("OK: %s %s %s seed %s %s-fix %s (testcases %d/%d)" % (
            args.run_id, args.test, args.config, args.seed, args.rtl, args.result,
            len(tests | {args.test}), MAX_TESTS))
        return 0
    if not Path(args.ledger).is_file():
        print("ERROR: ledger not found: %s" % args.ledger)
        return 1
    tests, pairs, problems = ledger_problems(ledger)
    for b, a in pairs:
        print("PAIR    %s %s seed %s: %s FAIL -> %s PASS" % (b["test"], b["config"], b["seed"],
                                                          b["run_id"], a["run_id"]))
    for p in problems:
        print("ERROR: %s" % p)
    print("RESULT: %s runs=%d testcases=%d/%d pairs=%d" % (
        "FAIL" if problems else "PASS", len(ledger["runs"]), len(tests), MAX_TESTS, len(pairs)))
    return 1 if problems else 0


def action_close_check(args):
    text = read(args.report)
    fields = bug_table(text, args.bug)
    if fields is None:
        print("ERROR: no '### %s' table in %s" % (args.bug, args.report))
        return 1
    problems = []
    if fields.get("Engineer Confirmation") != "Fix RTL":
        problems.append("Engineer Confirmation is '%s', not 'Fix RTL'" % fields.get("Engineer Confirmation"))
    resolution = fields.get("Resolution", "")
    cited = resolution + " " + fields.get("Evidence", "")
    if not COMMIT.search(resolution):
        problems.append("Resolution names no commit hash")
    if not Path(args.ledger).is_file():
        problems.append("ledger not found: %s" % args.ledger)
    else:
        _, pairs, ledger_errs = ledger_problems(load_ledger(args.ledger))
        problems += ledger_errs
        if pairs and not any(b["run_id"] in cited and a["run_id"] in cited for b, a in pairs):
            problems.append("Resolution or Evidence does not name the run IDs of a ledger pair")
    row = index_row(text, args.bug)
    status = fields.get("Status", "")
    if row and row[-1] != status:
        problems.append("index Status '%s' differs from the bug table '%s'" % (row[-1], status))
    for p in problems:
        print("ERROR: %s" % p)
    print("RESULT: %s %s status=%s" % ("FAIL" if problems else "PASS", args.bug, status or "-"))
    return 1 if problems else 0


def action_check(_args):
    if sys.version_info < (3, 8):
        print("NOT READY\nmissing: Python 3.8 or later")
        return 3
    print("READY")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check", help="report whether this machine is ready")
    p = sub.add_parser("intake", help="read one bug and gate on the engineer decision")
    p.add_argument("report")
    p.add_argument("--bug", required=True)
    p = sub.add_parser("xref", help="cross-reference signals in RTL")
    p.add_argument("paths", nargs="+")
    p.add_argument("--signal", action="append", required=True)
    p = sub.add_parser("similar", help="search RTL outside comments")
    p.add_argument("paths", nargs="+")
    p.add_argument("--pattern", action="append", required=True)
    p.add_argument("--limit", type=int, default=12)
    p = sub.add_parser("sync", help="compare an RTL file with its copies")
    p.add_argument("source")
    p.add_argument("copies", nargs="+")
    p = sub.add_parser("lint-diff", help="compare baseline and new lint logs")
    p.add_argument("baseline")
    p.add_argument("new")
    p = sub.add_parser("runs", help="testcase ledger")
    rs = p.add_subparsers(dest="runs_action", required=True)
    a = rs.add_parser("add")
    a.add_argument("--ledger", required=True)
    a.add_argument("--test", required=True)
    a.add_argument("--config", required=True)
    a.add_argument("--seed", required=True)
    a.add_argument("--rtl", choices=("before", "after"), required=True)
    a.add_argument("--result", choices=("PASS", "FAIL"), required=True)
    a.add_argument("--run-id", required=True)
    c = rs.add_parser("check")
    c.add_argument("--ledger", required=True)
    p = sub.add_parser("close-check", help="check the closing rules of one bug")
    p.add_argument("report")
    p.add_argument("--bug", required=True)
    p.add_argument("--ledger", required=True)
    return parser


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    handlers = {"check": action_check, "intake": action_intake, "xref": action_xref,
                "similar": action_similar, "sync": action_sync, "lint-diff": action_lint_diff,
                "runs": action_runs, "close-check": action_close_check}
    try:
        return handlers[args.action](args)
    except (OSError, ValueError, KeyError) as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
