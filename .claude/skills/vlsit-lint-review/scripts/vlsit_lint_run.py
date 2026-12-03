#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lint_run.py
# Function : Find a lint tool, build a lint command when none is given, and run the command into a phase folder
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Find a lint tool, build a lint command when none is given, run it into a phase folder.

Actions:
  tools                                   list the known tools and their command templates
  find-tool [--tool T] [--exe PATH]       locate a known tool (PATH or the given file) and print its version
  build-cmd --tool T --top TOP --filelist F --phase-dir D [--exe PATH]
                                          write D/command.txt (and D/run_lint.tcl for Tcl tools);
                                          the command must be shown to the user before it runs
  run --phase-dir D (--cmd "..." | --cmd-file FILE) [--cwd DIR] [--source verbatim|built]
      [--timeout S]                       run the command once through the shell, writing D/run.log
                                          and D/run.json (command, source, exit code, time, new files)

A full command supplied by the user is run exactly as given (--source verbatim);
this script never rewrites it.

Exit codes: 0 success (run: the command finished, whatever its own exit code),
1 error, 3 the tool was not found, 5 the run timed out.

Examples:
  vlsit_lint_run.py find-tool --tool verilator
  vlsit_lint_run.py build-cmd --tool verilator --top demo --filelist files.f --phase-dir out/phase_01
  vlsit_lint_run.py run --phase-dir out/phase_01 --cmd-file out/phase_01/command.txt --source built
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTRY = HERE.parent / "reference" / "vlsit_lint_tools.json"


def registry():
    return json.loads(REGISTRY.read_text(encoding="utf-8"))["tools"]


def locate(tool, exe=None):
    reg = registry()
    names = [tool] if tool else list(reg)
    for name in names:
        if name not in reg:
            continue
        if exe:
            if Path(exe).is_file():
                return name, str(Path(exe).resolve())
            continue
        for cand in reg[name]["exes"]:
            path = shutil.which(cand)
            if path:
                return name, path
    return None, None


def version_of(name, path):
    try:
        res = subprocess.run([path] + registry()[name]["version"], capture_output=True, text=True,
                             timeout=30, errors="replace")
        text = (res.stdout or res.stderr).strip().splitlines()
        return text[0][:200] if text else "unknown"
    except (OSError, subprocess.SubprocessError) as exc:
        return "unknown (%s)" % exc.__class__.__name__


def read_filelist(path):
    files = []
    base = Path(path).resolve().parent
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("//")[0].strip()
        if not line or line.startswith(("+", "-")):
            continue
        p = Path(os.path.expandvars(line))
        files.append(str(p if p.is_absolute() else base / p))
    return files


def action_tools(_args):
    for name, t in registry().items():
        print("%-11s exes=%s  parser=%s  [%s]" % (name, "/".join(t["exes"]), t["parser"], t["evidence"]))
    return 0


def action_find(args):
    name, path = locate(args.tool, args.exe)
    if not path:
        print("NOT FOUND: %s; ask the user for the tool path or the full lint command" % (args.tool or "no known lint tool on PATH"))
        return 3
    print("TOOL: %s  %s" % (name, path))
    print("VERSION: %s" % version_of(name, path))
    return 0


