#!/usr/bin/env python3
# Function: List RTL modules, ports and module instantiations in the hierarchy.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""List Verilog/SystemVerilog modules, the instance tree of a top module, and module ports.

Purpose : speeds up analysis stage 1 (RHD-030..033) and the port part of stage 3: module definitions,
          instantiations (instance, module, file:line, parameterized or not), hierarchy tree to a depth,
          and the declared ports of one module. The RTL is only read (RHD-002).
Usage   : python vlsit_rtl_hier.py RTL_DIR [--top MODULE] [--depth N] [--ports MODULE] [--md]
          python vlsit_rtl_hier.py RTL_DIR --prepare NEW_SCRATCH_DIR
Input   : *.v, *.sv, *.vh, *.svh files below RTL_DIR.
Output  : text, or Markdown tables with --md, on stdout. With --prepare, writes
          comment-free copies under a new directory outside RTL_DIR.
Exit    : 0 success, 2 invalid input, preparation failure or module not found.
Limits  : text-level parser. Compiler directives are not evaluated (inactive `ifdef branches are listed too)
          and generate blocks are not unrolled; confirm the result in the RTL.
Only the Python standard library is used.
"""
import argparse
import os
import re
import stat
import sys
from pathlib import Path

KEYWORDS = set("""module endmodule input output inout wire reg logic integer parameter localparam assign always
always_ff always_comb always_latch initial begin end if else case endcase for generate endgenerate function
endfunction task endtask genvar posedge negedge or and not nand nor xor xnor buf default while repeat forever
supply0 supply1 tri""".split())
PARAM = r"(#\s*\((?:[^()]|\((?:[^()]|\([^()]*\))*\))*\)\s*)"
INSTANCE = re.compile(r"(?:^|[;\n\)])\s*(\w+)(?:\s+|\s*" + PARAM + r")(\w+)\s*(?:\[[^\]]*\]\s*)?\(")


RTL_SUFFIXES = {".v", ".sv", ".vh", ".svh"}
# Match literals and escaped identifiers before looking for comment delimiters.
TOKEN_PATTERN = r'"(?:\\[\s\S]|[^"\\])*"|\\\S+|//[^\r\n]*|/\*[\s\S]*?(?:\*/|\Z)'
LEXICAL_TOKENS = re.compile(TOKEN_PATTERN, re.ASCII)
SOURCE_TOKENS = re.compile(TOKEN_PATTERN.encode("ascii"))
DIRECTIVE = re.compile(
    r"^[ \t]*`(?:include|timescale|define|undef|ifdef|ifndef|else|elsif|endif)\b[^\n]*$",
    re.M,
)


def blank_token(token):
    return re.sub(r"[^\r\n]", " ", token)


def strip_comments(source):
    """Mask comment bytes, keeping all other bytes and both line break characters."""
    def replace(match):
        token = match.group()
        if token.startswith(b"/*") and (len(token) < 4 or not token.endswith(b"*/")):
            raise ValueError(f"unterminated block comment at offset {match.start()}")
        return re.sub(rb"[^\r\n]", b" ", token) if token.startswith(b"/") else token

    return SOURCE_TOKENS.sub(replace, source)


def prepare_sources(root, destination):
    root, destination = root.resolve(), destination.resolve()
    if destination == root or root in destination.parents:
        raise ValueError("the scratch directory must be outside RTL_DIR")
    files = []
    pending = [root]
    while pending:
        folder = pending.pop()
        with os.scandir(folder) as entries:
            for entry in entries:
                path = Path(entry.path)
                if entry.is_dir(follow_symlinks=False):
                    if os.name == "nt" and (entry.stat(follow_symlinks=False).st_file_attributes
                                            & stat.FILE_ATTRIBUTE_REPARSE_POINT):
                        continue
                    pending.append(path)
                elif path.suffix.lower() in RTL_SUFFIXES and entry.is_file():
                    files.append(path)
    if not files:
        raise ValueError(f"no Verilog/SystemVerilog files under {root}")
    destination.mkdir()  # A fresh directory prevents overwrites and mixed snapshots.
    for path in sorted(files):
        relative = path.relative_to(root)
        try:
            cleaned = strip_comments(path.read_bytes())
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open("xb") as handle:
                handle.write(cleaned)
        except (OSError, ValueError) as exc:
            raise ValueError(f"{relative}: {exc}") from exc
    print(f"RESULT: PASS ({len(files)} comment-free RTL files in {destination})")


def read_analysis_text(path):
    text = strip_comments(Path(path).read_bytes()).decode("utf-8", errors="surrogateescape")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = DIRECTIVE.sub("", text)
    # Strings and escaped identifiers may contain keywords or punctuation.
    return LEXICAL_TOKENS.sub(lambda match: blank_token(match.group()), text)


