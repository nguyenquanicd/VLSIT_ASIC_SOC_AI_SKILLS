#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_rtl_repo_search.py
# Function : search public RTL repositories and inspect one at a pinned commit for implementation research
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Search public RTL repositories and inspect one repository for implementation-focused research.

Purpose : the low and full research profiles (R-027, R-028) count register-transfer-level (RTL) repositories
          as implementation references. This script prints one short line per candidate so the assistant does
          not read whole repositories, which keeps the token cost low. The search part is adapted from
          vlsit-opencore-ip-downloader/scripts/vlsit_ip_search.py; this skill keeps its own copy so it runs alone.
Actions :
  search QUERY [--source github|gitee|both] [--limit 10] [--lang Verilog|SystemVerilog|VHDL]
      one line per repository: CANDIDATE or EXCLUDED, stars, licence, primary language, last push, evidence tags.
      CANDIDATE needs a declared licence and an HDL primary language (or HDL evidence in the README).
  inspect URL
      GitHub only: pinned commit of the default branch, HDL file count per language, testbench files and licence,
      plus the ready-to-use add-repo flags. Nothing is downloaded to disk.
Evidence tags (quality context, not a gate): tapeout, fpga, verification, asic-flow. Stars are context only.
Exit    : 0 success, 1 error. Network access is required; GITHUB_TOKEN (optional) raises the API limit.
Standard library only; text is read as UTF-8.
Examples:
  vlsit_rtl_repo_search.py search "vending machine fsm" --lang Verilog --limit 10
  vlsit_rtl_repo_search.py inspect https://github.com/owner/repo
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = {"User-Agent": "vlsit-asic-ip-feature-research/1.0", "Accept": "application/vnd.github+json"}
HDL_LANGUAGES = ("verilog", "systemverilog", "vhdl")
HDL_SUFFIXES = {".v": "Verilog", ".vh": "Verilog", ".sv": "SystemVerilog", ".svh": "SystemVerilog",
                ".vhd": "VHDL", ".vhdl": "VHDL"}
TESTBENCH = re.compile(r"(^|/)(tb|test|tests|testbench|sim|verif|dv)(/|$)|(^|/)tb_|_tb\.|_test\.|test_.*\.py$|cocotb",
                       re.I)
EVIDENCE = {
    "tapeout": r"tape-?out|taped[- ]out|\bMPW\b|chipignite|tiny ?tapeout|silicon[- ](?:proven|validated)|流片",
    "fpga": r"\bFPGA\b|vivado|quartus|bitstream|\barty\b|nexys|basys|zynq|artix|cyclone|\bice40\b|\becp5\b|上板",
    "verification": r"testbench|\buvm\b|cocotb|verilator|symbiyosys|formal|coverage|仿真|验证",
    "asic-flow": r"openlane|openroad|sky130|gf180|design compiler|genus|innovus",
}
NO_LICENSE = (None, "", "NOASSERTION", "none", "other")
BUDGET = 15


def get(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers=headers or UA)
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        req.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8", errors="replace")


def tags_of(text):
    return [name for name, pattern in EVIDENCE.items() if re.search(pattern, text or "", flags=re.I)]


def classify(licence, language, readme):
    """Return (status, reason) of one search candidate."""
    hdl = (language or "").casefold() in HDL_LANGUAGES or bool(re.search(r"\.s?v\b|\.vhdl?\b|verilog|vhdl", readme or "", re.I))
    reasons = [r for r, bad in (("no licence", licence in NO_LICENSE), ("no HDL evidence", not hdl)) if bad]
    return ("EXCLUDED", ", ".join(reasons)) if reasons else ("CANDIDATE", "")


def line(status, name, stars, licence, language, pushed, tags, url, reason):
    return "%s | %s | stars %s | %s | %s | pushed %s | %s | %s%s" % (
        status, name, stars, licence or "no licence", language or "?", (pushed or "?")[:10],
        ",".join(tags) or "no tags", url, (" | " + reason) if reason else "")


def github(query, limit, lang):
    q = urllib.parse.quote("%s%s" % (query, " language:" + lang if lang else ""))
    data = json.loads(get("https://api.github.com/search/repositories?q=%s&sort=stars&per_page=%d" % (q, limit)))
    rows = []
    for repo in data.get("items", []):
        try:
            readme = get("https://api.github.com/repos/%s/readme" % repo["full_name"],
                         dict(UA, Accept="application/vnd.github.raw+json"))
        except urllib.error.URLError:
            readme = ""
        licence = (repo.get("license") or {}).get("spdx_id")
        text = readme + " " + (repo.get("description") or "") + " " + " ".join(repo.get("topics", []))
        status, reason = classify(licence, repo.get("language"), text)
        rows.append((status, line(status, repo["full_name"], repo.get("stargazers_count"), licence,
                                  repo.get("language"), repo.get("pushed_at"), tags_of(text), repo["html_url"], reason)))
    return rows


