#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_run.py
# Function : find a formal tool, probe its SVA subset, record the plan approval and run the planned properties
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run a formal tool on the properties of an approved plan.

Actions:
  find-tool  list the places where a formal tool may be installed (never installs anything)
  probe      run one probe per profile rule through the tool and compare with the profile (R-017 to R-020);
             a probe file holds SVA cases or design (RTL construct) cases
  approve    record the user's approval of the plan (R-028)
  run        run every assert and cover row of the inventory; refuses to run without a valid approval
  tools      print the built-in command templates and the download pointer of Q3AFORMAL

Built-in tool: Q3AFORMAL (commands prove, dev-prove-four-state, dev-check-liveness, and the Event Mask commands
dev-check-events / dev-prove-events of the R151 development build). Another tool is run
with --tool custom and --command-template; its statuses are then only TOOL_PASS, TOOL_FAIL or INCONCLUSIVE
by the regular expressions the user confirmed. Standard library only (Python 3.8 or later).
Exit codes: 0 success, 1 findings (a mismatch, a failed property is NOT an error of this script), 2 bad input,
3 the approval is missing or stale.
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

GITHUB = "https://github.com/nguyenquanicd/Q3AFORMAL"
RELEASES = GITHUB + "/releases/tag/r17-preview"
EXE_NAMES = ("q3aformal-sourcecheck.exe", "q3aformal-sourcecheck")
CLASSES = {
    "PROVEN": "PROVEN", "COVERED": "COVERED", "UNREACHABLE": "UNREACHABLE", "BOUNDED_PASS": "BOUNDED_PASS",
    "NO_VIOLATION": "NO_VIOLATION", "BOUNDED_FAIL": "FAILED", "COUNTEREXAMPLE": "FAILED", "FAILED": "FAILED", "FAIL": "FAILED",
    "BOUNDED_COVER_MISS": "COVER_NOT_FOUND", "NOT_FOUND_WITHIN_BOUND": "COVER_NOT_FOUND",
    "TIMEOUT": "INCONCLUSIVE", "RESOURCE_LIMIT": "INCONCLUSIVE", "UNKNOWN": "INCONCLUSIVE", "CANCELLED": "INCONCLUSIVE",
    "UNSUPPORTED": "ERROR", "SETUP_ERROR": "ERROR", "ELABORATION_ERROR": "ERROR",
    "INCONSISTENT_MODEL_OR_ASSUMPTIONS": "ERROR", "REJECTED": "ERROR",
    "BOUNDED_COMPLETE": "BOUNDED_PASS", "BOUNDED_INCOMPLETE": "INCONCLUSIVE", "INCONCLUSIVE": "INCONCLUSIVE",
    "UNPROVEN": "INCONCLUSIVE",
}
SIGNALS = ("clk2", "clk", "rst_n", "req", "ack", "data", "cnt", "st")
DUT = """module dut (
  input logic clk, input logic clk2, input logic rst_n, input logic req, input logic [3:0] data,
  output logic ack, output logic [3:0] cnt, output logic [1:0] st);
  always_ff @(posedge clk) begin
    ack <= req;
    cnt <= data;
    st <= st + 2'd1;
  end
"""


