#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_clock_reset_generate.py
# Function : Render the clock and reset information workbook (.xlsx) of an SoC from its JSON data file
# Author   : Nguyen Quan (VLSI Technology)
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Render the clock and reset information workbook from a JSON data file.

The layout (sheets, columns, purple theme) is fixed here; the content comes from the
data file described in reference/vlsit_data_schema.md. The clock relationship matrix
of each block is computed: same 'group' and an Fmax ratio -> 'SYNC n:m', 'alias' ->
'SAME', otherwise 'ASYNC'.

Writers:
  --writer auto      openpyxl when it is installed, otherwise the built-in writer
  --writer openpyxl  third-party package openpyxl (pip install openpyxl)
  --writer stdlib    built-in SpreadsheetML writer, standard library only

An existing output file is kept unless --force is given; with --force the old file is
first copied to <name>.bak_<timestamp>.xlsx.

Exit codes: 0 success, 1 error (message on the last line), 3 openpyxl requested but missing.

Examples:
  vlsit_clock_reset_generate.py soc_clock_reset.json --out SoC_Clock_Reset_Info.xlsx
  vlsit_clock_reset_generate.py soc_clock_reset.json --out x.xlsx --writer stdlib --force
"""
import argparse
import datetime
import json
import shutil
import sys
import zipfile
from fractions import Fraction
from pathlib import Path
from xml.sax.saxutils import escape

# ---------------------------------------------------------------- theme (purple)
THEME = {
    "title_font": "4B1A7A",
    "section_fill": "4B1A7A",
    "header_fill": "7E57C2",
    "key_fill": "EDE4F7",
    "border": "8E7CA8",
}
STATUS_FILL = {
    "Spec": "C6EFCE", "RTL": "A9D08E", "Decision": "BDD7EE", "Proposal": "FFF2CC", "TBD": "F8CBAD",
}
STATUS_TEXT = {
    "Spec": "Stated in an IP specification or SoC document",
    "RTL": "Read from RTL",
    "Decision": "Architecture decision already taken",
    "Proposal": "Recommendation of this workbook (needs review)",
    "TBD": "No source yet, to be decided",
}
REL_FILL = {"SAME": "D9C8EE", "SYNC": "E4D9F2", "ASYNC": "FCE4D6", "-": "D9D9D9"}

# style keys -> (font bold, font color, font size, fill, h-align, rotate, border)
STYLES = {
    "plain": (False, None, 11, None, None, 0, False),
    "title": (True, THEME["title_font"], 14, None, None, 0, False),
    "note": (False, None, 11, None, None, 0, False),
    "section": (True, "FFFFFF", 12, THEME["section_fill"], None, 0, False),
    "header": (True, "FFFFFF", 11, THEME["header_fill"], "center", 0, True),
    "header_rot": (True, "FFFFFF", 11, THEME["header_fill"], "center", 90, True),
    "body": (False, None, 11, None, None, 0, True),
    "center": (False, None, 11, None, "center", 0, True),
    "key": (True, None, 11, THEME["key_fill"], None, 0, True),
    "bold": (True, None, 11, None, None, 0, False),
}
for _k, _c in STATUS_FILL.items():
    STYLES["st_" + _k] = (False, None, 11, _c, "center", 0, True)
for _k, _c in REL_FILL.items():
    STYLES["rel_" + _k] = (False, None, 11, _c, "center", 0, True)

CLK_COLS = [("No.", 5), ("Clock", 24), ("Consumer IP : pin", 38), ("Type", 12), ("Source in CRM", 24),
            ("Fmax (MHz)", 10), ("Gating / DFS", 16), ("Description: function and why this Fmax", 72),
            ("Evidence", 42), ("Status", 10)]
RST_COLS = [("No.", 5), ("Reset", 24), ("Consumer IP : pin", 38), ("Polarity", 9), ("Assert / de-assert", 18),
            ("Sync to clock", 18), ("Reset sources (OR)", 32), ("Release order", 9), ("Description", 62),
            ("Evidence", 40), ("Status", 10)]
REL_COLS = [("No.", 5), ("Clock A", 24), ("Clock B", 38), ("Relation", 12), ("Crossing mechanism and constraint", 24)]
IF_COLS = [("No.", 5), ("Interface", 24), ("Peer IP / block", 26), ("Protocol, width", 18), ("Clock (this side)", 18),
           ("Clock (peer side)", 18), ("Crossing", 12), ("Required BW", 18), ("BW at Fmax", 18), ("Margin", 10),
           ("Description: traffic and why the clocks are sized this way", 70), ("Evidence", 34)]


# ---------------------------------------------------------------- sheet model
class Sheet:
    def __init__(self, title):
        self.title = title[:31]
        self.cells = {}          # (row, col) -> (value, style)
        self.merges = []         # (r1, c1, r2, c2)
        self.widths = {}         # col -> width
        self.heights = {}        # row -> height
        self.freeze = None       # (row, col) of the first unfrozen cell

    def put(self, r, c, v, style="body"):
        self.cells[(r, c)] = (v, style)

    def width(self, c, w):
        self.widths[c] = max(self.widths.get(c, 0), w)


def _txt(v):
    return "" if v is None else v


def section(sh, r, text, ncol):
    sh.merges.append((r, 1, r, ncol))
    sh.put(r, 1, text, "section")
    sh.heights[r] = 20
    return r + 1


def header(sh, r, cols, rot=False):
    for i, (name, w) in enumerate(cols, 1):
        sh.put(r, i, name, "header_rot" if rot else "header")
        sh.width(i, w)
    sh.heights[r] = 32
    return r + 1


def notes(sh, r, lines, ncol):
    for ln in lines:
        sh.merges.append((r, 1, r, ncol))
        sh.put(r, 1, ln, "note")
        sh.heights[r] = 15 * (1 + len(ln) // 170)
        r += 1
    return r


def row(sh, r, values, center=(), status_col=None):
    for i, v in enumerate(values, 1):
        st = "center" if i in center else "body"
        if status_col == i and v in STATUS_FILL:
            st = "st_" + v
        sh.put(r, i, _txt(v), st)
    return r + 1


def fmt_mhz(v):
    if v is None or v == "":
        return "TBD"
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return v


def relation(a, b):
    if a["name"] == b["name"]:
        return "-"
    if a.get("alias") == b["name"] or b.get("alias") == a["name"] or (a.get("alias") and a.get("alias") == b.get("alias")):
        return "SAME"
    ga, gb = a.get("group"), b.get("group")
    fa, fb = a.get("fmax"), b.get("fmax")
    if ga and ga == gb and isinstance(fa, (int, float)) and isinstance(fb, (int, float)) and fa > 0 and fb > 0:
        r = Fraction(fa / fb).limit_denominator(16)
        return "SYNC 1:1" if r == 1 else "SYNC %d:%d" % (r.numerator, r.denominator)
    return "ASYNC"


def block_sheet(blk):
    sh = Sheet(blk["sheet"])
    ncol = 12
    sh.put(1, 1, "%s - clock and reset requirements to %s" % (blk["name"], blk.get("crm", "its CRM")), "title")
    r = notes(sh, 2, blk.get("intro", []), ncol) + 1
    r = section(sh, r, "1. Clocks the CRM must generate (one row per CRM output; consumers list every IP clock pin it drives)", ncol)
    r = header(sh, r, CLK_COLS)
    sh.freeze = (r, 3)
    for i, c in enumerate(blk.get("clocks", []), 1):
        r = row(sh, r, [i, c["name"], c.get("consumers"), c.get("type"), c.get("source"), fmt_mhz(c.get("fmax")),
                        c.get("gating"), c.get("desc"), c.get("evidence"), c.get("status")],
                center=(1, 4, 6, 10), status_col=10)
    r += 1
    r = section(sh, r, "2. Resets the CRM must generate", ncol)
    r = header(sh, r, RST_COLS)
    for i, x in enumerate(blk.get("resets", []), 1):
        r = row(sh, r, [i, x["name"], x.get("consumers"), x.get("polarity", "Low"),
                        x.get("kind", "Async assert, sync de-assert"), x.get("sync_clock"), x.get("sources"),
                        x.get("order"), x.get("desc"), x.get("evidence"), x.get("status")],
                center=(1, 4, 8, 11), status_col=11)
    r += 1
    clocks = blk.get("clocks", [])
    r = section(sh, r, "3. Clock relationship inside the block (SYNC n:m = same source, ratio of Fmax, CTS-balanced; "
                       "SAME = same net; ASYNC = needs a synchronizer or an async FIFO)", ncol)
    sh.put(r, 1, "From \\ To", "bold")
    for j, c in enumerate(clocks):
        sh.put(r, 2 + j, c["name"], "header_rot")
        sh.width(2 + j, 10)
    sh.heights[r] = 150
    r += 1
    for a in clocks:
        sh.put(r, 1, a["name"], "key")
        for j, b in enumerate(clocks):
            rel = relation(a, b)
            kind = "-" if rel == "-" else rel.split()[0]
            sh.put(r, 2 + j, rel, "rel_" + kind)
        r += 1
    if blk.get("relations"):
        r += 1
        r = header(sh, r, REL_COLS)
        for i, x in enumerate(blk["relations"], 1):
            r = row(sh, r, [i, x.get("a"), x.get("b"), x.get("relation"), x.get("mechanism")], center=(1, 4))
    if blk.get("interfaces"):
        r += 1
        r = section(sh, r, "4. Interface performance with the IPs / blocks around it (high-performance block)", ncol)
        r = header(sh, r, IF_COLS)
        for i, x in enumerate(blk["interfaces"], 1):
            r = row(sh, r, [i, x.get("name"), x.get("peer"), x.get("protocol"), x.get("clk_this"), x.get("clk_peer"),
                            x.get("crossing"), x.get("required"), x.get("available"), x.get("margin"),
                            x.get("desc"), x.get("evidence")], center=(1, 7, 10))
    if blk.get("notes"):
        r += 1
        r = section(sh, r, "5. Notes and open items", ncol)
        notes(sh, r, blk["notes"], ncol)
    return sh


def table_sheet(title, heading, cols, rows, intro=(), status_col=None, center=()):
    sh = Sheet(title)
    sh.put(1, 1, heading, "title")
    r = notes(sh, 2, list(intro), len(cols)) + 1
    r = header(sh, r, cols)
    sh.freeze = (r, 3)
    for x in rows:
        r = row(sh, r, list(x), center=center, status_col=status_col)
    return sh


def build_model(d):
    soc = d.get("soc", "SoC")
    sheets = []
    rd = Sheet("README")
    rd.put(1, 1, "%s - Clock and reset information per physical block" % soc, "title")
    meta = [("Author", d.get("author", "")), ("Date", d.get("date", "")), ("Status", d.get("status", "Proposal for review")),
            ("Data file", d.get("_data_file", ""))]
    r = 2
    for k, v in meta:
        rd.put(r, 1, k, "key")
        rd.put(r, 2, v, "body")
        r += 1
    r += 1
    r = notes(rd, r, d.get("readme", []) + [
        "Block sheet sections: 1 Clocks (Fmax only); 2 Resets; 3 Clock relationship matrix and crossing notes; "
        "4 Interface performance (high-performance blocks); 5 Notes.",
        "Relationship: SYNC n:m = same source group, ratio of Fmax; SAME = same net; ASYNC = different source. "
        "Clocks of different physical blocks are treated as asynchronous.",
        "Status colours:"], 6)
    for k, c in STATUS_FILL.items():
        rd.put(r, 1, k, "st_" + k)
        rd.put(r, 2, STATUS_TEXT[k], "body")
        r += 1
    if d.get("glossary"):
        r += 1
        r = section(rd, r, "Glossary", 3)
        r = header(rd, r, [("Term", 14), ("Full term", 60), ("Meaning in this workbook", 70)])
        for g in d["glossary"]:
            r = row(rd, r, g)
    rd.width(1, 14)
    rd.width(2, 60)
    sheets.append(rd)

    summ = []
    for b in d.get("blocks", []):
        for c in b.get("clocks", []):
            summ.append((b["sheet"], c["name"], c.get("type"), c.get("source"), fmt_mhz(c.get("fmax")), c.get("group"),
                         c.get("status")))
    nrst = sum(len(b.get("resets", [])) for b in d.get("blocks", []))
    sheets.append(table_sheet("Summary", "All clocks per block (from the block sheets)",
                              [("Block", 10), ("Clock", 30), ("Type", 16), ("Source", 34), ("Fmax (MHz)", 10),
                               ("Source group", 14), ("Status", 10)], summ,
                              intro=["Clocks of one source group inside one block are synchronous; across blocks every clock is asynchronous.",
                                     "Total: %d clocks, %d resets, %d PLLs." % (len(summ), nrst, len(d.get("plls", [])))],
                              status_col=7, center=(5, 6, 7)))
    pr = []
    for p in d.get("plls", []):
        outs = "; ".join("%s = %s MHz (ODIV %s%s)" % (o.get("name"), fmt_mhz(o.get("mhz")), o.get("odiv", "-"),
                                                        ", CRM /%s" % o["crm_div"] if o.get("crm_div") else "")
                         for o in p.get("outputs", []))
        rng = p.get("vco_range")
        ref = p.get("ref_mhz")
        if p.get("ref_div", 1) != 1:
            ref = "%s / %s" % (ref, p["ref_div"])
        pr.append((p.get("name"), p.get("block"), ref, p.get("vco_mhz"),
                   "%s-%s" % tuple(rng) if rng else "", outs, p.get("purpose"), p.get("reason"), p.get("status")))
    sheets.append(table_sheet("PLL_Plan", "PLL plan", [("PLL", 12), ("Block / CRM", 20), ("Ref / ref_div (MHz)", 11), ("VCO (MHz)", 10),
                                                       ("VCO range", 11), ("Outputs", 46), ("Purpose", 46), ("Reason / evidence", 60),
                                                       ("Status", 10)],
                              pr, intro=d.get("pll_intro", []), status_col=9, center=(3, 4, 5, 9)))
    for b in d.get("blocks", []):
        sheets.append(block_sheet(b))
    sheets.append(table_sheet("Reset_Sequence", "Chip-level reset release order",
                              [("Step", 6), ("Block", 12), ("Action", 90), ("Resets released", 30),
                               ("Handshake to next step", 26), ("Evidence", 34), ("Status", 10)],
                              [(x.get("step"), x.get("block"), x.get("action"), x.get("resets"), x.get("handshake"),
                                x.get("evidence"), x.get("status")) for x in d.get("reset_sequence", [])],
                              status_col=7, center=(1,)))
    sheets.append(table_sheet("Open_Issues", "Conflicts and open items found while collecting clocks and resets",
                              [("ID", 7), ("Topic", 26), ("Finding", 70), ("Proposal / action", 50), ("Blocks", 16),
                               ("Confirmed (OK / Change / Drop)", 16), ("By / date", 16)],
                              [(x.get("id"), x.get("topic"), x.get("finding"), x.get("proposal"), x.get("blocks"),
                                x.get("confirmed", ""), x.get("by", "")) for x in d.get("open_issues", [])]))
    sheets.append(table_sheet("Sources", "Sources (short key used in the Evidence columns)",
                              [("Key", 10), ("Document / RTL", 80), ("What was taken", 80)],
                              [tuple(s) for s in d.get("sources", [])]))
    return sheets


# ---------------------------------------------------------------- writer: openpyxl
def write_openpyxl(sheets, out):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils import get_column_letter
    side = Side(style="thin", color=THEME["border"])
    border = Border(left=side, right=side, top=side, bottom=side)
    cache = {}

    def style(cell, key):
        bold, color, size, fill, halign, rot, brd = STYLES[key]
        if key not in cache:
            cache[key] = (Font(bold=bold, color=color, size=size),
                          PatternFill("solid", fgColor=fill) if fill else None,
                          Alignment(wrap_text=True, vertical="bottom" if rot else "top", horizontal=halign, text_rotation=rot))
        f, p, a = cache[key]
        cell.font, cell.alignment = f, a
        if p:
            cell.fill = p
        if brd:
            cell.border = border

    wb = Workbook()
    wb.remove(wb.active)
    for s in sheets:
        ws = wb.create_sheet(s.title)
        for (r, c), (v, st) in s.cells.items():
            cell = ws.cell(r, c, v)
            if isinstance(v, str) and v.startswith("="):
                cell.data_type = "s"  # the model holds data only: text such as "=channel" is not a formula
            style(cell, st)
        for m in s.merges:
            ws.merge_cells(start_row=m[0], start_column=m[1], end_row=m[2], end_column=m[3])
        for c, w in s.widths.items():
            ws.column_dimensions[get_column_letter(c)].width = w
        for r, h in s.heights.items():
            ws.row_dimensions[r].height = h
        if s.freeze:
            ws.freeze_panes = ws.cell(*s.freeze)
        ws.sheet_view.zoomScale = 85
    wb.save(out)


# ---------------------------------------------------------------- writer: standard library
def _col(c):
    s = ""
    while c:
        c, rem = divmod(c - 1, 26)
        s = chr(65 + rem) + s
    return s


def _styles_xml(keys):
    fonts, fills, xfs = [], ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>'], []
    for k in keys:
        bold, color, size, fill, halign, rot, brd = STYLES[k]
        fonts.append('<font>%s<sz val="%d"/>%s<name val="Calibri"/></font>'
                     % ("<b/>" if bold else "", size, '<color rgb="FF%s"/>' % color if color else ""))
        fill_id = 0
        if fill:
            fills.append('<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/><bgColor indexed="64"/></patternFill></fill>' % fill)
            fill_id = len(fills) - 1
        align = '<alignment wrapText="1" vertical="%s"%s%s/>' % ("bottom" if rot else "top",
                                                                ' horizontal="%s"' % halign if halign else "",
                                                                ' textRotation="%d"' % rot if rot else "")
        xfs.append('<xf numFmtId="0" fontId="%d" fillId="%d" borderId="%d" xfId="0" applyFont="1" applyFill="1" '
                   'applyBorder="1" applyAlignment="1">%s</xf>' % (len(fonts) - 1, fill_id, 1 if brd else 0, align))
    b = THEME["border"]
    borders = ('<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border>'
               '<border>%s<diagonal/></border></borders>'
               % "".join('<%s style="thin"><color rgb="FF%s"/></%s>' % (e, b, e) for e in ("left", "right", "top", "bottom")))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="%d">%s</fonts><fills count="%d">%s</fills>%s'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="%d">%s</cellXfs>'
            '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>'
            % (len(fonts), "".join(fonts), len(fills), "".join(fills), borders, len(xfs), "".join(xfs)))


def _sheet_xml(s, sidx):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
           '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
           'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">']
    out.append('<sheetViews><sheetView workbookViewId="0" zoomScale="85">')
    if s.freeze:
        fr, fc = s.freeze
        out.append('<pane xSplit="%d" ySplit="%d" topLeftCell="%s%d" activePane="bottomRight" state="frozen"/>'
                   % (fc - 1, fr - 1, _col(fc), fr))
    out.append('</sheetView></sheetViews>')
    if s.widths:
        out.append("<cols>" + "".join('<col min="%d" max="%d" width="%s" customWidth="1"/>' % (c, c, w)
                                      for c, w in sorted(s.widths.items())) + "</cols>")
    out.append("<sheetData>")
    rows = sorted({r for r, _ in s.cells} | set(s.heights))
    for r in rows:
        ht = ' ht="%s" customHeight="1"' % s.heights[r] if r in s.heights else ""
        out.append('<row r="%d"%s>' % (r, ht))
        for c in sorted(c for rr, c in s.cells if rr == r):
            v, st = s.cells[(r, c)]
            ref = "%s%d" % (_col(c), r)
            si = sidx[st]
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                out.append('<c r="%s" s="%d"><v>%s</v></c>' % (ref, si, v))
            else:
                t = escape(str(v))
                out.append('<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, si, t))
        out.append("</row>")
    out.append("</sheetData>")
    if s.merges:
        out.append('<mergeCells count="%d">%s</mergeCells>' % (len(s.merges), "".join(
            '<mergeCell ref="%s%d:%s%d"/>' % (_col(c1), r1, _col(c2), r2) for r1, c1, r2, c2 in s.merges)))
    out.append("</worksheet>")
    return "".join(out)


def write_stdlib(sheets, out):
    keys = list(STYLES)
    sidx = {k: i for i, k in enumerate(keys)}
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        ov = "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-'
                     'officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1) for i in range(len(sheets)))
        z.writestr("[Content_Types].xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
                   + ov + "</Types>")
        z.writestr("_rels/.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
                   "</Relationships>")
        z.writestr("xl/workbook.xml",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(s.title), i + 1, i + 1)
                             for i, s in enumerate(sheets)) + "</sheets></workbook>")
        z.writestr("xl/_rels/workbook.xml.rels",
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + "".join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                             'relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, i + 1)
                             for i in range(len(sheets)))
                   + '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
                     'styles" Target="styles.xml"/>' % (len(sheets) + 1) + "</Relationships>")
        z.writestr("xl/styles.xml", _styles_xml(keys))
        for i, s in enumerate(sheets):
            z.writestr("xl/worksheets/sheet%d.xml" % (i + 1), _sheet_xml(s, sidx))


# ---------------------------------------------------------------- main
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data", help="JSON data file (reference/vlsit_data_schema.md)")
    ap.add_argument("--out", required=True, help="output .xlsx")
    ap.add_argument("--writer", choices=("auto", "openpyxl", "stdlib"), default="auto")
    ap.add_argument("--force", action="store_true", help="overwrite an existing output after making a backup")
    a = ap.parse_args(argv)
    src, out = Path(a.data), Path(a.out)
    if not src.is_file():
        print("ERROR: data file not found: %s" % src)
        return 1
    try:
        d = json.loads(src.read_text(encoding="utf-8"))
    except ValueError as e:
        print("ERROR: invalid JSON in %s: %s" % (src, e))
        return 1
    d["_data_file"] = src.name
    writer = a.writer
    if writer in ("auto", "openpyxl"):
        try:
            import openpyxl  # noqa: F401
            writer = "openpyxl"
        except ImportError:
            if a.writer == "openpyxl":
                print("MISSING: openpyxl is not installed (pip install openpyxl), or use --writer stdlib")
                return 3
            writer = "stdlib"
    backup = None
    if out.exists():
        if not a.force:
            print("ERROR: %s exists; pass --force to overwrite (a backup is made first)" % out)
            return 1
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = out.with_name("%s.bak_%s%s" % (out.stem, stamp, out.suffix))
        shutil.copy2(out, backup)
    sheets = build_model(d)
    try:
        (write_openpyxl if writer == "openpyxl" else write_stdlib)(sheets, out)
    except PermissionError:
        print("ERROR: cannot write %s (is it open in Excel?)" % out)
        return 1
    nclk = sum(len(b.get("clocks", [])) for b in d.get("blocks", []))
    print("WROTE %s (writer %s, %d sheets, %d clocks)%s" % (out, writer, len(sheets), nclk,
                                                          ", backup %s" % backup.name if backup else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
