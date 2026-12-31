#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_sva.py
# Function : write the wrapper skeleton of the properties and compile them with Q3AFORMAL on a stub of the design
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Make sure the property code compiles and starts to run in the tool (R-046, R-047).

scaffold  writes a wrapper module that instantiates the design with the port names of the specification.
compile   builds a stub of the design from the same port table, loads the property files with the tool and
          runs the real command of every assert and cover row of the inventory with a small bound. No RTL of
          the user is read, so it runs before the approval (R-028). A verdict on the stub means nothing; only
          "accepted" or "rejected" counts. The record it writes is required by `vlsit_formal_run.py approve`.

Exit codes: 0 compiled, 1 at least one rejection, 2 bad input, 3 no tool.
Standard library only (Python 3.8 or later).
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_formal_inventory as INVENTORY  # noqa: E402
import vlsit_formal_run as RUN
import vlsit_sva_lint as LINT  # noqa: E402

OPTION_OF_MODE = {"four-state": "Q3A-FOUR-STATE-DEVELOPMENT", "events": "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT",
                  "liveness": "Q3A-LIVENESS-DEVELOPMENT"}
# statuses with which the tool says that it did not accept the code or the request
REJECTED = ("", "UNSUPPORTED", "ELABORATION_ERROR", "SETUP_ERROR", "ENGINE_ERROR", "REJECTED")


class InputError(Exception):
    pass


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def load_facts(path):
    try:
        facts = json.loads(Path(path).read_text(encoding="utf-8"))
        ports = facts["ports"]
    except (OSError, ValueError, KeyError) as error:
        raise InputError("cannot read the specification facts %s: %s" % (path, error))
    if not ports:
        raise InputError("the facts hold no port; complete the port table of the specification (R-005)")
    return facts


def direction(port):
    word = port["direction"].strip().lower()
    if word.startswith("inout"):
        raise InputError("port %s is inout; the stub cannot model it, ask the user how to treat it (R-004)" % port["name"])
    if word.startswith("i"):
        return "input"
    if word.startswith("o"):
        return "output"
    raise InputError("port %s has the unknown direction '%s'" % (port["name"], port["direction"]))


def port_range(port):
    """The packed range of a port from the width cell: 1, 8, PARA_W, PARA_W/8 or [PARA_W-1:0]."""
    width = port.get("width", "").replace("`", "").strip()
    if width in ("", "1"):
        return "", "1"
    if re.fullmatch(r"\[[\w\s+\-*/()$]+:[\w\s+\-*/()$]+\]", width):
        high, low = width[1:-1].split(":")
        return width + " ", "(%s)-(%s)+1" % (high.strip(), low.strip())
    if re.fullmatch(r"\d+", width):
        return "[%d:0] " % (int(width) - 1), width
    if re.fullmatch(r"[\w\s+\-*/()$]+", width) and re.search(r"[A-Za-z_]", width):
        return "[(%s)-1:0] " % width, width
    raise InputError("port %s: the width '%s' is not a number, a parameter expression or a range; correct the port table (R-004)"
                     % (port["name"], width))


def names_in_ranges(ports):
    found = []
    for port in ports:
        for name in re.findall(r"(?<![$\w'])[A-Za-z_]\w*", port_range(port)[0]):
            if name not in found:
                found.append(name)
    return found


def port_list(ports):
    return ",\n".join("  %-6s logic %s%s" % (direction(p), port_range(p)[0], p["name"]) for p in ports)


def action_scaffold(args):
    facts = load_facts(args.facts)
    ports = facts["ports"]
    values = dict(args.param)
    missing = [n for n in names_in_ranges(ports) if n not in values]
    if missing:
        raise InputError("give a value for %s with --param NAME VALUE (the port widths use it)" % ", ".join(missing))
    out = Path(args.out)
    if out.exists():
        raise InputError("%s exists; a scaffold never replaces property code" % out)
    parameters = ",\n".join("  parameter int %s = %s" % item for item in values.items())
    header = "module %s_formal%s (\n%s\n);\n" % (args.design, " #(\n%s\n)" % parameters if values else "", port_list(ports))
    passed = " #(%s)" % ", ".join(".%s(%s)" % (n, n) for n in values) if values else ""
    connections = ",\n".join("    .%s(%s)" % (p["name"], p["name"]) for p in ports)
    text = ("// Properties of %s. Top of the formal project: %s_formal (R-047).\n"
            "// When the RTL uses another port name, change only the name after the dot (R-027).\n"
            "%s\n  %s%s u_dut (\n%s\n  );\n\n"
            "  // Reference models: ports, parameters and other models only (R-042).\n\n"
            "  // Properties: labels as_, am_, c_; one explicit clock each (R-025, R-026).\n\n"
            "endmodule\n") % (args.design, args.design, header, args.design, passed, connections)
    out.write_text(text, encoding="utf-8")
    print("WROTE %s (top %s_formal, %d port(s), %d parameter(s))" % (out, args.design, len(ports), len(values)))
    return 0


