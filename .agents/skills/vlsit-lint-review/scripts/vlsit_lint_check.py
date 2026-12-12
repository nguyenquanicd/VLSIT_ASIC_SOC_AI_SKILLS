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
  R-024  the findings register of the phase has one row per group with a proposed verdict;
         every decided row in any phase has an allowed value, the designer name and a
         YYYY-MM-DD date; with --require-confirmation no row of any phase is Pending

On PASS the section hash is stored in lint_state.json, which allows the next
phase to be opened when the designer submits revised RTL. The hash leaves out the
Engineer Confirmation, Engineer, Date and Resolution cells of the findings register, so
the designer can record a decision in a frozen section.

Actions:
  check --out DIR [--no-freeze] [--require-confirmation]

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
ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def register_problems(sec, col, group_ids, require):
    """Check the findings register of one phase section (rule R-024).

    group_ids is the set of group IDs the register must list (None for a closed phase,
    where only the decisions are checked). Return (problems, confirmed, pending)."""
    header, rows = P.register_table(sec)
    if not header:
        return (["%s has no findings register" % col] if group_ids else []), 0, 0
    lower = [h.lower() for h in header]
    missing = [c for c in P.REGISTER_COLUMNS if c.lower() not in lower]
    if missing:
        return ["%s register has no column %s" % (col, ", ".join(missing))], 0, 0
    ix = {c: lower.index(c.lower()) for c in P.REGISTER_COLUMNS}
    allowed = {c.lower() for c in P.CONFIRMATIONS}
    probs, seen, confirmed, pending = [], set(), 0, 0
    for _j, cells in rows:
        rid = cells[ix["ID"]].strip("` ")
        if not rid:
            continue
        seen.add(rid)
        proposed = cells[ix["Proposed verdict"]].strip("` ")
        if group_ids is not None and not any(proposed.startswith(v) for v in P.VERDICTS):
            probs.append("%s proposed verdict is not one of %s" % (rid, "|".join(P.VERDICTS)))
        decision = cells[ix["Engineer Confirmation"]].strip("` ")
        if not decision or decision.lower() == P.PENDING.lower():
            pending += 1
            if not decision:
                probs.append("%s has an empty Engineer Confirmation; write %s" % (rid, P.PENDING))
            elif require:
                probs.append("%s is still Pending" % rid)
            continue
        if decision.lower() not in allowed:
            probs.append("%s Engineer Confirmation %r is not one of %s or %s"
                         % (rid, decision, ", ".join(P.CONFIRMATIONS), P.PENDING))
            continue
        confirmed += 1
        if cells[ix["Engineer"]].strip() in ("", "-"):
            probs.append("%s is decided without the designer name" % rid)
        if not ISO_DATE.match(cells[ix["Date"]].strip("` ")):
            probs.append("%s is decided without a YYYY-MM-DD date" % rid)
    if group_ids is not None:
        probs += ["%s is not in the register" % g for g in sorted(group_ids - seen)]
        probs += ["the register lists %s, which is not a group of %s" % (g, col) for g in sorted(seen - group_ids)]
    return probs, confirmed, pending


def check(out, freeze, require=False):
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
        ok = sec is not None and P.section_sha(sec) == old.get("section_sha")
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
    probs, confirmed, pending = register_problems(sec, col, {"%s-%s" % (col, g["id"]) for g in groups}, require)
    for old in st["phases"][:-1]:
        old_sec = P.section_text(text, old["n"])
        if old_sec is not None:
            more, c_old, p_old = register_problems(old_sec, P.pname(old["n"]), None, require)
            probs += more
            confirmed, pending = confirmed + c_old, pending + p_old
    res("R-024", not probs, "findings register: designer confirmed %d, pending %d%s" % (
        confirmed, pending, ("; " + "; ".join(probs[:8])) if probs else ""))
    scan = stats.get("log_scan", {})
    if scan and scan.get("verdict") != "CLEAN":
        m = re.search(r"### %s\.2 Log analysis(.*?)### %s\.3" % (col, col), sec, re.S)
        body = m.group(1) if m else ""
        prose = [ln for ln in body.splitlines() if ln.strip() and not ln.startswith("|") and not ln.startswith("Log scan:")]
        res("R-010", bool(prose), "log scan %s: assessment %s" % (scan["verdict"], "written" if prose else "missing"))
    ok_all = all(results)
    if ok_all and freeze:
        ph["checked"] = True
        ph["section_sha"] = P.section_sha(sec)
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
    c.add_argument("--require-confirmation", action="store_true",
                   help="fail while any register row of any phase is Pending (sign-off)")
    args = ap.parse_args()
    return check(args.out, not args.no_freeze, args.require_confirmation)


if __name__ == "__main__":
    sys.exit(main())
