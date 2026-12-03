#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lint_check.py
# Function : Check the lint review report of the current phase against the rules and freeze it when it passes
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check the lint review report of the current phase and freeze it when it passes.

Checks (each line printed as PASS or FAIL with the rule ID):
  R-002  the RTL fingerprint still equals the one recorded when the phase opened
  R-011  every closed phase section is unchanged since it was checked
  R-013  the statistics block equals the one computed from stats.json
  R-013  the ledger lint_violations.csv agrees with stats.json
  R-013  the overview table equals the one computed from the state
  R-014  every violation of the phase belongs to exactly one group shown in the report
  R-015  no FILL marker is left in the phase section
  R-016  every group has a known verdict, an explanation, RTL evidence with file:line,
         at least two options, a recommendation and a risk
  R-010  the log assessment is written when the log scan found blocking or degrading lines

On PASS the section hash is stored in lint_state.json, which allows the next
phase to be opened when the designer submits revised RTL.

Actions:
  check --out DIR [--no-freeze]

Exit codes: 0 PASS, 1 FAIL or error.

Example:
  vlsit_lint_check.py check --out lint_review
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_lint_phase as P  # noqa: E402

FIELDS = ["Verdict", "Explanation", "RTL evidence", "Recommendation", "Risk if left unresolved"]


def check(out, freeze):
    out = Path(out)
    st = P.load_state(out)
    if not st["phases"]:
        print("FAIL: no phase")
        return 1
    ph = st["phases"][-1]
    n, col = ph["n"], P.pname(ph["n"])
    pd = P.phase_dir(out, n)
    text = (out / P.REPORT).read_text(encoding="utf-8")
    results = []

    def res(rule, ok, msg):
        results.append(ok)
        print("%s %s %s" % ("PASS" if ok else "FAIL", rule, msg))

    combined, _h, _m = P.fingerprint_rtl(st)
    res("R-002", combined == ph["rtl_sha"], "RTL fingerprint %s the phase record" % ("equals" if combined == ph["rtl_sha"] else
        "differs from (the RTL changed after the run: if the designer changed it, the analysis is stale - open the next phase; the skill itself must never edit RTL)"))
    for old in st["phases"][:-1]:
        sec = P.section_text(text, old["n"])
        ok = sec is not None and P.sha_text(sec) == old.get("section_sha")
        res("R-011", ok, "closed section %s %s" % (P.pname(old["n"]), "unchanged" if ok else "is missing or was edited after closure"))
    sec = P.section_text(text, n)
    if sec is None:
        res("R-015", False, "section %s not found; run vlsit_lint_phase.py skeleton" % col)
        return 1
    stats = json.loads((pd / "stats.json").read_text(encoding="utf-8"))
    res("R-013", P.stats_block(stats, n) in sec, "statistics block of %s matches stats.json" % col)
    res("R-013", P.trend_block(st) in text, "overview table matches lint_state.json (refresh with skeleton --force if not)")
    with open(out / P.LEDGER, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    led = {k: sum(1 for r in rows if r.get(col) == k) for k in ("new", "remaining", "reopened", "fixed")}
    total = led["new"] + led["remaining"] + led["reopened"]
    ok = led == stats["delta"] and total == stats["total"]
    res("R-013", ok, "ledger counts %s (total %d) vs stats %s (total %d)" % (led, total, stats["delta"], stats["total"]))
    groups = json.loads((pd / "groups.json").read_text(encoding="utf-8"))["groups"]
    vids = [v for g in groups for v in g["vids"]]
    nviol = len(json.loads((pd / "violations.json").read_text(encoding="utf-8"))["violations"])
    missing_heads = [g["id"] for g in groups if ("#### %s-%s " % (col, g["id"])) not in sec]
    ok = len(vids) == len(set(vids)) == nviol and not missing_heads
    res("R-014", ok, "%d violations in %d groups%s" % (nviol, len(groups), ("; groups missing from report: %s" % missing_heads[:10]) if missing_heads else ""))
    fills = sec.count("<!-- FILL")
    res("R-015", fills == 0, "%d FILL markers left in %s" % (fills, col))
    blocks = re.split(r"(?m)^#### ", sec)[1:]
    bad = []
    for b in blocks:
        head = b.splitlines()[0].split()[0]
        b = b.split("\n### ")[0]
        probs = []
        for f in FIELDS:
            m = re.search(r"\*\*%s:\*\*\s*(.+)" % re.escape(f), b)
            if not m or not m.group(1).strip() or "FILL" in m.group(1):
                probs.append(f)
        m = re.search(r"\*\*Verdict:\*\*\s*`?([\w-]+)", b)
        if not m or m.group(1) not in P.VERDICTS:
            probs.append("verdict not in %s" % "|".join(P.VERDICTS))
        m = re.search(r"\*\*RTL evidence:\*\*\s*(.+)", b)
        if m and not re.search(r"[\w./\\-]+:\d+", m.group(1)):
            probs.append("RTL evidence without file:line")
        opts = re.findall(r"(?m)^\s+-\s+[A-Z]\.\s+\S", b)
        if len(opts) < 2:
            probs.append("fewer than two options")
        if probs:
            bad.append("%s (%s)" % (head, ", ".join(probs)))
    res("R-016", not bad, "group analysis complete" if not bad else "incomplete: %s" % "; ".join(bad[:8]))
    scan = stats.get("log_scan", {})
    if scan and scan.get("verdict") != "CLEAN":
        m = re.search(r"### %s\.2 Log analysis(.*?)### %s\.3" % (col, col), sec, re.S)
        body = m.group(1) if m else ""
        prose = [ln for ln in body.splitlines() if ln.strip() and not ln.startswith("|") and not ln.startswith("Log scan:")]
        res("R-010", bool(prose), "log scan %s: assessment %s" % (scan["verdict"], "written" if prose else "missing"))
    ok_all = all(results)
    if ok_all and freeze:
        ph["checked"] = True
        ph["section_sha"] = P.sha_text(sec)
        P.save_state(out, st)
    print("RESULT: %s (%d checks, %d failed)%s" % ("PASS" if ok_all else "FAIL", len(results), results.count(False),
          "; %s frozen, waiting for revised RTL" % col if ok_all and freeze else ""))
    return 0 if ok_all else 1


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    c = sub.add_parser("check")
    c.add_argument("--out", required=True)
    c.add_argument("--no-freeze", action="store_true")
    args = ap.parse_args()
    return check(args.out, not args.no_freeze)


if __name__ == "__main__":
    sys.exit(main())
