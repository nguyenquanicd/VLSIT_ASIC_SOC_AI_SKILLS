#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_logic_depth.py
# Function : measure the combinational logic depth of an RTL set and compare it with the specification target
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Measure the deepest combinational path of an RTL set and compare it with the depth target (R-104).

The specification sets, per clock domain, a target frequency and a maximum combinational depth per
register-to-register stage (microspec R-079, section 13.1). This script synthesizes the RTL with yosys to a
generic two-input gate netlist (`synth -flatten`, `abc -g AND,NAND,OR,NOR,XOR,XNOR,ANDNOT,ORNOT,MUX`) and runs
`ltp -noff`, which reports the longest topological path between flip-flops and ports, in gate levels. The level
count of a generic gate netlist is an early estimate of the depth in FO4 units, not a timing result: sign-off
needs synthesis to the target library and static timing analysis.

Usage:
  vlsit_logic_depth.py measure <filelist.f> --top M --max-depth N [--define NAME[=V]]... [--file F]...
                               [--clock NAME] [--out DIR] [--json FILE]
  vlsit_logic_depth.py parse <yosys log with ltp output> --max-depth N [--clock NAME] [--json FILE]
Run `measure` from the folder that the filelist paths are relative to. For a design with several clock domains,
run it once per domain with that domain's limit, on the top or on the module of that domain.

Exit codes: 0 depth within the limit, 1 depth above the limit, 2 bad input or synthesis error, 3 yosys or the slang
plugin not found. Standard library only.

Example:
  vlsit_logic_depth.py measure filelist.f --top m_fifo_top --max-depth 18 --clock CLK-CORE --out depth
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from vlsit_param_elab_check import find_yosys, fwd  # noqa: E402

GATES = "AND,NAND,OR,NOR,XOR,XNOR,ANDNOT,ORNOT,MUX"
LTP_HEAD = re.compile(r"Longest topological path in (\S+) \(length=(\d+)\)")
LTP_NODE = re.compile(r"^\s*(\d+):\s*(\S+)")


def parse_ltp(text):
    """Return (module, depth, path nodes) of the deepest path in a yosys log with `ltp` output, or None."""
    best = None
    lines = text.splitlines()
    for i, line in enumerate(lines):
        m = LTP_HEAD.search(line)
        if not m:
            continue
        nodes = []
        for nxt in lines[i + 1:]:
            n = LTP_NODE.match(nxt)
            if not n:
                break
            nodes.append(n.group(2))
        cand = (m.group(1), int(m.group(2)), nodes)
        if best is None or cand[1] > best[1]:
            best = cand
    return best


def report(found, limit, clock, json_path, log):
    module, depth, nodes = found
    start, end = (nodes[0], nodes[-1]) if nodes else ("?", "?")
    ok = depth <= limit
    print("clock %s: deepest combinational path %d gate levels (limit %d) in %s" % (clock or "-", depth, limit, module))
    print("  from %s to %s" % (start, end))
    print("RESULT: %s" % ("within the limit" if ok else "ABOVE the limit by %d levels" % (depth - limit)))
    print("note: generic-gate levels are an early estimate, not a timing result (R-104)")
    if json_path:
        Path(json_path).write_text(json.dumps({
            "clock": clock, "max_levels": limit, "measured_levels": depth, "module": module,
            "deepest_path": "%s -> %s" % (start, end), "path_nodes": nodes, "unit": "generic gate levels",
            "tool": "yosys ltp -noff", "log": fwd(log) if log else None, "within_limit": ok}, indent=2) + "\n",
            encoding="utf-8")
    return 0 if ok else 1


def measure(args):
    if not Path(args.filelist).is_file():
        print("ERROR: filelist %s not found" % args.filelist)
        return 2
    yosys = find_yosys()
    if not yosys:
        print("NOT RUN: yosys not found. Install the OSS CAD Suite (yosys with the slang plugin):")
        print("  https://github.com/YosysHQ/oss-cad-suite-build/releases")
        return 3
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="vlsit_logic_depth_"))
    out.mkdir(parents=True, exist_ok=True)
    extra = sorted({g for pat in args.file for g in (glob.glob(pat) or [pat])})
    script = ("read_slang %s %s -F %s --top %s; synth -flatten -top %s; abc -g %s; opt_clean; stat; ltp -noff" % (
        " ".join("-D %s" % d for d in args.define), " ".join(fwd(f) for f in extra), fwd(args.filelist),
        args.top, args.top, GATES))
    log = out / ("logic_depth_%s.log" % re.sub(r"[^\w]", "_", args.clock or args.top))
    env = dict(os.environ)
    ybin = Path(yosys).resolve().parent
    env["PATH"] = os.pathsep.join([str(ybin), str(ybin.parent / "lib"), env.get("PATH", "")])
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("# yosys -m slang -p \"%s\"\n" % script)
        fh.flush()
        rc = subprocess.run([yosys, "-m", "slang", "-p", script], stdout=fh, stderr=subprocess.STDOUT,
                            env=env).returncode
    text = log.read_text(encoding="utf-8", errors="replace")
    if rc != 0:
        if "slang" in text and ("not found" in text or "Can't load" in text or "No such" in text):
            print("NOT RUN: the yosys slang plugin is not available (yosys -m slang); install the OSS CAD Suite")
            return 3
        print("ERROR: yosys exit %d, see %s" % (rc, log))
        return 2
    found = parse_ltp(text)
    if not found:
        print("ERROR: no ltp result in %s" % log)
        return 2
    print("log: %s" % log)
    return report(found, args.max_depth, args.clock, args.json, log)


def parse(args):
    path = Path(args.log)
    if not path.is_file():
        print("ERROR: log %s not found" % path)
        return 2
    found = parse_ltp(path.read_text(encoding="utf-8", errors="replace"))
    if not found:
        print("ERROR: no 'Longest topological path' result in %s" % path)
        return 2
    return report(found, args.max_depth, args.clock, args.json, path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("measure", help="synthesize to generic gates with yosys and measure the depth")
    m.add_argument("filelist")
    m.add_argument("--top", required=True)
    m.add_argument("--define", action="append", default=[])
    m.add_argument("--file", action="append", default=[], help="extra source file or glob (cell models)")
    m.add_argument("--out", default="")
    p = sub.add_parser("parse", help="read the depth from an existing yosys log with ltp output")
    p.add_argument("log")
    for s in (m, p):
        s.add_argument("--max-depth", type=int, required=True, help="depth limit of section 13.1, in levels")
        s.add_argument("--clock", default="", help="clock domain ID of section 13.1")
        s.add_argument("--json", default="", help="write the result as JSON")
    args = ap.parse_args(argv)
    if args.max_depth < 1:
        print("ERROR: --max-depth must be at least 1")
        return 2
    return measure(args) if args.cmd == "measure" else parse(args)


if __name__ == "__main__":
    sys.exit(main())
