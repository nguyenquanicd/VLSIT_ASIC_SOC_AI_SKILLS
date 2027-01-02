#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_spec_tool.py
# Function : create, check and edit an ASIC IP design specification written in the VLSIT template
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Create, check and edit an ASIC IP design specification written in the VLSIT template.

Actions :
  env                              report Python, optional packages, Pandoc and Typst availability (read-only)
  init NAME --out FILE [--id ID]   copy the bundled template, fill the title, ip_name and document_id, and add
                                   the "Signal type" column to 6.2 and the waveform plan table to 10.3
  check FILE [--json] [--naming default|user] [--existing-rtl]
                                   verify structure and content (see below); exit 1 when errors exist
  mark-not-required FILE SECTION --reason TEXT [--date YYYY-MM-DD]
                                   replace the body of section "7" or "7.4" with the Not required line
  sections FILE                    list sections with their status: filled, not-required, N/A, TBD, placeholder
  modules TOP.md                   count the modules of section 14.2, list the module specifications required
                                   (Source new or structural) and report missing files (R-081, R-082)
  init-module MODULE --out FILE [--number NN] [--top-spec PATH]
                                   copy the module specification template for one module (R-084)
  check-module FILE                check a module specification: 13 sections in order, no placeholder, the
                                   block diagram of 4.2 when the module has two or more blocks, at most 10
                                   function blocks, FSM and waveform figures present (R-083, R-084)
Checks  : all 22 sections present in order with the template titles; leftover template placeholders
          (<...>); "N/A" without a reason; "Not required" lines without date and reason; unique REQ-IDs
          in section 3 with a verification method; every REQ of section 3 appears in section 19;
          every REQ used elsewhere is defined; each TBD is listed in section 20; the port table of 6.2 has
          a function, a clock domain and a signal type (level, pulse, clock, reset, data, static) for every
          port (R-025); the waveform plan of 10.3 covers every operation of 10.2 and each figure and its
          source file exist beside the specification (R-024; a figure marked 'R-017 exempt' needs no source);
          every real state table of 10.1 has an FSM figure and a .drawio source beside it (R-068); section 2 records the naming rule, and with
          --naming default (the default) the port names of 6.2 follow the default naming rule of the skill
          vlsit-rtl-generator (direction prefix, i_clk_<domain>, i_rst_n_<domain>, 30 characters, NAM-08
          abbreviations); with --naming user the rule supplied by the user is checked by hand (R-026).
          Vietnamese letters outside code blocks (R-005); empty "###" subsections and template instruction
          lines left in sections other than 2, 14 and 22 (R-013); every TEST, SVA or COV ID used is defined in
          section 15 and every REQ row of section 19 names one (R-015); when a CSR workbook sits beside the
          specification, 11.1, 11.3 and 11.4 are filled (R-031); section 13.1 gives a frequency and a depth
          target for every clock domain of 7.1 (R-079) and every path of 13.2 has a target and a decision
          (R-080); when section 18 names an ASIL, the functional safety analysis is linked, current and
          traced (R-087, R-088); the IP top of 14.2 is structural, has child modules and no function
          block in 5.2 (R-089, including with --existing-rtl). Not checked: 6.1 interfaces against 6.2 ports.
Exit    : 0 success, 1 findings or error, 3 prerequisite missing.
Standard library only; text is read and written as UTF-8.
Examples:
  vlsit_spec_tool.py init "APB to TL-UL Bridge" --out VLSIT_APB_TLUL_BRIDGE_HDS.md
  vlsit_spec_tool.py mark-not-required spec.md 7.4 --reason "no power domains in this IP"
  vlsit_spec_tool.py check spec.md
"""
import argparse
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import vlsit_safety_link
from vlsit_capability_check import contract, uint

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "reference" / "templates" / "VLSIT_ASIC_IP_Design_Specification_Template.md"
MODULE_TEMPLATE = ROOT / "reference" / "templates" / "VLSIT_Module_Specification_Template.md"
MODULE_SOURCES = ("top", "new", "structural", "reused", "generated")
PLACEHOLDER = r"<(?!/?(?:br|td|tr|th|table|p|strong|em|sup|sub|a|img|code|ul|li|details|summary)\b)[^<>\n]{1,80}>"
NR = "**Not required (confirmed by user, %s):** %s"
NR_RE = re.compile(r"\*\*Not required \(confirmed by user, (\d{4}-\d{2}-\d{2})\):\*\* \S")
REQ_RE = re.compile(r"\bREQ-[A-Z]+-\d{3}\b")
SIGNAL_TYPE_RE = re.compile(r"^(level|pulse|clock|reset|data|static)\b", re.I)
PORT_HEAD = "| Port | Direction | Width | Meaning | Clock domain | Reset / idle value | Timing / sampling | Configurations |"
PORT_HEAD_NEW = ("| Port | Direction | Width | Meaning (function) | Clock domain | Signal type | Reset / idle value "
                 "| Timing / sampling | Configurations |")
PORT_SEP = "|---|---|---:|---|---|---|---|---|"
PORT_SEP_NEW = "|---|---|---:|---|---|---|---|---|---|"
PORT_ROW = "| <port> | Input / Output | <bits> | <...> | <domain / async> | <...> | <edge, setup/hold, handshake> | <...> |"
PORT_ROW_NEW = ("| <port> | Input / Output | <bits> | <function of the signal> | <domain / async> "
                "| <level / pulse (N cycles) / clock / reset / data (valid with ...) / static> "
                "| <...> | <edge, setup/hold, handshake> | <...> |")
WAVE_PLAN = """**Waveform plan (rule R-024).** List the waveforms agreed with the user: every operation of 10.2, the success and error case of every interface, and the special cases. Draw each one and link its image; the source file stays beside it.

