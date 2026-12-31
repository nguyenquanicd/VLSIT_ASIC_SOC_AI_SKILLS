"""Check planned parameter options and report formal execution by configuration."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

from vlsit_formal_inventory import planned_digest, read_rows
from vlsit_formal_constraints import diagnostic
from vlsit_formal_report import verdict_rows


def read_json(path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def validate_matrix(matrix):
    options = matrix.get("parameters")
    configs = matrix.get("configurations")
    if not isinstance(options, dict) or not isinstance(configs, dict) or not configs:
        raise ValueError("expected a parameters object and at least one configuration")
    expected = set()
    for name, entry in options.items():
        if not nonempty(name) or not isinstance(entry, dict) or not nonempty(entry.get("source")):
            raise ValueError(f"{name}: specify the source of the legal options")
        values = entry.get("options")
        if not isinstance(values, list) or not values or not all(nonempty(v) for v in values):
            raise ValueError(f"{name}: specify nonempty option values as strings")
        if len(set(values)) != len(values):
            raise ValueError(f"{name}: duplicate option")
        expected.update((name, value) for value in values)
    selected = set()
    for name, config in configs.items():
        if not nonempty(name) or not isinstance(config, dict) or not nonempty(config.get("source")):
            raise ValueError(f"{name}: specify why this combination is legal")
        values = config.get("parameters")
        if not isinstance(values, dict) or values.keys() != options.keys():
            raise ValueError(f"{name}: assign every declared parameter")
        for key, value in values.items():
            if not nonempty(value) or (key, value) not in expected:
                raise ValueError(f"{name}: illegal option {key}={value}")
            selected.add((key, value))
        runs = config.get("runs")
        if not isinstance(runs, list) or not runs:
            raise ValueError(f"{name}: specify at least one planned run")
        for run in runs:
            if not isinstance(run, dict) or not all(nonempty(run.get(k)) for k in ("inventory", "results")):
                raise ValueError(f"{name}: each run needs inventory and results paths")
    return expected, selected


def check_run(base, run, parameters):
    inventory = base / run["inventory"]
    result_path = base / run["results"]
    rows = [row for row in read_rows(inventory)
            if row["kind"].lower() in ("assert", "cover") and row["status"].upper() != "NOT_REQUIRED"]
    planned = {row["property"]: row for row in rows}
    if not any(row["kind"].lower() == "assert" for row in rows) or len(rows) != len(planned):
        raise ValueError("inventory needs at least one assertion and unique property names")
    data = read_json(result_path)
    if diagnostic(data):
        raise ValueError("R-053 diagnostic run cannot supply configuration sign-off evidence")
    if data.get("inventory_planned_sha256") != planned_digest(inventory):
        raise ValueError("result does not match the planned inventory")
    if not isinstance(data.get("results"), list):
        raise ValueError("result file needs a results list")
    results = {}
    for item in data["results"]:
        if not isinstance(item, dict) or not nonempty(item.get("property")):
            raise ValueError("invalid result property")
        prop = item["property"]
        row = planned.get(prop)
        if (not row or prop in results or item.get("plan_id") != row["plan_id"]
                or item.get("kind", "").lower() != row["kind"].lower()):
            raise ValueError(f"{prop}: unexpected, duplicate or mismatched property result")
        if item.get("parameters") != parameters:
            raise ValueError(f"{prop}: executed parameters do not match the configuration")
        if not nonempty(item.get("status")) or item["status"] in ("PLANNED", "NOT_RUN", "NOT_REQUIRED"):
            raise ValueError(f"{prop}: no execution result")
        if not item.get("command"):
            raise ValueError(f"{prop}: missing tool command")
        results[prop] = item
    return rows, results


def cell(value):
    return str(value).replace("|", r"\|").replace("\r", " ").replace("\n", " ")


def report_matrix(configs, expected, base):
    issues = []
    checked = set()
    seen = set()
    lines = ["# Formal results by configuration", ""]
    for name, config in configs.items():
        parameters = config["parameters"]
        values = ", ".join(f"{key}={value}" for key, value in parameters.items()) or "None"
        lines += [f"## {name}", "", f"Parameters: {values}", ""]
        complete = True
        for run in config["runs"]:
            path = (base / run["results"]).resolve()
            lines += [f"Evidence: `{run['results']}`", ""]
            try:
                if path in seen:
                    raise ValueError("result file reused by another planned run")
                seen.add(path)
                rows, results = check_run(base, run, parameters)
            except (OSError, ValueError, KeyError, TypeError, AttributeError, csv.Error) as error:
                gap = str(error)
            else:
                counts = Counter(item["status"] for item in results.values())
                lines += ["Property results: " + (", ".join(f"{k}={v}" for k, v in sorted(counts.items())) or "none"), "",
                          "| Property | Status | Raw tool status |", "|---|---|---|"]
                lines += [f"| {cell(prop)} | {cell(item['status'])} | {cell(item.get('tool_status', ''))} |"
                          for prop, item in results.items()]
                lines += ["", "| Requirement | Verdict | Properties |", "|---|---|---|"]
                lines += verdict_rows(rows, results) + [""]
                missing = sorted({row["property"] for row in rows} - results.keys())
                rejected = sorted(prop for prop, item in results.items()
                                  if item["status"] == "ERROR" or item["status"].startswith("OTHER:"))
                gaps = []
                if missing:
                    gaps.append("properties not run: " + ", ".join(missing))
                if rejected:
                    gaps.append("tool could not check: " + ", ".join(rejected))
                gap = ". ".join(gaps)
            if gap:
                issues.append(f"{name} ({run['results']}): {gap}")
                complete = False
        if complete:
            checked.update(parameters.items())
        lines += [f"Execution: {'COMPLETE' if complete else 'MISSING EVIDENCE'}", ""]
    for name, value in sorted(expected - checked):
        issues.append(f"no complete formal execution for option {name}={value}")
    lines += ["## Execution gaps", ""] + ([f"- {issue}" for issue in issues] or ["None."])
    return lines, issues


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("matrix", type=Path)
    parser.add_argument("--out", type=Path, help="write and check the execution report")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    try:
        matrix = read_json(args.matrix)
        expected, selected = validate_matrix(matrix)
        if args.out is None:
            issues = [f"no planned configuration for option {name}={value}"
                      for name, value in sorted(expected - selected)]
        else:
            lines, issues = report_matrix(matrix["configurations"], expected, args.matrix.resolve().parent)
            with args.out.open("w" if args.force else "x", encoding="utf-8") as stream:
                stream.write("\n".join(lines) + "\n")
    except (OSError, ValueError) as error:
        print(f"ERROR {error}", file=sys.stderr)
        return 2
    for issue in issues:
        print(f"ERROR {issue}", file=sys.stderr)
    if not issues:
        print(f"PASS {len(expected)} option(s) in {len(matrix['configurations'])} configuration(s)")
    return int(bool(issues))


if __name__ == "__main__":
    sys.exit(main())
