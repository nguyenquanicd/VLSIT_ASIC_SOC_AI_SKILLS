#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_rtl_profile.py
# Function : tell which formal-tool profile the SystemVerilog constructs of a design need
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Find the profiles of the formal tool that accept a design.

The scan reads the RTL as text (comments and strings removed) and matches the constructs of the profile file
(group rtl_constructs). It is a first answer, not an elaboration: it does not evaluate `ifdef, macros or
generate conditions. With --exe, --top and --clock the tool itself loads the design under each profile with an
always-true property; that runs the tool, so in the skill it follows the approval of the test plan (R-028).

Standard library only (Python 3.8 or later). The RTL is only read; every tool project is written into --work.
Exit codes: 0 a profile accepts the design, 1 no profile accepts it, 2 bad input.
"""
import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_formal_run as RUN  # noqa: E402
from vlsit_sva_lint import blank, clean_text, line_of, load_profile  # noqa: E402

DEFAULT_PROFILE = Path(__file__).resolve().parent.parent / "reference" / "vlsit_tool_profile_q3aformal.json"
SUFFIXES = (".sv", ".v")
HEADERS = (".svh", ".vh")
PREFERENCE = ("Q3A-P0-R0.9.1", "Q3A-P0-R0.10", "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT", "Q3A-FOUR-STATE-DEVELOPMENT")
CONSTANTS = re.compile(r"\b(?:localparam|parameter)\b[^;]*?(?=;|\)\s*\(|\Z)", re.S)
SUBPROGRAMS = re.compile(r"\b(function|task)\b.*?\bend\1\b", re.S)
REDUCTION = re.compile(r"(?:[(,!?:{=]|&&|\|\|)\s*(?:~&|~\||~\^|\^~|&(?![&=])|\|(?![|=\-])|\^(?!=))\s*[A-Za-z_$({]")
SIGNAL_DECL = re.compile(r"\b(?:input|output|inout|logic|wire|reg|bit)\b(?:\s+(?:logic|wire|reg|bit|var|signed|unsigned))*"
                         r"(?:\s*\[[^\]]*\])*\s+([A-Za-z_]\w*(?:\s*,\s*(?!(?:input|output|inout)\b)[A-Za-z_]\w*)*)")
TYPEDEF = re.compile(r"\btypedef\s+(struct|enum|union)\b[^{;]*\{")
DIMENSION = r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]"
OPERATORS = {"multiply": r"(?<![*(])\*(?![*)=])", "divide": r"(?<![/*])[/%](?![/*=])", "power-of-two-divide": r"(?<![/*])[/%](?![/*=])",
             "constant-divide": r"(?<![/*])[/%](?![/*=])",
             "power": r"\*\*", "folded-power": r"\*\*"}
XZ_LITERAL = r"(?:\d*\s*'\s*[sS]?[bBoOdDhH]\s*[0-9a-fA-F_]*[xXzZ][0-9a-fA-F_xXzZ?]*|(?<![\w'])'[xXzZ](?![\w']))"


def collect(paths):
    """Return (sources, headers). A directory is searched recursively; packages come first."""
    sources, headers = [], []
    for item in paths:
        path = Path(item)
        if path.is_dir():
            found = sorted(p for p in path.rglob("*") if p.suffix.lower() in SUFFIXES + HEADERS)
        elif path.is_file():
            found = [path]
        else:
            raise SystemExit("ERROR no such file or folder: %s" % item)
        for file in found:
            (headers if file.suffix.lower() in HEADERS else sources).append(file)
    if not sources:
        raise SystemExit("ERROR no .sv or .v file in the input")
    sources.sort(key=lambda p: 0 if re.search(r"(?m)^\s*package\b", read(p)) else 1)
    return sources, headers


def read(path):
    return Path(path).read_text(encoding="utf-8", errors="replace")


def prepare(text):
    """Comments and strings out; `timescale and attributes out. Line numbers stay."""
    text = clean_text(text)
    text = re.sub(r"(?m)^[ \t]*`timescale[^\n]*", blank, text)
    return re.sub(r"\(\*(?!\s*\))(?:(?!\*\)).)*\*\)", blank, text, flags=re.S)


def uncommented(text):
    """Comments out, strings kept; positions stay. Strings of system tasks and `include are not values."""
    text = re.sub(r'"(?:\\.|[^"\\\n])*"|/\*.*?\*/|//[^\n]*', lambda m: m.group(0) if m.group(0)[0] == '"' else blank(m), text,
                  flags=re.S)
    return re.sub(r"(?m)\$\w+\s*\([^;]*|^[ \t]*`(?:include|timescale)[^\n]*", blank, text)