def modules_of(text):
    """(name, parameter list text, body) of every module in the text."""
    found = []
    for match in re.finditer(r"\bmodule\s+([A-Za-z_]\w*)(.*?)\bendmodule\b", text, flags=re.S):
        name, rest = match.group(1), match.group(2)
        parameters = ""
        head = re.match(r"\s*#\s*\(", rest)
        if head:
            depth, index = 1, head.end()
            while index < len(rest) and depth:
                depth += {"(": 1, ")": -1}.get(rest[index], 0)
                index += 1
            parameters = rest[head.end():index - 1]
        found.append((name, parameters, rest))
    return found


def find_wrapper(texts, design):
    """The module that instantiates the design, or None when the design itself is the top ($root or bind form)."""
    instance = re.compile(r"(?m)^\s*%s\s*(?:#\s*\(|[A-Za-z_]\w*\s*\()" % re.escape(design))
    for text in texts:
        for name, parameters, body in modules_of(text):
            if instance.search(body):
                return name, parameters, body
    return None


def stub_source(facts, design, wrapper, params):
    """A module with the specified ports and nothing of the real design: outputs hold an arbitrary value."""
    declared = []
    if wrapper:
        _name, head, body = wrapper
        if head.strip():
            declared.append(head.strip().rstrip(","))
        used = set(names_in_ranges(facts["ports"]))
        for match in re.finditer(r"\blocalparam\b([^;=]*?)\b([A-Za-z_]\w*)\s*=\s*([^;]+);", body):
            if match.group(2) in used:
                declared.append("parameter%s%s = %s" % (match.group(1) or " ", match.group(2), match.group(3).strip()))
    known = " ".join(declared)
    declared += ["parameter int %s = %s" % (n, v) for n, v in params if not re.search(r"\b%s\b" % re.escape(n), known)]
    known = " ".join(declared)
    missing = [n for n in names_in_ranges(facts["ports"]) if not re.search(r"\b%s\b" % re.escape(n), known)]
    if missing:
        raise InputError("the port widths use %s: declare it as a parameter of the wrapper or pass --param NAME VALUE"
                         % ", ".join(missing))
    header = " #(\n  %s\n)" % ",\n  ".join(declared) if declared else ""
    clocks = [c for c in facts.get("clocks", []) if any(p["name"] == c and direction(p) == "input" for p in facts["ports"])]
    lines = ["// Stub generated from the port table of the specification. Not the design.",
             "module %s%s (\n%s\n);" % (design, header, port_list(facts["ports"]))]
    for index, port in enumerate(p for p in facts["ports"] if direction(p) == "output"):
        packed, width = port_range(port)
        if clocks:
            lines.append("  logic %sr_stub_%d;" % (packed, index))
            lines.append("  always_ff @(posedge %s) r_stub_%d <= r_stub_%d;" % (clocks[0], index, index))
            lines.append("  assign %s = r_stub_%d;" % (port["name"], index))
        else:
            lines.append("  assign %s = {(%s){1'b0}};" % (port["name"], width))
    for index, clock in enumerate(clocks):
        lines.append("  logic r_stub_clk_%d;\n  always_ff @(posedge %s) r_stub_clk_%d <= 1'b1;" % (index, clock, index))
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def diagnostic(data, stderr):
    messages = [d.get("message", "") for d in data.get("diagnostics", [])]
    return "; ".join(messages) or ([line for line in stderr.splitlines() if "ERROR" in line] or [""])[-1] or "no message"


def declared_in(texts, name):
    return any(re.search(r"(?<![\w$])%s\s*:\s*(?:assert|assume|cover)\s+property\b" % re.escape(name), t) for t in texts)


# operators that spread a check over more than one cycle
MULTI_CYCLE = re.compile(r"##|\|=>|#=#|#-#|\[\s*(?:\*|=|->)|\b(?:throughout|within|intersect|until|until_with|s_until|"
                         r"s_until_with|nexttime|s_nexttime|eventually|s_eventually)\b")


