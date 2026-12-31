#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_report.py
# Function : build the detailed formal verification report from the inventory and the tool results, and check it
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Detailed report of a formal run (R-030, R-031).

Actions:
  generate  write the report from the inventory and results.json; the cause analysis of every failed
            property is left as a marked hole that the assistant fills with the counterexample reading
  check     check that every result appears with its tool status, no hole is left, every failed
            property has a counterexample reference and a cause class, and (with --inventory) that the
            requirement verdicts were not edited (R-039)
  compare   compare two results.json files and list weaker, missing and changed results (R-045)

Verdict wording follows the tool: a bounded pass is never called proven, and a pass without a reached
cover is not a pass. Exit codes: 0 pass, 1 findings (compare: a weaker or missing result), 2 bad input.
Standard library only (Python 3.8 or later).
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vlsit_formal_inventory import requirement_verdict  # noqa: E402,F401
from vlsit_formal_constraints import diagnostic

CAUSES = ("DESIGN_BUG_SUSPECTED", "SPECIFICATION_AMBIGUITY", "ASSUMPTION_GAP", "PROPERTY_ERROR", "TOOL_LIMIT")
HOLE = "<<FILL"


def read_inventory(path):
    with open(str(path), encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(handle)]


def items_by_key(inventory, results, key_of):
    """Group the assert and cover rows by requirement or standard clause, with what the run did."""
    groups = {}
    for row in inventory:
        if row["kind"].lower() not in ("assert", "cover"):
            continue
        run = results.get(row["property"], {})
        item = {"plan_id": row["plan_id"], "property": row["property"], "kind": row["kind"].lower(),
                "status": run.get("status", "NOT_RUN"), "notes": row.get("notes", ""),
                "required_depth": row.get("required_depth", ""), "bound": run.get("bound") or row.get("bound", ""),
                "engine": run.get("engine") or row.get("engine", ""), "start_state": run.get("start_state", "")}
        for key in key_of(row):
            groups.setdefault(key, []).append(item)
    return groups


def requirement_ids(row):
    return [x.strip() for x in re.split(r"[;/]", row["requirement"]) if x.strip()]


def verdict_rows(inventory, results):
    groups = items_by_key(inventory, results, requirement_ids)
    return ["| %s | %s | %s |" % (req, requirement_verdict(items), ", ".join(i["property"] for i in items))
            for req, items in sorted(groups.items())]


DIAGNOSTIC_NOTICE = "R-053 diagnostic only. This run provides no formal sign-off or activation coverage."


def report_results(data):
    if not diagnostic(data):
        return data["results"]
    return [dict(row, status="DIAGNOSTIC") for row in data["results"]]