def type_names(texts):
    """Names of the struct, enum and union types declared by typedef anywhere in the design."""
    names = {"struct": set(), "enum": set(), "union": set()}
    for text in texts:
        for match in TYPEDEF.finditer(text):
            depth, index = 0, match.end() - 1
            while index < len(text):
                depth += {"{": 1, "}": -1}.get(text[index], 0)
                if depth == 0:
                    break
                index += 1
            found = re.match(r"\}\s*(?:\[[^\]]*\]\s*)*([A-Za-z_]\w*)", text[index:])
            if found:
                names[match.group(1)].add(found.group(1))
    return names


def alternation(names):
    return "|".join(sorted(map(re.escape, names))) or r"(?!x)x"


def declaration_ranges(text, typed):
    """Spans of the packed and unpacked dimensions of declarations (not of selects)."""
    pattern = (r"\b(?:input|output|inout|logic|wire|reg|bit|%s)\b(?:\s+(?:logic|wire|reg|bit|var|signed|unsigned))*"
               r"((?:\s*%s)*)(?:\s*[A-Za-z_]\w*((?:\s*%s)*))?" % (typed, DIMENSION, DIMENSION))
    return [m.span(i) for m in re.finditer(pattern, text) for i in (1, 2) if m.group(i)]


def constant_names(text):
    """Parameters, genvars and for-loop variables: the tool treats them as constants."""
    names = set()
    for match in CONSTANTS.finditer(text):
        names.update(re.findall(r"([A-Za-z_]\w*)\s*(?:%s\s*)*=(?!=)" % DIMENSION, match.group(0)))
    for match in re.finditer(r"\bgenvar\s+([A-Za-z_]\w*(?:\s*,\s*[A-Za-z_]\w*)*)", text):
        names.update(re.findall(r"\w+", match.group(1)))
    names.update(re.findall(r"\bfor\s*\(\s*(?:int|integer)\s+(?:unsigned\s+)?([A-Za-z_]\w*)", text))
    return names


def group_end(text, index, step):
    """Index of the bracket that closes (step 1) or opens (step -1) the one at index."""
    depth = 0
    while 0 <= index < len(text):
        if text[index] in "([{":
            depth += step
        elif text[index] in ")]}":
            depth -= step
        if depth == 0:
            return index
        index += step
    return index - step


def operand(text, index, step):
    """The token, call, cast or bracketed group left (step -1) or right (step 1) of an operator at index."""
    while 0 <= index < len(text) and (text[index].isspace() or (step == 1 and text[index] in "-+~!")):
        index += step
    start = index
    openers = "([{" if step == 1 else ")]}"
    while 0 <= index < len(text):
        if text[index] in openers:
            index = group_end(text, index, step) + step
        elif text[index].isalnum() or text[index] in "_$'.:":
            index += step
        else:
            break
    return text[start:index] if step == 1 else text[index + 1:start + 1]


def is_constant(value, names):
    value = re.sub(r"'\s*[sS]?[bBhHoOdD]\s*[0-9a-fA-F_xXzZ?]+|\$bits\s*\([^()]*\)|\$\w+|\b\w+::|\b\d\w*", " ", value)
    return all(word in names or re.fullmatch(r"[A-Z_][A-Z0-9_]*", word) or word in ("int", "signed", "unsigned")
               for word in re.findall(r"[A-Za-z_]\w*", value))


def is_power_of_two(value, text):
    """True for a literal power of two, or a parameter of this file that is set to one."""
    value = value.strip().strip("()").strip()
    if re.fullmatch(r"[A-Za-z_]\w*", value):
        found = re.search(r"\b%s\s*=\s*([^,;)]+)" % value, " ".join(m.group(0) for m in CONSTANTS.finditer(text)))
        value = found.group(1).strip() if found else ""
    found = re.fullmatch(r"(?:\d*\s*'\s*[sS]?([bBoOdDhH])\s*)?([0-9a-fA-F_]+)", value)
    if not found:
        return False
    try:
        number = int(found.group(2).replace("_", ""), {"b": 2, "o": 8, "d": 10, "h": 16}[(found.group(1) or "d").lower()])
    except ValueError:
        return False
    return number > 0 and not number & (number - 1)


