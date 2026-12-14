#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_clock_reset_extract.py
# Function : List the clock and reset ports of the top module(s) of Verilog/SystemVerilog RTL as JSON
# Author   : Nguyen Quan (VLSI Technology)
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""List clock and reset ports of RTL top modules.

Reads .v/.sv/.svh files (a file, a folder searched recursively, or a filelist .f),
strips comments, finds every module and its ports (ANSI and non-ANSI style), and
classifies ports by name: clocks (clk, clock, tck, ...) and resets (rst, reset, por, ...).
The top module is the one no other module instantiates, unless --top names it.
Classification is by name only: the assistant confirms each port against the spec.

Output: JSON written to --out (refused if it exists, unless --force), and a short summary.
Exit codes: 0 success, 1 error (no RTL, top not found, output exists).

Examples:
  vlsit_clock_reset_extract.py path/to/rtl --out eth_ports.json
  vlsit_clock_reset_extract.py filelist.f --top m_fpt_eth_wrap --out eth_ports.json
"""
import argparse
import json
import re
import sys
from pathlib import Path

EXT = (".v", ".sv", ".svh", ".vh")
CLK_TOK = re.compile(r"^(\w*clk\w*|clock\w*|tck|ck|ckp|ckn)$", re.I)
CLK_NOT = re.compile(r"(active|not|en$|_en|sel|stop|gate|div|cnt|count|err|sts|status|lock|req|ack|wdata|we$|qgtp|qcs|sgt|ecs|feat|auto)", re.I)
RST_TOK = re.compile(r"^(n?rst\d*n?|n?rstn?|\w*reset\w*|areset\w*|srst|por|porn|porst\w*)$", re.I)
RST_NOT = re.compile(r"(busy|req|ack|done|safe|sts|status|cfg|wdata|we$|burst|cause|reason)", re.I)
TB_RE = re.compile(r"(^tb_|^fv_|^sva_|Testbench|_tb\b|_tb |[\\/](tb|tbs|sim|test|tests|verif|dv)[\\/])", re.I)
KW = {"module", "if", "for", "while", "case", "assign", "always", "always_ff", "always_comb", "always_latch",
      "initial", "function", "task", "generate", "begin", "end", "else", "return", "wire", "logic", "reg",
      "input", "output", "inout", "localparam", "parameter", "typedef", "assert", "property", "default"}


def _tokens(name):
    return [t for t in re.split(r"_+", name) if t]


def is_clock(name):
    toks = _tokens(name)
    return any(CLK_TOK.match(t) for t in toks) and not CLK_NOT.search(name) and not is_reset(name)


def is_reset(name):
    return any(RST_TOK.match(t) for t in _tokens(name)) and not RST_NOT.search(name)


def strip_comments(t):
    t = re.sub(r"/\*.*?\*/", " ", t, flags=re.S)
    return re.sub(r"//[^\n]*", "", t)


def collect(paths):
    files = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            files += [f for f in sorted(p.rglob("*")) if f.suffix.lower() in EXT]
        elif p.suffix.lower() == ".f":
            for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
                ln = ln.strip()
                if ln and not ln.startswith(("+", "-", "//", "#")):
                    q = (p.parent / ln) if not Path(ln).is_absolute() else Path(ln)
                    if q.suffix.lower() in EXT and q.is_file():
                        files.append(q)
        elif p.is_file():
            files.append(p)
    return files


def parse_ports(header, body):
    ports = []
    # ANSI: direction inside the header
    for m in re.finditer(r"\b(input|output|inout)\b([^,;()]*?(?:\[[^\]]*\][^,;()]*?)*)\s*([A-Za-z_]\w*)\s*(?=,|\)|$|\[)",
                         header):
        ports.append((m.group(1), m.group(3), m.group(2).strip()))
    if not ports:  # non-ANSI: declarations in the body
        for m in re.finditer(r"\b(input|output|inout)\b([^;]*);", body):
            names = re.sub(r"\[[^\]]*\]", " ", m.group(2))
            for n in re.split(r"[,\s]+", names):
                if n and re.match(r"^[A-Za-z_]\w*$", n) and n not in KW and n not in ("wire", "logic", "reg", "signed"):
                    ports.append((m.group(1), n, ""))
    seen, out = set(), []
    for d, n, t in ports:
        if n not in seen and n not in KW:
            seen.add(n)
            out.append((d, n, t))
    return out


def _balanced(t, i):
    """t[i] == '(' -> index just after the matching ')'."""
    depth = 0
    for j in range(i, len(t)):
        if t[j] == "(":
            depth += 1
        elif t[j] == ")":
            depth -= 1
            if depth == 0:
                return j + 1
    return len(t)


def split_modules(t):
    """Yield (name, port header, body) of every module, with balanced parentheses."""
    for m in re.finditer(r"\b(?:module|macromodule)\s+(?:automatic\s+|static\s+)?([A-Za-z_]\w*)", t):
        i = m.end()
        end = t.find("endmodule", i)
        if end < 0:
            continue
        k = i
        while k < end and t[k].isspace():
            k += 1
        hdr = ""
        if t.startswith("import", k):  # package import before the parameter list
            k = t.find(";", k) + 1
            while k < end and t[k].isspace():
                k += 1
        if t[k] == "#":
            k = t.find("(", k)
            k = _balanced(t, k)
            while k < end and t[k].isspace():
                k += 1
        if t[k] == "(":
            e = _balanced(t, k)
            hdr, k = t[k + 1:e - 1], e
        semi = t.find(";", k)
        yield m.group(1), hdr, t[semi + 1:end]


def parse(files):
    mods, inst, bodies = {}, set(), {}
    for f in files:
        t = strip_comments(f.read_text(encoding="utf-8", errors="replace"))
        for name, hdr, body in split_modules(t):
            mods[name] = {"file": str(f), "ports": parse_ports(hdr, body)}
            bodies[name] = body
    for name in mods:
        pat = re.compile(r"\b%s\s*(#|[A-Za-z_])" % re.escape(name))
        if any(other != name and pat.search(b) for other, b in bodies.items()):
            inst.add(name)
    return mods, inst


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+", help="RTL files, folders or filelists (.f)")
    ap.add_argument("--top", help="top module name (default: modules that nobody instantiates)")
    ap.add_argument("--out", required=True, help="JSON output file")
    ap.add_argument("--force", action="store_true", help="overwrite an existing output")
    ap.add_argument("--include-tb", action="store_true", help="keep testbench modules (tb_*, *_tb, tb/ sim/ verif/ folders) as top candidates")
    a = ap.parse_args(argv)
    out = Path(a.out)
    if out.exists() and not a.force:
        print("ERROR: %s exists; pass --force to overwrite" % out)
        return 1
    files = collect(a.paths)
    if not files:
        print("ERROR: no RTL file (.v/.sv) found")
        return 1
    mods, inst = parse(files)
    if a.top:
        if a.top not in mods:
            print("ERROR: top module %s not found among %d modules" % (a.top, len(mods)))
            return 1
        tops = [a.top]
    else:
        tops = sorted(m for m in mods if m not in inst and mods[m]["ports"] and (a.include_tb or not TB_RE.search(m + " " + mods[m]["file"])))
        if not tops:  # mutual references (for example a lockstep wrapper): take the module with most ports
            tops = [max(mods, key=lambda m: len(mods[m]["ports"]))]
            print("WARN: no module is uninstantiated; using %s (most ports) - confirm or pass --top" % tops[0])
    res = []
    for t in tops:
        ports = mods[t]["ports"]
        clks = [{"dir": d, "name": n, "type": ty} for d, n, ty in ports if d == "input" and is_clock(n)]
        rsts = [{"dir": d, "name": n, "type": ty, "polarity": "low" if re.search(r"(_n|n)$|_n_|b$", n) else "high"}
                for d, n, ty in ports if is_reset(n)]
        ctl = [{"dir": d, "name": n} for d, n, _ in ports
               if re.search(r"(test_?en|scan|clk_?en|clock_?en|cg_?en|sleep|stop_?req|stop_?ack|lock)", n, re.I)
               and not is_clock(n) and not is_reset(n)]
        clk_out = [{"dir": d, "name": n} for d, n, _ in ports if d == "output" and is_clock(n)]
        res.append({"top": t, "file": mods[t]["file"], "n_ports": len(ports), "clock_inputs": clks,
                    "clock_outputs": clk_out, "resets": rsts, "clock_control": ctl})
    out.write_text(json.dumps({"files": len(files), "modules": len(mods), "tops": res}, indent=2), encoding="utf-8")
    for r in res:
        print("TOP %s: %d ports, clocks [%s], resets [%s]" % (r["top"], r["n_ports"],
              ", ".join(c["name"] for c in r["clock_inputs"]), ", ".join(x["name"] for x in r["resets"])))
    print("WROTE %s (%d files, %d modules, %d top)" % (out, len(files), len(mods), len(res)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
