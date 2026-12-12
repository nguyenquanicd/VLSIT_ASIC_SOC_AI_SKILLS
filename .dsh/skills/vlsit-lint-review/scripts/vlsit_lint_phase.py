#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lint_phase.py
# Function : Manage lint review phases: RTL fingerprint, open and close, violation tracking, statistics, groups, RTL excerpts and the report skeleton
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Manage the phases of a lint review.

One phase is one lint run on one RTL revision plus its analysis. A phase is
closed when the designer submits revised RTL (the RTL fingerprint changes) and
the next phase is opened; a closed phase section of the report is frozen.

Output folder layout (--out DIR):
  lint_state.json          phases, RTL fingerprints, closure records (written by this script)
  lint_violations.csv      ledger: one row per violation, one status column per phase
  lint_review_report.md    the report: generated overview/trend block + one section per phase
  phase_NN/                command, run.log, run.json, violations.json, log_scan.json,
                           stats.json, groups.json, excerpts.md

Actions:
  init      --out DIR --top TOP (--filelist F ... | --rtl-dir D ...)   create the state and the report
  status    --out DIR                                    print the phases and what to do next
  open      --out DIR [--reason TEXT]                    close the current phase and open the next one
  track     --out DIR                                    match phase_NN/violations.json against the ledger,
                                                         write stats.json, groups.json and the ledger
  regroup   --out DIR --merge G03 G07 [--title TEXT]   merge groups that share one root cause
  excerpts  --out DIR [--context 6] [--per-group 3]      write phase_NN/excerpts.md (RTL around violations)
  skeleton  --out DIR [--force]                          append the phase section with FILL markers and the
                                                         findings register (engineer columns Pending), and
                                                         regenerate the overview/trend block

Exit codes: 0 success, 1 error, 6 refused (for example: RTL unchanged, previous
phase not checked, closed section edited).

Examples:
  vlsit_lint_phase.py init --out lint_review --top demo --filelist files.f
  vlsit_lint_phase.py open --out lint_review
  vlsit_lint_phase.py track --out lint_review
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path

RTL_EXT = {".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl", ".vp", ".svp"}
SEVS = ("fatal", "error", "warning", "info")
SEV_RANK = {s: i for i, s in enumerate(SEVS)}
STATE = "lint_state.json"
LEDGER = "lint_violations.csv"
REPORT = "lint_review_report.md"
TREND_START, TREND_END = "<!-- LINT_TREND START -->", "<!-- LINT_TREND END -->"
VERDICTS = ("real-bug", "mismatch-risk", "intent-ok", "style", "setup-or-false-positive", "needs-designer-input")
MAX_ROWS = 25
# Engineer decision on each group (rule R-024): the skill writes PENDING; only the named
# designer replaces it with one of CONFIRMATIONS and fills Engineer, Date and Resolution.
PENDING = "Pending"
CONFIRMATIONS = ("Fix RTL", "Fix lint setup", "Waive", "Need more info")
REGISTER_COLUMNS = ("ID", "Severity", "Title", "Evidence", "Proposed verdict",
                    "Engineer Confirmation", "Engineer", "Date", "Resolution")
ENGINEER_COLUMNS = ("Engineer Confirmation", "Engineer", "Date", "Resolution")


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def pname(n):
    return "P%02d" % n


def phase_dir(out, n):
    return Path(out) / ("phase_%02d" % n)


def load_state(out):
    p = Path(out) / STATE
    if not p.is_file():
        raise SystemExit("ERROR: %s not found; run init first" % p)
    return json.loads(p.read_text(encoding="utf-8"))


def save_state(out, st):
    (Path(out) / STATE).write_text(json.dumps(st, indent=1), encoding="utf-8")


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_text(text):
    return hashlib.sha256(text.replace("\r\n", "\n").encode("utf-8")).hexdigest()


def table_cells(line):
    """Split one Markdown table row into stripped cells, keeping escaped pipes."""
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def register_table(section):
    """Return (header, [(line index, cells)]) of the findings register of a phase section."""
    lines = section.split("\n")
    for i, line in enumerate(lines):
        if line.strip().startswith("|") and "engineer confirmation" in line.lower():
            header = table_cells(line)
            rows = []
            for j in range(i + 1, len(lines)):
                if not lines[j].strip().startswith("|"):
                    break
                cells = table_cells(lines[j])
                if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
                    continue
                rows.append((j, cells + [""] * (len(header) - len(cells))))
            return header, rows
    return [], []