def action_build(args):
    reg = registry()
    if args.tool not in reg:
        print("ERROR: unknown tool %s; known: %s" % (args.tool, ", ".join(reg)))
        return 1
    name, path = locate(args.tool, args.exe)
    if not path:
        print("NOT FOUND: %s; pass --exe or ask the user for the full command" % args.tool)
        return 3
    flist = Path(args.filelist).resolve()
    if not flist.is_file():
        print("ERROR: filelist not found: %s" % flist)
        return 1
    pdir = Path(args.phase_dir).resolve()
    pdir.mkdir(parents=True, exist_ok=True)
    t = reg[name]
    fields = {"exe": '"%s"' % path, "top": args.top, "filelist": '"%s"' % flist, "outdir": str(pdir).replace("\\", "/"),
              "files": " ".join('"%s"' % f for f in read_filelist(flist)), "tcl": '"%s"' % (pdir / "run_lint.tcl"),
              "vlib": '"%s"' % str(Path(path).with_name("vlib" + Path(path).suffix))}
    written = []
    if "tcl" in t:
        tcl = pdir / "run_lint.tcl"
        if tcl.exists() and not args.force:
            print("ERROR: %s exists; pass --force" % tcl)
            return 1
        tcl_fields = dict(fields, filelist=flist.as_posix())
        tcl.write_text("\n".join(x.format(**tcl_fields) for x in t["tcl"]) + "\n", encoding="utf-8")
        written.append(tcl)
    cmd = t["command"].format(**fields)
    cfile = pdir / "command.txt"
    if cfile.exists() and not args.force:
        print("ERROR: %s exists; pass --force" % cfile)
        return 1
    cfile.write_text(cmd + "\n", encoding="utf-8")
    written.append(cfile)
    print("COMMAND (built, show it to the user before running): %s" % cmd)
    for w in written:
        print("WROTE: %s" % w)
    print("NOTE: template evidence - %s" % t["evidence"])
    return 0


def snapshot(root, depth=3):
    seen = {}
    root = Path(root)
    for dirpath, dirnames, filenames in os.walk(root):
        rel = Path(dirpath).relative_to(root)
        if len(rel.parts) >= depth:
            dirnames[:] = []
        for f in filenames:
            p = Path(dirpath) / f
            try:
                seen[str(p)] = p.stat().st_mtime
            except OSError:
                pass
    return seen


def action_run(args):
    pdir = Path(args.phase_dir).resolve()
    pdir.mkdir(parents=True, exist_ok=True)
    if args.cmd_file:
        cmd = Path(args.cmd_file).read_text(encoding="utf-8").strip()
    else:
        cmd = args.cmd
    if not cmd:
        print("ERROR: empty command")
        return 1
    log, meta = pdir / "run.log", pdir / "run.json"
    for f in (log, meta):
        if f.exists() and not args.force:
            print("ERROR: %s exists; this phase was already run (pass --force only to repeat a failed setup run)" % f)
            return 1
    cwd = Path(args.cwd).resolve() if args.cwd else pdir
    before = snapshot(cwd)
    start = time.time()
    status = "finished"
    with open(log, "w", encoding="utf-8", errors="replace") as fh:
        try:
            res = subprocess.run(cmd, shell=True, cwd=str(cwd), stdout=fh, stderr=subprocess.STDOUT,
                                 timeout=args.timeout, errors="replace", text=True)
            code = res.returncode
        except subprocess.TimeoutExpired:
            code, status = None, "timeout"
    after = snapshot(cwd)
    new_files = sorted(p for p, m in after.items() if p not in before or m > before[p] + 0.001)
    data = {"command": cmd, "source": args.source, "cwd": str(cwd), "exit_code": code, "status": status,
            "start": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(start)),
            "seconds": round(time.time() - start, 2), "log": str(log), "new_files": new_files[:200]}
    meta.write_text(json.dumps(data, indent=1), encoding="utf-8")
    print("RUN: %s, exit code %s, %.1f s, log %s, %d new or changed files" % (
        status, code, data["seconds"], log, len(new_files)))
    return 5 if status == "timeout" else 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("tools")
    f = sub.add_parser("find-tool")
    f.add_argument("--tool")
    f.add_argument("--exe")
    b = sub.add_parser("build-cmd")
    b.add_argument("--tool", required=True)
    b.add_argument("--top", required=True)
    b.add_argument("--filelist", required=True)
    b.add_argument("--phase-dir", required=True)
    b.add_argument("--exe")
    b.add_argument("--force", action="store_true")
    r = sub.add_parser("run")
    r.add_argument("--phase-dir", required=True)
    g = r.add_mutually_exclusive_group(required=True)
    g.add_argument("--cmd")
    g.add_argument("--cmd-file")
    r.add_argument("--cwd")
    r.add_argument("--source", choices=["verbatim", "built"], default="verbatim")
    r.add_argument("--timeout", type=int, default=3600)
    r.add_argument("--force", action="store_true")
    args = ap.parse_args()
    return {"tools": action_tools, "find-tool": action_find, "build-cmd": action_build, "run": action_run}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
