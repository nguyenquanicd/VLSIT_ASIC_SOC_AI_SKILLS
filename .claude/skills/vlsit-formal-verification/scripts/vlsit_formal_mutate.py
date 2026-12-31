#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_mutate.py
# Function : inject small faults into copies of the RTL and report which ones the passing properties do not notice
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Measure how strong the properties are (R-041). The result is never verification evidence.

For each mutant the project folder is copied into the work folder, one change is made in one RTL file of
the copy, and the assertions that passed in the baseline results are run again with the Q3AFORMAL commands
of vlsit_formal_run.py. A mutant is KILLED when an assertion fails, COVER-ONLY when no assertion fails but a
cover is no longer reached, SURVIVED when nothing notices it (a missing property or an equivalent mutant)
and INVALID when the tool could not check it. An unchanged copy (m000) is checked first and must reproduce the
baseline. The approval of the plan is required (R-028).

Operators: cond_neg, eq_flip, arith, logic_swap, const_flip, rel_boundary, off_by_one, stuck_reg. Comments,
strings, bit ranges, parameter declarations, loop headers and assertions are never changed.

Exit codes: 0 no survivor, 1 at least one SURVIVED or COVER-ONLY mutant, 2 bad input, no reproducible baseline or no
mutant that could be checked, 3 no valid approval.
Standard library only (Python 3.8 or later).
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_formal_run as RUN  # noqa: E402

MAX_COPY_BYTES = 200 * 1024 * 1024
IGNORE = shutil.ignore_patterns(".git", "__pycache__", "node_modules")


def blank(match):
    return re.sub(r"[^\n]", " ", match.group(0))


def mutable_view(source):
    """The source with everything that must not be mutated blanked; positions stay the same."""
    view = re.sub(r"/\*.*?\*/|//[^\n]*|\"(?:\\.|[^\"\\\n])*\"", blank, source, flags=re.S)
    view = re.sub(r"(?m)^[ \t]*`.*$", blank, view)
    view = re.sub(r"\[[^\[\]]*\]", blank, view)
    view = re.sub(r"\b(?:parameter|localparam)\b[^;)]*[;)]?", blank, view)
    view = re.sub(r"\bfor\s*\((?:[^()]|\([^()]*\))*\)", blank, view)
    return re.sub(r"\b(?:assert|assume|cover)\s+property\b[^;]*;", blank, view)


def closing(text, opening):
    depth = 0
    for index in range(opening, len(text)):
        if text[index] == "(":
            depth += 1
        elif text[index] == ")":
            depth -= 1
            if depth == 0:
                return index
    return -1


SIMPLE = [
    ("eq_flip", r"(?<![=!<>])==(?![=?])", "!="),
    ("eq_flip", r"!=(?![=?])", "=="),
    ("arith", r"(?<![+\-'])\+(?![+:=])", "-"),
    ("arith", r"(?<![+\-'])-(?![\->=:])", "+"),
    ("logic_swap", r"&&", "||"),
    ("logic_swap", r"\|\|", "&&"),
    ("const_flip", r"\b1'b0\b", "1'b1"),
    ("const_flip", r"\b1'b1\b", "1'b0"),
    ("rel_boundary", r"(?<![<>=\-|])<(?![<=>])", "<="),
    ("rel_boundary", r"(?<![<>=\-|])>(?![>=])", ">="),
    ("rel_boundary", r">=", ">"),
]
OFF_BY_ONE = re.compile(r"(?:==|!=)\s*(\d+)'d(\d+)")
STUCK = re.compile(r"(?m)(?:^|\)|\belse\b|\bbegin\b|;|:)[ \t]*([A-Za-z_]\w*)\s*<=\s*([^;]+);")


def mutants_of(source):
    """List of (operator, line, start, end, replacement) for one source text."""
    view = mutable_view(source)
    found = []
    for operator, pattern, replacement in SIMPLE:
        for match in re.finditer(pattern, view):
            found.append((operator, match.start(), match.end(), replacement))
    for match in re.finditer(r"\bif\s*\(", view):
        opening = match.end() - 1
        end = closing(view, opening)
        if end > 0:
            found.append(("cond_neg", opening + 1, end, "!(%s)" % source[opening + 1:end]))
    for match in OFF_BY_ONE.finditer(view):
        width, value = int(match.group(1)), int(match.group(2))
        changed = value - 1 if value else 1
        if changed < (1 << width):
            found.append(("off_by_one", match.start(2), match.end(2), str(changed)))
    for match in STUCK.finditer(view):
        name = match.group(1)
        if match.group(2).strip() != name:
            found.append(("stuck_reg", match.start(2), match.end(2), name))
    return [(op, source.count("\n", 0, start) + 1, start, end, new) for op, start, end, new in sorted(found, key=lambda m: m[1])]


