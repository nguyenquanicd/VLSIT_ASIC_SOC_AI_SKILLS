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
  load       elaborate the real project (listing command only, no property is checked) before the approval (R-048)
  approve    record the user's approval of the plan, the property files, the inventory and the loaded project (R-028)
  run        run every assert and cover row of the inventory; refuses to run without a valid approval
             and, for the proof and Event Mask commands, without a declared start state (R-044)
  tools      print the built-in command templates and the download pointer of Q3AFORMAL

Built-in tool: Q3AFORMAL (commands prove, dev-prove-four-state, dev-check-liveness, and the Event Mask commands
dev-check-events / dev-prove-events of the R151 development build). Another tool is run
with --tool custom and --command-template; its statuses are then only TOOL_PASS, TOOL_FAIL or INCONCLUSIVE
by the regular expressions the user confirmed. Standard library only (Python 3.8 or later).
Exit codes: 0 success, 1 findings (a mismatch, a failed property is NOT an error of this script), 2 bad input,
3 the approval is missing or stale. A project without a start state is bad input (2).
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_formal_inventory as INVENTORY  # noqa: E402
import vlsit_formal_constraints as CONSTRAINTS

GITHUB = "https://github.com/nguyenquanicd/Q3AFORMAL"
RELEASES = GITHUB + "/releases/tag/r17-preview"
START_DIRECTIVES = ("reset", "initial", "initial_reset")
RECORD_KEYS = ("build_id", "semantic_profile", "source_set_sha256", "project_manifest_sha256", "reset_initial_policy")
EXE_NAMES = ("q3aformal-sourcecheck.exe", "q3aformal-sourcecheck")
CLASSES = {
    "PROVEN": "PROVEN", "COVERED": "COVERED", "UNREACHABLE": "UNREACHABLE", "BOUNDED_PASS": "BOUNDED_PASS",
    "NO_VIOLATION": "NO_VIOLATION", "BOUNDED_FAIL": "FAILED", "COUNTEREXAMPLE": "FAILED", "FAILED": "FAILED", "FAIL": "FAILED",
    "BOUNDED_COVER_MISS": "COVER_NOT_FOUND", "NOT_FOUND_WITHIN_BOUND": "COVER_NOT_FOUND",
    "TIMEOUT": "INCONCLUSIVE", "RESOURCE_LIMIT": "INCONCLUSIVE", "UNKNOWN": "INCONCLUSIVE", "CANCELLED": "INCONCLUSIVE",
    "UNSUPPORTED": "ERROR", "SETUP_ERROR": "ERROR", "ELABORATION_ERROR": "ERROR",
    "INCONSISTENT_MODEL_OR_ASSUMPTIONS": "INCONSISTENT_ASSUMPTIONS", "REJECTED": "ERROR",
    "BOUNDED_COMPLETE": "BOUNDED_PASS", "BOUNDED_INCOMPLETE": "INCONCLUSIVE", "INCONCLUSIVE": "INCONCLUSIVE",
    "UNPROVEN": "INCONCLUSIVE", "WITNESS_PENDING_ASSUMPTION": "INCONCLUSIVE",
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
    lines = ["Q3AFORMAL_PROJECT 2", "top " + case.get("top", "dut"), 'source systemverilog "dut.sv"']
    dut = DUT.replace("posedge clk)", "negedge clk)") if case.get("edge") == "negedge" else DUT
    standalone_file = case.get("separate") or case.get("top") or (case["mode"] in ("prove", "events") and not case.get("inline"))
    if standalone_file:
        (folder / "dut.sv").write_text(dut + "endmodule\n", encoding="utf-8")
        body = case["property"] if case.get("verbatim") else standalone(case["property"])
        (folder / "sva.sv").write_text(body + "\n", encoding="utf-8")
        lines.append('property_source systemverilog "sva.sv"')
    else:
        (folder / "dut.sv").write_text(dut + "  " + case["property"] + "\nendmodule\n", encoding="utf-8")
    if case.get("profile"):
        lines.append("option profile " + case["profile"])
    (folder / "p.q3a").write_text("\n".join(lines) + "\n", encoding="utf-8")


def probe_command(exe, case):
    label = case.get("label", "as_a")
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


def compile_evidence(args, files):
    """(fields for the approval record, None) or (None, why the compile records do not cover what is approved)."""
    if args.not_compiled:
        return {"not_compiled": args.not_compiled}, None
    if not args.compile:
        return None, "give --compile <compile.json> of vlsit_formal_sva.py, or --not-compiled <reason> (such a plan cannot run in Q3AFORMAL)"
    digest = INVENTORY.planned_digest(args.inventory)
    hashes, properties, builds = set(), set(), []
    for name in args.compile:
        try:
            record = json.loads(Path(name).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            return None, "cannot read the compile record %s: %s" % (name, error)
        if record.get("result") != "PASS":
            return None, "the compile record %s did not pass" % name
        if record.get("inventory_planned_sha256") != digest:
            return None, "the inventory changed after the compile %s; compile again" % name
        hashes.update(f["sha256"] for f in record.get("property_files", []))
        properties.update(r["property"] for r in record.get("results", []))
        builds.append(record.get("build_id", ""))
    stale = [f.name for f in files if sha256_file(f) not in hashes]
    if stale:
        return None, "not compiled in their present content: %s" % ", ".join(stale)
    missing = [r["property"].strip() for r in read_inventory(args.inventory)
               if (r.get("kind") or "").strip().lower() in ("assert", "cover")
               and (r.get("status") or "").strip().upper() != "NOT_REQUIRED" and r["property"].strip() not in properties]
    if missing:
        return None, "rows that no compile covered: %s" % ", ".join(missing)
    return {"compiled": {"builds": sorted(set(builds)), "records": [Path(n).name for n in args.compile]}}, None


def action_approve(args):
    plan = Path(args.plan)
    files = [Path(f) for f in args.sva]
    for needed in [plan, Path(args.inventory)] + files:
        if not needed.is_file():
            print("ERROR file not found: %s" % needed)
            return 2
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it" % out)
        return 2
    compiled, problem = compile_evidence(args, files)
    if problem:
        print("REFUSED: %s (R-046)" % problem)
        return 1
    loaded, problem = load_evidence(args, files)
    if problem:
        print("REFUSED: %s (R-048)" % problem)
        return 1
    record = {"plan": plan.name, "plan_sha256": sha256_file(plan),
              "property_files": [{"name": f.name, "sha256": sha256_file(f)} for f in files],
              "inventory": Path(args.inventory).name, "inventory_planned_sha256": INVENTORY.planned_digest(args.inventory),
              "approved_by": args.approver, "date": datetime.date.today().isoformat(), "statement": args.statement}
    record.update(compiled)
    record.update(loaded)
    exception = getattr(args, "constraint_exception", None)
    if exception:
        try:
            CONSTRAINTS.authorize([], exception)
            record["constraint_exception_sha256"] = sha256_file(exception)
        except (OSError, ValueError) as error:
            print("REFUSED: %s" % error)
            return 3
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print("WROTE %s (plan sha256 %s, %d property file(s))" % (out, record["plan_sha256"][:16], len(files)))
    print("Record the same date and approver in the approval section of the plan (R-028).")
    return 0


def manifest_lines(project):
    for raw in Path(project).read_text(encoding="utf-8-sig").splitlines():
        line = raw.strip()
        if line and not line.startswith(("#", "//")):
            yield line


def project_files(project):
    """Return (all source files, property_source files) that a Q3AFORMAL project names, as paths."""
    folder = Path(project).resolve().parent
    roots = [folder]
    names = []
    for line in manifest_lines(project):
        word = line.split()[0]
        quoted = re.findall(r'"([^"]+)"', line)
        if not quoted:
            continue
        if word == "source_root":
            roots.append((folder / quoted[0]).resolve())
        elif word in ("source", "property_source", "filelist"):
            names.append((word, quoted[0]))

    def find(name, extra=()):
        for root in list(extra) + roots:
            candidate = (root / name).resolve()
            if candidate.is_file():
                return candidate
        return folder / name

    everything, properties = [], []
    for word, name in names:
        target = find(name)
        if word == "filelist" and target.is_file():
            for entry in manifest_lines(target):
                if not entry.startswith(("+", "-")):
                    everything.append(find(entry.strip('"'), [target.parent]))
            continue
        everything.append(target)
        if word == "property_source":
            properties.append(target)
    return everything, properties


def start_directives(project):
    return [line for line in manifest_lines(project) if line.split()[0] in START_DIRECTIVES]


def constraint_preflight(args):
    """Inspect the selected project before elaboration or checking properties."""
    if getattr(args, "tool", "q3aformal") == "custom":
        files = list(args.sva or [])
        top = getattr(args, "constraint_top", None)
    else:
        files, _properties = project_files(args.project)
        top = next((line.split()[1] for line in manifest_lines(args.project)
                    if line.startswith("top ") and len(line.split()) > 1), None)
    files = [args.project, *files, *getattr(args, "constraint_source", [])]
    findings = CONSTRAINTS.audit(files, top, CONSTRAINTS.read_facts(getattr(args, "facts", None)),
                                 getattr(args, "command_template", None))
    return CONSTRAINTS.authorize(findings, getattr(args, "constraint_exception", None))


def manifest_parameters(project):
    parameters = {}
    for line in manifest_lines(project):
        words = line.split(None, 2)
        if len(words) == 3 and words[0] == "parameter":
            parameters[words[1]] = re.split(r"\s+(?:#|//)", words[2], maxsplit=1)[0].strip()
    return parameters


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
    approved = {f["sha256"] for f in record.get("property_files", [])}
    if not approved or "inventory_planned_sha256" not in record:
        print("REFUSED: the approval record covers the plan only; approve again with --sva and --inventory (R-028)")
        return None
    if INVENTORY.planned_digest(args.inventory) != record["inventory_planned_sha256"]:
        print("REFUSED: the planned columns of the inventory changed after the approval (R-028)")
        return None
    if getattr(args, "tool", "q3aformal") != "custom" and "compiled" not in record:
        print("REFUSED: the property code was not compiled (%s); run vlsit_formal_sva.py compile and approve again (R-046)"
              % record.get("not_compiled", "no compile record"))
        return None
    if getattr(args, "tool", "q3aformal") == "custom":
        given = [Path(f) for f in (args.sva or [])]
        used, properties = given, given
    else:
        used, properties = project_files(args.project)
    present = {sha256_file(f) for f in used if f.is_file()}
    loaded = record.get("loaded")
    if loaded and getattr(args, "tool", "q3aformal") != "custom":
        if sha256_file(args.project) != loaded["project_sha256"]:
            print("REFUSED: the project file (sources, defines, parameters or start state) changed after the approval; "
                  "run load again and ask for a new approval (R-048)")
            return None
        if dict(getattr(args, "parameter", [])) != dict(loaded.get("parameters", [])):
            print("REFUSED: parameter overrides differ from the approved load (R-048)")
            return None
        edited = sorted(f["name"] for f in loaded.get("files", []) if f["sha256"] not in present)
        approved_names = {f["name"] for f in record.get("property_files", [])}
        edited = [name for name in edited if name not in approved_names]
        if edited:
            print("NOTE  RTL differs from the files loaded before the approval: %s; report it with the results" % ", ".join(edited))
    changed = [f.name for f in properties if not f.is_file() or sha256_file(f) not in approved]
    missing = [f["name"] for f in record["property_files"] if f["sha256"] not in present]
    if changed or missing:
        print("REFUSED: property code differs from the approved files (not approved: %s; approved but not used: %s); "
              "ask the user to approve it again (R-028)" % (", ".join(changed) or "none", ", ".join(missing) or "none"))
        return None
    return record


def read_inventory(path):
    with open(str(path), encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def tool_name(row):
    """A property of a bound monitor is addressed with its instance path, such as u_mon.as_a."""
    instance = (row.get("instance") or "").strip()
    return (instance + "." if instance else "") + row["property"].strip()


def effective_setup(args, row):
    """(engine, bound) that the run really uses; the bound is empty for an unbounded command."""
    mode = (row.get("mode") or "prove").strip() or "prove"
    engine = (row.get("engine") or args.engine).strip().lower()
    bound = (row.get("bound") or "").strip() or str(args.frames)
    if mode == "four-state" or (mode == "events" and engine != "pdr"):
        return "bmc", bound
    if mode == "liveness":
        return "liveness", ""
    return engine, bound if engine in INVENTORY.BOUNDED_ENGINES else ""


def build_command(args, row, evidence, work):
    mode = (row.get("mode") or "prove").strip() or "prove"
    prop = tool_name(row)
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
        # these commands read no --parameter; a parameter goes into the project file
        limit = ["--timeout-ms", str(args.timeout_ms)]
        if engine == "pdr":
            return base + ["dev-prove-events", args.project, "--property", prop, "--output-dir", str(evidence)] + limit
        reduced = ["--model", "cone"] if getattr(args, "event_model", "cone") == "cone" else []
        return base + ["dev-check-events", args.project, "--property", prop, "--output-dir", str(evidence),
                       "--frames", bound] + limit + reduced
    if mode == "liveness":
        command = base + ["dev-check-liveness", args.project, "--property", prop, "--evidence", str(evidence) + ".q3live"]
        for name in [s for s in re.split(r"[;,]", row.get("justice", "")) if s.strip()]:
            command += ["--justice", name.strip()]
        return command
    if engine == "sweep":
        command = base + ["bmc-sweep", args.project, "--property", prop, "--frames", bound,
                          "--timeout-ms", str(args.timeout_ms), "--bundle-dir", str(work / "bundles" / row["property"].strip())]
        return command
    command = base + ["prove", args.project]
    for name, value in args.parameter:
        command += ["--parameter", name, value]
    command += ["--timeout-ms", str(args.timeout_ms), "--engine", engine, "--property", prop]
    if engine == "pdr":
        command += ["--evidence-dir", str(evidence)]
    else:
        command += ["--frames", bound]
    command += ["--bundle-dir", str(work / "bundles" / row["property"].strip())]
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


LOAD_HINTS = (
    (r"missing connection for port", "the tool wants every output port named: connect it as .name() in a copy of the "
                                     "file and record the change in the plan (R-048)"),
    (r"expected logic, bit|Q3A_PARSE_ERROR|unsupported", "often simulation-only code: define the synthesis macro of the "
                                                         "design in the project (define NAME) and add its cell models"),
    (r"unknown module|undeclared module|not found|no module", "a source file is missing: add the library or cell file "
                                                             "that declares the module"),
)


def list_properties(exe, project, parameters, timeout_s):
    """Run the listing command, which elaborates the design and the properties and checks no property."""
    command = [str(Path(exe).resolve()), "properties", str(Path(project).resolve()), "--json"]
    for name, value in parameters:
        command += ["--parameter", name, value]
    code, stdout, stderr, _ = run_tool(command, Path(project).resolve().parent, timeout_s)
    data = parse_json(stdout) or {}
    if code != 0 or data.get("status") != "PROPERTIES":
        message = "; ".join(d.get("message", "") for d in data.get("diagnostics", []))
        return data, message or (stderr or "").strip()[-300:] or "no message"
    return data, None


def mode_of(row):
    return (row.get("mode") or "prove").strip() or "prove"


def missing_rows(data, rows):
    listed = {p["name"] for p in data.get("properties", [])}
    return [tool_name(r) for r in rows if tool_name(r) not in listed]


def load_problem(args, rows):
    """Load the real project once (design and properties); None, or why the planned properties cannot run."""
    checked = [r for r in rows if mode_of(r) != "four-state"]
    if not checked:
        return None  # the four-state profile has no listing command; each row reports its own diagnostic
    data, problem = list_properties(args.exe, args.project, args.parameter, args.timeout_ms / 1000.0 + 120)
    if problem:
        return problem
    missing = missing_rows(data, checked)
    return "the project has no property %s" % ", ".join(missing) if missing else None


def action_load(args):
    """Elaborate the real project before the approval is asked (R-048). No property is checked."""
    if not Path(args.exe).is_file() or not Path(args.project).is_file():
        print("ERROR tool or project file not found (R-029)")
        return 2
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it" % out)
        return 2
    try:
        constraint_preflight(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("REFUSED: %s" % error)
        return 3
    rows = [r for r in read_inventory(args.inventory)
            if (r.get("kind") or "").strip().lower() in ("assert", "cover")
            and (r.get("status") or "").strip().upper() != "NOT_REQUIRED"]
    checked = [r for r in rows if mode_of(r) != "four-state"]
    if not checked:
        print("UNCHECKED: the four-state profile has no listing command; approve with --not-loaded REASON")
        return 1
    data, problem = list_properties(args.exe, args.project, args.parameter, args.timeout_ms / 1000.0 + 120)
    if not problem:
        missing = missing_rows(data, checked)
        problem = "the project has no property %s" % ", ".join(missing) if missing else None
    if not problem and not start_directives(args.project) and any(mode_of(r) in ("prove", "events") for r in checked):
        problem = "the project declares no start state (R-044)"
    used, _properties = project_files(args.project)
    record = {"result": "FAIL" if problem else "PASS", "date": datetime.date.today().isoformat(),
              "tool": str(Path(args.exe).resolve()), "project": Path(args.project).name,
              "project_sha256": sha256_file(args.project), "source_set_sha256": data.get("source_set_sha256", ""),
              "files": [{"name": f.name, "sha256": sha256_file(f)} for f in used if f.is_file()],
              "parameters": args.parameter, "listed": len(data.get("properties", [])), "problem": problem or ""}
    if getattr(args, "facts", None):
        record["constraint_facts_sha256"] = sha256_file(args.facts)
    out.write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    if problem:
        print("ERROR the project does not load: %s" % problem)
        for pattern, hint in LOAD_HINTS:
            if re.search(pattern, problem, re.IGNORECASE):
                print("HINT  %s" % hint)
                break
    print("WROTE %s" % out)
    print("LOAD: %s (%d propert(ies) listed, no property checked)" % (record["result"], record["listed"]))
    return 1 if problem else 0


def load_evidence(args, files):
    """(record entry, problem) for the load check of the approval."""
    if getattr(args, "not_loaded", None):
        return {"not_loaded": args.not_loaded}, None
    if not getattr(args, "load", None):
        return None, "give --load load.json of the load check, or --not-loaded REASON when there is no RTL to load"
    path = Path(args.load)
    if not path.is_file():
        return None, "file not found: %s" % path
    record = json.loads(path.read_text(encoding="utf-8"))
    if record.get("result") != "PASS":
        return None, "the load check did not pass: %s" % record.get("problem", "")
    loaded = {f["sha256"] for f in record.get("files", [])}
    absent = [f.name for f in files if sha256_file(f) not in loaded]
    if absent:
        return None, "the loaded project did not hold this version of %s; run load again" % ", ".join(absent)
    return {"loaded": {"project_sha256": record["project_sha256"],
                       "source_set_sha256": record.get("source_set_sha256", ""), "files": record.get("files", []),
                       "parameters": record.get("parameters", []),
                       "constraint_facts_sha256": record.get("constraint_facts_sha256")}}, None


def action_run(args):
    approved = check_approval(args)
    if approved is None:
        return 3
    exe = Path(args.exe)
    if not exe.is_file():
        print("ERROR tool not found: %s (R-029)" % exe)
        return 2
    if args.tool == "custom" and not args.command_template:
        print("ERROR --tool custom needs --command-template")
        return 2
    try:
        exception = getattr(args, "constraint_exception", None)
        digest = sha256_file(exception) if exception else None
        if digest != approved.get("constraint_exception_sha256"):
            raise ValueError("R-053 diagnostic approval differs from the approved formal plan")
        facts = getattr(args, "facts", None)
        approved_facts = approved.get("loaded", {}).get("constraint_facts_sha256")
        if approved_facts and (not facts or sha256_file(facts) != approved_facts):
            raise ValueError("R-053 port facts differ from the approved load")
        diagnostic = constraint_preflight(args)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("REFUSED: %s" % error)
        return 3
    rows = [r for r in read_inventory(args.inventory)
            if (r.get("kind") or "").strip().lower() in ("assert", "cover")
            and (r.get("status") or "").strip().upper() not in ("NOT_REQUIRED",)]
    if args.only:
        wanted = set(args.only)
        rows = [r for r in rows if r.get("plan_id") in wanted or r.get("property") in wanted]
    declared = [] if args.tool == "custom" else start_directives(args.project)
    needs_start = args.tool != "custom" and any(((r.get("mode") or "prove").strip() or "prove") in ("prove", "events") for r in rows)
    if needs_start and not declared and not args.no_state and not args.any_start_state:
        print("ERROR %s declares no start state (reset ... cycles N, initial, or initial_reset). Add the directive that the "
              "profile accepts, or pass --no-state for a design without state, or --any-start-state \"<reason>\" and accept "
              "that no cover of this run counts (R-044)" % args.project)
        return 2
    if args.parameter and any(mode_of(r) == "events" for r in rows):
        print("ERROR the Event Mask commands read no --parameter: write 'parameter NAME VALUE' in the project file")
        return 2
    # the tool runs inside the project folder, so every path handed to it is absolute
    if args.tool != "custom":
        problem = load_problem(args, rows)
        if problem:
            print("ERROR the project does not load, so nothing was run: %s" % problem)
            return 2
    out = Path(args.out_dir).resolve()
    if out.exists() and any(out.iterdir()):
        print("ERROR %s is not empty; every run uses a new folder (R-002)" % out)
        return 2
    out.mkdir(parents=True, exist_ok=True)
    project_dir = Path(args.project).resolve().parent
    args.exe, args.project = str(exe.resolve()), str(Path(args.project).resolve())
    project_parameters = {} if args.tool == "custom" else manifest_parameters(args.project)
    results = []
    for row in rows:
        prop = row["property"].strip()
        evidence = out / "evidence" / prop
        evidence.parent.mkdir(parents=True, exist_ok=True)
        command = build_command(args, row, evidence, out)
        code, stdout, stderr, elapsed = run_tool(command, project_dir, args.timeout_ms / 1000.0 + 120)
        (out / ("%s.out.txt" % prop)).write_text(stdout, encoding="utf-8")
        (out / ("%s.err.txt" % prop)).write_text(stderr, encoding="utf-8")
        engine, bound = effective_setup(args, row)
        data = parse_json(stdout, last=(engine == "sweep")) or {}
        raw = data.get("status", "")
        if args.tool == "custom":
            status = custom_class(stdout + stderr, code, args)
        elif code is None:
            status = "INCONCLUSIVE"
            raw = raw or "NOT_COMPLETED"
        else:
            status = classify(raw) if raw else ("OTHER:no-json-status" if code else "OTHER:no-json-status")
        mode = (row.get("mode") or "prove").strip() or "prove"
        configuration = data.get("run_configuration") or {}
        if args.tool == "custom":
            parameters = configuration.get("parameters", {})
        else:
            parameters = project_parameters.copy()
            if "--parameter" in command[3:]:
                parameters.update(args.parameter)
        record = {k: configuration.get(k, data.get(k)) for k in RECORD_KEYS if configuration.get(k, data.get(k))}
        if args.tool == "custom":
            start_state = "set by the user's tool"
        elif args.no_state:
            start_state = "none: design without state"
        elif mode == "four-state":
            # a verified fact of the profile: an initial line is read but the design still starts in any state
            start_state = "the profile accepts no start-state directive"
        elif declared:
            start_state = "declared: " + "; ".join(declared)
        elif args.any_start_state and mode in ("prove", "events"):
            start_state = "any: " + args.any_start_state
        else:
            start_state = "the profile accepts no start-state directive"
        item = {"plan_id": row.get("plan_id", ""), "property": prop, "kind": row.get("kind", ""), "mode": mode,
                "engine": engine, "bound": bound, "start_state": start_state, "run_record": record,
                "status": status, "tool_status": raw, "exit_code": code, "elapsed_s": round(elapsed, 2),
                "evidence": str(evidence) if evidence.exists() else "",
                "bundle": str(out / "bundles" / prop) if (out / "bundles" / prop).exists() else "", "assumptions": (data.get("run_configuration") or {}).get("assumptions", []),
                "command": command, "parameters": parameters}
        if mode == "events":
            item["event_model"] = "full" if engine == "pdr" else getattr(args, "event_model", "cone")
        reason = (data.get("stop_detail") or {}).get("reason", "")
        if reason:
            item["stop_reason"] = reason
        if mode == "events" and status == "FAILED" and evidence.exists() and args.tool != "custom":
            _code, wave, _err, _elapsed = run_tool([args.exe, "dev-export-event-vcd", args.project, "--property",
                                                    tool_name(row), "--evidence-dir", str(evidence)], project_dir, 300)
            if wave.startswith("$"):
                (out / ("%s.vcd" % prop)).write_text(wave, encoding="utf-8")
                item["waveform"] = str(out / ("%s.vcd" % prop))
        if diagnostic is not None:
            item["diagnostic_status"] = status
            item["status"] = "DIAGNOSTIC"
        results.append(item)
        print("%-10s %-40s tool=%s exit=%s %.1fs" % (item["status"], prop, raw or "-", code, elapsed), flush=True)
    summary = {"tool": str(exe), "project": args.project, "date": datetime.date.today().isoformat(),
               "project_sha256": sha256_file(args.project) if Path(args.project).is_file() else "",
               "inventory_planned_sha256": INVENTORY.planned_digest(args.inventory),
               "engine_default": args.engine, "results": results}
    if diagnostic is not None:
        summary.update(signoff_eligible=False, constraint_exception=diagnostic)
        print("R-053 diagnostic only; results do not count toward formal sign-off.")
    (out / "results.json").write_text(json.dumps(summary, indent=1) + "\n", encoding="utf-8")
    counts = {}
    for item in results:
        counts[item["status"]] = counts.get(item["status"], 0) + 1
    print("WROTE %s" % (out / "results.json"))
    print("RUN: %d propert(ies): %s" % (len(results), ", ".join("%s=%d" % kv for kv in sorted(counts.items()))))
    print("note: a failed or inconclusive property is a result, not a script error; report it as the tool gave it (R-030)")
    short = [r["property"] for r in results if r.get("stop_reason") == "memory_budget" or r["tool_status"] == "RESOURCE_LIMIT"]
    if short:
        print("note: %d row(s) stopped at a resource limit, which is neither a pass nor a failure. Close other programs and "
              "rerun only these under the same approval: %s" % (len(short), " ".join("--only " + n for n in short)))
    open_ = [r["property"] for r in results if r["tool_status"] in ("BOUNDED_INCOMPLETE", "WITNESS_PENDING_ASSUMPTION")]
    if open_:
        print("note: %s left an obligation open at the bound; write the check in one cycle (R-049)" % ", ".join(open_))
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
    approve = sub.add_parser("approve", help="record the user's approval of the plan, property files and inventory")
    approve.add_argument("--plan", required=True)
    approve.add_argument("--sva", required=True, nargs="+", help="every file with properties or reference models")
    approve.add_argument("--inventory", required=True)
    approve.add_argument("--compile", nargs="+", help="compile.json records of vlsit_formal_sva.py compile (R-046)")
    approve.add_argument("--not-compiled", metavar="REASON", help="no Q3AFORMAL build compiled the code; it cannot run there")
    approve.add_argument("--load", help="load.json record of the load check of the real project (R-048)")
    approve.add_argument("--not-loaded", metavar="REASON", help="there is no RTL to load yet, or no listing command")
    approve.add_argument("--approver", required=True, help="who approved, as the user stated it")
    approve.add_argument("--statement", default="approved by the user in the conversation")
    approve.add_argument("--out", required=True)
    approve.add_argument("--force", action="store_true")
    approve.add_argument("--constraint-exception", help="separate prior user approval JSON for a diagnostic run (R-053)")
    load = sub.add_parser("load", help="elaborate the real project before asking for the approval; checks no property")
    load.add_argument("--exe", required=True)
    load.add_argument("--project", required=True)
    load.add_argument("--inventory", required=True)
    load.add_argument("--out", required=True)
    load.add_argument("--parameter", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
    load.add_argument("--timeout-ms", type=int, default=600000)
    load.add_argument("--force", action="store_true")
    run = sub.add_parser("run", help="run the planned properties")
    run.add_argument("--exe", required=True)
    run.add_argument("--project", required=True, help="the tool's project file (.q3a for Q3AFORMAL)")
    run.add_argument("--inventory", required=True)
    run.add_argument("--plan", required=True)
    run.add_argument("--approval", required=True)
    run.add_argument("--sva", nargs="+", help="with --tool custom: the property files the command reads")
    run.add_argument("--no-state", action="store_true", help="the design has no state element, so no start state is needed")
    run.add_argument("--any-start-state", metavar="REASON", help="start from any state; no cover of this run counts (R-044)")
    run.add_argument("--out-dir", required=True)
    run.add_argument("--tool", choices=("q3aformal", "custom"), default="q3aformal")
    run.add_argument("--engine", choices=("pdr", "bmc", "sweep"), default="pdr",
                     help="pdr: unbounded proof; bmc: one bounded check; sweep: bmc-sweep, every depth up to --frames (latest source build)")
    run.add_argument("--frames", type=int, default=20, help="bound for bmc and the default steps")
    run.add_argument("--timeout-ms", type=int, default=600000)
    run.add_argument("--parameter", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
    run.add_argument("--event-model", choices=("cone", "full"), default="cone",
                     help="bounded Event Mask checks: cone of influence (less memory, the default) or the full model")
    run.add_argument("--only", action="append", help="run only this plan ID or property (repeatable)")
    run.add_argument("--command-template", help="custom tool command with {exe} {project} {property} {evidence} {engine} {bound}")
    run.add_argument("--pass-regex")
    run.add_argument("--fail-regex")
    for phase in (load, run):
        phase.add_argument("--facts", help="reviewed spec_facts.json for the formal boundary (R-053)")
        phase.add_argument("--constraint-source", action="append", default=[], help="additional used constraint source, repeatable")
        phase.add_argument("--constraint-exception", help="prior user approval JSON, diagnostic only (R-053)")
    run.add_argument("--constraint-top", help="formal boundary top for a custom project")
    args = parser.parse_args()
    return {"find-tool": action_find_tool, "tools": action_tools, "probe": action_probe,
            "approve": action_approve, "load": action_load, "run": action_run}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
