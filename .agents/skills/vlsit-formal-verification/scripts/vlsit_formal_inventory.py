#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_inventory.py
# Function : create and check the property inventory and the test plan, export a vplan, merge tool results
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Property inventory of a formal test plan (CSV): one row per assertion, assumption or cover.

Actions:
  init        write an empty inventory with the standard header
  check       check labels, traceability, covers, splits, bounded depths, activation of passing rows and
              requirement coverage (R-010, R-013 to R-016, R-024, R-026, R-039, R-043)
  check-plan  check that the test plan has the sections of R-012 and no placeholder left
  to-vplan    export the assert rows as a vplan CSV for vlsit_verify_plan.py of vlsit-verification-generator
  update      write a new inventory whose status and evidence come from a results.json of vlsit_formal_run.py

Exit codes: 0 pass, 1 findings, 2 bad input. Standard library only (Python 3.8 or later).
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

from vlsit_formal_constraints import diagnostic

sys.path.insert(0, str(Path(__file__).resolve().parent))

COLUMNS = ["plan_id", "property", "kind", "requirement", "source", "clause", "config", "engine", "bound", "claim",
           "mode", "justice", "split_reason", "status", "evidence", "notes", "instance", "required_depth", "depth_reason"]
# added later: an older inventory without them is still read
OPTIONAL = ("instance", "required_depth", "depth_reason")
# written after the run, so they are not part of what the user approves (R-028)
RUN_COLUMNS = ("status", "evidence")
KINDS = {"assert": "as_", "assume": "am_", "cover": "c_"}
STATUSES = {"PLANNED", "WRITTEN", "PROVEN", "FAILED", "COVERED", "UNREACHABLE", "BOUNDED_PASS", "NO_VIOLATION",
            "COVER_NOT_FOUND", "INCONCLUSIVE", "INCONSISTENT_ASSUMPTIONS", "ERROR", "NOT_RUN", "NOT_REQUIRED", "TOOL_PASS", "TOOL_FAIL"}
SECTIONS = [
    ("summary", r"summary"),
    ("specification facts", r"specification facts|facts from the specification"),
    ("specification review", r"specification review|review findings"),
    ("standards and compliance matrix", r"standards?.*compliance|compliance matrix"),
    ("formal configuration", r"formal configuration|configuration"),
    ("environment assumptions", r"environment assumptions?|assumptions"),
    ("property plan", r"property plan"),
    ("cover plan", r"cover plan"),
    ("proof strategy", r"proof strategy|engine"),
    ("acceptance criteria", r"acceptance criteria"),
    ("open questions", r"open questions?"),
    ("approval", r"approval"),
]
NOT_REQUIRED = re.compile(r"not required \(confirmed by user, (\d{4}-\d{2}-\d{2})\): *(\S.*)", re.I)
PLACEHOLDER = re.compile(r"<[^<>\n]{1,80}>|TODO|TBD")


