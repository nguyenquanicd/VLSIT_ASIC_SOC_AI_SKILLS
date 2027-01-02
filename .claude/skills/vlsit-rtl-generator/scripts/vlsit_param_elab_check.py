#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_param_elab_check.py
# Function : elaborate an RTL set in several parameter configurations and report never-loaded registers
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Elaborate an RTL file set for several parameter configurations and report registers without a load path (R-101).

A register that an always_ff resets but never loads in a configuration (for example its only load is under
`if (PARA_X == 1)` and the build has PARA_X = 0) keeps its reset value for ever. Synopsys Design Compiler elaborates
it as a latch and stops (ELAB-395 with hdlin_check_no_latch, ELAB-978); yosys-slang replaces it by an undriven x
constant without a message, and simulation shows the reset value, so lint and tests do not see it (R-100).

The script runs yosys with the slang plugin (`read_slang`, `proc`, `opt_expr`, `opt_clean`, `write_json`) for each
configuration and reports:
  never loaded (x)  a named register net reg_* whose bits are the constant x (assigned only in reset)
  D=Q               a flip-flop whose data input is its own output (never loaded)
  EN=0              a flip-flop whose enable is constant inactive

Usage:
  vlsit_param_elab_check.py <filelist.f> --top M [--out DIR] [--define NAME[=V]]... [--file F]...
                            [--matrix approved-configurations.json | --configs default,all_off,all_on,flip:NAME,...]
Run it from the folder that the filelist paths are relative to.

Configurations: default, all_off, all_on and flip:<PARA> for every binary enable of the top module (a parameter
whose default is 0 or 1 and whose name ends in _EN or _ENABLE, plus the names given with --param). The default set
is all of them. Add --define VLSIT_SYNTHESIS and the cell models with --file when the RTL has a synthesis branch.

Use a JSON matrix for sign-off. Each row lists the entire legal elaboration case:\n{"configurations":[{"id":"default","parameters":{},"defines":[]},\n {"id":"wide_synth","parameters":{"PARA_WIDTH":32},"defines":["VLSIT_SYNTHESIS"]}]}\nThe script checks for latch cells before optimization and bounds diagnostics for each row.\nThe approved parameter and branch inventory must be reconciled against the rows.\n\nExit codes: 0 no finding, 1 findings, 2 bad input or elaboration error, 3 yosys or the slang plugin not found.
Standard library only.

Example:
  vlsit_param_elab_check.py filelist.f --top m_canfd_top --define VLSIT_SYNTHESIS --file ../cells/VLSIT_CELL_*.sv