def gitee(query, limit):
    url = "https://gitee.com/api/v5/search/repositories?q=%s&per_page=%d&order=desc&sort=stars_count" % (
        urllib.parse.quote(query), limit)
    data = json.loads(get(url, {"User-Agent": UA["User-Agent"]}))
    rows = []
    for repo in data if isinstance(data, list) else []:
        branch = repo.get("default_branch") or "master"
        try:
            readme = get("https://gitee.com/%s/raw/%s/README.md" % (repo["full_name"], branch),
                         {"User-Agent": UA["User-Agent"]})
        except urllib.error.URLError:
            readme = ""
        licence = repo.get("license")
        text = readme + " " + (repo.get("description") or "")
        status, reason = classify(licence, repo.get("language"), text)
        rows.append((status, line(status, repo["full_name"], repo.get("stargazers_count"), licence,
                                  repo.get("language"), repo.get("pushed_at"), tags_of(text), repo["html_url"], reason)))
    return rows


def action_search(args):
    if not 1 <= args.limit <= BUDGET:
        print("ERROR: --limit must be 1 to %d per batch (search budget, R-031); report this batch, then ask "
              "the user before the next one" % BUDGET)
        return 1
    rows, errors = [], []
    for source in (["github", "gitee"] if args.source == "both" else [args.source]):
        try:
            rows += github(args.query, args.limit, args.lang) if source == "github" else gitee(args.query, args.limit)
        except (urllib.error.URLError, ValueError, OSError) as exc:
            errors.append("%s: %s" % (source, exc))
    rows.sort(key=lambda r: r[0] != "CANDIDATE")
    for _, text in rows:
        print(text)
    for error in errors:
        print("WARNING: source failed (%s); ask the user to search it by hand or to supply links" % error)
    print("%d repository(ies), %d candidate(s); stars are context only, inspect a candidate before recording it" %
          (len(rows), sum(1 for r in rows if r[0] == "CANDIDATE")))
    return 0 if rows or not errors else 1


def summarize_tree(paths):
    """Count HDL files per language and list testbench files from a repository file list."""
    languages, testbenches = {}, []
    for path in paths:
        suffix = os.path.splitext(path)[1].casefold()
        if suffix in HDL_SUFFIXES:
            languages[HDL_SUFFIXES[suffix]] = languages.get(HDL_SUFFIXES[suffix], 0) + 1
            if TESTBENCH.search(path):
                testbenches.append(path)
        elif suffix == ".py" and TESTBENCH.search(path):
            testbenches.append(path)
    return languages, testbenches


def action_inspect(args):
    parsed = urllib.parse.urlparse(args.url)
    parts = [p for p in parsed.path.split("/") if p][:2]
    if "github.com" not in parsed.netloc or len(parts) < 2:
        print("ERROR: inspect supports https://github.com/owner/repo; inspect other hosts by hand "
              "(commit hash, HDL files, testbench, licence)")
        return 1
    full = "%s/%s" % (parts[0], re.sub(r"\.git$", "", parts[1]))
    try:
        repo = json.loads(get("https://api.github.com/repos/%s" % full))
        branch = repo.get("default_branch") or "main"
        commit = json.loads(get("https://api.github.com/repos/%s/commits/%s" % (full, branch)))
        tree = json.loads(get("https://api.github.com/repos/%s/git/trees/%s?recursive=1" % (full, commit["sha"])))
    except (urllib.error.URLError, ValueError, OSError, KeyError) as exc:
        print("ERROR: cannot read %s: %s" % (full, exc))
        return 1
    paths = [item["path"] for item in tree.get("tree", []) if item.get("type") == "blob"]
    languages, testbenches = summarize_tree(paths)
    licence = (repo.get("license") or {}).get("spdx_id") or ""
    hdl = ";".join(sorted(languages))
    print("REPO: %s | commit %s | branch %s | licence %s | pushed %s" % (
        repo.get("html_url"), commit["sha"], branch, licence or "none", (repo.get("pushed_at") or "?")[:10]))
    print("HDL: %s" % (", ".join("%s=%d" % kv for kv in sorted(languages.items())) or "no HDL files"))
    print("TESTBENCH: %d file(s)%s" % (len(testbenches), (": " + ", ".join(testbenches[:8])) if testbenches else ""))
    if tree.get("truncated"):
        print("WARNING: the file list is truncated by the API; counts are lower bounds")
    usable = bool(languages) and licence not in NO_LICENSE
    print("STATUS: %s" % ("CANDIDATE" if usable else "EXCLUDED (%s)" % ", ".join(
        r for r, bad in (("no licence", licence in NO_LICENSE), ("no HDL files", not languages)) if bad)))
    print('ADD-REPO FLAGS: --url "%s" --revision %s --hdl "%s" --testbench %s --license-notice "%s"' % (
        repo.get("html_url"), commit["sha"], hdl, "yes" if testbenches else "no", licence or "none"))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    search = sub.add_parser("search", help="search GitHub and/or Gitee for RTL repositories")
    search.add_argument("query")
    search.add_argument("--source", choices=["github", "gitee", "both"], default="github")
    search.add_argument("--limit", type=int, default=10, help="candidates per source (search budget, R-031)")
    search.add_argument("--lang", default="")
    inspect = sub.add_parser("inspect", help="inspect one GitHub repository at its current commit")
    inspect.add_argument("url")
    args = parser.parse_args(argv)
    return {"search": action_search, "inspect": action_inspect}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