def choose(candidates, limit):
    """Deterministic sample that takes the operators in turn."""
    by_operator = {}
    for candidate in candidates:
        by_operator.setdefault(candidate["operator"], []).append(candidate)
    chosen = []
    while len(chosen) < limit and any(by_operator.values()):
        for name in sorted(by_operator):
            if by_operator[name] and len(chosen) < limit:
                chosen.append(by_operator[name].pop(len(by_operator[name]) // 2))
    return chosen


def run_row(args, row, folder, project):
    evidence = folder / "_ev" / row["property"].strip()
    evidence.parent.mkdir(parents=True, exist_ok=True)
    # the command names the project of the copy; the approved path would check the unchanged design
    command = RUN.build_command(argparse.Namespace(**dict(vars(args), project=str(project))), row, evidence, folder / "_run")
    engine, _bound = RUN.effective_setup(args, row)
    code, stdout, _stderr, _elapsed = RUN.run_tool(command, project.parent, args.timeout_ms / 1000.0 + 120)
    if code is None:
        return "INCONCLUSIVE"
    data = RUN.parse_json(stdout, last=(engine == "sweep")) or {}
    return RUN.classify(data.get("status", ""))


def judge(args, asserts, covers, folder, project):
    statuses = []
    for row in asserts:
        status = run_row(args, row, folder, project)
        statuses.append(status)
        if status == "FAILED":
            return "KILLED", row["property"]
    if all(s == "ERROR" or s.startswith("OTHER") for s in statuses):
        return "INVALID", "the tool could not check the mutant"
    lost = [row["property"] for row in covers if run_row(args, row, folder, project) != "COVERED"]
    if lost:
        return "COVER-ONLY", ", ".join(lost)
    if not all(s in ("PROVEN", "BOUNDED_PASS", "NO_VIOLATION") for s in statuses):
        return "INVALID", "an assertion was inconclusive"
    return "SURVIVED", ""


def write_report(work, outcomes):
    counts = {}
    for item in outcomes:
        counts[item["verdict"]] = counts.get(item["verdict"], 0) + 1
    (work / "mutation.json").write_text(json.dumps({"counts": counts, "mutants": outcomes}, indent=1) + "\n", encoding="utf-8")
    lines = ["# Mutation check of the properties", "",
             "A measure of what the properties would not notice. It is not verification evidence (R-041).", "",
             "| Verdict | Mutants |", "|---|---:|"]
    lines += ["| %s | %d |" % kv for kv in sorted(counts.items())]
    lines += ["", "| Mutant | File | Line | Operator | Change | Verdict | By |", "|---|---|---:|---|---|---|---|"]
    for item in outcomes:
        change = ("`%s` -> `%s`" % (item["old"], item["new"])).replace("|", "\\|")
        lines.append("| %s | %s | %d | %s | %s | %s | %s |" % (item["id"], item["file"], item["line"], item["operator"],
                     change, item["verdict"], item["by"] or "-"))
    lines += ["", "Each `SURVIVED` or `COVER-ONLY` row is a candidate missing property, when the specification states the "
              "behavior, or an equivalent mutant.", ""]
    (work / "mutation.md").write_text("\n".join(lines), encoding="utf-8")
    return counts


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the passing properties against mutated copies of the RTL.")
    parser.add_argument("--exe", required=True)
    parser.add_argument("--project", required=True, help="the .q3a project of the approved run")
    parser.add_argument("--inventory", required=True)
    parser.add_argument("--plan", required=True)
    parser.add_argument("--approval", required=True)
    parser.add_argument("--results", required=True, help="results.json of the run on the unchanged RTL")
    parser.add_argument("--mutate", required=True, nargs="+", help="RTL files inside the project folder")
    parser.add_argument("--work", required=True, help="new folder outside the project folder")
    parser.add_argument("--max", type=int, default=20, help="number of mutants")
    parser.add_argument("--engine", default="pdr", choices=("pdr", "bmc", "sweep", "induction"))
    parser.add_argument("--frames", type=int, default=20)
    parser.add_argument("--timeout-ms", type=int, default=60000)
    parser.add_argument("--parameter", nargs=2, action="append", default=[])
    parser.add_argument("--facts", help="reviewed spec_facts.json for formal constraints (R-053)")
    parser.add_argument("--constraint-source", action="append", default=[])
    args = parser.parse_args(argv)
    args.tool, args.command_template, args.sva = "q3aformal", None, None
    if Path(args.exe).is_file():
        args.exe = str(Path(args.exe).resolve())
    approval = RUN.check_approval(args)
    if approval is None:
        return 3
    data = json.loads(Path(args.results).read_text(encoding="utf-8"))
    if RUN.CONSTRAINTS.diagnostic(data) or approval.get("constraint_exception_sha256"):
        print("ERROR R-053 a diagnostic run cannot be the mutation baseline")
        return 2
    try:
        RUN.constraint_preflight(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("REFUSED: %s" % error)
        return 3
    project = Path(args.project).resolve()
    folder = project.parent
    work = Path(args.work).resolve()
    if work == folder or folder in work.parents or (work.exists() and any(work.iterdir())):
        print("ERROR --work must be a new folder outside the project folder")
        return 2
    if any(line.split()[0] == "source_root" for line in RUN.manifest_lines(project)):
        print("ERROR the project uses source_root; make a project whose sources are all under its folder")
        return 2
    _used, properties = RUN.project_files(project)
    approved = {f["sha256"] for f in json.loads(Path(args.approval).read_text(encoding="utf-8"))["property_files"]}
    targets = []
    for name in args.mutate:
        target = Path(name).resolve()
        if not target.is_file() or folder not in target.parents:
            print("ERROR %s is not a file under the project folder %s" % (name, folder))
            return 2
        if target in properties or RUN.sha256_file(target) in approved:
            print("ERROR %s holds properties; mutate the design only" % name)
            return 2
        targets.append(target)
    if sum(f.stat().st_size for f in folder.rglob("*") if f.is_file()) > MAX_COPY_BYTES:
        print("ERROR the project folder is larger than %d MB" % (MAX_COPY_BYTES // 1048576))
        return 2
    baseline = {r["property"]: r["status"] for r in data["results"]}
    rows = RUN.read_inventory(args.inventory)
    asserts = [r for r in rows if r["kind"].lower() == "assert"
               and baseline.get(r["property"]) in ("PROVEN", "BOUNDED_PASS", "NO_VIOLATION")]
    covers = [r for r in rows if r["kind"].lower() == "cover" and baseline.get(r["property"]) == "COVERED"]
    if not asserts:
        print("ERROR the baseline results hold no passing assertion")
        return 2
    candidates = []
    for target in targets:
        source = target.read_bytes().decode("utf-8")
        for operator, line, start, end, new in mutants_of(source):
            candidates.append({"operator": operator, "line": line, "start": start, "end": end, "new": new,
                               "old": source[start:end], "target": target, "file": target.relative_to(folder).as_posix()})
    work.mkdir(parents=True, exist_ok=True)
    control = work / "m000"
    shutil.copytree(str(folder), str(control), ignore=IGNORE)
    verdict, by = judge(args, asserts, covers, control, control / project.name)
    if verdict != "SURVIVED":
        print("ERROR the unchanged copy does not reproduce the baseline (%s %s); no mutant was run" % (verdict, by))
        return 2
    outcomes = []
    for number, item in enumerate(choose(candidates, args.max), 1):
        copy = work / ("m%03d" % number)
        shutil.copytree(str(folder), str(copy), ignore=IGNORE)
        mutated = copy / item["file"]
        source = item["target"].read_bytes().decode("utf-8")
        mutated.write_bytes((source[:item["start"]] + item["new"] + source[item["end"]:]).encode("utf-8"))
        verdict, by = judge(args, asserts, covers, copy, copy / project.name)
        outcomes.append({"id": "m%03d" % number, "file": item["file"], "line": item["line"], "operator": item["operator"],
                         "old": " ".join(item["old"].split()), "new": " ".join(item["new"].split()), "verdict": verdict, "by": by})
        print("%-5s %-10s %s:%d %s %s" % ("m%03d" % number, verdict, item["file"], item["line"], item["operator"], by), flush=True)
    counts = write_report(work, outcomes)
    print("WROTE %s" % (work / "mutation.md"))
    print("MUTANTS: %d of %d candidate(s): %s" % (len(outcomes), len(candidates),
          ", ".join("%s=%d" % kv for kv in sorted(counts.items())) or "none"))
    if outcomes and counts.get("INVALID") == len(outcomes):
        print("ERROR no mutant could be checked, so the run says nothing about the properties")
        return 2
    return 1 if counts.get("SURVIVED") or counts.get("COVER-ONLY") else 0


if __name__ == "__main__":
    sys.exit(main())