def scan(root):
    modules, instances, order = {}, {}, []
    for folder, _, names in os.walk(root):
        for name in sorted(names):
            if Path(name).suffix.lower() not in RTL_SUFFIXES:
                continue
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            text = read_analysis_text(path)
            starts = [(m.group(1), m.start()) for m in re.finditer(r"\bmodule\s+(\w+)", text)]
            ends = [m.end() for m in re.finditer(r"\bendmodule\b", text)]
            for index, (mod, start) in enumerate(starts):
                end = ends[index] if index < len(ends) else len(text)
                line = text.count("\n", 0, start) + 1
                modules[mod] = {"file": rel, "line": line, "path": path}
                order.append(mod)
                body = text[start:end]
                header_end = body.find(";")
                header_lines = body.count("\n", 0, header_end + 1) if header_end >= 0 else 0
                body = body[header_end + 1:] if header_end >= 0 else body
                for m in INSTANCE.finditer(body):
                    kind, inst = m.group(1), m.group(3)
                    if kind in KEYWORDS or inst in KEYWORDS or kind == mod:
                        continue
                    ln = line + header_lines + body.count("\n", 0, m.start(1))
                    instances.setdefault(mod, []).append(
                        {"inst": inst, "module": kind, "file": rel, "line": ln, "param": m.group(2) is not None})
    return modules, instances, order


def ports_of(modules, name):
    info = modules.get(name)
    if not info:
        return None
    text = read_analysis_text(info["path"])
    m = re.search(r"\bmodule\s+" + re.escape(name) + r"\b(.*?)\bendmodule\b", text, flags=re.S)
    if not m:
        return None
    found, seen = [], set()
    pattern = r"\b(input|output|inout)\b\s*(?:(?:wire|reg|logic|signed|var)\s+)*(\[[^\]]*\])?\s*([\w\s,\[\]]+?)\s*(?:[;,)]|$)"
    for d in re.finditer(pattern, m.group(1)):
        for raw in d.group(3).split(","):
            port = re.sub(r"\[.*", "", re.sub(r"\s+", "", raw))
            if re.fullmatch(r"\w+", port) and port not in KEYWORDS and port not in seen:
                seen.add(port)
                found.append((port, d.group(1), d.group(2) or ""))
    return found


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("rtl_dir")
    parser.add_argument("--top")
    parser.add_argument("--depth", type=int)
    parser.add_argument("--ports")
    parser.add_argument("--md", action="store_true")
    parser.add_argument("--prepare", type=Path, metavar="NEW_SCRATCH_DIR")
    args = parser.parse_args()
    if not os.path.isdir(args.rtl_dir):
        print("error: RTL_DIR is not a directory", file=sys.stderr)
        return 2
    try:
        if args.prepare is not None:
            if args.top is not None or args.depth is not None or args.ports is not None or args.md:
                parser.error("--prepare cannot be combined with analysis options")
            prepare_sources(Path(args.rtl_dir), args.prepare)
            return 0
        modules, instances, order = scan(args.rtl_dir)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if args.ports:
        found = ports_of(modules, args.ports)
        if not found:
            print(f"error: module '{args.ports}' not found or has no declared ports", file=sys.stderr)
            return 2
        if args.md:
            print("| Port | Direction | Width |\n|---|---|---|")
            for port, direction, width in found:
                print(f"| {port} | {direction} | {width or '1'} |")
        else:
            for port, direction, width in found:
                print(f"{port:32s} {direction:7s} {width or '1'}")
        return 0
    used = {i["module"] for lst in instances.values() for i in lst}
    tops = [m for m in order if m not in used]

    def reach(mod, seen):
        if mod in seen:
            return 0
        seen.add(mod)
        return 1 + sum(reach(i["module"], seen) for i in instances.get(mod, []) if i["module"] in modules)

    top = args.top
    if top is None:
        print(f"Modules defined: {len(order)}; candidate tops (not instantiated anywhere): {' '.join(tops)}")
        if not tops:
            print("error: no top module found", file=sys.stderr)
            return 2
        top = sorted(tops, key=lambda m: -reach(m, set()))[0]
        print(f"Selected top: {top} (largest hierarchy); use --top to override")
    if top not in modules:
        print(f"error: top module '{top}' not found", file=sys.stderr)
        return 2
    if args.md:
        print("| Depth | Instance | Module | File:line | Parent | Parameterized |\n|---|---|---|---|---|---|")
        print(f"| 0 | TOP | {top} | {modules[top]['file']}:{modules[top]['line']} | - | - |")
    else:
        print(f"TOP ({top})  {modules[top]['file']}:{modules[top]['line']}")

    def walk(mod, depth, path, parent):
        if args.depth is not None and depth > args.depth:
            return
        for i in instances.get(mod, []):
            known = i["module"] in modules
            note = "" if known else " (not defined in RTL_DIR)"
            if args.md:
                print(f"| {depth} | {i['inst']} | {i['module']}{note} | {i['file']}:{i['line']} | {parent} | {'yes' if i['param'] else 'no'} |")
            else:
                print("  " * depth + f"{i['inst']} ({i['module']}){note}  {i['file']}:{i['line']}" + ("  #params" if i["param"] else ""))
            if known and i["module"] not in path:
                walk(i["module"], depth + 1, path | {mod}, i["inst"])

    walk(top, 1, set(), "TOP")
    if not args.md:
        missing = sorted({i["module"] for lst in instances.values() for i in lst if i["module"] not in modules})
        if missing:
            print("\nModules instantiated but not defined in RTL_DIR: " + " ".join(missing))
        unref = [m for m in order if m not in used and m != top]
        if unref:
            print("Defined but never instantiated: " + " ".join(unref))
    return 0


if __name__ == "__main__":
    sys.exit(main())