def is_signed(value, text):
    declared = r"\bsigned\b(?:\s*%s)*\s+(\w+)" % DIMENSION
    return "$signed" in value or bool(set(re.findall(r"[A-Za-z_]\w*", value)) & set(re.findall(declared, text)))


def arithmetic(detector, text, typed):
    """Positions of * / % ** that the baseline profile does not fold.

    The baseline folds * / % only in a parameter declaration, a declaration range and a procedural for header.
    The four-state and Event Mask profiles fold ** only in a parameter declaration, a range and a for header.
    """
    body = re.sub(r"@\s*\(\s*\*\s*\)|@\s*\*|\.\*", blank, text)
    header = r"\bfor\s*\(\s*%s[^;]*;[^;]*;(?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)"
    folded = [m.span() for m in CONSTANTS.finditer(body)] + declaration_ranges(body, typed)
    folded += [m.span() for m in re.finditer(header % (r"" if "power" in detector else r"(?:int|integer)\b"), body)]
    names = constant_names(body)
    hits = []
    for match in re.finditer(OPERATORS[detector], body):
        left, right = operand(body, match.start() - 1, -1), operand(body, match.end(), 1)
        if not left or not right:
            continue
        inside = any(first <= match.start() < last for first, last in folded)
        if detector == "folded-power":
            wanted = inside
        elif detector in ("divide", "power-of-two-divide"):
            shift = is_power_of_two(right, body) and not is_signed(left, body)
            wanted = (not inside and not (is_constant(left, names) and is_constant(right, names))
                      and shift == (detector == "power-of-two-divide"))
        elif detector == "constant-divide":
            wanted = not inside and is_constant(left, names) and is_constant(right, names)
        else:
            wanted = not inside
        if wanted:
            hits.append(match.start())
    return hits


def unknown_values(text):
    """X or Z literals used as values; casez/casex labels, inside sets and ==? patterns are not values."""
    label = r"(?:(?<=[;)])|(?<=\bend))\s*%s(?:\s*,\s*%s)*\s*:(?!:)" % (XZ_LITERAL, XZ_LITERAL)
    text = re.sub(r"\bcase[xz]\b.*?\bendcase\b", lambda m: re.sub(label, blank, m.group(0)), text, flags=re.S)
    text = re.sub(r"\binside\s*\{(?:[^{}]|\{[^{}]*\})*\}|[=!]=\?\s*%s" % XZ_LITERAL, blank, text)
    return [m.start() for m in re.finditer(XZ_LITERAL, text)]


def hints(messages):
    """What to change in the command or the RTL for the loading errors that are not a profile limit."""
    joined = "\n".join(messages)
    found = []
    missing = sorted(set(re.findall(r"unresolved module '(\w+)'", joined)))
    if missing:
        found.append("add the source files of: %s (the tool needs the whole design)" % ", ".join(missing))
    ports = sorted(set(re.findall(r"instance '(\w+)' is missing connection for port '(\w+)'", joined)))
    if ports:
        found.append("connect every port of an instance, an unused output as .port(): %s" %
                     ", ".join("%s.%s" % pair for pair in ports))
    if "exceeds the expression budget" in joined:
        found.append("a function expands past a size limit of this profile; use a profile that loads the design")
    return found