"""
import argparse
import glob
import json
import os
import re
import shutil
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HOME = Path.home()
SUITE_DIRS = [os.environ.get("OSS_CAD_SUITE", ""), r"C:\Tools\oss-cad-suite", str(HOME / "oss-cad-suite"),
              "/opt/oss-cad-suite", "/usr/local/oss-cad-suite", str(HOME / "tools" / "oss-cad-suite")]
FF_TYPES = {"$dff", "$adff", "$dffe", "$adffe", "$sdff", "$sdffe", "$sdffce", "$aldff", "$aldffe", "$dffsr",
            "$dffsre"}


def find_yosys():
    exe = shutil.which("yosys")
    if exe:
        return exe
    for d in SUITE_DIRS:
        if not d:
            continue
        for name in ("yosys.exe", "yosys"):
            cand = Path(d) / "bin" / name
            if cand.is_file():
                return str(cand)
    return None


def read_filelist(path):
    files = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.split("//")[0].strip()
        if line and not line.startswith(("+", "-")):
            files.append(line)
    return files


def top_params(files, top, extra):
    """Binary enable parameters (name -> default) of the top module."""
    for f in files:
        try:
            text = Path(f).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        m = re.search(r"\bmodule\s+%s\b(.*?)\bendmodule\b" % re.escape(top), text, re.S)
        if not m:
            continue
        found = {}
        for pm in re.finditer(r"\bparameter\b[^=;,]*?\b(\w+)\s*=\s*([^,;)\n]+)", m.group(1)):
            name, val = pm.group(1), pm.group(2).strip()
            v = re.sub(r"^\d*'[sS]?[dDbBhH]", "", val)
            if v in ("0", "1") and (name.endswith(("_EN", "_ENABLE")) or name in extra):
                found[name] = int(v)
        return found
    return None


def config_params(cfg, enables):
    if cfg == "default":
        return {}
    if cfg == "all_off":
        return {k: 0 for k in enables}
    if cfg == "all_on":
        return {k: 1 for k in enables}
    if cfg.startswith("flip:") and cfg[5:] in enables:
        return {cfg[5:]: 1 - enables[cfg[5:]]}
    raise SystemExit("unknown configuration %s" % cfg)


def reviewed_configurations(path):
    """Read explicit legal parameter and synthesis define combinations."""
    rows = json.loads(Path(path).read_text(encoding="utf-8"))["configurations"]
    if not isinstance(rows, list) or not rows:
        raise ValueError("configurations must be a nonempty list")
    seen = set()
    configurations = []
    for row in rows:
        tag, params, defines = row["id"], row.get("parameters", {}), row.get("defines", [])
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_-]*", tag) or tag.casefold() in seen:
            raise ValueError("configuration IDs must be unique and contain only letters, digits, _ or -")
        if not isinstance(params, dict) or not all(
                re.fullmatch(r"[A-Za-z_]\w*", key) and (type(value) is int or (
                    isinstance(value, str) and re.fullmatch(r"[+-]?(?:\d[\d_]*|\d+'[sS]?[bBoOdDhH][0-9a-fA-F_]+)|[A-Za-z_]\w*(?:::\w+)*", value)))
                for key, value in params.items()):
            raise ValueError("%s: parameters must map identifiers to integer literals or enum names" % tag)
        if not isinstance(defines, list) or not all(
                isinstance(d, str) and re.fullmatch(r"[A-Za-z_]\w*(?:=[A-Za-z0-9_+-]+)?", d) for d in defines):
            raise ValueError("%s: defines must be a list of NAME or NAME=VALUE" % tag)
        seen.add(tag.casefold())
        configurations.append((tag, params, defines))
    if not any(tag == "default" and not params for tag, params, _ in configurations):
        raise ValueError("include id default without parameter overrides")
    return configurations


def fwd(p):
    return str(p).replace("\\", "/")


def elaborate(yosys, cfg, params, defines, args, extra_files, out):
    tag = re.sub(r"[^\w-]", "_", cfg)
    js = out / ("%s.json" % tag)
    gopts = " ".join("-G %s=%s" % (k, v) for k, v in params.items())
    dopts = " ".join("-D %s" % d for d in [*args.define, *defines])
    files = " ".join(fwd(f) for f in extra_files)
    script = "read_slang %s %s -F %s --top %s %s; proc; select -assert-none t:$*latch*; opt_expr; opt_clean; write_json %s" % (
        dopts, files, fwd(args.filelist), args.top, gopts, fwd(js))
    log = out / ("%s.log" % tag)
    env = dict(os.environ)
    ybin = Path(yosys).resolve().parent
    env["PATH"] = os.pathsep.join([str(ybin), str(ybin.parent / "lib"), env.get("PATH", "")])
    with open(log, "w", encoding="utf-8") as fh:
        command = [yosys, "-q", "-m", "slang", "-p", script]
        fh.write("$ " + shlex.join(command) + "\n")
        fh.flush()
        rc = subprocess.run(command, stdout=fh, stderr=subprocess.STDOUT, env=env).returncode
    text = log.read_text(encoding="utf-8", errors="replace").partition("\n")[2]
    if re.search(r"(?<!\w)(?:-W)?(?:index-oob|range-oob|SELRANGE)\b|(?:index|selection|range).*out of (?:range|bounds)", text, re.I):
        return None, "COM-12/P35 out-of-range access, see %s" % log
    if re.search(r"(?im)^ERROR:.*(?:latch inferred|inferred latch|selection is not empty: t:\$\*latch\*)", text):
        return None, "COM-07 inferred latch, see %s" % log
    if rc != 0 or not js.is_file():
        if "slang" in text and ("not found" in text or "Can't load" in text or "No such" in text):
            return None, "slang plugin not found"
        return None, "yosys exit %d, see %s" % (rc, log)
    found = analyse(json.loads(js.read_text(encoding="utf-8")))
    js.unlink()
    return found, None


def analyse(data):
    found = []
    for mname, mod in data.get("modules", {}).items():
        names = {}
        for nname, n in mod.get("netnames", {}).items():
            for i, b in enumerate(n["bits"]):
                if isinstance(b, int) and (b not in names or nname.split(".")[-1].startswith("reg_")):
                    names[b] = nname
        for c in mod.get("cells", {}).values():
            if c["type"] not in FF_TYPES:
                continue
            con = c["connections"]
            q, d, en = con.get("Q", []), con.get("D", []), con.get("EN")
            pol = str(c.get("parameters", {}).get("EN_POLARITY", "1"))
            pol_bit = int(pol[-1]) if pol and pol[-1] in "01" else 1
            en_dead = en is not None and len(en) == 1 and isinstance(en[0], str) and en[0] in "01" and \
                int(en[0]) != pol_bit
            dead = list(range(len(q))) if en_dead else [i for i, (a, b) in enumerate(zip(q, d)) if a == b]
            if dead:
                src = re.sub(r".*[\\/]", "", c.get("attributes", {}).get("src", "?").split("|")[0])
                regs = sorted({names.get(q[i], "?") for i in dead})
                found.append((mname, ",".join(regs), len(dead), len(q), src, "EN=0" if en_dead else "D=Q"))
        for nname, n in mod.get("netnames", {}).items():
            if not nname.split(".")[-1].startswith("reg_"):
                continue
            xb = [i for i, b in enumerate(n["bits"]) if b == "x"]
            if xb:
                src = re.sub(r".*[\\/]", "", n.get("attributes", {}).get("src", "?").split("|")[0])
                found.append((mname, nname, len(xb), len(n["bits"]), src, "never loaded (x)"))
    return found


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog=__doc__.split("Use a JSON matrix", 1)[1], formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("filelist")
    ap.add_argument("--top", required=True)
    ap.add_argument("--out", default="")
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--file", action="append", default=[], help="extra source file or glob (cell models)")
    ap.add_argument("--param", action="append", default=[], help="extra binary parameter to vary")
    options = ap.add_mutually_exclusive_group()
    options.add_argument("--configs", default="")
    options.add_argument("--matrix", type=Path, help="approved JSON with explicit legal parameter/define configurations")
    args = ap.parse_args(argv)
    if not Path(args.filelist).is_file():
        print("ERROR: filelist %s not found" % args.filelist)
        return 2
    yosys = find_yosys()
    if not yosys:
        print("NOT RUN: yosys not found. Install the OSS CAD Suite (yosys with the slang plugin):")
        print("  https://github.com/YosysHQ/oss-cad-suite-build/releases")
        return 3
    files = read_filelist(args.filelist)
    extra_files = sorted({g for pat in args.file for g in (glob.glob(pat) or [pat])})
    enables = top_params(files + extra_files, args.top, set(args.param))
    if enables is None:
        print("ERROR: module %s not found in the filelist" % args.top)
        return 2
    cfgs = args.configs.split(",") if args.configs else \
        ["default", "all_off", "all_on"] + ["flip:%s" % k for k in sorted(enables)]
    try:
        configurations = reviewed_configurations(args.matrix) if args.matrix else [(cfg, config_params(cfg, enables), []) for cfg in cfgs]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print("ERROR: invalid configuration matrix: %s" % exc)
        return 2
    out = Path(args.out) if args.out else Path(tempfile.mkdtemp(prefix="vlsit_param_elab_"))
    out.mkdir(parents=True, exist_ok=True)
    print("binary enables of %s: %s" % (args.top, ", ".join("%s=%d" % kv for kv in sorted(enables.items())) or "none"))
    if not args.matrix:
        print("Coverage scope: binary enable samples only. Use --matrix for the reviewed legal options and branches.")
    total, errors = 0, 0
    for cfg, params, defines in configurations:
        found, err = elaborate(yosys, cfg, params, defines, args, extra_files, out)
        if err == "slang plugin not found":
            print("NOT RUN: the yosys slang plugin is not available (yosys -m slang); install the OSS CAD Suite")
            return 3
        if err:
            print("CONFIG %s: ERROR %s" % (cfg, err))
            errors += 1
            continue
        print("CONFIG %s: %d findings" % (cfg, len(found)))
        for f in sorted(found):
            print("  %-40s %-44s %d/%d bits %s %s" % (f[0][:40], f[1], f[2], f[3], f[5], f[4]))
        total += len(found)
    print("RESULT: %d findings in %d configurations, %d errors" % (total, len(configurations), errors))
    return 2 if errors else (1 if total else 0)


if __name__ == "__main__":
    sys.exit(main())