| Waveform ID | Function / operation | Scenario (success / error / corner) | Signals shown | Figure | Confirmed by user |
|---|---|---|---|---|---|
| WF-001 | <OP-001 and what it does> | <success / error / corner> | <signals> | <figures/name.svg> | <YYYY-MM-DD> |
"""


def read(path):
    return Path(path).read_text(encoding="utf-8")


def find_tool(name):
    """Find a tool on PATH or in the default per-user Windows install location."""
    found = shutil.which(name)
    if found or os.name != "nt":
        return found
    local_roots = []
    if os.environ.get("LOCALAPPDATA"):
        local_roots.append(Path(os.environ["LOCALAPPDATA"]))
    profile_local = Path.home() / "AppData" / "Local"
    if profile_local not in local_roots:
        local_roots.append(profile_local)
    candidates = []
    if name == "pandoc":
        candidates.extend(local / "Pandoc" / "pandoc.exe" for local in local_roots)
    elif name == "typst":
        for local in local_roots:
            package_root = local / "Microsoft" / "WinGet" / "Packages"
            if package_root.is_dir():
                for package in package_root.glob("Typst.Typst_*"):
                    candidates.extend(package.glob("typst-*/typst.exe"))
    return next((str(path) for path in candidates if path.is_file()), None)


def split_sections(text):
    """Return a list of (number, title, start_line, end_line) for '## N. Title' headings (outside code)."""
    lines, out, in_code = text.splitlines(), [], False
    for i, line in enumerate(lines):
        if line.startswith("```") or line.startswith("~~~"):
            in_code = not in_code
        m = None if in_code else re.match(r"## (\d+)\. (.*)", line)
        if m:
            out.append([int(m.group(1)), m.group(2).strip(), i, len(lines)])
    for a, b in zip(out, out[1:]):
        a[3] = b[2]
    return [tuple(s) for s in out]


def template_titles():
    return [(n, t) for n, t, _, _ in split_sections(read(TEMPLATE))]


def strip_code(text):
    return re.sub(r"(```|~~~).*?\1", "", text, flags=re.S)


def action_env(_a):
    ok = True
    print("python: %s" % sys.version.split()[0])
    for mod, label in (("openpyxl", "openpyxl (CSR workbook)"), ("pymupdf", "PyMuPDF (PDF conversion)")):
        found = importlib.util.find_spec(mod) is not None or (mod == "pymupdf" and importlib.util.find_spec("fitz") is not None)
        print("%s: %s" % (label, "found" if found else "MISSING (ask the user before installing)"))
    for tool, purpose in (("pandoc", "DOCX/PDF export"), ("typst", "recommended PDF engine")):
        print("%s (%s): %s" % (tool, purpose, find_tool(tool) or "MISSING (optional; ask before installing)"))
    print("Diagrams: draw.io only, built by the skill's scripts (rule R-085); no LaTeX toolchain is needed")
    return 0 if ok else 3


def action_init(a):
    out = Path(a.out)
    if out.exists() and not a.force:
        print("ERROR: %s already exists; pass --force to overwrite it" % out)
        return 1
    text = read(TEMPLATE)
    ident = a.id or re.sub(r"[^A-Z0-9]+", "-", a.name.upper()).strip("-") + "-SPEC"
    text = text.replace('"<PROJECT>-<IP>-SPEC"', '"%s"' % ident).replace('"<IP full name> Design Specification"', '"%s Design Specification"' % a.name)
    text = text.replace('ip_name: "<IP name>"', 'ip_name: "%s"' % a.name).replace("# <IP Name> Design Specification", "# %s Design Specification" % a.name)
    text = add_extensions(text)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("OK: wrote %s from the template (%d sections)" % (out, len(template_titles())))
    return 0


def add_extensions(text):
    """Add the 'Signal type' column to the 6.2 port table, the waveform plan table to 10.3 (R-024, R-025) and the
    line that records the naming rule to section 2 (R-026).

    The bundled template stays an exact copy of the VLSIT template; the additions are made on the new file.
    """
    text = text.replace(PORT_HEAD, PORT_HEAD_NEW).replace(PORT_SEP, PORT_SEP_NEW).replace(PORT_ROW, PORT_ROW_NEW)
    naming = "### 2.3 Compliance declaration\n"
    if naming in text and "Naming rule:" not in text:
        line = ("**Naming rule:** <the user's naming rule, or the default naming rule of vlsit-rtl-generator "
                "(VLSIT_RTL_Design_Rule.md v2, section 2)>, path <path>, version <version> (rule R-026).\n\n")
        text = text.replace(naming, line + naming, 1)
    marker = "### 10.3 Cycle-level behavior\n"
    if marker in text and "Waveform ID" not in text:
        text = text.replace(marker, marker + "\n" + WAVE_PLAN, 1)
    return text


def table_rows(block):
    """Return (header cells, [row cells]) of the first Markdown table in block, or (None, [])."""
    rows = [[c.strip() for c in re.split(r"(?<!\\)\|", l.strip().strip("|"))] for l in block.splitlines() if l.strip().startswith("|")]
    rows = [r for r in rows if not all(re.fullmatch(r":?-{3,}:?", c) for c in r if c)]
    return (rows[0], rows[1:]) if rows else (None, [])


def all_tables(block):
    """Every Markdown table of block, as (header cells, [row cells]); tables are separated by lines that are not table rows."""
    groups, cur = [], []
    for l in block.splitlines():
        if l.strip().startswith("|"):
            cur.append(l)
        elif cur:
            groups.append("\n".join(cur))
            cur = []
    if cur:
        groups.append("\n".join(cur))
    return [table_rows(g) for g in groups]


def port_tables(block):
    """The tables of block that have a 'Port' column: section 6.2 may hold one table for the top and one per module."""
    out = []
    for head, rows in all_tables(block):
        if head and any(h.lower().startswith("port") for h in head):
            out.append((head, rows))
    return out


def subsection(text, number):
    """Text of '### number ...' up to the next heading of level 2 or 3, or ''."""
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if re.match(r"### %s\b" % re.escape(number), l)), None)
    if start is None:
        return ""
    end = next((j for j in range(start + 1, len(lines)) if re.match(r"###? ", lines[j])), len(lines))
    return "\n".join(lines[start + 1:end])


# Default naming rule (VLSIT_RTL_Design_Rule.md v2, section 2, the default of the skill vlsit-rtl-generator).
# NAM-08: a spelled-out word of this table inside a name must be written as its abbreviation.
SPELLED = {"address": "addr", "next": "nxt", "counter": "cnt", "enable": "en", "clock": "clk", "request": "req",
           "response": "resp", "select": "sel", "status": "sts", "write": "wr", "read": "rd", "transmit": "tx",
           "receive": "rx", "buffer": "buf", "pointer": "ptr", "index": "idx", "length": "len", "source": "src",
           "destination": "dst", "error": "err", "frequency": "freq", "divider": "div", "threshold": "thr",
           "arbiter": "arb", "grant": "gnt", "priority": "prio", "multiplexer": "mux", "decoder": "dec",
           "encoder": "enc", "maximum": "max", "minimum": "min", "number": "num", "parity": "par",
           "interrupt": "int", "configuration": "config", "configure": "config", "reset": "rst",
           "acknowledge": "ack", "command": "cmd", "control": "ctrl"}
PROTOCOL_TAGS = ("apb", "axi", "axil", "ahb", "tl", "tlul", "spi", "i2c", "uart", "jtag")


def check_remainder(text, errors):
    """Rule R-078 (ARI-05): no remainder operator in an RTL code block of the specification."""
    for block in re.findall(r"```(?:systemverilog|verilog|sv)\b(.*?)```", text, re.S | re.I):
        if re.search(r"%=?", re.sub(r"\$\w+\s*\(\s*\"[^\"]*\"", "", re.sub(r"//[^\n]*", "", block))):
            errors.append("an RTL code block uses the remainder operator %; specify bounded logic instead "
                          "(ARI-05, rule R-078)")
            break


def check_synthesis_snippets(text, errors):
    """Check case/wildcard equality in synthesizable pseudocode (R-094)."""
    trivia = re.compile(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"|\\\S+', re.S)
    for block in re.findall(r"\x60\x60\x60(?:systemverilog|verilog|sv)\b(.*?)\x60\x60\x60", text, re.S | re.I):
        if re.search(r"===|!==|==\?|!=\?", trivia.sub(" ", block)):
            errors.append("an RTL code block uses case or wildcard equality (ARI-06, rule R-094)")
            break


def check_port_names(sec6, errors):
    """R-026 with the default naming rule: direction prefix, i_clk_<domain>, i_rst_n_<domain>, at most 30
    characters, lowercase snake_case, NAM-08 abbreviations. Names fixed by a protocol (NAM-02) are exempt
    from the abbreviation check."""
    body = subsection(sec6, "6.2")
    if not body or NR_RE.search(body):
        return
    for head, rows in port_tables(body):
        _check_port_names_table(head, rows, errors)


def _check_port_names_table(head, rows, errors):
    pi = next((i for i, h in enumerate(head) if h.lower().startswith("port")), None)
    di = next((i for i, h in enumerate(head) if h.lower().startswith("direction")), None)
    ti = next((i for i, h in enumerate(head) if h.lower().startswith("signal type")), None)
    if pi is None:
        return
    for r in rows:
        if len(r) != len(head):
            continue
        port = r[pi].strip("`* ")
        if not port or port.lower().startswith(("not applicable", "n/a", "<")):
            continue
        direction = r[di].lower() if di is not None else ""
        sig = r[ti].lower() if ti is not None else ""
        msg = "section 6.2: port %s: " % port
        if len(port) > 30:
            errors.append(msg + "name has %d characters; the limit is 30 (NAM-07, rule R-026)" % len(port))
        if not re.fullmatch(r"[a-z][a-z0-9_]*", port):
            errors.append(msg + "name is not lowercase snake_case (rule R-026)")
            continue
        if direction.startswith("input") and not port.startswith("i_"):
            errors.append(msg + "an input name starts with i_ (rule R-026)")
        elif direction.startswith("output") and not port.startswith("o_"):
            errors.append(msg + "an output name starts with o_ (rule R-026)")
        elif direction.startswith("inout") and not port.startswith("io_"):
            errors.append(msg + "a bidirectional name starts with io_ (rule R-026)")
        if sig.startswith("clock") and not re.fullmatch(r"[io]_clk_[a-z0-9_]+", port):
            errors.append(msg + "a clock input is named i_clk_<domain> (rule R-026)")
        if sig.startswith("reset") and direction.startswith("input") and not re.fullmatch(r"i_rst_n_[a-z0-9_]+", port):
            errors.append(msg + "a reset input is named i_rst_n_<domain> (rule R-026)")
        parts = port.split("_")
        if len(parts) > 1 and parts[1] in PROTOCOL_TAGS:
            continue
        for word in parts[1:]:
            if word in SPELLED:
                errors.append(msg + "'%s' is spelled out; write '%s' (NAM-08, rule R-026)" % (word, SPELLED[word]))


def check_signal_table(sec6, errors):
    """R-025: every port has a function, a clock domain and a signal type."""
    body = subsection(sec6, "6.2")
    if not body or NR_RE.search(body):
        return
    tables = port_tables(body)
    if not tables:
        errors.append("section 6.2: no port table (rule R-025)")
        return
    for head, rows in tables:
        _check_signal_table(head, rows, errors)


def _check_signal_table(head, rows, errors):
    idx = {name: next((i for i, h in enumerate(head) if h.lower().startswith(name)), None)
           for name in ("port", "meaning", "clock domain", "signal type")}
    for name, i in idx.items():
        if i is None:
            errors.append("section 6.2: the port table has no '%s' column (rule R-025)" % name)
    if None in idx.values():
        return
    for r in rows:
        if len(r) != len(head) or r[idx["port"]].lower().startswith(("not applicable", "n/a", "<")):
            continue
        port = r[idx["port"]]
        if len(r[idx["meaning"]]) < 3:
            errors.append("section 6.2: port %s has no function description (rule R-025)" % port)
        if not r[idx["clock domain"]]:
            errors.append("section 6.2: port %s has no clock domain (rule R-025)" % port)
        if not SIGNAL_TYPE_RE.match(r[idx["signal type"]]):
            errors.append("section 6.2: port %s has signal type '%s'; start it with level, pulse, clock, reset, "
                          "data or static (rule R-025)" % (port, r[idx["signal type"]][:30]))


def check_block_diagram(sec5, base, errors):
    """R-017, R-028, R-057, R-085: section 5.2 links an existing image with its JSON and .drawio sources beside it."""
    body = subsection(sec5, "5.2")
    if NR_RE.search(body):
        return
    m = re.search(r"!\[[^\]]*\]\(([^)\s]+\.(?:svg|png))\)", body)
    if not m:
        errors.append("section 5.2: no block diagram image (rule R-017)")
        return
    if base is not None:
        path = Path(base) / m.group(1)
        if not path.is_file():
            errors.append("section 5.2: image %s not found" % m.group(1))
        else:
            if not path.with_suffix(".json").is_file():
                errors.append("section 5.2: no diagram-spec .json beside %s (rules R-018, R-057)" % m.group(1))
            if not path.with_suffix(".drawio").is_file():
                errors.append("section 5.2: no editable .drawio source beside %s (rules R-018, R-057, R-085)" % m.group(1))


NON_DRAWIO_FENCE = re.compile(r"(?m)^(```|~~~)\s*(mermaid|tikz|latex|tex|dot|graphviz|plantuml|puml)\b", re.I)


def check_diagram_format(text, base, errors):
    """R-085: every diagram is a draw.io file with an SVG export; waveforms (WaveJSON) are excluded."""
    for m in NON_DRAWIO_FENCE.finditer(text):
        line = text.count("\n", 0, m.start()) + 1
        errors.append("line %d: a %s diagram block; draw every diagram in draw.io with the skill's scripts "
                      "(rule R-085)" % (line, m.group(2).lower()))
    if re.search(r"\\begin\{tikzpicture\}", text):
        errors.append("a TikZ picture is used; draw every diagram in draw.io (rule R-085)")
    if base is None:
        return
    for line in text.splitlines():
        if "R-017 exempt" in line:
            continue
        for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+\.(?:svg|png))\)", line):
            path = Path(base) / m.group(1)
            if not path.is_file() or path.with_suffix(".drawio").is_file():
                continue
            source = path.with_suffix(".json")
            try:
                waveform = source.is_file() and '"signal"' in source.read_text(encoding="utf-8-sig")
            except OSError:
                waveform = False
            if not waveform:
                errors.append("figure %s has no draw.io source beside it; only waveforms may come from "
                              "WaveJSON (rule R-085)" % m.group(1))


def check_fsm_diagram(sec10, base, errors):
    """R-068, R-069, R-028: section 10.1 links an FSM figure for a real state table and its JSON source."""
    body = subsection(sec10, "10.1")
    states = []
    state_table = False
    for line in body.splitlines():
        if not line.startswith("|"):
            state_table = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0].lower() == "mode/state":
            state_table = True
            continue
        if not state_table or len(cells) < 5 or set(cells[0]) <= set("-: "):
            continue
        if cells[0].lower().startswith("mode/state") or cells[0].startswith("<"):
            continue
        states.append(cells[0].strip("`"))
    images = re.findall(r"!\[[^\]]*\]\(([^)\s]+\.(?:svg|png))\)", body)
    if states and not images:
        errors.append("section 10.1: no FSM state diagram image for %d state(s) (rule R-068)" % len(states))
    drawn_states = set()
    for image in images:
        if base is None:
            continue
        path = Path(base) / image
        if not path.is_file():
            errors.append("section 10.1: image %s not found (rule R-068)" % image)
        else:
            source = path.with_suffix(".json")
            if not source.is_file():
                errors.append("section 10.1: no FSM-spec .json beside %s (rules R-068, R-057)" % image)
            else:
                try:
                    spec = json.loads(source.read_text(encoding="utf-8-sig"))
                    drawn_states.update(state["name"] for state in spec["states"])
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    errors.append("section 10.1: invalid FSM source %s: %s" % (source, exc))
            if not path.with_suffix(".drawio").is_file():
                errors.append("section 10.1: no editable .drawio source beside %s (rules R-068, R-057)" % image)
    if base is not None and images:
        missing = sorted(set(states) - drawn_states)
        if missing:
            errors.append("section 10.1: states missing from FSM figures (R-068): " + ", ".join(missing))


def check_wave_plan(sec10, base, errors):
    """R-024: the waveform plan covers every operation, and each figure and its source file exist."""
    sec103 = subsection(sec10, "10.3")
    if "Waveform ID" not in sec103:
        if not NR_RE.search(sec103) and not NR_RE.search(sec10.split("### 10.1")[0]):
            errors.append("section 10.3: no waveform plan table with a 'Waveform ID' column (rule R-024)")
        return
    block = sec103[sec103.rfind("\n", 0, sec103.find("Waveform ID")) + 1:]
    head, rows = table_rows(block)
    idx = {name: next((i for i, h in enumerate(head) if h.lower().startswith(name)), None)
           for name in ("waveform id", "function", "scenario", "figure")}
    if None in idx.values():
        errors.append("section 10.3: the waveform plan table needs the columns Waveform ID, Function / operation, "
                      "Scenario and Figure (rule R-024)")
        return
    covered, planned = "", 0
    for r in rows:
        fig = r[idx["figure"]] if len(r) == len(head) else ""
        if len(r) != len(head) or r[0].startswith("<") or fig.startswith("<"):
            continue
        planned += 1
        covered += " " + r[idx["function"]]
        if NR_RE.search(fig):
            continue
        m = re.search(r"([\w./\\-]+\.(?:svg|png))", fig)
        if not m:
            errors.append("section 10.3: %s has no image in the Figure cell (rule R-024)" % r[0])
            continue
        if base is not None:
            path = Path(base) / m.group(1)
            if not path.is_file():
                errors.append("section 10.3: %s: figure %s not found" % (r[0], m.group(1)))
            elif "R-017 exempt" in fig:
                pass   # R-017: a figure from a simulation of a specification written before 2026-10-30
            elif not (path.with_suffix(".json").is_file() or path.with_suffix(".tex").is_file()):
                errors.append("section 10.3: %s: no .json or .tex source beside %s (rule R-017)" % (r[0], m.group(1)))
    if not planned:
        errors.append("section 10.3: the waveform plan has no filled row (rule R-024)")
    ops = [re.match(r"\|\s*(OP-\d+)", l).group(1) for l in subsection(sec10, "10.2").splitlines()
           if re.match(r"\|\s*OP-\d+", l)]
    for op in ops:
        if not re.search(r"\b%s\b" % re.escape(op), covered):
            errors.append("section 10.3: operation %s is not in the waveform plan (rule R-024)" % op)


VIET_RE = re.compile("[àáảãạăằắẳẵặâầấẩẫậèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵđ]", re.I)
VERIF_ID_RE = re.compile(r"(?<![\w-])(?:TEST|SVA|COV)-(?:[A-Z]+-)*\d+\b")


def check_english(text, errors):
    """R-005: the specification is written in English; report the first lines that hold Vietnamese letters."""
    hits = [i + 1 for i, l in enumerate(strip_code(text).splitlines()) if VIET_RE.search(l)]
    if hits:
        errors.append("%d line(s) contain Vietnamese letters; the specification is written in English (rule R-005); "
                      "first lines of the text outside code blocks: %s" % (len(hits), hits[:5]))


def check_empty_subsections(text, errors):
    """A '###' subsection without any text or table is an unfilled section (rule R-013)."""
    for m in re.finditer(r"^### (\d+\.\d+)[^\n]*", strip_code(text), re.M):
        body = subsection(strip_code(text), m.group(1))
        if not re.sub(r"<!--.*?-->", "", body, flags=re.S).strip():
            errors.append("section %s is empty (rule R-013)" % m.group(1))


def check_template_text(text, errors):
    """R-013: instruction sentences copied from the template must be replaced by the content of the IP."""
    tpl = {l.strip() for l in strip_code(read(TEMPLATE)).splitlines()
           if len(l.strip()) > 50 and l.strip()[0] not in "|#<!>" and "<" not in l
           and not re.match(r"\s*(?:\d+\.|[-*])\s+\[", l)}
    keep = {n: strip_code("\n".join(text.splitlines()[s:e])) for n, _, s, e in split_sections(text) if n not in (2, 14, 22)}
    left = [l.strip()[:60] for body in keep.values() for l in body.splitlines()
            if l.strip() in tpl and not re.match(r"\d+\.\s", l.strip())]
    if left:
        errors.append("%d template instruction line(s) left, for example: %s (rule R-013)" % (len(left), left[0]))


def check_verification_ids(sec, errors):
    """Every TEST, SVA or COV ID that is used is defined in section 15, and every REQ row of section 19 names one."""
    s15, s19 = sec.get(15, ""), sec.get(19, "")
    defined = set()
    for line in strip_code(s15).splitlines():
        if line.startswith("|"):
            defined |= set(VERIF_ID_RE.findall(line.strip().strip("|").split("|")[0]))
    used = set()
    for n, body in sec.items():
        if n != 15:
            used |= set(VERIF_ID_RE.findall(strip_code(body)))
    for vid in sorted(used - defined):
        errors.append("%s is used but not defined in section 15 (rule R-015)" % vid)
    for line in s19.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells and REQ_RE.fullmatch(cells[0]) and not VERIF_ID_RE.search(line) \
                and not re.search(r"inspection|review|analysis", line, re.I):
            errors.append("section 19: %s names no TEST, SVA or COV ID (rule R-015)" % cells[0])


GENERIC_APP_RE = re.compile(r"(used in (many|various|several)|many (other )?(systems|applications|products|designs)|various (systems|applications|products)|"
                            r"general[- ]purpose|any (system|application)|and so on|\betc\b)", re.I)


def dv_trace_rows(block, configurations):
    for header, rows in all_tables(strip_code(block)):
        if header and header[0] == "Requirement ID":
            for row in rows:
                if len(row) >= 6 and REQ_RE.fullmatch(row[0].strip("` ")):
                    yield (row[0].strip("` "), set(SCENARIO_RE.findall(row[5])),
                           dv_configurations(row[4], configurations), set(VERIF_ID_RE.findall(row[2])))


def dv_top_checks(text, sec, requirements, errors):
    config_pattern = re.compile(r"CFG-[A-Z0-9]+(?:-[A-Z0-9]+)*")
    configurations = {r[0].strip("` ") for head, rows in all_tables(sec.get(4, ""))
                      if head and head[0] == "Configuration ID" for r in rows
                      if r and config_pattern.fullmatch(r[0].strip("` "))}
    scenarios = dv_top_scenarios(text, requirements, configurations, errors)
    properties = dv_rows(subsection(text, "15.3"), "SVA ID", SVA_RE,
                         ("TOP REQ IDs and scenario", "trigger or invariant", "required or forbidden outcome",
                          "response window", "clock and reset conditions", "mode or configuration",
                          "checker owner and acceptance criterion"), "section 15.3", "R-092", errors, optional=True)
    tests = {row[0].strip("` "): (set(REQ_RE.findall(row[1])), dv_configurations(row[5], configurations))
             for head, rows in all_tables(subsection(text, "15.2"))
             if head and head[0] == "Test ID" for row in rows if len(row) >= 6}
    trace = list(dv_trace_rows(sec.get(19, ""), configurations))
    sva_points = set()
    for prop, row in properties.items():
        reqs = set(REQ_RE.findall(row[1]))
        scenario_ids = set(SCENARIO_RE.findall(row[1]))
        cfgs = dv_configurations(row[6], configurations)
        if not reqs or not scenario_ids or not cfgs:
            errors.append("%s: specify TOP REQ IDs, scenario IDs and CFG scope (rule R-092)" % prop)
        linked_reqs = set()
        for sid in sorted(scenario_ids):
            scenario = scenarios.get(sid)
            if scenario is None or not reqs.intersection(scenario[0]) or not cfgs <= scenario[1]:
                errors.append("%s: scenario %s has unknown or incompatible REQ/CFG scope (rule R-092)" % (prop, sid))
                continue
            linked = reqs.intersection(scenario[0])
            linked_reqs.update(linked)
            sva_points.update((req, sid, cfg, prop) for req in linked for cfg in cfgs)
        if reqs - linked_reqs:
            errors.append("%s: REQ IDs %s have no linked behavior (rule R-092)" % (prop, ", ".join(sorted(reqs - linked_reqs))))

    trace_points = {(req, sid, cfg, proof) for req, sids, cfgs, proofs in trace
                    for sid in sids for cfg in cfgs for proof in proofs}
    for req, sid, cfg, prop in sorted(sva_points - trace_points):
        errors.append("section 19: missing %s / %s / %s / %s trace (rule R-092)" % (req, sid, cfg, prop))
    for req, sids, cfgs, proofs in trace:
        for prop in sorted(proofs.intersection(properties)):
            points = {(req, sid, cfg, prop) for sid in sids for cfg in cfgs}
            # A row may also trace an independent scenario or check.
            matched_cfgs = {point[2] for point in points.intersection(sva_points)}
            if not matched_cfgs or cfgs != matched_cfgs:
                errors.append("section 19: %s / %s has incorrect REQ, scenario or CFG trace (rule R-092)" % (req, prop))
    sva_coverage = {point[:3] for point in sva_points}
    for sid, (reqs, cfgs, applicability) in scenarios.items():
        needed = {(req, sid, cfg) for req in reqs for cfg in cfgs}
        if applicability.strip("` ").lower() == "required":
            if not needed <= sva_coverage:
                errors.append("%s: missing required SVA for one or more REQ/CFG pairs (rule R-092)" % sid)
            continue
        alternate = re.fullmatch(r"Alternative:\s*(TEST-[A-Z0-9-]*\d+)\s+-\s+(.+)", applicability, re.I)
        if not alternate or alternate[1] not in tests or not dv_cell_filled(alternate[2]):
            errors.append("%s: use Required or Alternative: TEST-ID - reason (rule R-092)" % sid)
        else:
            test_id = alternate[1]
            test_reqs, test_cfgs = tests[test_id]
            if (not reqs <= test_reqs or not cfgs <= test_cfgs
                    or any((*point, test_id) not in trace_points for point in needed)):
                errors.append("%s: alternate %s lacks matching REQ/scenario/CFG trace (rule R-092)" % (sid, test_id))


SCENARIO_RE = re.compile(r"\b(?:OP|COL)-\d+\b")
MODULE_SCENARIO_RE = re.compile(r"\b(?:MFN|MCOL)-\d+\b")
SVA_RE = re.compile(r"\bSVA-(?:[A-Z]+-)*\d+\b")
CFG_RE = re.compile(r"\bCFG-[A-Z0-9]+(?:-[A-Z0-9]+)*\b")
EMPTY_DV_CELL = re.compile(r"^(?:[-\u2013\u2014]+|TBD|TODO|N/A|\.\.\.)$", re.I)


def dv_cell_filled(cell):
    cell = cell.strip(" `*")
    return bool(cell and not EMPTY_DV_CELL.fullmatch(cell) and not re.search(PLACEHOLDER, cell))


def dv_rows(block, header, id_pattern, columns, location, rule, errors, optional=False):
    """Read one structured table and report missing or incomplete rows."""
    block = strip_code(block)
    rows = {}
    for headings, entries in all_tables(block):
        if not headings or headings[0] != header:
            continue
        for row in entries:
            key = row[0].strip("` ") if row else ""
            if not id_pattern.fullmatch(key):
                errors.append("%s: invalid %s '%s' (rule %s)" % (location, header, key, rule))
                continue
            if key in rows:
                errors.append("%s: duplicate %s (rule %s)" % (location, key, rule))
                continue
            rows[key] = row
            if len(row) != len(columns) + 1:
                errors.append("%s: %s needs %d columns (rule %s)" % (location, key, len(columns) + 1, rule))
                continue
            for label, cell in zip(columns, row[1:]):
                if not dv_cell_filled(cell):
                    errors.append("%s: %s is missing %s (rule %s)" % (location, key, label, rule))
    if not rows and not (optional and (NR_RE.search(block) or re.search(
            r"(?im)^\s*(?:No(?: applicable)? collisions|None|N/A)\s*:\s*\S.*$", block))):
        errors.append("%s: no %s rows (rule %s)" % (location, header, rule))
    return {key: row for key, row in rows.items() if len(row) == len(columns) + 1}


def dv_configurations(cell, defined):
    if "all configurations" in cell.lower():
        return defined
    return set(CFG_RE.findall(cell))


def dv_top_scenarios(text, requirements, configurations, errors):
    operations = dv_rows(subsection(text, "10.2"), "Operation / scenario ID",
                         re.compile(r"OP-\d+"),
                         ("feature and REQ IDs", "inputs, configuration and prior state", "trigger",
                          "expected changes", "expected holds", "clock edge and latency", "SVA applicability"),
                         "section 10.2", "R-090", errors)
    collisions = dv_rows(subsection(text, "10.4"), "Collision ID", re.compile(r"COL-\d+"),
                         ("events", "state, configuration and clock edge", "priority or combined action",
                          "final values, holds and observation cycle", "governing requirement", "SVA applicability"),
                         "section 10.4", "R-091", errors, optional=True)
    scenarios = {}
    for sid, row in {**operations, **collisions}.items():
        is_operation = sid in operations
        rule = "R-090" if is_operation else "R-091"
        reqs = set(REQ_RE.findall(row[1 if is_operation else 5]))
        cfgs = dv_configurations(row[2], configurations)
        if not reqs or reqs - requirements:
            errors.append("%s: specify defined TOP REQ IDs (rule %s)" % (sid, rule))
        if not cfgs or cfgs - configurations:
            errors.append("%s: specify defined CFG IDs or All configurations (rule %s)" % (sid, rule))
        scenarios[sid] = (reqs, cfgs, row[-1])
    return scenarios


def check_applications(text, errors):
    """R-041: section 1.4 names the real-world application of every feature of 1.3, with a need, a number and a consequence."""
    s13, s14 = subsection(text, "1.3"), subsection(text, "1.4")
    feats = re.findall(r"^\|\s*(FEAT-\d+)\s*\|", s13, re.M)
    if not feats:
        return
    if not s14.strip():
        errors.append("section 1.4 (real-world applications of the features) is missing (rule R-041)")
        return
    if NR_RE.search(s14):
        return
    head, rows = table_rows(s14)
    by_id = {r[0]: r for r in rows if r and re.fullmatch(r"FEAT-\d+", r[0])}
    for f in feats:
        r = by_id.get(f)
        if r is None:
            errors.append("section 1.4: %s has no row (rule R-041)" % f)
            continue
        if len(r) < 7:
            errors.append("section 1.4: %s needs 7 cells: feature, application, need, values, consequence, requirements, source (rule R-041)" % f)
            continue
        names = ("application", "need", "typical values", "consequence", "requirements", "source")
        for cell, name in zip(r[1:7], names):
            if not cell or cell.startswith("<") or cell.upper() == "TBD":
                errors.append("section 1.4: %s has an empty or placeholder %s cell (rule R-041)" % (f, name))
        if GENERIC_APP_RE.search(r[1]) or len(r[1]) < 25:
            errors.append("section 1.4: %s application is generic or too short; name a concrete system and an example product (rule R-041)" % f)
        if not re.search(r"\d", r[3]):
            errors.append("section 1.4: %s typical values hold no number (rule R-041)" % f)


def check_timing_targets(text, errors):
    """R-079, R-080: section 13.1 gives a frequency and a combinational depth target for every clock domain of 7.1,
    and section 13.2 compares every deep path with a target and records a decision."""
    clocks = re.findall(r"^\|\s*(CLK-[A-Za-z0-9_]+)\s*\|", subsection(text, "7.1"), re.M)
    s131, s132 = subsection(text, "13.1"), subsection(text, "13.2")
    if not s131.strip():
        errors.append("section 13.1 (frequency and combinational logic depth targets) is missing (rule R-079)")
    elif not NR_RE.search(s131):
        _head, rows = table_rows(s131)
        rows = [r for r in rows if r and re.fullmatch(r"FREQ-\d+", r[0])]
        if not rows:
            errors.append("section 13.1 has no FREQ-NNN target row (rule R-079)")
        covered = " ".join(r[1] for r in rows if len(r) > 1)
        for clk in clocks:
            if not re.search(r"\b%s\b" % re.escape(clk), covered):
                errors.append("section 13.1: clock domain %s of section 7.1 has no frequency and depth target (rule R-079)" % clk)
        for r in rows:
            if len(r) < 9:
                errors.append("section 13.1: %s needs 9 cells (rule R-079)" % r[0])
                continue
            for idx, name in ((2, "target frequency"), (5, "maximum combinational depth"), (7, "technology basis"), (8, "source")):
                cell = r[idx]
                if not cell or cell.startswith("<") or re.fullmatch(r"TBD(-\d+)?", cell):
                    errors.append("section 13.1: %s has an empty or placeholder %s cell (rule R-079)" % (r[0], name))
            if not re.search(r"\d", r[5]):
                errors.append("section 13.1: %s depth target holds no number (rule R-079)" % r[0])
    if not s132.strip():
        errors.append("section 13.2 (deep combinational paths and architecture decisions) is missing (rule R-080)")
    elif not NR_RE.search(s132):
        _head, rows = table_rows(s132)
        rows = [r for r in rows if r and re.fullmatch(r"DP-\d+", r[0])]
        if not rows:
            errors.append("section 13.2 lists no DP-NNN path (rule R-080)")
        for r in rows:
            if len(r) < 8:
                errors.append("section 13.2: %s needs 8 cells (rule R-080)" % r[0])
                continue
            for idx, name in ((3, "estimated depth"), (4, "target"), (5, "decision")):
                if not r[idx] or r[idx].startswith("<"):
                    errors.append("section 13.2: %s has an empty or placeholder %s cell (rule R-080)" % (r[0], name))


def check_csr_sections(text, base, errors):
    """R-031: when a CSR workbook sits beside the specification, 11.3 and 11.4 are filled."""
    if base is None or not any("csr" in p.name.lower() for p in Path(base).glob("*.xlsx")):
        return
    for n in ("11.1", "11.3", "11.4"):
        body = subsection(text, n)
        if not body.strip() or NR_RE.search(body):
            errors.append("section %s is empty or Not required although a CSR workbook exists (rule R-031)" % n)
    if "m_vlsit_tie" not in subsection(text, "11.3"):
        errors.append("section 11.3 does not state that the version fields ver_major / ver_minor are driven by tie cells "
                      "through m_vlsit_tie although a CSR workbook exists (rule R-067)")


def section_status(body):
    plain = strip_code(body)
    if NR_RE.search(plain):
        return "not-required"
    if re.search(r"\bN/A\b", plain) and len(plain.strip().splitlines()) <= 6:
        return "N/A"
    if re.search(r"<[A-Za-z][^<>\n]{0,80}>", plain.replace("<br>", "")):
        return "placeholder"
    if re.search(r"\bTBD\b", plain):
        return "TBD"
    return "filled"


def check_capabilities(text, section8, base, errors):
    body = subsection(text, "11.3")
    refs = re.findall(r"(?m)^\*\*Capability contract:\*\*\s*\[[^\]\n]+\]\(([^)\n]+\.json)\)\s*$", body)
    if len(refs) != 1:
        errors.append("section 11.3 must link one Capability contract JSON (R-093)")
        return
    if base is None:
        return
    try:
        path = Path(refs[0])
        if path.is_absolute():
            raise ValueError("use a relative JSON link")
        doc = json.loads((Path(base) / path).read_text(encoding="utf-8-sig"))
        params = dict(re.findall(r"(?m)^[ \t]*\|\s*`?(PARA_[A-Z0-9_]+)`?\s*\|[^|\n]*\|([^|\n]*)\|", section8))
        visible, _layout = contract(doc, params)
        for name, (default, _required, _codes, _bounds) in visible.items():
            value = params[name].strip().strip("`").replace("_", "")
            literal = re.fullmatch(r"(?:[0-9]+)?'([bBoOdDhH])([0-9a-fA-F]+)", value)
            if literal:
                number = int(literal[2], {"b": 2, "o": 8, "d": 10, "h": 16}[literal[1].lower()])
            elif re.fullmatch(r"[0-9]+|0[xX][0-9a-fA-F]+", value):
                number = uint(value, name)
            else:
                continue  # Review symbolic or prose defaults against the source specification.
            if number != default:
                raise ValueError(f"{name}: section 8 default {number} disagrees with capability default {default}")
        if doc["capabilities"]["mode"] == "none" and re.search(r"\]\([^)\n]+\.xlsx\)", subsection(text, "11.1"), re.I):
            raise ValueError("a spec with a CSR workbook cannot declare no software-visible capabilities")
    except (ValueError, TypeError, OSError, KeyError, AttributeError) as error:
        errors.append("section 11.3 capability contract: %s (R-093)" % error)


def findings_for(text, base=None, naming="default", existing=False):
    errors, lines = [], text.splitlines()
    secs = split_sections(text)
    want = template_titles()
    got = [(n, t) for n, t, _, _ in secs]
    if got != want:
        missing = [w for w in want if w not in got]
        errors.append("sections differ from the template: missing %s; found %d of %d" % (missing[:4], len(got), len(want)))
    for n, title, s, e in secs:
        body = "\n".join(lines[s + 1:e])
        plain = strip_code(body)
        status = section_status(body)
        if status == "placeholder":
            hit = re.search(r"<[A-Za-z][^<>\n]{0,80}>", plain.replace("<br>", ""))
            errors.append("section %d: template placeholder left: %s" % (n, hit.group(0)))
        for m in re.finditer(r"\bN/A\b(?!\s*[-:(]\s*\S)", plain):
            line = plain[max(0, m.start() - 40):m.end() + 40].replace("\n", " ")
            if "Mark inapplicable" not in line and "N/A with a reason" not in line:
                errors.append("section %d: 'N/A' without a reason near: ...%s..." % (n, line.strip()))
                break
        if "Not required" in plain and not NR_RE.search(plain):
            errors.append("section %d: 'Not required' line must read: %s" % (n, NR % ("YYYY-MM-DD", "reason")))
    sec = {n: "\n".join(lines[s:e]) for n, _, s, e in secs}
    s3, s19, s20 = sec.get(3, ""), sec.get(19, ""), sec.get(20, "")
    defined = {}
    for line in s3.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells and REQ_RE.fullmatch(cells[0]):
            if cells[0] in defined:
                errors.append("section 3: duplicate %s" % cells[0])
            defined[cells[0]] = cells
            if len(cells) < 5 or not cells[-1] or cells[-1].startswith("<"):
                errors.append("section 3: %s has no verification method" % cells[0])
            if not re.search(r"\b(shall|should|may)\b", cells[1] if len(cells) > 1 else "", re.I):
                errors.append("section 3: %s does not use shall/should/may" % cells[0])
    if 3 in sec and not defined and not NR_RE.search(s3):
        errors.append("section 3 defines no REQ-ID")
    in19 = set(REQ_RE.findall(s19))
    for req in defined:
        if req not in in19 and not NR_RE.search(s19):
            errors.append("%s is not traced in section 19" % req)
    used = set(REQ_RE.findall(strip_code(text)))
    for req in sorted(used - set(defined)):
        errors.append("%s is used but not defined in section 3" % req)
    check_signal_table(sec.get(6, ""), errors)
    check_remainder(text, errors)
    check_synthesis_snippets(text, errors)
    if naming == "default":
        check_port_names(sec.get(6, ""), errors)
    if not re.search(r"naming rule", sec.get(2, ""), re.I):
        errors.append("section 2 does not record the naming rule that the specification follows: the user's rule "
                      "or the default of vlsit-rtl-generator (rule R-026)")
    check_wave_plan(sec.get(10, ""), base, errors)
    check_fsm_diagram(sec.get(10, ""), base, errors)
    check_block_diagram(sec.get(5, ""), base, errors)
    check_diagram_format(text, base, errors)
    check_english(text, errors)
    check_empty_subsections(text, errors)
    check_template_text(text, errors)
    check_verification_ids(sec, errors)
    if 10 in sec:
        dv_top_checks(text, sec, set(defined), errors)
    check_csr_sections(text, base, errors)
    if 11 in sec or subsection(text, "11.3"):
        check_capabilities(text, sec.get(8, ""), base, errors)
    check_applications(text, errors)
    check_timing_targets(text, errors)
    errors.extend(vlsit_safety_link.findings(text, base))
    if base is not None and hierarchy_rows(text) is not None:
        modules, missing = module_spec_findings(text, base)
        errors.extend(missing)
        if modules:
            for module, link in modules[1]:
                path = Path(base) / link if link else None
                if path is not None and path.is_file():
                    module_errors = []
                    dv_module_checks(read(path), text, module_errors)
                    errors.extend("%s: %s" % (module, error) for error in module_errors)
    errors.extend(top_findings(text))
    tbd_secs = [n for n, _, s, e in secs if n != 20 and re.search(r"\bTBD\b", strip_code("\n".join(lines[s + 1:e])))]
    if tbd_secs and "TBD" not in s20:
        errors.append("TBD used in section(s) %s but section 20 records none" % tbd_secs)
    return errors


def hierarchy_rows(text):
    """Rows of the 14.2 hierarchy table as dicts with module, parent, source and spec; None without the columns."""
    head, rows = table_rows(subsection(text, "14.2"))
    if head is None:
        return None
    low = [h.lower() for h in head]
    col = lambda word: next((i for i, h in enumerate(low) if h.startswith(word)), None)
    ri = col("responsib")
    mi, pi, si, ki = col("module"), col("parent"), col("source"), col("module spec")
    if None in (mi, si, ki):
        return None
    out = []
    for r in rows:
        if len(r) <= max(mi, si, ki):
            continue
        out.append({"module": r[mi].strip("` "), "parent": r[pi] if pi is not None else "",
                    "source": r[si].strip("` ").lower(), "spec": r[ki],
                    "role": r[ri] if ri is not None and ri < len(r) else ""})
    return out


def top_module_name(ip_name):
    key = re.sub(r"[\s-]+", "_", ip_name.strip().lower())
    if key.startswith("m_"):
        key = key[2:]
    if re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", key):
        return "m_" + key
    return None


def spec_top_name(text):
    header = re.match(r"\A\ufeff?---[ \t]*\n([\s\S]*?)\n---[ \t]*(?:\n|$)", text)
    if header is None:
        return None
    names = re.findall(r"(?m)^ip_name:[ \t]*(.*)$", header.group(1))
    if len(names) != 1:
        return None
    value = names[0].strip()
    if value[:1] in ('"', "'") and value[-1:] == value[:1]:
        value = value[1:-1]
    return top_module_name(value)


def top_findings(text):
    """R-089: the IP top is named from ip_name and holds connections only."""
    rows = hierarchy_rows(text)
    if rows is None:
        return []
    errors = []
    tops = [r for r in rows if r["source"].split()[:1] == ["top"]]
    if not tops:
        errors.append("section 14.2: no module has the Source 'top' (rule R-089)")
    expected = spec_top_name(text)
    if tops and expected is None:
        errors.append("set ip_name in the document front matter to check the required top name m_<ip> (rule R-089)")
    for r in tops:
        if expected is not None and r["module"] != expected:
            errors.append("section 14.2: IP top '%s' must be named '%s' (rule R-089)" % (r["module"], expected))
        role = re.sub(r"\b(?:no|without) [^,;.]+", "", r["role"], flags=re.I)
        functional = re.search(r"\b(?:pure RTL|functional logic|combinational logic|sequential logic|"
                               r"counters?|FSMs?|state machines?|datapath|arithmetic|mux(?:es)?|decod(?:e|er|ing))\b",
                               role, re.I)
        if not re.match(r"[\s\x60*]*structural\b", role, re.I) or functional:
            errors.append("section 14.2: the top %s is not described as structural; it holds interface, parameters, interconnect "
                          "and instances only; pure RTL (functional logic) belongs in a child module (rule R-089)"
                          % r["module"])
    if tops and len(rows) == len(tops):
        errors.append("section 14.2: the top %s has no child module to hold the logic (rule R-089)" % tops[0]["module"])
    for name in re.findall(r'\{[^{}]*"block_type"\s*:\s*"function"[^{}]*', subsection(text, "5.2")):
        key = re.search(r'"key"\s*:\s*"([^"]*)"', name)
        errors.append("section 5.2: block %s is a function block, that is logic in the top; draw the child module that owns it "
                      "(rule R-089)" % (key.group(1) if key else "?"))
    return errors


def module_spec_findings(text, base):
    """R-081, R-082: every new or structural module of 14.2 links an existing module specification."""
    rows = hierarchy_rows(text)
    if rows is None:
        return None, ["section 14.2 has no Source and Module specification columns (rule R-081)"]
    errors, required = [], []
    for r in rows:
        src = r["source"].split()[0] if r["source"] else ""
        if src not in MODULE_SOURCES:
            errors.append("section 14.2: module %s has Source '%s'; use one of %s (rule R-081)"
                          % (r["module"], r["source"], ", ".join(MODULE_SOURCES)))
            continue
        if src in ("new", "structural"):
            link = re.search(r"\]\(([^)\s]+\.md)\)", r["spec"])
            required.append((r["module"], link.group(1) if link else None))
            if not link:
                errors.append("section 14.2: module %s has no link to its module specification (rule R-081)" % r["module"])
            elif base is not None and not (Path(base) / link.group(1)).is_file():
                errors.append("section 14.2: module specification %s of %s is missing (rule R-081)"
                              % (link.group(1), r["module"]))
        elif not r["spec"].strip() or re.fullmatch(r"<[^>]*>", r["spec"].strip()):
            errors.append("section 14.2: module %s (%s) needs a link to its document or N/A with a reason (rule R-081)"
                          % (r["module"], src))
    return (rows, required), errors


def action_modules(a):
    text = read(a.file)
    res, errors = module_spec_findings(text, Path(a.file).resolve().parent)
    if res is not None:
        rows, required = res
        print("modules in section 14.2: %d" % len(rows))
        print("module specifications and block diagrams required: %d" % len(required))
        for mod, link in required:
            print("  %-32s %s" % (mod, link or "(no link)"))
        others = [r for r in rows if r["module"] not in {m for m, _ in required}]
        if others:
            print("no module specification (top, reused or generated): %d" % len(others))
            for r in others:
                print("  %-32s %-10s %s" % (r["module"], r["source"], r["spec"]))
    for e in errors:
        print("ERROR: " + e)
    print("%s: %d error(s)" % ("PASS" if not errors else "FAIL", len(errors)))
    return 1 if errors else 0


def action_init_module(a):
    out = Path(a.out)
    if out.exists() and not a.force:
        print("ERROR: %s already exists; pass --force to overwrite it" % out)
        return 1
    text = read(MODULE_TEMPLATE).replace("<m_module>", a.module).replace("M<NN>", "M" + a.number)
    if a.top_spec:
        text = text.replace("../VLSIT_<DESIGN_FUNCTION>_HDS.md", a.top_spec)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("OK: wrote %s from the module template (%d sections)" % (out, len(module_titles())))
    return 0


def module_titles():
    return [(int(n), t.strip()) for n, t in re.findall(r"(?m)^## (\d+)\. (.+)$", read(MODULE_TEMPLATE))]


def dv_module_checks(text, top_text, errors):
    lines = text.splitlines()
    sections = {n: "\n".join(lines[start:end]) for n, _, start, end in split_sections(text)}
    if 3 not in sections:
        return
    functions = dv_rows(sections[3], "Function / scenario ID", re.compile(r"MFN-\d+"),
                        ("TOP operation and REQ", "inputs, configuration and prior state", "trigger",
                         "expected changes", "expected holds", "clock edge and latency"),
                        "module section 3", "R-090", errors)
    collisions = dv_rows(sections[3], "Module collision ID", re.compile(r"MCOL-\d+"),
                         ("events and applicability", "priority or combined action", "final values and timing",
                          "TOP collision and REQ"), "module section 3", "R-091", errors, optional=True)
    local = {}
    for sid, row in {**functions, **collisions}.items():
        link = row[1] if sid in functions else row[4]
        reqs, top_ids = set(REQ_RE.findall(link)), set(SCENARIO_RE.findall(link))
        prefix, rule = ("OP-", "R-090") if sid in functions else ("COL-", "R-091")
        if not reqs or not top_ids or any(not item.startswith(prefix) for item in top_ids):
            errors.append("%s: missing linked TOP scenario and REQ ID (rule %s)" % (sid, rule))
        local[sid] = (reqs, top_ids)

    top_trace = None
    if top_text is not None:
        lines = top_text.splitlines()
        top_sections = {n: "\n".join(lines[start:end]) for n, _, start, end in split_sections(top_text)}
        configs = {row[0].strip("` ") for head, rows in all_tables(top_sections.get(4, ""))
                   if head and head[0] == "Configuration ID" for row in rows if row}
        top_trace = list(dv_trace_rows(top_sections.get(19, ""), configs))

    covered = set()
    for head, rows in all_tables(strip_code(sections.get(12, ""))):
        if not head or head[0] != "Module function / collision ID":
            continue
        for row in rows:
            if len(row) != 6 or not all(dv_cell_filled(cell) for cell in row):
                errors.append("module section 12: incomplete verification row (rule R-092)")
                continue
            local_ids = set(MODULE_SCENARIO_RE.findall(row[0]))
            reqs = set(REQ_RE.findall(row[1]))
            proofs = set(VERIF_ID_RE.findall(row[2]))
            if not local_ids or not reqs or not proofs:
                errors.append("module section 12: verification row needs scenario, REQ and check IDs (rule R-092)")
                continue
            for sid in sorted(local_ids):
                if sid not in local or not reqs <= local[sid][0]:
                    errors.append("%s: module verification row has incorrect scenario or REQ (rule R-092)" % sid)
                    continue
                covered.add(sid)
                if top_trace is None:
                    continue
                cfgs = dv_configurations(row[4], configs)
                for req in sorted(reqs):
                    for proof in sorted(proofs):
                        traced = set().union(*(cfg for top_req, top_ids, cfg, checks in top_trace
                                               if top_req == req and top_ids.intersection(local[sid][1]) and proof in checks))
                        if not cfgs or not cfgs <= traced:
                            errors.append("%s: %s lacks matching TOP REQ/scenario/CFG trace (rule R-092)" % (sid, proof))
    for sid in sorted(local.keys() - covered):
        errors.append("%s: missing module verification trace in section 12 (rule R-092)" % sid)


def module_findings(text, base=None):
    errors = []
    got = [(int(n), t.strip()) for n, t in re.findall(r"(?m)^## (\d+)\. (.+)$", text)]
    if got != module_titles():
        errors.append("module sections differ from the template: expected %s (rule R-084)"
                      % ", ".join("%d. %s" % s for s in module_titles()))
    plain = strip_code(re.sub(r"(?s)^---.*?---", "", text)).replace("<br>", "")
    hit = re.search(r"<[A-Za-z][^<>\n]{0,80}>", plain)
    if hit:
        errors.append("template placeholder left: %s (rule R-084)" % hit.group(0))
    check_english(text, errors)
    head, rows = table_rows(subsection(text, "4.1"))
    kinds = [r[1].lower() for r in rows if len(r) > 1] if head else []
    nfunc = sum(1 for k in kinds if k.startswith("function"))
    if nfunc > 10:
        errors.append("section 4.1: %d function blocks; at most 10, group the logic further (rule R-083)" % nfunc)
    if not kinds:
        errors.append("section 4.1: no function block or child instance listed (rule R-083)")
    figs = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", subsection(text, "4.2"))
    if len(kinds) >= 2 and not figs:
        errors.append("section 4.2: a module with two or more blocks needs its block diagram (rule R-083)")
    for f in figs:
        if base is not None and not (Path(base) / f).is_file():
            errors.append("section 4.2: figure %s is missing (rule R-083)" % f)
        elif base is not None and not (Path(base) / f).with_suffix(".drawio").is_file():
            errors.append("section 4.2: draw.io source of %s is missing (rule R-057)" % f)
    check_diagram_format(text, base, errors)
    sec7 = text.split("## 7.", 1)[-1].split("\n## 8.", 1)[0]
    if not re.search(r"!\[", sec7) and not re.search(r"(?m)^None\b", sec7):
        errors.append("section 7: no FSM figure and no 'None: <reason>' line (rule R-084)")
    sec8 = text.split("## 8.", 1)[-1].split("\n## 9.", 1)[0]
    for f in re.findall(r"\(([^)\s]+\.svg)\)", sec8):
        if base is not None and not (Path(base) / f).is_file():
            errors.append("section 8: waveform figure %s is missing (rule R-084)" % f)
    top_text = None
    link = re.search(r'(?m)^top_specification:\s*"([^"\n]+)"\s*$', text.split("---", 2)[1]) if text.startswith("---") else None
    if base is not None:
        top = Path(base) / link[1] if link else None
        if top is not None and top.is_file():
            top_text = read(top)
        else:
            errors.append("module: missing linked TOP specification for verification trace (rule R-092)")
    dv_module_checks(text, top_text, errors)
    return errors


def action_check_module(a):
    text = read(a.file)
    errors = module_findings(text, Path(a.file).resolve().parent)
    for e in errors:
        print("ERROR: " + e)
    print("%s: %d error(s)" % ("PASS" if not errors else "FAIL", len(errors)))
    return 1 if errors else 0


def action_check(a):
    text = read(a.file)
    errors = findings_for(text, Path(a.file).resolve().parent, a.naming, a.existing_rtl)
    if a.json:
        print(json.dumps({"errors": errors}, indent=2))
    else:
        for e in errors:
            print("ERROR: " + e)
        if a.naming == "user":
            print("naming: the user's rule is checked by hand (R-026); the IP top name is still checked by R-089")
        print("%s: %d error(s), %d section(s)" % ("PASS" if not errors else "FAIL", len(errors), len(split_sections(text))))
    return 1 if errors else 0


def action_sections(a):
    text = read(a.file)
    lines = text.splitlines()
    for n, title, s, e in split_sections(text):
        print("%2d %-48s %s" % (n, title[:48], section_status("\n".join(lines[s + 1:e]))))
    return 0


def action_mark(a):
    text = read(a.file)
    lines = text.splitlines()
    target = a.section.strip()
    pat = re.compile((r"## %s\. " if "." not in target else r"### %s ") % re.escape(target))
    idx = next((i for i, l in enumerate(lines) if pat.match(l)), None)
    if idx is None:
        print("ERROR: section %s not found" % target)
        return 1
    level = 2 if "." not in target else 3
    end = len(lines)
    for j in range(idx + 1, len(lines)):
        m = re.match(r"(#{1,6}) ", lines[j])
        if m and len(m.group(1)) <= level:
            end = j
            break
    new = lines[:idx + 1] + ["", NR % (a.date or date.today().isoformat(), a.reason), ""] + lines[end:]
    Path(a.file).write_text("\n".join(new).rstrip("\n") + "\n", encoding="utf-8")
    print("OK: section %s marked Not required (%d lines replaced)" % (target, end - idx - 1))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("env")
    i = sub.add_parser("init")
    i.add_argument("name")
    i.add_argument("--out", required=True)
    i.add_argument("--id")
    i.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("file")
    c.add_argument("--json", action="store_true")
    c.add_argument("--existing-rtl", action="store_true", help="compatibility flag for existing specs; R-089 remains an error")
    c.add_argument("--naming", choices=("default", "user"), default="default",
                   help="default = check port names against the default naming rule of vlsit-rtl-generator; "
                        "user = the user supplied another rule, check it by hand")
    s = sub.add_parser("sections")
    s.add_argument("file")
    mo = sub.add_parser("modules")
    mo.add_argument("file")
    im = sub.add_parser("init-module")
    im.add_argument("module")
    im.add_argument("--out", required=True)
    im.add_argument("--number", default="01")
    im.add_argument("--top-spec")
    im.add_argument("--force", action="store_true")
    cm = sub.add_parser("check-module")
    cm.add_argument("file")
    m = sub.add_parser("mark-not-required")
    m.add_argument("file")
    m.add_argument("section")
    m.add_argument("--reason", required=True)
    m.add_argument("--date")
    a = parser.parse_args()
    return {"env": action_env, "init": action_init, "check": action_check, "sections": action_sections,
            "mark-not-required": action_mark, "modules": action_modules, "init-module": action_init_module,
            "check-module": action_check_module}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