def section_sha(section):
    """Hash of a phase section without the engineer columns of its findings register, so
    the designer can record a decision in a frozen section (rule R-011, rule R-024)."""
    header, rows = register_table(section)
    if not header:
        return sha_text(section)
    lines = section.replace("\r\n", "\n").split("\n")
    lower = [h.lower() for h in header]
    mask = [lower.index(c.lower()) for c in ENGINEER_COLUMNS if c.lower() in lower]
    for j, cells in rows:
        cells = list(cells)
        for k in mask:
            cells[k] = ""
        lines[j] = "| " + " | ".join(cells) + " |"
    return sha_text("\n".join(lines))


# ------------------------------------------------------------ RTL files --

def filelist_files(flist, seen=None):
    seen = seen if seen is not None else set()
    flist = Path(flist).resolve()
    if flist in seen or not flist.is_file():
        return []
    seen.add(flist)
    base, out = flist.parent, []
    for raw in flist.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.split("//")[0].split("#")[0].strip()
        if not line:
            continue
        for tok in line.split():
            tok = os.path.expandvars(tok)
            if tok.startswith("+incdir+"):
                for d in tok[len("+incdir+"):].split("+"):
                    dp = Path(d) if Path(d).is_absolute() else base / d
                    if dp.is_dir():
                        out += [str(p.resolve()) for p in dp.iterdir() if p.suffix.lower() in (".vh", ".svh")]
            elif tok in ("-f", "-F"):
                continue
            elif tok.startswith(("+", "-")):
                continue
            else:
                p = Path(tok) if Path(tok).is_absolute() else base / tok
                if p.suffix.lower() in (".f", ".flist", ".vc"):
                    out += filelist_files(p, seen)
                elif p.suffix.lower() in RTL_EXT:
                    out.append(str(p.resolve()))
    return out


def rtl_files(st):
    files = []
    for f in st["rtl"]["filelists"]:
        files += filelist_files(f)
    for d in st["rtl"]["dirs"]:
        for p in Path(d).rglob("*"):
            if p.suffix.lower() in RTL_EXT and p.is_file():
                files.append(str(p.resolve()))
    return sorted(set(files))


def fingerprint_rtl(st):
    hashes, missing = {}, []
    for f in rtl_files(st):
        if Path(f).is_file():
            hashes[f] = sha_file(f)
        else:
            missing.append(f)
    combined = hashlib.sha256("\n".join("%s %s" % (hashes[k], Path(k).name) for k in sorted(hashes)).encode()).hexdigest()
    return combined, hashes, missing


def diff_files(old, new):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    modified = sorted(k for k in set(old) & set(new) if old[k] != new[k])
    return {"added": added, "removed": removed, "modified": modified}


# --------------------------------------------------------------- ledger --