def detect(detector, text, names, raw):
    """Positions of one named detector in the prepared text of a file; raw is the same file with its strings."""
    variable = CONSTANTS.sub(blank, text)
    typed = alternation(names["struct"] | names["enum"] | names["union"])
    if detector == "literal":
        based = r"(?<![\w)\]'])'\s*[sS]?[bBhHoOdD](?=\s*[0-9a-fA-F_xXzZ?])"
        string = r"""(?:(?<![<>!=])=|==|!=|\{|\?|\.\w+\s*\()\s*\""""
        return [m.start() for m in re.finditer(based, text)] + [m.start() for m in re.finditer(string, raw)]
    if detector == "pattern-assign":
        return [m.start() for m in re.finditer(r"(?:<=|(?<![=!<>])=)\s*'\{", variable)]
    if detector == "struct-port":
        pattern = r"\b(?:input|output|inout)\s+(?:var\s+)?(?:\w+::)?(?:%s)\b" % alternation(names["struct"] | names["union"])
        outside = SUBPROGRAMS.sub(blank, text)
        return [m.start() for m in re.finditer(pattern, outside)]
    if detector in ("typed-function", "typed-task"):
        keyword = detector.split("-")[1]
        return [m.start() for m in re.finditer(r"\b%s\s+automatic\b([^;]*);" % keyword, text)
                if re.search(r"\b(?:%s)\b" % typed, m.group(1))]
    if detector == "unpacked-array":
        pattern = (r"\b(?:logic|bit|reg|wire|%s)\b(?:\s+(?:signed|unsigned))?(?:\s*\[[^\]]*\])*\s+(?!(?:signed|unsigned)\b)[A-Za-z_]\w*\s*\[" % typed)
        return [m.start() for m in re.finditer(pattern, variable)]
    if detector == "signal-index":
        signals = set()
        for match in SIGNAL_DECL.finditer(variable):
            signals.update(n.strip() for n in match.group(1).split(","))
        return [m.start() for m in re.finditer(r"[\w\]]\s*\[\s*([A-Za-z_]\w*)\b(?!\s*::)", variable) if m.group(1) in signals]
    if detector == "reduction":
        return [m.start() for m in REDUCTION.finditer(variable)]
    if detector in OPERATORS:
        return arithmetic(detector, text, typed)
    if detector == "unknown-value":
        return unknown_values(text)
    if detector == "multi-clock":
        first = {}
        for match in re.finditer(r"\balways(?:_ff)?\s*@\s*\(\s*(?:pos|neg)edge\s+(\w+)", text):
            first.setdefault(match.group(1), match.start())
        return sorted(first.values())[1:]
    if detector == "initializer":
        body = SUBPROGRAMS.sub(blank, variable)
        pattern = r"(?m)^[ \t]*(?:logic|bit|reg|%s)\b[^;()=\n]*(?<![<>=!])=(?!=)[^;\n]*;" % typed
        return [m.start() for m in re.finditer(pattern, body)]
    raise SystemExit("ERROR the profile names an unknown detector: %s" % detector)


def scan(files, profile):
    """Return one row per construct found: the construct, its locations and the profiles that accept it."""
    sources = [read(path) for path in files]
    texts = [prepare(source) for source in sources]
    raws = [uncommented(source) for source in sources]
    names = type_names(texts)
    rows = []
    for construct in profile.get("rtl_constructs", []):
        places = []
        for path, text, raw in zip(files, texts, raws):
            if "detector" in construct:
                positions = detect(construct["detector"], text, names, raw)
            else:
                positions = [m.start() for m in re.finditer(construct["regex"], text)]
            places += ["%s:%d" % (path.name, line_of(text, index)) for index in positions]
        if places:
            rows.append({"id": construct["id"], "construct": construct["construct"], "support": construct["support"],
                         "note": construct.get("note", ""), "places": places})
    return rows, texts


def candidates(rows, profiles):
    return [p for p in PREFERENCE if p in profiles and all(p in row["support"] for row in rows)]


def load_project(folder, profile_name, sources, headers, top, clock, edge, async_reset, exe, timeout):
    """Load a copy of the design under one profile with an always-true property. Return (accepted, message)."""
    folder.mkdir(parents=True, exist_ok=True)
    lines = ["Q3AFORMAL_PROJECT 2", "top %s" % top]
    inline = profile_name not in ("Q3A-P0-R0.9.1", "Q3A-P0-R0.10")
    property_text = "as_q3a_load: assert property (@(%sedge %s) 1'b1);" % (edge, clock if inline else "$root.%s.%s" % (top, clock))
    placed = False
    for header in headers:
        shutil.copyfile(str(header), str(folder / header.name))
    for path in sources:
        text = read(path)
        if inline and not placed:
            found = re.search(r"\bmodule\s+(?:automatic\s+)?%s\b" % re.escape(top), clean_text(text))
            if found:
                end = clean_text(text).find("endmodule", found.end())
                if end >= 0:
                    text = text[:end] + "  " + property_text + "\n" + text[end:]
                    placed = True
        (folder / path.name).write_text(text, encoding="utf-8")
        lines.append('source systemverilog "%s"' % path.name)
    if inline and not placed:
        return False, "module %s is not in the sources" % top
    if not inline:
        (folder / "q3a_load_sva.sv").write_text(property_text + "\n", encoding="utf-8")
        lines.append('property_source systemverilog "q3a_load_sva.sv"')
    if profile_name != "Q3A-P0-R0.9.1":
        lines.append("option profile " + profile_name)
    (folder / "p.q3a").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if profile_name == "Q3A-FOUR-STATE-DEVELOPMENT":
        command = [exe, "dev-prove-four-state", "p.q3a", "--property", "as_q3a_load", "--evidence-dir", "ev", "--steps", "1"]
        if async_reset:
            command.append("--assume-binary-async-reset")
    elif profile_name == "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT":
        command = [exe, "dev-check-events", "p.q3a", "--property", "as_q3a_load", "--output-dir", "ev", "--frames", "1"]
    else:
        command = [exe, "prove", "p.q3a", "--engine", "bmc", "--property", "as_q3a_load", "--frames", "1"]
    code, out, err, _elapsed = RUN.run_tool(command, folder, timeout)
    if code in (0, 1):
        return True, (RUN.parse_json(out) or {}).get("status", "")
    data = RUN.parse_json(out) or {}
    for entry in (data.get("diagnostics") or [])[:1]:
        return False, entry.get("message", "")
    for line in (out + "\n" + err).splitlines():
        if "ERROR" in line and not line.startswith("{"):
            return False, line.strip()
    return False, (err.strip() or "exit %s" % code)[:200]