def sha256_file(path):
    digest = hashlib.sha256()
    with open(str(path), "rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def candidates():
    found = []
    env = os.environ.get("Q3AFORMAL_EXE")
    if env:
        found.append(Path(env))
    for name in EXE_NAMES:
        on_path = shutil.which(name)
        if on_path:
            found.append(Path(on_path))
    home = Path.home()
    roots = [Path(os.environ.get("LOCALAPPDATA", str(home / "AppData" / "Local"))) / "Q3AFORMAL",
             home / ".local" / "opt" / "q3aformal"]
    for root in roots:
        for name in EXE_NAMES:
            found.append(root / "prototype" / "bin" / name)
    return found


def action_find_tool(_args):
    hits = [c for c in candidates() if c.is_file()]
    for hit in hits:
        print("FOUND %s" % hit)
    if not hits:
        print("NOT FOUND: no Q3AFORMAL executable in Q3AFORMAL_EXE, PATH or the default install folders")
        print("Ask the user for the path of a formal tool, or offer Q3AFORMAL (%s); download and install only after the user agrees (R-029)." % GITHUB)
        return 3
    return 0


def action_tools(_args):
    print("Q3AFORMAL  %s  (releases: %s)" % (GITHUB, RELEASES))
    print("  prove PROJECT [--parameter N V] --timeout-ms T --engine pdr|bmc --property P (--evidence-dir DIR | --frames N)")
    print("  dev-prove-four-state PROJECT --property P --evidence-dir DIR --steps N     (profile Q3A-FOUR-STATE-DEVELOPMENT)")
    print("  dev-check-liveness PROJECT --property P --justice SIGNAL --evidence FILE   (profile Q3A-LIVENESS-DEVELOPMENT)")
    print("  dev-check-events PROJECT --property P --output-dir DIR --frames N           (profile Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT, bounded)")
    print("  dev-prove-events PROJECT --property P --output-dir DIR                      (same profile, unbounded proof)")
    print("  bmc-sweep PROJECT --property P --frames N [--bundle-dir DIR]                (incremental BMC, latest source build)")
    print("  properties PROJECT | verify-pdr PROJECT --property P --evidence-dir DIR | --verify-bundle DIR")
    print("Profiles: baseline Q3A-P0-R0.9.1; option profile Q3A-P0-R0.10 adds * / % ** === !== >>> <<< reductions and size casts")
    print("Another tool: --tool custom --command-template \"{exe} check {project} {property}\" with --pass-regex and --fail-regex.")
    return 0


def run_tool(command, cwd, timeout):
    started = time.time()
    try:
        done = subprocess.run(command, cwd=str(cwd), capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as error:
        return None, "", "%s" % error, time.time() - started
    return done.returncode, done.stdout, done.stderr, time.time() - started


def parse_json(text, last=False):
    starts = [m.start() for m in re.finditer(r"(?m)^\{", text)]
    if last:
        for start in reversed(starts):
            line = text[start:].split("\n", 1)[0]
            try:
                return json.loads(line)
            except ValueError:
                continue
    for start in starts:
        try:
            return json.loads(text[start:])
        except ValueError:
            continue
    return None


def classify(raw):
    if raw in CLASSES:
        return CLASSES[raw]
    if raw.startswith("NOT_") and raw.endswith("_INDUCTIVE"):
        return "INCONCLUSIVE"
    return "OTHER:" + raw if raw else "OTHER:"


def standalone(text):
    """Property text with plain signal names becomes a $root.dut.<name> path."""
    return re.sub(r"(?<![\w$.])(%s)\b" % "|".join(SIGNALS), r"$root.dut.\1", text)


def write_probe_project(folder, case):
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["Q3AFORMAL_PROJECT 2", "top dut", 'source systemverilog "dut.sv"']
    dut = DUT.replace("posedge clk)", "negedge clk)") if case.get("edge") == "negedge" else DUT
    standalone_file = case["mode"] in ("prove", "events") and not case.get("inline")
    if standalone_file:
        (folder / "dut.sv").write_text(dut + "endmodule\n", encoding="utf-8")
        (folder / "sva.sv").write_text(standalone(case["property"]) + "\n", encoding="utf-8")
        lines.append('property_source systemverilog "sva.sv"')
    else:
        (folder / "dut.sv").write_text(dut + "  " + case["property"] + "\nendmodule\n", encoding="utf-8")
    if case.get("profile"):
        lines.append("option profile " + case["profile"])
    (folder / "p.q3a").write_text("\n".join(lines) + "\n", encoding="utf-8")


def probe_command(exe, case):
    label = "as_a"
    if case["mode"] == "four-state":
        return [exe, "dev-prove-four-state", "p.q3a", "--property", label, "--evidence-dir", "ev", "--steps", "6"]
    if case["mode"] == "liveness":
        return [exe, "dev-check-liveness", "p.q3a", "--property", label, "--justice", "ack", "--evidence", "r.q3live"]
    if case["mode"] == "events":
        return [exe, "dev-check-events", "p.q3a", "--property", label, "--output-dir", "ev", "--frames", "4"]
    return [exe, "prove", "p.q3a", "--engine", "bmc", "--property", label, "--frames", "4"]


DESIGN_MODES = {
    "Q3A-P0-R0.9.1": ("prove", None),
    "Q3A-P0-R0.10": ("prove", "Q3A-P0-R0.10"),
    "Q3A-FOUR-STATE-DEVELOPMENT": ("four-state", "Q3A-FOUR-STATE-DEVELOPMENT"),
    "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT": ("events", "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"),
}


def write_design_project(folder, case, profile_name, property_text):
    """A design case carries the whole source with a //PROP line where the module-scope property goes."""
    mode, option = DESIGN_MODES[profile_name]
    folder.mkdir(parents=True, exist_ok=True)
    source = "\n".join(case["design"]) + "\n"
    lines = ["Q3AFORMAL_PROJECT 2", "top dut", 'source systemverilog "dut.sv"']
    if mode == "prove":
        (folder / "dut.sv").write_text(source.replace("  //PROP\n", ""), encoding="utf-8")
        (folder / "sva.sv").write_text(standalone(property_text) + "\n", encoding="utf-8")
        lines.append('property_source systemverilog "sva.sv"')
    else:
        (folder / "dut.sv").write_text(source.replace("//PROP", property_text), encoding="utf-8")
    if option:
        lines.append("option profile " + option)
    (folder / "p.q3a").write_text("\n".join(lines) + "\n", encoding="utf-8")


def design_outcome(exe, folder, case, profile_name, timeout):
    """reject, accept (property holds, its negation fails), accept-cex (both fail) or unmodeled (negation not failed)."""
    command = probe_command(exe, {"mode": DESIGN_MODES[profile_name][0]})
    if profile_name == "Q3A-FOUR-STATE-DEVELOPMENT" and case.get("async_reset"):
        command.append("--assume-binary-async-reset")
    statuses = []
    for tag, key in (("pos", "property"), ("neg", "negative")):
        write_design_project(folder / tag, case, profile_name, case[key])
        code, out, err, _elapsed = run_tool(command, folder / tag, timeout)
        if code not in (0, 1):
            if code is None or code == 3:
                return "error", err.strip()[:90]
            return "reject", ""
        statuses.append((parse_json(out) or {}).get("status", ""))
    holds = classify(statuses[0]) in ("PROVEN", "BOUNDED_PASS") or statuses[0] == "BOUNDED_INCOMPLETE"
    falsified = classify(statuses[1]) == "FAILED"
    if not falsified:
        return "unmodeled", "/".join(statuses)
    return ("accept" if holds else "accept-cex"), "/".join(statuses)


def action_probe(args):
    exe = args.exe
    if not Path(exe).is_file():
        print("ERROR tool not found: %s" % exe)
        return 2
    exe = str(Path(exe).resolve())
    work = Path(args.work)
    if work.exists() and any(work.iterdir()):
        print("ERROR the work folder %s is not empty; choose a new folder" % work)
        return 2
    probes = json.loads(Path(args.probes).read_text(encoding="utf-8"))
    mismatches = 0
    rows = []
    work = work.resolve()
    total = 0
    for index, case in enumerate(probes["cases"]):
        folder = work / ("c%03d" % index)
        if case.get("mode") == "design":
            for number, (profile_name, wanted) in enumerate(case["expect"].items()):
                got, detail = design_outcome(exe, folder / ("p%d" % number), case, profile_name, args.timeout)
                total += 1
                mismatches += 0 if got == wanted else 1
                rows.append("%-4s %-6s %-42s %-24s expect=%-10s got=%s %s" % (
                    "ok" if got == wanted else "DIFF", case["rule"], case["name"][:42], profile_name[:24], wanted, got, detail))
            continue
        total += 1
        write_probe_project(folder, case)
        code, out, err, _elapsed = run_tool(probe_command(exe, case), folder, args.timeout)
        data = parse_json(out) or {}
        status = data.get("status", "")
        accepted = code in (0, 1) if code is not None else False
        wanted = case["expect"] == "accept"
        ok = accepted == wanted
        mismatches += 0 if ok else 1
        diag = ""
        for item in (data.get("diagnostics") or [])[:1]:
            diag = (item.get("message") or "")[:90]
        rows.append("%-4s %-8s %-42s expect=%-6s exit=%s %s %s" % (
            "ok" if ok else "DIFF", case["rule"], case["name"][:42], case["expect"], code, status, diag))
    for row in rows:
        print(row)
    print("PROBES: %d, MISMATCHES: %d (tool %s)" % (total, mismatches, exe))
    print("RESULT: %s" % ("PASS" if not mismatches else "FAIL; correct the profile rule or the build (R-020)"))
    return 1 if mismatches else 0


def action_approve(args):
    plan = Path(args.plan)
    if not plan.is_file():
        print("ERROR plan not found: %s" % plan)
        return 2
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it" % out)
        return 2
    record = {"plan": plan.name, "plan_sha256": sha256_file(plan), "approved_by": args.approver,
              "date": datetime.date.today().isoformat(), "statement": args.statement}
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print("WROTE %s (plan sha256 %s)" % (out, record["plan_sha256"][:16]))
    print("Record the same date and approver in the approval section of the plan (R-028).")
    return 0


def check_approval(args):
    path = Path(args.approval)
    if not path.is_file():
        print("REFUSED: no approval record %s; the user must approve the plan first (R-028)" % path)
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    plan = Path(args.plan)
    if not plan.is_file() or sha256_file(plan) != record.get("plan_sha256"):
        print("REFUSED: the plan changed after its approval; ask the user to approve it again (R-028)")
        return None
    return record


def read_inventory(path):
    with open(str(path), encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def build_command(args, row, evidence, work):
    mode = (row.get("mode") or "prove").strip() or "prove"
    prop = row["property"].strip()
    engine = (row.get("engine") or args.engine).strip().lower()
    bound = (row.get("bound") or "").strip() or str(args.frames)
    exe = args.exe
    if args.tool == "custom":
        template = args.command_template
        return shlex_split(template.format(exe=exe, project=args.project, property=prop, evidence=str(evidence),
                                           engine=engine, bound=bound))
    base = [exe]
    if mode == "four-state":
        return base + ["dev-prove-four-state", args.project, "--property", prop, "--evidence-dir", str(evidence),
                       "--steps", bound, "--save-witness"]
    if mode == "events":
        if engine == "pdr":
            return base + ["dev-prove-events", args.project, "--property", prop, "--output-dir", str(evidence)]
        return base + ["dev-check-events", args.project, "--property", prop, "--output-dir", str(evidence), "--frames", bound]
    if mode == "liveness":
        command = base + ["dev-check-liveness", args.project, "--property", prop, "--evidence", str(evidence) + ".q3live"]
        for name in [s for s in re.split(r"[;,]", row.get("justice", "")) if s.strip()]:
            command += ["--justice", name.strip()]
        return command
    if engine == "sweep":
        command = base + ["bmc-sweep", args.project, "--property", prop, "--frames", bound,
                          "--timeout-ms", str(args.timeout_ms), "--bundle-dir", str(work / "bundles" / prop)]
        return command
    command = base + ["prove", args.project]
    for name, value in args.parameter:
        command += ["--parameter", name, value]
    command += ["--timeout-ms", str(args.timeout_ms), "--engine", engine, "--property", prop]
    if engine == "pdr":
        command += ["--evidence-dir", str(evidence)]
    else:
        command += ["--frames", bound]
    command += ["--bundle-dir", str(work / "bundles" / prop)]
    return command


def shlex_split(text):
    import shlex
    return shlex.split(text, posix=(os.name != "nt"))


def custom_class(text, code, args):
    if args.fail_regex and re.search(args.fail_regex, text):
        return "TOOL_FAIL"
    if args.pass_regex and re.search(args.pass_regex, text):
        return "TOOL_PASS"
    return "INCONCLUSIVE"


def action_run(args):
    if check_approval(args) is None:
        return 3
    exe = Path(args.exe)
    if not exe.is_file():
        print("ERROR tool not found: %s (R-029)" % exe)
        return 2
    if args.tool == "custom" and not args.command_template:
        print("ERROR --tool custom needs --command-template")
        return 2
    out = Path(args.out_dir)
    if out.exists() and any(out.iterdir()):
        print("ERROR %s is not empty; every run uses a new folder (R-002)" % out)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    rows = [r for r in read_inventory(args.inventory)
            if (r.get("kind") or "").strip().lower() in ("assert", "cover")
            and (r.get("status") or "").strip().upper() not in ("NOT_REQUIRED",)]
    if args.only:
        wanted = set(args.only)
        rows = [r for r in rows if r.get("plan_id") in wanted or r.get("property") in wanted]
    project_dir = Path(args.project).resolve().parent
    results = []
    for row in rows:
        prop = row["property"].strip()
        evidence = out / "evidence" / prop
        evidence.parent.mkdir(parents=True, exist_ok=True)
        command = build_command(args, row, evidence, out)
        code, stdout, stderr, elapsed = run_tool(command, project_dir, args.timeout_ms / 1000.0 + 120)
        (out / ("%s.out.txt" % prop)).write_text(stdout, encoding="utf-8")
        (out / ("%s.err.txt" % prop)).write_text(stderr, encoding="utf-8")
        engine = (row.get("engine") or args.engine).strip().lower()
        data = parse_json(stdout, last=(engine == "sweep")) or {}
        raw = data.get("status", "")
        if args.tool == "custom":
            status = custom_class(stdout + stderr, code, args)
        elif code is None:
            status = "INCONCLUSIVE"
            raw = raw or "NOT_COMPLETED"
        else:
            status = classify(raw) if raw else ("OTHER:no-json-status" if code else "OTHER:no-json-status")
        item = {"plan_id": row.get("plan_id", ""), "property": prop, "kind": row.get("kind", ""), "mode": row.get("mode", "prove"),
                "status": status, "tool_status": raw, "exit_code": code, "elapsed_s": round(elapsed, 2),
                "evidence": str(evidence) if evidence.exists() else "",
                "bundle": str(out / "bundles" / prop) if (out / "bundles" / prop).exists() else "", "assumptions": (data.get("run_configuration") or {}).get("assumptions", []),
                "command": command}
        results.append(item)
        print("%-10s %-40s tool=%s exit=%s %.1fs" % (status, prop, raw or "-", code, elapsed), flush=True)
    summary = {"tool": str(exe), "project": args.project, "date": datetime.date.today().isoformat(),
               "engine_default": args.engine, "results": results}
    (out / "results.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    counts = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    print("WROTE %s" % (out / "results.json"))
    print("RUN: %d propert(ies): %s" % (len(results), ", ".join("%s=%d" % kv for kv in sorted(counts.items()))))
    print("note: a failed or inconclusive property is a result, not a script error; report it as the tool gave it (R-030)")
    return 0


def main():
    parser = argparse.ArgumentParser(description="Probe and run a formal tool under the approval gate.")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("find-tool", help="list installed formal tools")
    sub.add_parser("tools", help="print the built-in command templates")
    probe = sub.add_parser("probe", help="probe the SVA subset of the installed tool")
    probe.add_argument("--exe", required=True)
    probe.add_argument("--probes", required=True, help="probe file, for example reference/vlsit_tool_probes_q3aformal.json")
    probe.add_argument("--work", required=True, help="new empty folder for the probe projects")
    probe.add_argument("--timeout", type=int, default=120)
    approve = sub.add_parser("approve", help="record the user's approval of the plan")
    approve.add_argument("--plan", required=True)
    approve.add_argument("--approver", required=True, help="who approved, as the user stated it")
    approve.add_argument("--statement", default="approved by the user in the conversation")
    approve.add_argument("--out", required=True)
    approve.add_argument("--force", action="store_true")
    run = sub.add_parser("run", help="run the planned properties")
    run.add_argument("--exe", required=True)
    run.add_argument("--project", required=True, help="the tool's project file (.q3a for Q3AFORMAL)")
    run.add_argument("--inventory", required=True)
    run.add_argument("--plan", required=True)
    run.add_argument("--approval", required=True)
    run.add_argument("--out-dir", required=True)
    run.add_argument("--tool", choices=("q3aformal", "custom"), default="q3aformal")
    run.add_argument("--engine", choices=("pdr", "bmc", "sweep"), default="pdr",
                     help="pdr: unbounded proof; bmc: one bounded check; sweep: bmc-sweep, every depth up to --frames (latest source build)")
    run.add_argument("--frames", type=int, default=20, help="bound for bmc and the default steps")
    run.add_argument("--timeout-ms", type=int, default=600000)
    run.add_argument("--parameter", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
    run.add_argument("--only", action="append", help="run only this plan ID or property (repeatable)")
    run.add_argument("--command-template", help="custom tool command with {exe} {project} {property} {evidence} {engine} {bound}")
    run.add_argument("--pass-regex")
    run.add_argument("--fail-regex")
    args = parser.parse_args()
    return {"find-tool": action_find_tool, "tools": action_tools, "probe": action_probe,
            "approve": action_approve, "run": action_run}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