def read_ledger(out):
    p = Path(out) / LEDGER
    if not p.is_file():
        return []
    with open(p, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def write_ledger(out, rows, nphases):
    cols = ["vid", "fingerprint", "tool", "rule", "severity", "file", "line", "object", "message",
            "group", "first_phase", "last_seen_phase", "status"] + [pname(i) for i in range(1, nphases + 1)]
    with open(Path(out) / LEDGER, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def present(status):
    return status in ("new", "remaining", "reopened")


# -------------------------------------------------------------- actions --

def action_init(args):
    out = Path(args.out)
    if (out / STATE).exists():
        print("ERROR: %s already exists; this review was already initialised" % (out / STATE))
        return 1
    if not args.filelist and not args.rtl_dir:
        print("ERROR: give --filelist or --rtl-dir so that the RTL revision can be fingerprinted")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    st = {"top": args.top, "created": now(),
          "rtl": {"filelists": [str(Path(f).resolve()) for f in args.filelist or []],
                  "dirs": [str(Path(d).resolve()) for d in args.rtl_dir or []]},
          "phases": []}
    combined, hashes, missing = fingerprint_rtl(st)
    if not hashes:
        print("ERROR: no RTL file found from the given filelist or folder")
        return 1
    save_state(out, st)
    rep = out / REPORT
    if not rep.exists():
        rep.write_text("# Lint review report: %s\n\n%s\n%s\n" % (args.top, TREND_START, TREND_END), encoding="utf-8")
    print("OK: review initialised in %s (%d RTL files%s)" % (out, len(hashes), ", %d missing" % len(missing) if missing else ""))
    return 0


def action_status(args):
    st = load_state(args.out)
    if not st["phases"]:
        print("STATUS: no phase yet; next: open")
        return 0
    for ph in st["phases"]:
        print("%s %-7s opened %s closed %s rtl %s checked %s total %s" % (
            pname(ph["n"]), ph["state"], ph["opened"], ph.get("closed", "-"), ph["rtl_sha"][:12],
            ph.get("checked", False), ph.get("stats", {}).get("total", "-")))
    cur = st["phases"][-1]
    combined, _h, _m = fingerprint_rtl(st)
    nxt = ("RTL changed since %s: open the next phase" % pname(cur["n"])) if combined != cur["rtl_sha"] \
        else ("waiting for the designer's revised RTL" if cur.get("checked") else "finish and check %s" % pname(cur["n"]))
    print("NEXT: %s" % nxt)
    return 0


def section_text(report_text, n):
    m = re.search(r"<!-- LINT_PHASE %02d START -->.*?<!-- LINT_PHASE %02d END -->" % (n, n), report_text, re.S)
    return m.group(0) if m else None


def action_open(args):
    out = Path(args.out)
    st = load_state(out)
    combined, hashes, missing = fingerprint_rtl(st)
    if missing:
        print("ERROR: RTL files listed but missing: %s" % ", ".join(missing[:5]))
        return 1
    reason = args.reason or "first run"
    if st["phases"]:
        cur = st["phases"][-1]
        if not cur.get("checked"):
            print("REFUSED: %s is not finished; complete its analysis and pass vlsit_lint_check.py first" % pname(cur["n"]))
            return 6
        text = (out / REPORT).read_text(encoding="utf-8")
        sec = section_text(text, cur["n"])
        if sec is None or section_sha(sec) != cur.get("section_sha"):
            print("REFUSED: the %s section changed after it was checked; run vlsit_lint_check.py again" % pname(cur["n"]))
            return 6
        if combined == cur["rtl_sha"] and not args.reason:
            print("REFUSED: the RTL is unchanged since %s; the phase closes only when the designer submits revised RTL "
                  "(pass --reason to re-run for a setup change)" % pname(cur["n"]))
            return 6
        reason = args.reason or "designer submitted revised RTL"
        cur.update({"state": "closed", "closed": now(), "close_reason": reason,
                    "changed_files": diff_files(cur["rtl_files"], hashes)})
    n = len(st["phases"]) + 1
    st["phases"].append({"n": n, "state": "open", "opened": now(), "reason": reason,
                         "rtl_sha": combined, "rtl_files": hashes})
    save_state(out, st)
    phase_dir(out, n).mkdir(parents=True, exist_ok=True)
    print("OK: opened %s in %s (RTL %s, %d files)%s" % (pname(n), phase_dir(out, n), combined[:12], len(hashes),
          "; closed %s" % pname(n - 1) if n > 1 else ""))
    return 0


def current(st):
    if not st["phases"]:
        raise SystemExit("ERROR: no phase is open; run open first")
    return st["phases"][-1]


def action_track(args):
    out = Path(args.out)
    st = load_state(out)
    ph = current(st)
    n = ph["n"]
    pd = phase_dir(out, n)
    vfile = pd / "violations.json"
    if not vfile.is_file():
        print("ERROR: %s not found; run vlsit_lint_parse.py parse ... --out %s" % (vfile, vfile))
        return 1
    data = json.loads(vfile.read_text(encoding="utf-8"))
    viols = data["violations"]
    col, prev = pname(n), (pname(n - 1) if n > 1 else None)
    # a repeated track of the same phase starts again from the ledger of the previous phase
    rows = [r for r in read_ledger(out) if r.get("first_phase") != col]
    for r in rows:
        r[col] = ""
    by_fp = {}
    for r in rows:
        by_fp.setdefault(r["fingerprint"], []).append(r)
    next_id = max([int(r["vid"][2:]) for r in rows] + [0]) + 1
    for v in viols:
        cands = by_fp.get(v["fingerprint"], [])
        pick = None
        for want in ("present", "absent"):
            for r in cands:
                if r[col]:
                    continue
                was = present(r.get(prev, "")) if prev else False
                if (want == "present" and was) or (want == "absent" and not was):
                    pick = r
                    break
            if pick:
                break
        if pick is None:
            pick = {"vid": "V-%04d" % next_id, "fingerprint": v["fingerprint"], "first_phase": col}
            next_id += 1
            rows.append(pick)
            by_fp.setdefault(v["fingerprint"], []).append(pick)
            pick[col] = "new"
        else:
            pick[col] = "remaining" if (prev and present(pick.get(prev, ""))) else "reopened"
        for k in ("tool", "rule", "severity", "file", "line", "object", "message"):
            pick[k] = v[k]
        pick["last_seen_phase"] = col
        v["vid"], v["status"] = pick["vid"], pick[col]
    for r in rows:
        if not r[col] and prev and present(r.get(prev, "")):
            r[col] = "fixed"
        r["status"] = r[col] or r.get("status", "")
    # groups: same rule and file, ordered by severity then size
    groups = {}
    for v in viols:
        groups.setdefault((v["rule"], v["file"]), []).append(v)
    ordered = sorted(groups.values(), key=lambda g: (min(SEV_RANK[x["severity"]] for x in g), -len(g), g[0]["rule"]))
    glist = []
    for i, g in enumerate(ordered, 1):
        gid = "G%02d" % i
        for v in g:
            v["group"] = gid
        glist.append({"id": gid, "rule": g[0]["rule"], "file": g[0]["file"],
                      "severity": min((x["severity"] for x in g), key=SEV_RANK.get),
                      "vids": [x["vid"] for x in g], "title": "",
                      "engineer_confirmation": PENDING, "engineer": "", "date": ""})
    vid_group = {v["vid"]: v["group"] for v in viols}
    for r in rows:
        if r["vid"] in vid_group:
            r["group"] = "%s-%s" % (col, vid_group[r["vid"]])
    write_ledger(out, rows, n)
    stats = compute_stats(rows, viols, n, pd)
    (pd / "groups.json").write_text(json.dumps({"phase": n, "groups": glist}, indent=1), encoding="utf-8")
    (pd / "stats.json").write_text(json.dumps(stats, indent=1), encoding="utf-8")
    vfile.write_text(json.dumps(data, indent=1), encoding="utf-8")
    ph["stats"] = {k: stats[k] for k in ("total", "by_severity", "delta")}
    ph["tool"] = data.get("tool")
    save_state(out, st)
    d = stats["delta"]
    print("OK: %s total %d (fatal %d, error %d, warning %d, info %d); new %d, remaining %d, reopened %d, fixed %d; %d groups" % (
        col, stats["total"], *[stats["by_severity"][s] for s in SEVS], d["new"], d["remaining"], d["reopened"], d["fixed"], len(glist)))
    return 0


def compute_stats(rows, viols, n, pd):
    col = pname(n)
    by_sev = {s: sum(1 for v in viols if v["severity"] == s) for s in SEVS}
    delta = {k: sum(1 for r in rows if r.get(col) == k) for k in ("new", "remaining", "reopened", "fixed")}
    by_rule, by_file = {}, {}
    for v in viols:
        by_rule.setdefault(v["rule"], {"count": 0, "severity": v["severity"]})["count"] += 1
        by_file[v["file"] or "(no file)"] = by_file.get(v["file"] or "(no file)", 0) + 1
    fixed_by_rule = {}
    for r in rows:
        if r.get(col) == "fixed":
            fixed_by_rule[r["rule"]] = fixed_by_rule.get(r["rule"], 0) + 1
    scan = {}
    if (pd / "log_scan.json").is_file():
        s = json.loads((pd / "log_scan.json").read_text(encoding="utf-8"))
        scan = {"counts": s["counts"], "verdict": "BLOCKED" if s["counts"]["BLOCKING"] else
                ("DEGRADED" if s["counts"]["DEGRADING"] else "CLEAN")}
    return {"phase": n, "total": len(viols), "by_severity": by_sev, "delta": delta,
            "by_rule": dict(sorted(by_rule.items(), key=lambda kv: (-kv[1]["count"], kv[0]))),
            "by_file": dict(sorted(by_file.items(), key=lambda kv: (-kv[1], kv[0]))),
            "fixed_by_rule": dict(sorted(fixed_by_rule.items(), key=lambda kv: (-kv[1], kv[0]))),
            "log_scan": scan}


def action_regroup(args):
    out = Path(args.out)
    st = load_state(out)
    ph = current(st)
    pd = phase_dir(out, ph["n"])
    gfile = pd / "groups.json"
    g = json.loads(gfile.read_text(encoding="utf-8"))
    ids = [x.upper().replace("-", "") for x in args.merge]
    found = [x for x in g["groups"] if x["id"] in ids]
    if len(found) != len(ids) or len(ids) < 2:
        print("ERROR: give two or more existing group IDs; found %s" % [x["id"] for x in found])
        return 1
    if (Path(out) / REPORT).read_text(encoding="utf-8").find("<!-- LINT_PHASE %02d START -->" % ph["n"]) >= 0:
        print("ERROR: the skeleton of this phase already exists; regroup before skeleton (or skeleton --force after)")
        return 1
    keep = found[0]
    for x in found[1:]:
        keep["vids"] += x["vids"]
        keep["severity"] = min(keep["severity"], x["severity"], key=SEV_RANK.get)
        keep["rule"] = keep["rule"] if keep["rule"] == x["rule"] else "%s+%s" % (keep["rule"], x["rule"])
        keep["file"] = keep["file"] if keep["file"] == x["file"] else "several files"
        g["groups"].remove(x)
    keep["title"] = args.title or keep.get("title", "")
    gfile.write_text(json.dumps(g, indent=1), encoding="utf-8")
    rows = read_ledger(out)
    col = pname(ph["n"])
    vids = set(keep["vids"])
    for r in rows:
        if r["vid"] in vids:
            r["group"] = "%s-%s" % (col, keep["id"])
    write_ledger(out, rows, ph["n"])
    print("OK: merged %s into %s (%d violations)" % (", ".join(ids[1:]), keep["id"], len(keep["vids"])))
    return 0


def resolve_rtl(st, ph, name, run_cwd):
    if not name:
        return None
    p = Path(name)
    if p.is_absolute() and p.is_file():
        return p
    for base in [run_cwd] + [str(Path(f).parent) for f in st["rtl"]["filelists"]] + st["rtl"]["dirs"]:
        if base and (Path(base) / name).is_file():
            return Path(base) / name
    base_name = p.name.lower()
    hits = [f for f in ph["rtl_files"] if Path(f).name.lower() == base_name]
    return Path(hits[0]) if len(hits) == 1 else None


def action_excerpts(args):
    out = Path(args.out)
    st = load_state(out)
    ph = current(st)
    pd = phase_dir(out, ph["n"])
    viols = {v["vid"]: v for v in json.loads((pd / "violations.json").read_text(encoding="utf-8"))["violations"]}
    groups = json.loads((pd / "groups.json").read_text(encoding="utf-8"))["groups"]
    run_cwd = ""
    if (pd / "run.json").is_file():
        run_cwd = json.loads((pd / "run.json").read_text(encoding="utf-8")).get("cwd", "")
    lines_out, unresolved = ["# RTL excerpts for %s (read-only copy for analysis)\n" % pname(ph["n"])], 0
    cache = {}
    for g in groups:
        lines_out.append("## %s %s (%s) %d violations\n" % (g["id"], g["rule"], g["severity"], len(g["vids"])))
        for vid in g["vids"][:args.per_group]:
            v = viols[vid]
            src = resolve_rtl(st, ph, v["file"], run_cwd)
            lines_out.append("### %s %s:%s  %s\n" % (vid, v["file"], v["line"], v["message"][:200]))
            if src is None or not v["line"]:
                unresolved += 1
                lines_out.append("(RTL file or line not resolved)\n")
                continue
            if src not in cache:
                cache[src] = src.read_text(encoding="utf-8", errors="replace").splitlines()
            text = cache[src]
            lo, hi = max(1, v["line"] - args.context), min(len(text), v["line"] + args.context)
            lines_out.append("```systemverilog")
            for i in range(lo, hi + 1):
                lines_out.append("%s%5d | %s" % (">" if i == v["line"] else " ", i, text[i - 1]))
            lines_out.append("```\n")
    (pd / "excerpts.md").write_text("\n".join(lines_out) + "\n", encoding="utf-8")
    print("OK: wrote %s (%d groups, %d excerpts not resolved)" % (pd / "excerpts.md", len(groups), unresolved))
    return 0


# --------------------------------------------------------------- report --

def md_cell(text):
    return str(text).replace("|", "\\|").replace("\n", " ")


def stats_block(stats, n):
    col = pname(n)
    s, d = stats["by_severity"], stats["delta"]
    out = ["<!-- LINT_STATS %s START -->" % col,
           "| Severity | Fatal | Error | Warning | Info | Total |", "|---|---:|---:|---:|---:|---:|",
           "| Count | %d | %d | %d | %d | %d |" % (s["fatal"], s["error"], s["warning"], s["info"], stats["total"]), "",
           "| Compared with the previous phase | New | Remaining | Reopened | Fixed |", "|---|---:|---:|---:|---:|",
           "| Violations | %d | %d | %d | %d |" % (d["new"], d["remaining"], d["reopened"], d["fixed"]), "",
           "| Rule | Severity | Count |", "|---|---|---:|"]
    for rule, v in list(stats["by_rule"].items())[:15]:
        out.append("| %s | %s | %d |" % (md_cell(rule), v["severity"], v["count"]))
    if len(stats["by_rule"]) > 15:
        out.append("| (%d more rules in lint_violations.csv) | | |" % (len(stats["by_rule"]) - 15))
    out += ["", "| File | Count |", "|---|---:|"]
    for f, c in list(stats["by_file"].items())[:15]:
        out.append("| %s | %d |" % (md_cell(f), c))
    if len(stats["by_file"]) > 15:
        out.append("| (%d more files in lint_violations.csv) | |" % (len(stats["by_file"]) - 15))
    out.append("<!-- LINT_STATS %s END -->" % col)
    return "\n".join(out)


def trend_block(st):
    lines = [TREND_START, "## Overview", "", "| Item | Value |", "|---|---|",
             "| Top | %s |" % st["top"], "| Review started | %s |" % st["created"],
             "| Phases | %d |" % len(st["phases"])]
    if st["phases"]:
        cur = st["phases"][-1]
        lines.append("| Current phase | %s (%s) |" % (pname(cur["n"]), cur["state"]))
    lines += ["", "## Violation count per phase", "",
              "| Phase | State | Opened | Closed | RTL fingerprint | Fatal | Error | Warning | Info | Total | New | Fixed | Remaining | Reopened |",
              "|---|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for ph in st["phases"]:
        s = ph.get("stats")
        if not s:
            lines.append("| %s | %s | %s | %s | %s | | | | | | | | | |" % (pname(ph["n"]), ph["state"], ph["opened"], ph.get("closed", ""), ph["rtl_sha"][:12]))
            continue
        b, d = s["by_severity"], s["delta"]
        lines.append("| %s | %s | %s | %s | %s | %d | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            pname(ph["n"]), ph["state"], ph["opened"], ph.get("closed", ""), ph["rtl_sha"][:12],
            b["fatal"], b["error"], b["warning"], b["info"], s["total"], d["new"], d["fixed"], d["remaining"], d["reopened"]))
    lines += ["", "Fixed counts a violation of the previous phase that is absent from this phase; a phase closes when the designer submits revised RTL.", TREND_END]
    return "\n".join(lines)


def refresh_trend(out, st):
    rep = Path(out) / REPORT
    text = rep.read_text(encoding="utf-8")
    new = re.sub(re.escape(TREND_START) + ".*?" + re.escape(TREND_END), lambda _m: trend_block(st), text, flags=re.S)
    rep.write_text(new, encoding="utf-8")


def skeleton_text(out, st, ph):
    n, col = ph["n"], pname(ph["n"])
    pd = phase_dir(out, n)
    stats = json.loads((pd / "stats.json").read_text(encoding="utf-8"))
    groups = json.loads((pd / "groups.json").read_text(encoding="utf-8"))["groups"]
    viols = {v["vid"]: v for v in json.loads((pd / "violations.json").read_text(encoding="utf-8"))["violations"]}
    vdata = json.loads((pd / "violations.json").read_text(encoding="utf-8"))
    run = json.loads((pd / "run.json").read_text(encoding="utf-8")) if (pd / "run.json").is_file() else {}
    scan = json.loads((pd / "log_scan.json").read_text(encoding="utf-8")) if (pd / "log_scan.json").is_file() else None
    L = ["<!-- LINT_PHASE %02d START -->" % n, "## Phase %02d" % n, "", "### %s.1 Run record" % col, "",
         "| Item | Value |", "|---|---|",
         "| Opened | %s |" % ph["opened"], "| Reason | %s |" % md_cell(ph["reason"]),
         "| Parser | %s (built from: %s) |" % (vdata.get("tool"), md_cell(vdata.get("parser_evidence", ""))),
         "| Report parsed | `%s` |" % md_cell(vdata.get("report", "")),
         "| Command source | %s |" % run.get("source", "not run by this skill (report supplied by the user)"),
         "| Command | `%s` |" % md_cell(run.get("command", "-")),
         "| Working folder | `%s` |" % md_cell(run.get("cwd", "-")),
         "| Exit code, time | %s, %s s |" % (run.get("exit_code", "-"), run.get("seconds", "-")),
         "| RTL fingerprint | `%s` (%d RTL files) |" % (ph["rtl_sha"], len(ph["rtl_files"]))]
    L += ["", "### %s.2 Log analysis" % col, ""]
    if scan:
        c = scan["counts"]
        L.append("Log scan: blocking %d, degrading %d, info %d%s." % (c["BLOCKING"], c["DEGRADING"], c["INFO"],
                 ("; " + scan["note"]) if scan.get("note") else ""))
        rows = [f for f in scan["findings"] if f["class"] != "INFO"]
        if rows:
            L += ["", "| Class | Category | Log line | Text |", "|---|---|---|---|"]
            for f in rows[:30]:
                L.append("| %s | %s | %s:%d | %s |" % (f["class"], f["category"], Path(f["log"]).name, f["line"], md_cell(f["text"][:160])))
            if len(rows) > 30:
                L.append("| | | | %d more in phase_%02d/log_scan.json |" % (len(rows) - 30, n))
    else:
        L.append("Log scan: not run (no log was available).")
    L += ["", "<!-- FILL: log assessment - what each blocking or degrading line means for the validity of the counts below -->", ""]
    L += ["### %s.3 Violation statistics" % col, "", stats_block(stats, n), ""]
    if n > 1:
        prevph = st["phases"][n - 2]
        ch = prevph.get("changed_files", {"added": [], "removed": [], "modified": []})
        d = stats["delta"]
        L += ["### %s.4 Closure of phase %02d" % (col, n - 1), "",
              "Phase %02d was closed on %s (%s)." % (n - 1, prevph.get("closed", "?"), md_cell(prevph.get("close_reason", ""))), "",
              "| Result of the fix | Count |", "|---|---:|",
              "| Fixed | %d |" % d["fixed"], "| Still present | %d |" % d["remaining"],
              "| New | %d |" % d["new"], "| Reopened | %d |" % d["reopened"], "",
              "| Changed RTL files | Files |", "|---|---|"]
        for k in ("modified", "added", "removed"):
            L.append("| %s | %s |" % (k, md_cell(", ".join(Path(x).name for x in ch.get(k, [])) or "-")))
        if stats["fixed_by_rule"]:
            L += ["", "| Fixed by rule | Count |", "|---|---:|"]
            for r, c in stats["fixed_by_rule"].items():
                L.append("| %s | %d |" % (md_cell(r), c))
        L += ["", "<!-- FILL: closure assessment - did the changes follow the options of phase %02d, and is any new or reopened violation a regression -->" % (n - 1), ""]
    L += ["### %s.5 Analysis by violation group" % col, ""]
    if not groups:
        L += ["No violation in this phase.", ""]
    else:
        L += ["Findings register (R-024): one row per group. The skill writes `%s`; the designer replaces it with "
              "%s, and fills Engineer, Date (YYYY-MM-DD) and Resolution (commit, waiver text or setup change)."
              % (PENDING, ", ".join("`%s`" % c for c in CONFIRMATIONS)), "",
              "| " + " | ".join(REGISTER_COLUMNS) + " |", "|" + "---|" * len(REGISTER_COLUMNS)]
        for g in groups:
            first = viols[g["vids"][0]]
            title = g["rule"] + ((" - " + g["title"]) if g.get("title") else "")
            L.append("| %s-%s | %s | %s | %s:%s | <!-- FILL: verdict, recommended option --> | %s | | | |" % (
                col, g["id"], g["severity"], md_cell(title), md_cell(first["file"] or "no file"), first["line"], PENDING))
        L.append("")
    for g in groups:
        vids = g["vids"]
        mix = {}
        for vid in vids:
            mix[viols[vid]["status"]] = mix.get(viols[vid]["status"], 0) + 1
        L += ["#### %s-%s %s (%s) - %s - %d violations (%s)" % (
            col, g["id"], g["rule"], g["severity"], g["file"] or "no file", len(vids),
            ", ".join("%s %d" % kv for kv in sorted(mix.items()))), "",
            "| ID | Status | Severity | Location | Message |", "|---|---|---|---|---|"]
        for vid in vids[:MAX_ROWS]:
            v = viols[vid]
            L.append("| %s | %s | %s | %s:%s | %s |" % (vid, v["status"], v["severity"], md_cell(v["file"]), v["line"], md_cell(v["message"][:200])))
        if len(vids) > MAX_ROWS:
            L.append("| | | | | %d more in lint_violations.csv (group %s-%s) |" % (len(vids) - MAX_ROWS, col, g["id"]))
        L += ["",
              "- **Verdict:** <!-- FILL: one of %s -->" % " | ".join(VERDICTS),
              "- **Explanation:** <!-- FILL: what the rule detects, why this code triggers it, and the hardware consequence -->",
              "- **RTL evidence:** <!-- FILL: file:line and what the code does there -->",
              "- **Options:**",
              "  - A. <!-- FILL: option, code sketch or waiver text, effect and risk -->",
              "  - B. <!-- FILL: option, effect and risk -->",
              "- **Recommendation:** <!-- FILL: the option and why -->",
              "- **Risk if left unresolved:** <!-- FILL -->", ""]
    L += ["### %s.6 Questions for the designer" % col, "",
          "<!-- FILL: each question with options, or the word None -->", "",
          "### %s.7 Phase status" % col, "",
          "This phase stays open until the designer submits revised RTL. The skill does not edit the RTL; the closure of this "
          "phase and the count of fixed violations are recorded in the overview table and in the next phase.",
          "<!-- LINT_PHASE %02d END -->" % n]
    return "\n".join(L) + "\n"


def action_skeleton(args):
    out = Path(args.out)
    st = load_state(out)
    ph = current(st)
    pd = phase_dir(out, ph["n"])
    if not (pd / "stats.json").is_file():
        print("ERROR: run track before skeleton")
        return 1
    rep = out / REPORT
    text = rep.read_text(encoding="utf-8")
    old = section_text(text, ph["n"])
    new = skeleton_text(out, st, ph)
    if old is not None:
        if not args.force:
            print("ERROR: the %s section exists; pass --force to rebuild it (the analysis written in it is lost)" % pname(ph["n"]))
            return 1
        text = text.replace(old + "\n", new).replace(old, new)
    else:
        text = text.rstrip("\n") + "\n\n" + new
    rep.write_text(text, encoding="utf-8")
    ph["checked"] = False
    save_state(out, st)
    refresh_trend(out, st)
    print("OK: %s section written to %s; fill every FILL marker, then run vlsit_lint_check.py" % (pname(ph["n"]), rep))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    i = sub.add_parser("init")
    i.add_argument("--out", required=True)
    i.add_argument("--top", required=True)
    i.add_argument("--filelist", action="append")
    i.add_argument("--rtl-dir", action="append")
    for name in ("status", "track"):
        sub.add_parser(name).add_argument("--out", required=True)
    o = sub.add_parser("open")
    o.add_argument("--out", required=True)
    o.add_argument("--reason")
    r = sub.add_parser("regroup")
    r.add_argument("--out", required=True)
    r.add_argument("--merge", nargs="+", required=True)
    r.add_argument("--title")
    e = sub.add_parser("excerpts")
    e.add_argument("--out", required=True)
    e.add_argument("--context", type=int, default=6)
    e.add_argument("--per-group", type=int, default=3)
    s = sub.add_parser("skeleton")
    s.add_argument("--out", required=True)
    s.add_argument("--force", action="store_true")
    args = ap.parse_args()
    return {"init": action_init, "status": action_status, "open": action_open, "track": action_track,
            "regroup": action_regroup, "excerpts": action_excerpts, "skeleton": action_skeleton}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
