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
  check     check that every result appears with its tool status, no hole is left, and every failed
            property has a counterexample reference and a cause class

Verdict wording follows the tool: a bounded pass is never called proven. Exit codes: 0 pass, 1 findings,
2 bad input. Standard library only (Python 3.8 or later).
"""
import argparse
import csv
import json
import re
import sys
from pathlib import Path

CAUSES = ("DESIGN_BUG_SUSPECTED", "SPECIFICATION_AMBIGUITY", "ASSUMPTION_GAP", "PROPERTY_ERROR", "TOOL_LIMIT")
HOLE = "<<FILL"


def read_inventory(path):
    with open(str(path), encoding="utf-8-sig", newline="") as handle:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(handle)]


def requirement_verdict(items):
    statuses = [i["status"] for i in items]
    asserts = [i for i in items if i["kind"] == "assert"]
    if any(s in ("FAILED", "TOOL_FAIL") for s in statuses):
        return "FAILED"
    if not items or all(s == "NOT_RUN" for s in statuses):
        return "NOT_RUN"
    if asserts and all(i["status"] in ("PROVEN", "TOOL_PASS") for i in asserts):
        return "PROVEN" if all(i["status"] in ("PROVEN", "COVERED", "UNREACHABLE", "TOOL_PASS") for i in items) else "PROVEN (a cover is open)"
    if asserts and all(i["status"] in ("PROVEN", "BOUNDED_PASS", "NO_VIOLATION", "TOOL_PASS") for i in asserts):
        return "BOUNDED (not proven)"
    return "INCONCLUSIVE"


def action_generate(args):
    inventory = read_inventory(args.inventory)
    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    results = {r["property"]: r for r in data["results"]}
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    lines = ["# Formal verification report: %s" % args.title, ""]
    counts = {}
    for r in data["results"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    lines += ["## 1. Summary", "",
              "Tool: `%s`. Run date: %s. Plan: `%s`." % (data.get("tool", ""), data.get("date", ""), args.plan_name), "",
              "| Status | Properties |", "|---|---:|"]
    lines += ["| %s | %d |" % kv for kv in sorted(counts.items())]
    lines += ["", "A `BOUNDED_PASS` holds only up to the checked bound and is not a proof; `NOT_RUN` means the tool did not run the property.", "",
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
    by_req = {}
    for row in inventory:
        if row["kind"].lower() in ("assert", "cover"):
            status = results[row["property"]]["status"] if row["property"] in results else "NOT_RUN"
            for req in [x.strip() for x in re.split(r"[;/]", row["requirement"]) if x.strip()]:
                by_req.setdefault(req, []).append({"kind": row["kind"].lower(), "status": status, "property": row["property"]})
    for req, items in sorted(by_req.items()):
        lines.append("| %s | %s | %s |" % (req, requirement_verdict(items), ", ".join(i["property"] for i in items)))
    lines += ["", "## 4. Compliance with the standards", "",
              "| Standard clause | Properties | Verdict |", "|---|---|---|"]
    clauses = {}
    for row in inventory:
        if row["source"].lower() == "standard" and row["kind"].lower() in ("assert", "cover"):
            status = results[row["property"]]["status"] if row["property"] in results else "NOT_RUN"
            clauses.setdefault(row["clause"], []).append({"kind": row["kind"].lower(), "status": status, "property": row["property"]})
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
    other = [r for r in data["results"] if r["status"] in ("INCONCLUSIVE", "ERROR", "COVER_NOT_FOUND") or r["status"].startswith("OTHER")]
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
    for r in data["results"]:
        if "`%s`" % r["property"] not in text and r["property"] not in text:
            findings.append("property %s is not in the report (R-030)" % r["property"])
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
    for finding in findings:
        print("ERROR %s" % finding)
    print("RESULT: %s (%d finding(s))" % ("FAIL" if findings else "PASS", len(findings)))
    return 1 if findings else 0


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
    args = parser.parse_args()
    return {"generate": action_generate, "check": action_check}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