def action_generate(args):
    inventory = read_inventory(args.inventory)
    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    diagnostic_run = diagnostic(data)
    data["results"] = report_results(data)
    results = {r["property"]: r for r in data["results"]}
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    lines = ["# Formal verification report: %s" % args.title, ""]
    if diagnostic_run:
        lines += [DIAGNOSTIC_NOTICE, ""]
    counts = {}
    for r in data["results"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    lines += ["## 1. Summary", "",
              "Tool: `%s`. Run date: %s. Plan: `%s`." % (data.get("tool", ""), data.get("date", ""), args.plan_name), "",
              "| Status | Properties |", "|---|---:|"]
    lines += ["| %s | %d |" % kv for kv in sorted(counts.items())]
    lines += ["", "A `BOUNDED_PASS` holds only up to the checked bound and is not a proof; `NOT_RUN` means the tool did not run the property.", ""]
    record = {}
    for r in data["results"]:
        for key, value in sorted(dict(r.get("run_record") or {}, start_state=r.get("start_state", "")).items()):
            if value and str(value) not in record.setdefault(key, []):
                record[key].append(str(value))
    if data.get("project_sha256"):
        record["project_file_sha256"] = [data["project_sha256"]]
    lines += ["| Run record | Value |", "|---|---|"]
    lines += ["| %s | %s |" % (key, "; ".join(values)) for key, values in sorted(record.items()) if values] or ["| none recorded | - |"]
    lines += ["",
              "## 2. Results per property", "",
              "| Plan ID | Property | Kind | Status | Tool status | Exit | Evidence |", "|---|---|---|---|---|---:|---|"]
    for row in inventory:
        item = results.get(row["property"])
        if row["kind"].lower() == "assume":
            lines.append("| %s | %s | assume | USED AS ASSUMPTION | - | - | - |" % (row["plan_id"], row["property"]))
        elif item:
            lines.append("| %s | %s | %s | %s | %s | %s | %s |" % (row["plan_id"], row["property"], row["kind"], item["status"],
                         item["tool_status"] or "-", item["exit_code"], item.get("evidence") or "-"))
        else:
            lines.append("| %s | %s | %s | NOT_RUN | - | - | - |" % (row["plan_id"], row["property"], row["kind"]))
    lines += ["", "## 3. Verdict per requirement", "", "| Requirement | Verdict | Properties |", "|---|---|---|"]
    lines += verdict_rows(inventory, results)
    lines += ["", "`VACUOUS`: a paired cover is unreachable. `ACTIVATION UNCHECKED`: a paired cover is missing, not reached, "
              "reached beyond the bound or run from any state. `BOUND SHORT`: the bound is below the required depth. None "
              "of the three is a pass (R-039, R-043).",
              "", "## 4. Compliance with the standards", "",
              "| Standard clause | Properties | Verdict |", "|---|---|---|"]
    clauses = items_by_key([r for r in inventory if r["source"].lower() == "standard"], results, lambda r: [r["clause"]])
    for clause, items in sorted(clauses.items()):
        lines.append("| %s | %s | %s |" % (clause, ", ".join(i["property"] for i in items), requirement_verdict(items)))
    if not clauses:
        lines.append("| none: state in the plan which limitation of the specification excludes the standard (R-009) | - | - |")
    failed = [r for r in data["results"] if r["status"] in ("FAILED", "TOOL_FAIL")]
    lines += ["", "## 5. Failures and counterexamples", ""]
    if not failed:
        lines.append("No property failed in this run.")
    for r in failed:
        lines += ["### %s" % r["property"], "",
                  "- Tool status: `%s`; evidence: `%s`." % (r["tool_status"], r.get("evidence") or r.get("bundle") or "-"),
                  "- Counterexample reading: %s describe the trace step by step (inputs, the state at the violation, the clause)>>" % HOLE,
                  "- Cause class: %s one of %s>>" % (HOLE, ", ".join(CAUSES)),
                  "- Suggested action for the user: %s>>" % HOLE, ""]
    lines += ["## 6. Assumptions used", ""]
    used = sorted({a for r in data["results"] for a in r.get("assumptions", [])})
    lines.append(", ".join("`%s`" % a for a in used) if used else "The tool reported no assumption.")
    lines += ["", "## 7. Not run, inconclusive and excluded", ""]
    other = [r for r in data["results"] if r["status"] in ("INCONCLUSIVE", "INCONSISTENT_ASSUMPTIONS", "ERROR", "COVER_NOT_FOUND", "UNREACHABLE")
             or r["status"].startswith("OTHER")]
    for r in other:
        lines.append("- `%s`: %s (tool status `%s`, exit %s)" % (r["property"], r["status"], r["tool_status"] or "-", r["exit_code"]))
    for row in inventory:
        if row["kind"].lower() in ("assert", "cover") and row["property"] not in results:
            lines.append("- `%s`: NOT_RUN" % row["property"])
    lines += ["", "## 8. Limits of this report", "",
              "- A result holds for the formal configuration, engine and bound of the plan only; a bounded result says nothing about longer behavior.",
              "- The properties follow the specification, not the RTL, and the proof covers the assumptions listed in section 6.",
              "- %s state anything else that limits the conclusion>>" % HOLE, ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    print("WROTE %s (%d result(s), %d failed, %d hole(s) to fill)" % (out, len(data["results"]), len(failed), len(failed) * 3 + 1))
    return 0


def action_check(args):
    text = Path(args.report).read_text(encoding="utf-8")
    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    findings = []
    diagnostic_run = diagnostic(data)
    data["results"] = report_results(data)
    if diagnostic_run and (DIAGNOSTIC_NOTICE not in text or not args.inventory):
        findings.append("R-053 diagnostic report needs its exclusion notice and --inventory")
    for r in data["results"]:
        if "`%s`" % r["property"] not in text and r["property"] not in text:
            findings.append("property %s is not in the report (R-030)" % r["property"])
        elif diagnostic_run and not re.search(r"\|\s*%s\s*\|[^|\n]*\|\s*DIAGNOSTIC\s*\|" % re.escape(r["property"]), text):
            findings.append("R-053 property %s must be reported as DIAGNOSTIC" % r["property"])
        elif r["status"] != "NOT_RUN" and not re.search(r"\|\s*%s\s*\|\s*%s\s*\|" % (re.escape(r["property"]), re.escape(r["status"])), text) \
                and not re.search(re.escape(r["property"]) + r".*" + re.escape(r["status"]), text):
            findings.append("property %s does not show its status %s (R-030)" % (r["property"], r["status"]))
    for hole in re.findall(re.escape(HOLE) + r"[^>]*>>", text):
        findings.append("a hole is left: %s" % hole[:60])
    for r in data["results"]:
        if r["status"] in ("FAILED", "TOOL_FAIL"):
            section = re.search(r"###\s+%s\b(.*?)(?=\n###|\n## |\Z)" % re.escape(r["property"]), text, re.S)
            if not section:
                findings.append("failed property %s has no failure section (R-031)" % r["property"])
            elif not any(c in section.group(1) for c in CAUSES):
                findings.append("failed property %s has no cause class (R-031)" % r["property"])
    if re.search(r"BOUNDED_PASS[^\n]*\b(proven|PROVEN)\b", text):
        findings.append("a bounded pass is called proven (R-030)")
    if args.inventory:
        results = {r["property"]: r for r in data["results"]}
        for line in verdict_rows(read_inventory(args.inventory), results):
            if line not in text.split("\n"):
                findings.append("the verdict row differs from the tool results (R-039): %s" % line)
    for finding in findings:
        print("ERROR %s" % finding)
    print("RESULT: %s (%d finding(s))" % ("FAIL" if findings else "PASS", len(findings)))
    return 1 if findings else 0


STRENGTH = {"PROVEN": 4, "COVERED": 4, "TOOL_PASS": 4, "BOUNDED_PASS": 3, "NO_VIOLATION": 3}


def compare_results(old, new):
    """Return (weaker or missing lines, changed lines) between two results dictionaries (R-045)."""
    weaker, changed = [], []
    after = {r["property"]: r for r in report_results(new)}
    before = {r["property"]: r for r in report_results(old)}
    for name, was in sorted(before.items()):
        now = after.get(name)
        if now is None:
            weaker.append("%s: %s before, not run now" % (name, was["status"]))
            continue
        if was["status"] != now["status"]:
            line = "%s: %s before, %s now" % (name, was["status"], now["status"])
            (weaker if STRENGTH.get(now["status"], 0) < STRENGTH.get(was["status"], 0) else changed).append(line)
        for key in ("engine", "bound", "mode", "start_state"):
            if str(was.get(key, "")) != str(now.get(key, "")):
                changed.append("%s: %s %r before, %r now" % (name, key, was.get(key, ""), now.get(key, "")))
        old_profile = (was.get("run_record") or {}).get("semantic_profile", "")
        new_profile = (now.get("run_record") or {}).get("semantic_profile", "")
        if old_profile != new_profile:
            changed.append("%s: profile %r before, %r now" % (name, old_profile, new_profile))
    changed += ["%s: new property (%s)" % (name, after[name]["status"]) for name in sorted(set(after) - set(before))]
    return weaker, changed


def action_compare(args):
    try:
        old, new = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (args.old, args.new))
    except (OSError, ValueError) as error:
        print("ERROR cannot read the results: %s" % error)
        return 2
    weaker, changed = compare_results(old, new)
    for line in weaker:
        print("WEAKER %s" % line)
    for line in changed:
        print("CHANGED %s" % line)
    print("RESULT: %s (%d weaker, %d changed)" % ("FAIL" if weaker else "PASS", len(weaker), len(changed)))
    return 1 if weaker else 0


def main():
    parser = argparse.ArgumentParser(description="Build and check the formal verification report.")
    sub = parser.add_subparsers(dest="action", required=True)
    gen = sub.add_parser("generate", help="write the report")
    gen.add_argument("--inventory", required=True)
    gen.add_argument("--results", required=True)
    gen.add_argument("--out", required=True)
    gen.add_argument("--title", default="design")
    gen.add_argument("--plan-name", default="test plan")
    gen.add_argument("--force", action="store_true")
    chk = sub.add_parser("check", help="check the report")
    chk.add_argument("report")
    chk.add_argument("--results", required=True)
    chk.add_argument("--inventory", help="recompute the requirement verdicts and compare them with the report")
    cmp_ = sub.add_parser("compare", help="compare the results of two runs")
    cmp_.add_argument("old")
    cmp_.add_argument("new")
    args = parser.parse_args()
    return {"generate": action_generate, "check": action_check, "compare": action_compare}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