def read_rows(path):
    with open(str(path), encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = [c for c in COLUMNS if c not in OPTIONAL and c not in (reader.fieldnames or [])]
        if missing:
            raise SystemExit("ERROR the inventory %s lacks the column(s): %s" % (path, ", ".join(missing)))
        return [dict({c: "" for c in OPTIONAL}, **{k: (v or "").strip() for k, v in row.items()}) for row in reader]


def write_rows(path, rows):
    with open(str(path), "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def planned_digest(path):
    """SHA-256 of what the user approves in an inventory: every column except the ones a run fills in."""
    rows = read_rows(path)
    planned = [[row.get(c, "") for c in COLUMNS if c not in RUN_COLUMNS] for row in rows]
    return hashlib.sha256(json.dumps(planned, ensure_ascii=False).encode("utf-8")).hexdigest()


PASSING = ("PROVEN", "BOUNDED_PASS", "NO_VIOLATION", "TOOL_PASS")
REACHED = ("COVERED", "TOOL_PASS")
BOUNDED_ENGINES = ("bmc", "sweep")


def as_depth(value):
    value = str(value or "").strip()
    return int(value) if value.isdigit() else None


# start_state texts of a run that began in any state: a cover reached there shows no real activation (R-044)
UNKNOWN_START = ("any:", "the profile accepts no start-state directive")


def activation_gate(item, covers):
    """None when the passing assertion counts as evidence, else the reason it does not (R-039, R-043).

    item and covers are dicts with kind, status, and optionally notes, bound, engine, required_depth, start_state.
    """
    bounded = item["status"] == "BOUNDED_PASS"
    bound = as_depth(item.get("bound"))
    if any(c["status"] == "UNREACHABLE" for c in covers):
        return "VACUOUS"
    if not covers and "cover_na=" not in (item.get("notes") or ""):
        return "ACTIVATION UNCHECKED"
    for cover in covers:
        if cover["status"] not in REACHED or str(cover.get("start_state") or "").startswith(UNKNOWN_START):
            return "ACTIVATION UNCHECKED"
        if bounded and cover["status"] == "COVERED":
            reached_at = as_depth(cover.get("bound"))
            if (cover.get("engine") or "").lower() not in BOUNDED_ENGINES or reached_at is None or bound is None or reached_at > bound:
                return "ACTIVATION UNCHECKED"
    if bounded:
        needed = as_depth(item.get("required_depth"))
        if needed is None or bound is None or bound < needed:
            return "BOUND SHORT"
    return None


def requirement_verdict(items):
    """Verdict of one requirement or standard clause from its assert and cover items."""
    statuses = [i["status"] for i in items]
    if any(status == "DIAGNOSTIC" for status in statuses):
        return "DIAGNOSTIC ONLY"
    asserts = [i for i in items if i["kind"] == "assert"]
    covers = [i for i in items if i["kind"] == "cover"]
    if any(i["status"] in ("FAILED", "TOOL_FAIL") for i in (asserts or items)):
        return "FAILED"
    if "INCONSISTENT_ASSUMPTIONS" in statuses:
        return "INCONSISTENT ASSUMPTIONS"
    if not items or all(s == "NOT_RUN" for s in statuses):
        return "NOT_RUN"
    if not asserts:
        if all(s in REACHED for s in statuses):
            return "REACHED"
        return "NOT REACHABLE" if "UNREACHABLE" in statuses else "INCONCLUSIVE"
    if not all(i["status"] in PASSING for i in asserts):
        return "INCONCLUSIVE"
    reasons = [activation_gate(a, [c for c in covers if c.get("plan_id") == a.get("plan_id")]) for a in asserts]
    for reason in ("VACUOUS", "ACTIVATION UNCHECKED", "BOUND SHORT"):
        if reason in reasons:
            return reason
    if all(i["status"] in ("PROVEN", "TOOL_PASS") for i in asserts):
        return "PROVEN"
    return "BOUNDED (not proven)"


def action_init(args):
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    write_rows(out, [])
    print("WROTE %s" % out)
    return 0


def requirement_lines(path):
    """Map requirement ID -> None (needs a property) or the reason it is not required."""
    result = {}
    for raw in Path(path).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        ident, _, rest = line.partition("|")
        ident = ident.strip()
        match = NOT_REQUIRED.search(rest.strip()) if rest else None
        result[ident] = match.group(2).strip() if match else None
        if rest and not match:
            result[ident] = "BAD:" + rest.strip()
    return result


def action_check(args):
    rows = read_rows(args.inventory)
    findings = []

    def add(severity, where, message):
        findings.append((severity, where, message))

    seen = {}
    plan_groups = {}
    for number, row in enumerate(rows, 2):
        where = "row %d (%s)" % (number, row["property"] or "no property")
        kind = row["kind"].lower()
        label = row["property"]
        if kind not in KINDS:
            add("ERROR", where, "kind must be assert, assume or cover")
            continue
        if not label.startswith(KINDS[kind]):
            add("ERROR", where, "the label of a %s starts with %s (R-026)" % (kind, KINDS[kind]))
        if label in seen:
            add("ERROR", where, "duplicate property label, first on row %d (R-026)" % seen[label])
        seen[label] = number
        if not row["plan_id"] or not row["requirement"]:
            add("ERROR", where, "plan_id and requirement are required (R-026)")
        if row["status"].upper() not in STATUSES:
            add("ERROR", where, "status %r is not one of %s" % (row["status"], ", ".join(sorted(STATUSES))))
        if row["source"].lower() == "standard" and not row["clause"]:
            add("ERROR", where, "a standard-derived property needs the document, revision and clause (R-010)")
        if kind in ("assert", "cover") and row["status"].upper() != "NOT_REQUIRED":
            for column in ("config", "engine", "bound", "claim"):
                if not row[column]:
                    add("WARN", where, "%s is empty; state configuration, engine, bound and claim (R-016)" % column)
        mode = row.get("mode", "").lower()
        is_bounded = row["engine"].lower() in BOUNDED_ENGINES or mode == "four-state"
        if kind == "assert" and is_bounded and row["status"].upper() != "NOT_REQUIRED":
            needed, bound = as_depth(row.get("required_depth")), as_depth(row["bound"])
            if needed is None or not row.get("depth_reason"):
                add("ERROR", where, "a bounded assertion needs required_depth and depth_reason from the specification (R-043)")
            elif bound is None or bound < needed:
                add("ERROR", where, "the bound %r is below the required depth %d (R-043)" % (row["bound"], needed))
        if row.get("instance") and not re.fullmatch(r"[A-Za-z_]\w*(\.[A-Za-z_]\w*)*", row["instance"]):
            add("ERROR", where, "instance is the instance path of a bound monitor, such as u_mon (R-027)")
        plan_groups.setdefault((row["plan_id"], row["requirement"]), []).append(row)
    for (plan_id, requirement), group in plan_groups.items():
        asserts = [r for r in group if r["kind"].lower() == "assert"]
        covers = [r for r in group if r["kind"].lower() == "cover"]
        if asserts and not covers and not any("cover_na=" in r["notes"] for r in asserts):
            add("ERROR", "plan %s / %s" % (plan_id, requirement), "no cover pairs the assertion; add a cover or notes 'cover_na=<reason>' (R-015)")
        if len(asserts) > 1:
            for row in asserts:
                if not row["split_reason"]:
                    add("WARN", "plan %s / %s" % (plan_id, requirement),
                        "%s is one of %d assertions of the same behavior and has no split_reason (R-023, R-024)" % (row["property"], len(asserts)))
    for row in rows:
        if row["kind"].lower() != "assert" or row["status"].upper() not in PASSING:
            continue
        covers = [{"kind": "cover", "status": c["status"].upper(), "bound": c["bound"], "engine": c["engine"]}
                  for c in rows if c["kind"].lower() == "cover" and c["plan_id"] == row["plan_id"]]
        reason = activation_gate(dict(row, status=row["status"].upper()), covers)
        if reason:
            add("ERROR", row["property"], "the pass does not count: %s (R-039, R-043)" % reason)
    if args.requirements:
        needed = requirement_lines(args.requirements)
        used = set()
        for row in rows:
            used.update(x.strip() for x in re.split(r"[;/]", row["requirement"]) if x.strip())
        for ident, reason in needed.items():
            if reason and reason.startswith("BAD:"):
                add("ERROR", ident, "write 'Not required (confirmed by user, YYYY-MM-DD): reason' (R-013)")
            elif ident not in used and reason is None:
                add("ERROR", ident, "no property and no 'Not required' line (R-013)")
    if args.review:
        import vlsit_spec_review as REVIEW
        blocks = REVIEW.parse(Path(args.review).read_text(encoding="utf-8"))
        open_blockers = {b["id"] for b in blocks if b["severity"] == "Blocker"
                         and (b["fields"].get("Resolution") or "OPEN").split("(")[0].strip().upper() == "OPEN"}
        for row in rows:
            cited = set(re.findall(r"SR-\d{3}", row["notes"] + " " + row["requirement"]))
            for ident in sorted(cited & open_blockers):
                add("ERROR", row["property"], "the property rests on the open Blocker %s (R-037)" % ident)
    if args.sva_emit:
        emitted = json.loads(Path(args.sva_emit).read_text(encoding="utf-8"))
        labels = {e["label"] for e in emitted if e.get("label") and e["kind"] in KINDS}
        for label in sorted(labels - set(seen)):
            add("ERROR", label, "the SVA has this property but the inventory does not (R-026)")
        for label in sorted(set(seen) - labels):
            if next(r for r in rows if r["property"] == label)["status"].upper() not in ("PLANNED", "NOT_REQUIRED"):
                add("ERROR", label, "the inventory lists this property but the SVA does not contain it")
    for severity, where, message in findings:
        print("%s %s: %s" % (severity, where, message))
    errors = sum(1 for f in findings if f[0] == "ERROR")
    kinds = {k: sum(1 for r in rows if r["kind"].lower() == k) for k in KINDS}
    print("PROPERTIES: assert=%d assume=%d cover=%d" % (kinds["assert"], kinds["assume"], kinds["cover"]))
    print("RESULT: %s (%d error(s), %d warning(s))" % ("FAIL" if errors else "PASS", errors, len(findings) - errors))
    return 1 if errors else 0


def action_check_plan(args):
    text = Path(args.plan).read_text(encoding="utf-8-sig")
    headings = [h.strip().lower() for h in re.findall(r"(?m)^#{1,4}\s+(.+)$", text)]
    missing = [name for name, pattern in SECTIONS if not any(re.search(pattern, h) for h in headings)]
    for name in missing:
        print("ERROR missing section: %s (R-012)" % name)
    holes = [m.group(0) for m in PLACEHOLDER.finditer(re.sub(r"```.*?```", "", text, flags=re.S))]
    for hole in holes[:10]:
        print("ERROR placeholder left: %s" % hole)
    print("SECTIONS: %d of %d present" % (len(SECTIONS) - len(missing), len(SECTIONS)))
    print("RESULT: %s" % ("FAIL" if missing or holes else "PASS"))
    return 1 if missing or holes else 0


def action_to_vplan(args):
    rows = read_rows(args.inventory)
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    status_map = {"PROVEN": "passing", "COVERED": "passing", "UNREACHABLE": "passing", "FAILED": "failing",
                  "BOUNDED_PASS": "implemented", "NO_VIOLATION": "implemented", "TOOL_PASS": "passing", "TOOL_FAIL": "failing"}
    header = ["req_id", "level", "feature", "scenario", "stimulus", "checker", "coverage_bin", "assertion", "test",
              "test_type", "combines", "interaction", "priority", "status", "evidence", "owner", "notes", "method"]
    lines = []
    covers = {}
    cover_rows = {}
    for row in rows:
        if row["kind"].lower() == "cover":
            covers.setdefault(row["plan_id"], []).append(row["property"])
            cover_rows.setdefault(row["plan_id"], []).append(
                {"kind": "cover", "status": row["status"].upper(), "bound": row["bound"], "engine": row["engine"]})
    for row in rows:
        if row["kind"].lower() != "assert":
            continue
        status = status_map.get(row["status"].upper(), "planned")
        if status == "passing" and activation_gate(dict(row, status=row["status"].upper()), cover_rows.get(row["plan_id"], [])):
            status = "implemented"
        for requirement in [x.strip() for x in re.split(r"[;/]", row["requirement"]) if x.strip()]:
            lines.append({
                "req_id": requirement, "level": args.level, "feature": row["plan_id"], "scenario": row["notes"] or row["property"],
                "stimulus": "formal: free inputs under the assumptions of the plan", "checker": row["property"],
                "coverage_bin": ";".join(covers.get(row["plan_id"], [])) or row["property"], "assertion": row["property"],
                "test": "t_" + row["property"], "test_type": "formal", "combines": "", "interaction": "",
                "priority": "high", "status": status,
                "evidence": row["evidence"], "owner": args.owner, "notes": row["claim"], "method": "formal"})
    with open(str(out), "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(lines)
    print("WROTE %s (%d row(s))" % (out, len(lines)))
    return 0


def action_update(args):
    rows = read_rows(args.inventory)
    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    if diagnostic(data):
        print("ERROR R-053 diagnostic results cannot update the sign-off inventory")
        return 1
    results = data["results"]
    by_property = {r["property"]: r for r in results}
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    changed = 0
    for row in rows:
        item = by_property.get(row["property"])
        if item:
            row["status"] = item["status"] if not item["status"].startswith("OTHER") else "INCONCLUSIVE"
            row["evidence"] = item.get("evidence", "") or item.get("bundle", "") or row["evidence"]
            changed += 1
        elif row["kind"].lower() in ("assert", "cover") and row["status"].upper() in ("PLANNED", "WRITTEN"):
            row["status"] = "NOT_RUN"
    write_rows(out, rows)
    print("WROTE %s (%d row(s) updated from the tool results)" % (out, changed))
    return 0


def main():
    parser = argparse.ArgumentParser(description="Property inventory of a formal test plan.")
    sub = parser.add_subparsers(dest="action", required=True)
    init = sub.add_parser("init", help="write an empty inventory")
    init.add_argument("out")
    init.add_argument("--force", action="store_true")
    check = sub.add_parser("check", help="check the inventory")
    check.add_argument("inventory")
    check.add_argument("--requirements", help="text file, one requirement ID per line; 'ID | Not required (confirmed by user, YYYY-MM-DD): reason'")
    check.add_argument("--review", help="specification review report; a property that cites an open Blocker fails (R-037)")
    check.add_argument("--sva-emit", help="JSON written by vlsit_sva_lint.py check --emit")
    plan = sub.add_parser("check-plan", help="check the plan sections")
    plan.add_argument("plan")
    vplan = sub.add_parser("to-vplan", help="export a vplan CSV")
    vplan.add_argument("inventory")
    vplan.add_argument("--out", required=True)
    vplan.add_argument("--level", default="block", choices=("component", "vip", "block", "soc"))
    vplan.add_argument("--owner", default="formal")
    vplan.add_argument("--force", action="store_true")
    update = sub.add_parser("update", help="merge tool results into a new inventory")
    update.add_argument("inventory")
    update.add_argument("--results", required=True)
    update.add_argument("--out", required=True)
    update.add_argument("--force", action="store_true")
    args = parser.parse_args()
    return {"init": action_init, "check": action_check, "check-plan": action_check_plan,
            "to-vplan": action_to_vplan, "update": action_update}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
