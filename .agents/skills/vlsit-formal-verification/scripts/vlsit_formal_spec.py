#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_formal_spec.py
# Function : extract the facts for a formal test plan from a Markdown design specification
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Read a Markdown design specification and list what a formal test plan needs (R-005, R-007, R-008).

Actions:
  extract    ports (name, direction, width, meaning), clocks, resets, parameters, requirement IDs,
             stated limitations and the standards the specification names, each with its line number
  standards  for each standard named in the specification, say whether a document of it is in the
             folders the user gave (R-008); never downloads anything

Heuristic and read-only: it finds candidates for the assistant to confirm with the user; a standard that
it misses is still a standard that the specification names. Exit codes: 0 success, 2 bad input.
Standard library only (Python 3.8 or later).
"""
import argparse
import json
import re
import sys
from pathlib import Path

STANDARDS = [
    (r"\bAMBA\s+(?:APB\d?|AXI\d?[- ]?(?:Lite|Stream)?|AHB\d?|ACE\d?|CHI)\b|\bAPB[345]?\b(?=.{0,40}(?:IHI|AMBA|protocol|specification))|\bAXI[345]?(?:-Lite|-Stream)?\b", "Arm AMBA (APB, AXI, AHB)"),
    (r"\bTile\s*Link(?:\s+(?:UL|UH|C))?\b|\bTL-U[LH]\b", "TileLink"),
    (r"\bPCI\s*Express\b|\bPCIe\b", "PCI Express"),
    (r"\bUSB\s*[0-9.]*\b", "USB"),
    (r"\bI2C\b|\bI²C\b", "I2C"),
    (r"\bSPI\b|\bQSPI\b", "SPI"),
    (r"\bUART\b", "UART"),
    (r"\bCAN(?:\s*FD)?\b", "CAN / CAN FD"),
    (r"\bEthernet\b|\bIEEE\s*802\.\d+[a-z]*\b", "Ethernet (IEEE 802)"),
    (r"\bDDR[2-5]?\b|\bLPDDR[2-5]?\b|\bJESD\d+\w*\b", "JEDEC memory (DDR, JESD)"),
    (r"\bMIPI\s+\w+\b", "MIPI"),
    (r"\bIEEE\s*(?:Std\s*)?\d{3,5}(?:\.\d+)?\b", "IEEE standard"),
    (r"\bISO(?:/IEC)?\s*\d{3,6}(?:-\d+)?\b", "ISO/IEC standard"),
    (r"\bRISC-V\b", "RISC-V"),
    (r"\bAES\b|\bSHA-?\d+\b|\bFIPS\s*\d+\b", "cryptographic standard (AES, SHA, FIPS)"),
]
CLAIM = re.compile(r"complian\w+|conform\w+|follow\w*|implement\w+|support\w+|based on|according to|as defined by|per ", re.I)
LIMIT = re.compile(r"\b(limitation|not supported|unsupported|out of scope|restriction|does not support|not implemented|"
                   r"excluded|reserved for future|only supports?|not required|N/A)\b", re.I)
REQ_ID = re.compile(r"\b(?:REQ|DEC|ASM|REF|OI|CFG)-[A-Z0-9]+-?\d*\b")
PARAM = re.compile(r"\b(?:PARA|LP)_[A-Z0-9_]+\b")


def table_rows(lines):
    """Yield (line_number, header, cells) for each Markdown table row."""
    header = None
    for number, line in enumerate(lines, 1):
        text = line.strip()
        if not text.startswith("|"):
            header = None
            continue
        cells = [c.strip().strip("`") for c in text.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        yield number, header, cells


def extract(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    ports = []
    for number, header, cells in table_rows(lines):
        if "port" not in header[0] and not any(h == "port" for h in header):
            continue
        try:
            row = dict(zip(header, cells))
            name = row.get("port") or cells[0]
            direction = row.get("direction", "")
            if not re.fullmatch(r"[A-Za-z_]\w*", name) or not direction:
                continue
            ports.append({"name": name, "direction": direction, "width": row.get("width", ""),
                          "meaning": row.get("meaning (function)") or row.get("meaning") or row.get("description") or "",
                          "domain": row.get("clock domain", ""), "signal_type": row.get("signal type", ""), "line": number})
        except IndexError:
            continue
    clocks = [p["name"] for p in ports if re.match(r"i_clk", p["name"]) or p["signal_type"].lower().startswith("clock")]
    resets = [p["name"] for p in ports if re.match(r"i_rst", p["name"]) or p["signal_type"].lower().startswith("reset")]
    requirements, limits, standards = {}, [], {}
    parameters = {}
    section = ""
    for number, line in enumerate(lines, 1):
        heading = re.match(r"^#{1,6}\s+(.*)", line)
        if heading:
            section = heading.group(1).strip()
        for ident in REQ_ID.findall(line):
            if ident.startswith("REQ-"):
                requirements.setdefault(ident, {"line": number, "section": section, "text": line.strip()[:160]})
        for name in PARAM.findall(line):
            parameters.setdefault(name, {"line": number, "section": section})
        if LIMIT.search(line) and not line.lstrip().startswith("|---"):
            limits.append({"line": number, "section": section, "text": line.strip()[:200]})
        for pattern, label in STANDARDS:
            match = re.search(pattern, line)
            if match:
                entry = standards.setdefault(label, {"mentions": [], "claim": False})
                entry["mentions"].append({"line": number, "section": section, "text": match.group(0)})
                if CLAIM.search(line):
                    entry["claim"] = True
    for entry in standards.values():
        entry["mentions"] = entry["mentions"][:6]
    return {"spec": str(path), "ports": ports, "clocks": clocks, "resets": resets, "parameters": parameters,
            "requirements": requirements, "limitations": limits[:60], "standards": standards}


def action_extract(args):
    path = Path(args.spec)
    if not path.is_file():
        print("ERROR specification not found: %s" % path)
        return 2
    data = extract(path)
    if args.json:
        Path(args.json).write_text(json.dumps(data, indent=1), encoding="utf-8")
        print("WROTE %s" % args.json)
    print("PORTS: %d (inputs %d, outputs %d)" % (len(data["ports"]),
          sum(1 for p in data["ports"] if p["direction"].lower().startswith("i")),
          sum(1 for p in data["ports"] if p["direction"].lower().startswith("o"))))
    print("CLOCKS: %s" % (", ".join(data["clocks"]) or "none found"))
    print("RESETS: %s" % (", ".join(data["resets"]) or "none found"))
    print("PARAMETERS: %s" % (", ".join(sorted(data["parameters"])) or "none found"))
    print("REQUIREMENTS: %d" % len(data["requirements"]))
    print("LIMITATION LINES: %d (confirm each with the user before excluding behavior, R-006)" % len(data["limitations"]))
    for label, entry in sorted(data["standards"].items()):
        where = ", ".join("line %d" % m["line"] for m in entry["mentions"][:3])
        print("STANDARD: %s (%s; %s)" % (label, "claim of compliance" if entry["claim"] else "mentioned", where))
    if not data["ports"]:
        print("note: no port table found; ask the user for the port list (R-004)")
    return 0


def action_standards(args):
    data = extract(Path(args.spec))
    folders = [Path(f) for f in args.docs]
    files = []
    for folder in folders:
        if folder.is_dir():
            files += [p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in (".pdf", ".md", ".txt", ".html", ".docx")]
    missing = 0
    for label, entry in sorted(data["standards"].items()):
        words = [w.lower() for w in re.findall(r"[A-Za-z0-9]+", label) if len(w) > 2 and w.lower() not in ("arm", "standard", "and")]
        hits = [f for f in files if any(w in f.name.lower() for w in words)]
        if hits:
            print("PROVIDED %s: %s" % (label, ", ".join(str(h) for h in hits[:3])))
        else:
            missing += 1
            print("MISSING  %s: ask the user for the document; if the user has none, propose a download with file, source, size and licence (R-008)" % label)
    if not data["standards"]:
        print("NONE named in the specification; ask the user whether the design follows a standard (R-007)")
    print("RESULT: %d standard(s), %d without a document" % (len(data["standards"]), missing))
    return 0 if not missing else 1


def main():
    parser = argparse.ArgumentParser(description="Extract formal test plan facts from a design specification.")
    sub = parser.add_subparsers(dest="action", required=True)
    ex = sub.add_parser("extract", help="list ports, clocks, resets, parameters, requirements, limitations, standards")
    ex.add_argument("spec")
    ex.add_argument("--json", help="also write the facts as JSON")
    st = sub.add_parser("standards", help="check which standard documents the user already provided")
    st.add_argument("spec")
    st.add_argument("--docs", nargs="*", default=[], help="folders with the standard documents")
    args = parser.parse_args()
    return {"extract": action_extract, "standards": action_standards}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