def multi_cycle(texts, rows):
    """Names of assertions and assumptions that leave an obligation open at the bound of an Event Mask check."""
    bounded = [r for r in rows if RUN.mode_of(r) == "events" and (r.get("engine") or "").strip().lower() not in ("", "pdr")]
    if not bounded:
        return []
    checked = {r["property"].strip() for r in bounded if r["kind"].strip().lower() == "assert"}
    found = []
    for text in texts:
        items = LINT.statements(text)
        declared = {i["label"]: i["body"] for i in items if i["kind"].startswith("declaration:")}
        for item in items:
            if not (item["kind"] == "assume" or item["kind"] == "assert" and item["label"] in checked):
                continue
            body, pending, seen = item["body"], [item["body"]], set()
            while pending:
                for word in re.findall(r"\b[A-Za-z_]\w*\b", pending.pop()):
                    if word in declared and word not in seen:
                        seen.add(word)
                        pending.append(declared[word])
                        body += " " + declared[word]
            if MULTI_CYCLE.search(body):
                found.append(item["label"] or "unnamed " + item["kind"])
    return found


def action_compile(args):
    if not Path(args.exe).is_file():
        print("ERROR tool not found: %s (R-029)" % args.exe)
        return 3
    exe = str(Path(args.exe).resolve())
    facts = load_facts(args.facts)
    files = [Path(f) for f in args.sva]
    for path in files:
        if not path.is_file():
            raise InputError("file not found: %s" % path)
    names = [f.name for f in files]
    if len(set(names)) != len(names) or "stub.sv" in names:
        raise InputError("give property files with distinct names, none called stub.sv")
    texts = [strip_comments(f.read_text(encoding="utf-8-sig")) for f in files]
    wrapper = find_wrapper(texts, args.design)
    top = args.top or (wrapper[0] if wrapper else args.design)
    try:
        RUN.CONSTRAINTS.authorize(RUN.CONSTRAINTS.audit(files, top, facts), getattr(args, "constraint_exception", None))
    except (OSError, ValueError, TypeError, KeyError) as error:
        raise InputError(str(error)) from error
    stub = stub_source(facts, args.design, wrapper, args.param)
    out = Path(args.out_dir).resolve()
    if out.exists() and any(out.iterdir()):
        raise InputError("%s is not empty; every compile uses a new folder (R-002)" % out)
    rows = [r for r in RUN.read_inventory(args.inventory)
            if (r.get("kind") or "").strip().lower() in ("assert", "cover")
            and (r.get("status") or "").strip().upper() != "NOT_REQUIRED"
            and declared_in(texts, r["property"].strip())]
    if not rows:
        raise InputError("no assert or cover row of the inventory is declared in the property files")
    out.mkdir(parents=True, exist_ok=True)
    modes = []
    for row in rows:
        mode = (row.get("mode") or "prove").strip() or "prove"
        if mode not in modes:
            modes.append(mode)
    results, problems, build = [], [], ""
    for mode in modes:
        folder = out / mode
        folder.mkdir()
        (folder / "stub.sv").write_text(stub, encoding="utf-8")
        manifest = ["Q3AFORMAL_PROJECT 2", "top " + top, 'source systemverilog "stub.sv"']
        for path in files:
            (folder / path.name).write_bytes(path.read_bytes())
            manifest.append('property_source systemverilog "%s"' % path.name)
        option = OPTION_OF_MODE.get(mode, args.profile)
        if option:
            manifest.append("option profile " + option)
        (folder / "p.q3a").write_text("\n".join(manifest) + "\n", encoding="utf-8")
        group = [r for r in rows if ((r.get("mode") or "prove").strip() or "prove") == mode]
        blocked = ""
        # the four-state profile has no listing command; its rows are checked one by one below
        if mode != "four-state":
            code, stdout, stderr, _ = RUN.run_tool([exe, "properties", "p.q3a", "--json"], folder, args.timeout_ms / 1000.0 + 60)
            data = RUN.parse_json(stdout) or {}
            if code != 0 or data.get("status") != "PROPERTIES":
                blocked = diagnostic(data, stderr or "")
                problems.append("%s: the property files do not load: %s" % (mode, blocked))
            else:
                listed = {p["name"] for p in data.get("properties", []) if p.get("kind") in ("assert", "cover")}
                known = {RUN.tool_name(r) for r in rows}
                for name in sorted(listed - known):
                    problems.append("%s: the tool lists %s, which no inventory row names, so it would never run (R-026)" % (mode, name))
        for row in group:
            name = row["property"].strip()
            if blocked:
                status, message = "NOT_LOADED", blocked
            else:
                small = dict(row)
                if (row.get("bound") or "").strip().isdigit():
                    small["bound"] = str(min(int(row["bound"]), 4))
                setup = argparse.Namespace(exe=exe, project="p.q3a", tool="q3aformal", engine="pdr", frames=4,
                                           timeout_ms=args.timeout_ms, parameter=[], command_template=None)
                command = RUN.build_command(setup, small, folder / "ev" / name, folder / "run")
                (folder / "ev").mkdir(exist_ok=True)
                code, stdout, stderr, _ = RUN.run_tool(command, folder, args.timeout_ms / 1000.0 + 60)
                data = RUN.parse_json(stdout, last=(small.get("engine", "").strip().lower() == "sweep")) or {}
                raw = data.get("status", "")
                build = build or (data.get("run_configuration") or {}).get("build_id", "") or data.get("build_id", "")
                if code is None:
                    status, message = "NOT_FINISHED", "the tool did not finish; raise --timeout-ms"
                elif code not in (0, 1) and raw != "INCONSISTENT_MODEL_OR_ASSUMPTIONS" or raw in REJECTED:
                    status, message = "REJECTED", diagnostic(data, stderr or "")
                else:
                    status, message = "COMPILED", ""
                    if raw == "INCONSISTENT_MODEL_OR_ASSUMPTIONS":
                        print("WARN  %s: the assumptions contradict each other on the stub; check them (R-014)" % name)
            results.append({"property": name, "plan_id": row.get("plan_id", ""), "mode": mode, "status": status, "message": message})
            print("%-12s %-8s %-40s %s" % (status, mode, name, message[:150]), flush=True)
    for name in multi_cycle(texts, rows):
        problems.append("%s spans more than one cycle, so a bounded Event Mask check ends BOUNDED_INCOMPLETE: compare in "
                        "one cycle against a reference register that holds the condition (R-049)" % name)
    for line in problems:
        print("ERROR " + line)
    passed = not problems and all(r["status"] == "COMPILED" for r in results)
    record = {"result": "PASS" if passed else "FAIL", "date": datetime.date.today().isoformat(), "tool": exe, "build_id": build,
              "design": args.design, "top": top, "profile": args.profile or "",
              "property_files": [{"name": f.name, "sha256": RUN.sha256_file(f)} for f in files],
              "inventory_planned_sha256": INVENTORY.planned_digest(args.inventory), "results": results, "problems": problems}
    (out / "compile.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    print("WROTE %s" % (out / "compile.json"))
    print("COMPILE: %d row(s), %d rejected; top %s%s" % (len(results), sum(r["status"] != "COMPILED" for r in results), top,
          "" if wrapper else " (the design is the top)"))
    print("RESULT: %s" % record["result"])
    return 0 if passed else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Write the property wrapper and compile the properties on a stub of the design.")
    sub = parser.add_subparsers(dest="action", required=True)
    scaffold = sub.add_parser("scaffold", help="write the wrapper skeleton from the port table")
    scaffold.add_argument("--facts", required=True, help="spec_facts.json of vlsit_formal_spec.py extract")
    scaffold.add_argument("--design", required=True, help="module name of the design")
    scaffold.add_argument("--out", required=True)
    scaffold.add_argument("--param", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"))
    compile_ = sub.add_parser("compile", help="load and start every property in Q3AFORMAL on a stub of the design")
    compile_.add_argument("--exe", required=True)
    compile_.add_argument("--facts", required=True)
    compile_.add_argument("--design", required=True)
    compile_.add_argument("--sva", required=True, nargs="+", help="the property files, in load order")
    compile_.add_argument("--inventory", required=True)
    compile_.add_argument("--out-dir", required=True)
    compile_.add_argument("--top", help="default: the module that instantiates the design, else the design")
    compile_.add_argument("--profile", help="option profile of the prove rows, for example Q3A-P0-R0.10")
    compile_.add_argument("--param", nargs=2, action="append", default=[], metavar=("NAME", "VALUE"),
                          help="stub parameter when no wrapper declares it")
    compile_.add_argument("--timeout-ms", type=int, default=60000)
    compile_.add_argument("--constraint-exception", help="prior user approval JSON for diagnostic constraints (R-053)")
    args = parser.parse_args(argv)
    try:
        return {"scaffold": action_scaffold, "compile": action_compile}[args.action](args)
    except InputError as error:
        print("ERROR %s" % error)
        return 2


if __name__ == "__main__":
    sys.exit(main())