def main(argv=None):
    parser = argparse.ArgumentParser(description="Which formal-tool profile does this RTL need?")
    parser.add_argument("rtl", nargs="+", help="RTL files or folders; list the design only, not the testbench")
    parser.add_argument("--profile", default=str(DEFAULT_PROFILE), help="tool profile JSON")
    parser.add_argument("--json", help="write the result as JSON")
    parser.add_argument("--exe", help="formal tool; confirm the answer by loading the design (needs --top and --clock)")
    parser.add_argument("--top", help="top module")
    parser.add_argument("--clock", help="a clock input of the top module")
    parser.add_argument("--work", help="new empty folder for the tool projects")
    parser.add_argument("--timeout", type=float, default=300.0)
    args = parser.parse_args(argv)
    profile = load_profile(args.profile)
    profiles = profile.get("rtl_profiles", [])
    if not profiles:
        print("ERROR the profile file has no rtl_constructs group")
        return 2
    sources, headers = collect(args.rtl)
    rows, texts = scan(sources + headers, profile)
    for row in rows:
        shown = ", ".join(row["places"][:3]) + (" (+%d)" % (len(row["places"]) - 3) if len(row["places"]) > 3 else "")
        print("%s %-52s %s" % (row["id"], row["construct"], shown))
        if len(row["support"]) != len(profiles):
            print("     accepted by: %s%s" % (", ".join(row["support"]) or "NO PROFILE",
                                              "  [%s]" % row["note"] if row["note"] else ""))
    found = candidates(rows, profiles)
    print("FILES: %d source(s), %d header(s); CONSTRUCTS: %d" % (len(sources), len(headers), len(rows)))
    if found:
        print("SCAN: use %s (also possible: %s)" % (found[0], ", ".join(found[1:]) or "none"))
    else:
        print("SCAN: no profile accepts every construct found")
        for name in profiles:
            print("  %s is blocked by %s" % (name, ", ".join(r["id"] for r in rows if name not in r["support"])))
    result = {"constructs": rows, "scan_profiles": found}
    if args.exe:
        if not (args.top and args.clock and args.work):
            print("ERROR --exe needs --top, --clock and --work")
            return 2
        if not Path(args.exe).is_file():
            print("ERROR tool not found: %s" % args.exe)
            return 2
        work = Path(args.work).resolve()
        if work.exists() and any(work.iterdir()):
            print("ERROR the work folder %s is not empty; choose a new folder" % work)
            return 2
        edge = "neg" if re.search(r"negedge\s+%s\b" % re.escape(args.clock), " ".join(texts)) and not re.search(
            r"posedge\s+%s\b" % re.escape(args.clock), " ".join(texts)) else "pos"
        async_reset = any(row["id"] == "T-28" for row in rows)
        loaded = {}
        for index, name in enumerate(p for p in PREFERENCE if p in profiles):
            ok, message = load_project(work / ("p%d" % index), name, sources, headers, args.top, args.clock, edge,
                                       async_reset, str(Path(args.exe).resolve()), args.timeout)
            loaded[name] = {"accepted": ok, "message": message}
            print("TOOL %-44s %s %s" % (name, "loads " if ok else "REJECTS", message[:150]))
        result["hints"] = hints([item["message"] for item in loaded.values() if not item["accepted"]])
        for line in result["hints"]:
            print("HINT: " + line)
        found = [name for name, item in loaded.items() if item["accepted"]]
        print("TOOL: use %s" % found[0] if found else "TOOL: no profile loads the design")
        result["tool"] = loaded
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
        print("WROTE %s" % args.json)
    return 0 if found else 1


if __name__ == "__main__":
    sys.exit(main())
