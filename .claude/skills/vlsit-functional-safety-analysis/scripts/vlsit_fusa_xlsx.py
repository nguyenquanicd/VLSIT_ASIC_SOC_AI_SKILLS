#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_xlsx.py
# Function : Write the FMEDA workbook with live formulas and cached values, standard library only
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""FMEDA workbook writer. Every result cell is a formula, so a changed FIT value,
coverage or configuration switch recalculates the verdicts in the spreadsheet."""
import zipfile
from xml.sax.saxutils import escape

import vlsit_fusa_model as m
import vlsit_fusa_report as report

STYLES = {  # bold, size, fill, border, wrap, number format id
    "plain": (0, 10, None, 0, 1, 0), "title": (1, 14, None, 0, 0, 0), "head": (1, 10, "E4DFEC", 1, 1, 0),
    "group": (1, 10, "CDBFE3", 1, 0, 0), "cell": (0, 10, None, 1, 1, 0), "key": (1, 10, "F3EFF9", 1, 1, 0),
    "num": (0, 10, None, 1, 0, 164), "pct": (0, 10, None, 1, 0, 10), "int": (0, 10, None, 1, 0, 3),
    "input": (0, 10, "FFF8DC", 1, 0, 0), "inpct": (0, 10, "FFF8DC", 1, 0, 10),
}
KEYS = list(STYLES)


def col(c):
    s = ""
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s


class F(object):
    """A formula with its cached value."""
    def __init__(self, text, value):
        self.text, self.value = text, value


class Sheet(object):
    def __init__(self, name, widths, freeze=None):
        self.name, self.widths, self.freeze = name, widths, freeze
        self.cells, self.verdicts, self.r = {}, [], 1

    def put(self, r, c, v, st="cell"):
        self.cells[(r, c)] = (v, st)

    def row(self, vals, st="cell"):
        for i, v in enumerate(vals):
            s = st[i] if isinstance(st, (list, tuple)) else st
            self.put(self.r, i + 1, v, s)
        self.r += 1
        return self.r - 1

    def xml(self):
        p = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?><worksheet xmlns='
             '"http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
        if self.freeze:
            r, c = self.freeze
            a = (' xSplit="%d"' % c if c else "") + (' ySplit="%d"' % r if r else "")
            pane = "bottomRight" if r and c else ("bottomLeft" if r else "topRight")
            p.append('<sheetViews><sheetView workbookViewId="0"><pane%s topLeftCell="%s%d" activePane="%s" '
                     'state="frozen"/></sheetView></sheetViews>' % (a, col(c + 1), r + 1, pane))
        p.append("<cols>%s</cols><sheetData>" % "".join(
            '<col min="%d" max="%d" width="%s" customWidth="1"/>' % (i + 1, i + 1, w)
            for i, w in enumerate(self.widths)))
        rows = {}
        for (r, c), v in self.cells.items():
            rows.setdefault(r, []).append((c, v))
        for r in sorted(rows):
            p.append('<row r="%d">' % r)
            for c, (v, st) in sorted(rows[r], key=lambda x: x[0]):
                p.append(cell_xml("%s%d" % (col(c), r), v, KEYS.index(st) + 1))
            p.append("</row>")
        p.append("</sheetData>")
        for i, ref in enumerate(self.verdicts):
            first = ref.split(":")[0]
            for j, word in enumerate(("PASS", "FAIL")):
                p.append('<conditionalFormatting sqref="%s"><cfRule type="expression" dxfId="%d" priority="%d">'
                         '<formula>LEFT(%s,4)="%s"</formula></cfRule></conditionalFormatting>'
                         % (ref, j, 2 * i + j + 1, first, word))
        p.append("</worksheet>")
        return "".join(p)


def cell_xml(ref, v, s):
    if v is None or v == "":
        return '<c r="%s" s="%d"/>' % (ref, s)
    if isinstance(v, F):
        if isinstance(v.value, str):
            return '<c r="%s" s="%d" t="str"><f>%s</f><v>%s</v></c>' % (ref, s, escape(v.text), escape(v.value))
        return '<c r="%s" s="%d"><f>%s</f><v>%r</v></c>' % (ref, s, escape(v.text), float(v.value))
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return '<c r="%s" s="%d"><v>%r</v></c>' % (ref, s, v)
    return '<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, s, escape(str(v)))


def styles_xml():
    fonts, fills, xfs = ['<font><sz val="10"/><name val="Arial"/></font>'], [
        '<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>'], [
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>']
    side = "".join('<%s style="thin"><color rgb="FF999999"/></%s>' % (s, s) for s in ("left", "right", "top", "bottom"))
    for k in KEYS:
        b, size, fill, border, wrap, fmt = STYLES[k]
        fonts.append('<font>%s<sz val="%d"/><name val="Arial"/></font>' % ("<b/>" if b else "", size))
        fid = 0
        if fill:
            fills.append('<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/></patternFill></fill>' % fill)
            fid = len(fills) - 1
        xfs.append('<xf numFmtId="%d" fontId="%d" fillId="%d" borderId="%d" xfId="0" applyNumberFormat="1" '
                   'applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1"><alignment vertical="top"%s/></xf>'
                   % (fmt, len(fonts) - 1, fid, border, ' wrapText="1"' if wrap else ""))
    dxf = "".join('<dxf><font><b/><color rgb="FF%s"/></font><fill><patternFill><bgColor rgb="FF%s"/></patternFill>'
                  '</fill></dxf>' % x for x in (("006100", "C6EFCE"), ("9C0006", "FFC7CE")))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><styleSheet xmlns='
            '"http://schemas.openxmlformats.org/spreadsheetml/2006/main"><numFmts count="1"><numFmt numFmtId="164" '
            'formatCode="0.00000"/></numFmts><fonts count="%d">%s</fonts><fills count="%d">%s</fills>'
            '<borders count="2"><border><left/><right/><top/><bottom/><diagonal/></border><border>%s<diagonal/>'
            '</border></borders><cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
            '</cellStyleXfs><cellXfs count="%d">%s</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" '
            'builtinId="0"/></cellStyles><dxfs count="2">%s</dxfs></styleSheet>'
            % (len(fonts), "".join(fonts), len(fills), "".join(fills), side, len(xfs), "".join(xfs), dxf))


def save(sheets, out):
    ns = "http://schemas.openxmlformats.org/"
    rel = ns + "officeDocument/2006/relationships/"
    top = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    ct = "application/vnd.openxmlformats-officedocument.spreadsheetml."
    with zipfile.ZipFile(str(out), "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", top + '<Types xmlns="%spackage/2006/content-types"><Default Extension='
                   '"rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default '
                   'Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType='
                   '"%ssheet.main+xml"/><Override PartName="/xl/styles.xml" ContentType="%sstyles+xml"/>%s</Types>'
                   % (ns, ct, ct, "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType='
                                          '"%sworksheet+xml"/>' % (i + 1, ct) for i in range(len(sheets)))))
        z.writestr("_rels/.rels", top + '<Relationships xmlns="%spackage/2006/relationships"><Relationship Id="rId1" '
                   'Type="%sofficeDocument" Target="xl/workbook.xml"/></Relationships>' % (ns, rel))
        z.writestr("xl/workbook.xml", top + '<workbook xmlns="%sspreadsheetml/2006/main" xmlns:r="%s"><sheets>%s'
                   '</sheets><calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>'
                   % (ns, rel[:-1], "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (s.name, i + 1, i + 1)
                                            for i, s in enumerate(sheets))))
        z.writestr("xl/_rels/workbook.xml.rels", top + '<Relationships xmlns="%spackage/2006/relationships">%s'
                   '<Relationship Id="rId%d" Type="%sstyles" Target="styles.xml"/></Relationships>'
                   % (ns, "".join('<Relationship Id="rId%d" Type="%sworksheet" Target="worksheets/sheet%d.xml"/>'
                                  % (i + 1, rel, i + 1) for i in range(len(sheets))), len(sheets) + 1, rel))
        z.writestr("xl/styles.xml", styles_xml())
        for i, s in enumerate(sheets):
            z.writestr("xl/worksheets/sheet%d.xml" % (i + 1), s.xml())


def build(model):
    cfgs = sorted(model["configs"], key=lambda c: c["id"] != model["meta"]["selected_config"])
    res = {c["id"]: m.compute_config(model, c) for c in cfgs}
    meta, target = model["meta"], m.TARGETS[model["meta"]["asil"]]

    # Assumptions: the numeric inputs live here and every other sheet refers to them.
    a = Sheet("Assumptions", [34, 18, 16, 80])
    a.row(["Assumptions and numeric inputs"], "title")
    a.row(["Yellow cells are inputs; change them and the workbook recalculates."], "plain")
    a.row(["Input", "Value", "Confidence", "Source"], "head")
    ref = {}
    for k in m.FIT_KEYS + ((m.SET_KEY,) if m.SET_KEY in model["fit_basis"] else ()):
        e = model["fit_basis"][k]
        ref[k] = "Assumptions!$B$%d" % a.row([k + " (FIT)", e["value"], e["confidence"], e["source"]],
                                             ["key", "input", "cell", "cell"])
    b = model["budget"]
    for k, unit in (("pmhf_share", "fraction of the item PMHF target given to this IP"),
                    ("lifetime_h", "operating hours used in the dual-point term"),
                    ("area_overhead_limit", "allowed area overhead of the safety mechanisms"),
                    ("gates_per_mem_bit", "gate equivalents per memory bit, for the area figure")):
        ref[k] = "Assumptions!$B$%d" % a.row([k, b.get(k, 0), "", b.get(k + "_source", unit)],
                                             ["key", "input", "cell", "cell"])
    if target:
        for k, v in zip(("spfm_target", "lfm_target", "pmhf_target_fit"), target):
            ref[k] = "Assumptions!$B$%d" % a.row([k, v, "standard", "ISO 26262-5:2018 target for ASIL %s" % meta["asil"]],
                                                 ["key", "input", "cell", "cell"])
    a.r += 1
    a.row(["ID", "Topic", "Status", "Assumption"], "head")
    for x in model["assumptions"]:
        a.row([x["id"], x.get("topic", ""), x.get("status", "open"), x["text"]])

    # Block_FIT
    bf = Sheet("Block_FIT", [16, 34, 12, 12, 12, 14, 16, 16, 40], (2, 2))
    bf.row(["Block failure rates (FIT)"], "title")
    bf.row(["Block", "Name", "Gates", "Flops", "Memory bits", "Implements SM", "Permanent FIT", "Transient FIT",
            "Size basis"], "head")
    brow = {}
    for x in m.leaves(model):
        if not x.get("safety_related", True):
            bf.row([x["id"], x["name"], x.get("gates", 0), x.get("flops", 0), x.get("mem_bits", 0), "", 0, 0,
                    "Not safety related: " + x["not_related_reason"]],
                   ["key", "cell", "int", "int", "int", "cell", "num", "num", "cell"])
            continue
        r, f = bf.r, m.block_fit(model, x)
        comb = "+C%d/1000000*%s" % (r, ref[m.SET_KEY]) if m.SET_KEY in ref else ''
        brow[x["id"]] = r
        bf.row([x["id"], x["name"], x.get("gates", 0), x.get("flops", 0), x.get("mem_bits", 0), x.get("sm") or "",
                F("C%d/1000000*%s+E%d/1048576*%s" % (r, ref[m.FIT_KEYS[0]], r, ref[m.FIT_KEYS[1]]), f["permanent"]),
                F("D%d/1000000*%s+E%d/1048576*%s" % (r, ref[m.FIT_KEYS[2]], r, ref[m.FIT_KEYS[3]]) + comb, f["transient"]),
                "%s (%s)" % (x.get("size_basis", "estimate from the specification"), x.get("size_confidence", "assumed"))],
               ["key", "cell", "input", "input", "input", "cell", "num", "num", "cell"])

    # SM_Catalog with the configuration matrix
    sc = Sheet("SM_Catalog", [10, 30, 18, 46, 10, 10, 10, 10, 10, 36, 12] + [14] * len(cfgs) + [14], (2, 2))
    sc.row(["Safety mechanisms and configuration matrix (1 = present)"], "title")
    sc.row(["SM", "Name", "Type", "Principle", "DC_RF", "DC_latent", "FDTI ms", "FRTI ms", "FTTI ms", "Coverage basis",
            "Confidence"] + [c["id"] for c in cfgs] + ["DC_RF transient"], "head")
    srow = {}
    for s in model["mechanisms"]:
        lim = m.sm_ftti(model, s["id"])
        srow[s["id"]] = sc.row(
            [s["id"], s["name"] + (" (at integration, %s)" % s["aou"] if s.get("location") == "integration" else ""), s["type"],
             s["principle"], s.get("dc_rf", 0), s.get("dc_latent", 0), s["fdti_ms"],
             s["frti_ms"], lim if lim is not None else "n/a", s["dc_basis"], s["confidence"]]
            + [1 if s["id"] in c["mechanisms"] else 0 for c in cfgs] + [m.entry_dc(s, {}, "rf", "transient")],
            ["key", "cell", "cell", "cell", "inpct", "inpct", "input", "input", "cell", "cell", "cell"] + ["input"] * len(cfgs)
            + ["inpct"])
    tcol = col(12 + len(cfgs))
    ccol = {c["id"]: col(12 + i) for i, c in enumerate(cfgs)}

    def act(cid, sid):
        return "SM_Catalog!$%s$%d" % (ccol[cid], srow[sid])

    # Error injection for software tests in silicon
    ei = Sheet("Error_Injection", [10, 28, 16, 12, 36, 36, 36, 30, 36, 36], (2, 2))
    ei.row(["Error injection for software tests in silicon"], "title")
    ei.row(["SM", "Name", "State", "Scope", "Software control", "Injected error", "Expected reaction", "Return to normal",
            "Guard against unintended use", "Hardware, evidence or reason"], "head")
    for s in model["mechanisms"]:
        x = s.get("injection", {})
        if s.get("location") == "integration":
            ei.row([s["id"], s["name"], "by the integrator", "", "", "", s["alarm"], "", "", s["aou"]])
        else:
            ei.row([s["id"], s["name"], x["status"].replace("_", " ")] + [x.get(k, "") for k in (
                "scope", "control", "stimulus", "expected", "restore", "guard")]
                + [x.get("reason") or ", ".join(x.get("evidence", [])) or x.get("hardware", "")])

    # FMEDA sheets
    fsheets, tot, gcol = [], {}, {}
    gids = [g["id"] for g in model["safety_goals"]]
    owns = {g: {q["block"] for q in model["fmeda"] if g in q["goals"]} for g in gids}
    base = ["ID", "Block", "Sub-part", "Failure mode", "Local effect", "Effect on safety goal", "Goals", "Violation",
            "Block FIT", "Share", "Lambda FIT", "F_safe", "F_safe basis", "SM against single-point", "SM against latent"]
    for t in m.FAULT_TYPES:
        perm = t == "permanent"
        cols = ["Lambda", "DC_RF", "Lambda SPF/RF"] + (["DC_L", "Lambda MPF,L"] if perm else []) + ["Lambda not safe"]
        n = len(cols)
        sh = Sheet("FMEDA_" + t.capitalize(), [9, 14, 18, 28, 28, 30, 9, 10, 11, 9, 11, 9, 26, 18, 18]
                   + [12] * (n * len(cfgs)) + [9] * (3 * len(gids)), (3, 4))
        sh.row(["FMEDA - %s faults (FIT)" % t], "title")
        for i, c in enumerate(cfgs):
            for j in range(n):
                sh.put(2, 16 + i * n + j, "%s %s" % (c["id"], c["name"]) if j == 0 else "", "group")
        g0 = 16 + n * len(cfgs)
        for i, g in enumerate(gids):
            for j in range(3):
                sh.put(2, g0 + 3 * i + j, g if j == 0 else "", "group")
        sh.r = 3
        sh.row(base + cols * len(cfgs) + ["Counts", "Not safe", "Single"] * len(gids), "head")
        rows = [r for r in model["fmeda"] if r["type"] == t]
        for q in rows:
            r = sh.r
            bcol = "G" if perm else "H"
            fit = m.block_fit(model, m.index(model, "blocks")[q["block"]])[t]
            vals = [q["id"], q["block"], q.get("subpart", ""), q["mode"], q["local_effect"], q["goal_effect"],
                    ", ".join(q["goals"]), q["violation"], F("Block_FIT!$%s$%d" % (bcol, brow[q["block"]]), fit),
                    q["share"], F("I%d*J%d" % (r, r), fit * q["share"]), q["f_safe"], q.get("f_safe_basis", ""),
                    ", ".join(e["sm"] for e in q.get("sm_rf", [])), ", ".join(e["sm"] for e in q.get("sm_latent", []))]
            st = ["key"] + ["cell"] * 7 + ["num", "inpct", "num", "inpct", "cell", "cell", "cell"]
            own = m.index(model, "blocks")[q["block"]].get("sm")
            for i, c in enumerate(cfgs):
                v = m.compute_row(model, q, c)
                L = [col(16 + i * n + j) + str(r) for j in range(n)]

                def dcf(which, key):
                    letter = "F" if key == "dc_latent" else "E" if perm else tcol
                    parts = [repr(q["f_perceived"])] if which == "latent" and q.get("f_perceived") else []
                    for e in q.get("sm_" + which, []):
                        s = m.index(model, "mechanisms")[e["sm"]]
                        plain = "dc" not in e and m.entry_dc(s, e, which, t) == m.entry_dc(s, {}, which, t)
                        parts.append("%s*%s" % (act(c["id"], e["sm"]), "SM_Catalog!$%s$%d" % (letter, srow[e["sm"]]) if plain
                                                else repr(m.entry_dc(s, e, which, t))))
                    return "MAX(0,%s)" % ",".join(parts) if parts else "0"
                vals.append(F("K%d%s" % (r, "*" + act(c["id"], own) if own else ""), v["lambda"]))
                ns = "%s*(1-$L%d)" % (L[0], r)
                single = q["violation"] == "single"
                vals.append(F(dcf("rf", "dc_rf"), v["dc"]))
                vals.append(F("%s*(1-%s)" % (ns, L[1]) if single else "0", v["rf"]))
                if perm:
                    vals.append(F(dcf("latent", "dc_latent"), v["dcl"]))
                    vals.append(F("(%s-%s)*(1-%s)" % (ns, L[2], L[3]), v["latent"]))
                vals.append(F(ns, v["ns"]))
                st += ["num", "pct", "num"] + (["pct", "num"] if perm else []) + ["num"]
            for g in gids:
                fs, vio = m.goal_view(q, g)
                same = g in q["goals"] and "f_safe" not in q.get("goal_view", {}).get(g, {})
                vals += [1 if q["block"] in owns[g] else 0, F("1-$L%d" % r, 1 - fs) if same else 1 - fs, 1 if vio == "single" else 0]
                st += ["cell", "cell", "cell"]
            sh.row(vals, st)
        last, r = sh.r - 1, sh.r
        sh.put(r, 1, "Total", "key")
        for i, c in enumerate(cfgs):
            s = res[c["id"]]["sums"][t]
            pick = {"lambda": 0, "rf": 2, "ns": n - 1}
            if perm:
                pick["latent"] = 4
            for k, j in pick.items():
                L = col(16 + i * n + j)
                sh.put(r, 16 + i * n + j, F("SUM(%s4:%s%d)" % (L, L, last), s[k]), "num")
                tot[(c["id"], t, k)] = "%s!%s%d" % (sh.name, L, r)

        def rng(c):
            return "%s!$%s$4:$%s$%d" % (sh.name, col(c), col(c), last)
        for i, c in enumerate(cfgs):
            lam, dc = rng(16 + i * n), rng(16 + i * n + 1)
            for k, g in enumerate(gids):
                e, d, s1 = (rng(g0 + 3 * k + j) for j in range(3))
                x = {"lambda": "SUMPRODUCT(%s,%s)" % (lam, e), "ns": "SUMPRODUCT(%s,%s)" % (lam, d),
                     "rf": "SUMPRODUCT(%s,%s,%s,1-%s)" % (lam, d, s1, dc)}
                if perm:
                    x["latent"] = "SUMPRODUCT(%s,%s,1-%s*(1-%s),1-%s)" % (lam, d, s1, dc, rng(16 + i * n + 3))
                for key, text in x.items():
                    gcol[(c["id"], g, t, key)] = text if rows else "0"
        fsheets.append(sh)

    # Goals: every configuration and goal on its own row; the verdict is the worst of them
    gs = Sheet("Goals", [12, 10, 7, 9, 9, 11] + [12] * 7 + [10] * 3 + [12, 12] + [9] * 4 + [9] * 4 + [44], (2, 2))
    gs.row(["Metrics of each safety goal"], "title")
    gs.row(["Config", "Goal", "ASIL", "Limit SPFM", "Limit LFM", "Limit PMHF", "Lambda perm.", "RF perm.", "Latent", "Not safe perm.",
            "Lambda trans.", "RF trans.", "Not safe trans.", "SPFM perm.", "SPFM trans.", "LFM", "Dual-point", "PMHF", "SPFM perm.",
            "SPFM trans.", "LFM", "PMHF", "Part SPFM", "Part LFM", "Part PMHF", "Unused allowance", "Goal"], "head")
    grows, gmap = {}, m.index(model, "safety_goals")
    word = lambda ok: "PASS" if ok else "FAIL"  # noqa: E731
    for c in cfgs:
        ev = m.Evaluator(model)
        sums = ev.sums(ev.mask(c["mechanisms"]))[0]
        first_g = gs.r
        for g in gids:
            x, r, lim, sm = res[c["id"]]["goals"][g], gs.r, res[c["id"]]["goals"][g]["limits"], sums[g]
            asil = m.goal_asil(model, gmap[g])
            if lim:
                same = asil == meta["asil"]
                limits = [F(ref["spfm_target"], lim[0]) if same else lim[0], F(ref["lfm_target"], lim[1]) if same else lim[1],
                          F("%s*%s" % (ref["pmhf_target_fit"] if same else repr(m.TARGETS[asil][2]), ref["pmhf_share"]), lim[2])]
            else:
                limits = ["none"] * 3
            vals = [c["id"], g, asil] + limits
            for t, keys in (("permanent", (("lambda", 0), ("rf", 1), ("latent", 2), ("ns", 3))),
                            ("transient", (("lambda", 0), ("rf", 1), ("ns", 3)))):
                vals += [F(gcol[(c["id"], g, t, k)], sm[t == "transient"][j]) for k, j in keys]
            vals += [F("IF(G%d=0,1,1-H%d/G%d)" % (r, r, r), x["spfm_p"]), F("IF(K%d=0,1,1-L%d/K%d)" % (r, r, r), x["spfm_t"]),
                     F("IF(G%d-H%d<=0,1,1-I%d/(G%d-H%d))" % (r, r, r, r, r), x["lfm"]),
                     F("I%d*(J%d+M%d)*%s*1E-9" % (r, r, r, ref["lifetime_h"]), x["dual"]), F("H%d+L%d+Q%d" % (r, r, r), x["pmhf"])]
            if lim:
                vals += [F('IF(N%d>=D%d,"PASS","FAIL")' % (r, r), word(x["gates"]["SPFM permanent"])),
                         F('IF(O%d>=D%d,"PASS","FAIL")' % (r, r), word(x["gates"]["SPFM transient"])),
                         F('IF(P%d>=E%d,"PASS","FAIL")' % (r, r), word(x["gates"]["LFM"])),
                         F('IF(R%d<F%d,"PASS","FAIL")' % (r, r), word(x["gates"]["PMHF"])),
                         F("MIN(1,(1-D%d)/MAX(1E-12,1-MIN(N%d,O%d)))" % (r, r, r), x["parts"]["SPFM"]),
                         F("MIN(1,(1-E%d)/MAX(1E-12,1-P%d))" % (r, r), x["parts"]["LFM"]),
                         F("MIN(1,F%d/MAX(1E-12,R%d))" % (r, r), x["parts"]["PMHF"]),
                         F("MIN(1-(1-MIN(N%d,O%d))/(1-D%d),1-(1-P%d)/(1-E%d),1-R%d/F%d)" % (r, r, r, r, r, r, r), x["margin"])]
            else:
                vals += ["no target"] * 4 + [1, 1, 1, 1]
            gs.row(vals + [gmap[g]["text"]], ["key", "key", "cell", "pct", "pct", "num"] + ["num"] * 7 + ["pct"] * 3 + ["num"] * 2
                   + ["cell"] * 4 + ["num"] * 3 + ["pct", "cell"])
        rated = [r for r, g in enumerate(gids, first_g) if res[c["id"]]["goals"][g]["limits"]]
        grows[c["id"]] = rated or list(range(first_g, gs.r))
    gs.verdicts.append("S3:V%d" % (gs.r - 1))
    gs.r += 1
    gs.row([report.GOALS_NOTE], "plain")

    def worst(fn, letter, c):
        return "%s(%s)" % (fn, ",".join("Goals!$%s$%d" % (letter, r) for r in grows[c]))

    def gate(letter, c):
        return 'IF(%s=0,"PASS","FAIL")' % "+".join('(Goals!$%s$%d="FAIL")' % (letter, r) for r in grows[c])

    # Config_Compare
    cc = Sheet("Config_Compare", [40] + [26] * len(cfgs), (2, 1))
    cc.row(["Safety configuration comparison - target ASIL %s - evidence level %s"
            % (meta["asil"], m.evidence_level(model))], "title")
    cc.row(["Item"] + ["%s %s" % (c["id"], c["name"]) for c in cfgs], "head")

    def line(label, fn, st):
        r = cc.r
        cc.row([label] + [fn(c["id"], col(i + 2), res[c["id"]]) for i, c in enumerate(cfgs)],
               ["key"] + [st] * len(cfgs))
        return r
    R = {}
    T = lambda c, t, k: tot[(c, t, k)]  # noqa: E731
    line("Mechanisms", lambda c, L, x: ", ".join(m.index(model, "configs")[c]["mechanisms"]) or "none", "cell")
    line("Weakest goal when generated", lambda c, L, x: x["weakest_goal"] or "no target", "cell")
    for k, name, fn, letter, key, st in (
            ("p", "SPFM permanent, weakest goal", "MIN", "N", "spfm_p", "pct"),
            ("t", "SPFM transient, weakest goal", "MIN", "O", "spfm_t", "pct"),
            ("l", "LFM (permanent), weakest goal", "MIN", "P", "lfm", "pct"),
            ("d", "Dual-point term, upper bound (FIT)", "MAX", "Q", "dual", "num"),
            ("m", "PMHF (FIT), weakest goal", "MAX", "R", "pmhf", "num")):
        R[k] = line(name, lambda c, L, x, fn=fn, letter=letter, key=key: F(worst(fn, letter, c), x[key]), st)
    pool = lambda c, t: "1-%s/%s" % (T(c, t, "rf"), T(c, t, "lambda"))  # noqa: E731
    line("SPFM permanent, all goals together (information)", lambda c, L, x: F(pool(c, "permanent"), x["pooled"]["spfm_p"]), "pct")
    line("SPFM transient, all goals together (information)", lambda c, L, x: F(
        "IF(%s=0,1,%s)" % (T(c, "transient", "lambda"), pool(c, "transient")), x["pooled"]["spfm_t"]), "pct")
    used = {e["sm"] for q in model["fmeda"] for e in q.get("sm_rf", [])}
    timed = [s for s in model["mechanisms"] if s["id"] in used]
    late = lambda c: "+".join("(%s=1)*(SM_Catalog!$G$%d+SM_Catalog!$H$%d>SM_Catalog!$I$%d)"  # noqa: E731
                              % (act(c, s["id"]), srow[s["id"]], srow[s["id"]], srow[s["id"]]) for s in timed) or "0"
    present = lambda c: "+".join(act(c, s["id"]) for s in timed) or "0"  # noqa: E731
    R["f"] = line("Mechanisms slower than the FTTI", lambda c, L, x: F(late(c), len(x["late"])), "int")
    R["n"] = line("Mechanisms with an FTTI limit", lambda c, L, x: F(present(c), x["timed"]), "int")
    gb = [(brow[x["id"]], x.get("sm")) for x in m.leaves(model) if x["id"] in brow]
    # Blocks that are not safety related still count in the reference area.
    other = sum(x.get("gates", 0) + x.get("mem_bits", 0) * b.get("gates_per_mem_bit", 0)
                for x in m.leaves(model) if x["id"] not in brow)
    size = lambda r: "(Block_FIT!$C$%d+Block_FIT!$E$%d*%s)" % (r, r, ref["gates_per_mem_bit"])  # noqa: E731
    denom = "+".join([size(r) for r, s in gb if not s] + [repr(other)])
    bare = [(s["id"], s["cost"]["gates"]) for s in model["mechanisms"] if (s.get("cost") or {}).get("gates")]
    R["a"] = line("Area overhead", lambda c, L, x: F("(%s)/(%s)" % ("+".join(
        ["%s*%s" % (act(c, s), size(r)) for r, s in gb if s] + ["%s*%r" % (act(c, s), v) for s, v in bare]) or "0", denom), x["area"]), "pct")
    cc.r += 1
    first = cc.r
    model_rated = any(x["limits"] for x in res[cfgs[0]["id"]]["goals"].values())
    pf = lambda ok: "PASS" if ok else "FAIL"  # noqa: E731
    if target:
        line("Limit: SPFM / LFM / PMHF", lambda c, L, x: ">= %.0f %% / >= %.0f %% / < %g FIT" % (target[0] * 100, target[1] * 100, x["limits"]["pmhf"]), "cell")
    else:
        line("Limit", lambda c, L, x: "ASIL A has no quantitative target", "cell")
    g = []
    if model_rated:
        for k, letter in (("SPFM permanent", "S"), ("SPFM transient", "T"), ("LFM", "U"), ("PMHF", "V")):
            g.append(line("Gate: %s, every goal" % k, lambda c, L, x, k=k, letter=letter: F(gate(letter, c), pf(x["gates"][k])), "cell"))
    g.append(line("Gate: FTTI", lambda c, L, x: F('IF(%s%d=0,"PASS","FAIL")' % (L, R["f"]), pf(x["gates"]["FTTI"])), "cell"))
    cc.r += 1
    W = m.WEIGHTS
    pts = []

    def part(k, expr):
        pts.append(line("Points: %s (max %d)" % (k, W[k]), lambda c, L, x: F("%d*%s" % (W[k], expr(c, L)), W[k] * x["parts"][k]), "num"))
    part("SPFM", lambda c, L: worst("MIN", "W", c))
    part("LFM", lambda c, L: worst("MIN", "X", c))
    part("PMHF", lambda c, L: worst("MIN", "Y", c))
    part("FTTI", lambda c, L: "IF(%s%d=0,0,1-%s%d/MAX(1,%s%d))" % (L, R["n"], L, R["f"], L, R["n"]))
    part("Area", lambda c, L: "MIN(1,%s/MAX(1E-12,%s%d))" % (ref["area_overhead_limit"], L, R["a"]))
    R["s"] = line("SCORE (0-100)", lambda c, L, x: F("SUM(%s%d:%s%d)" % (L, pts[0], L, pts[-1]), x["score"]), "num")
    R["v"] = line("VERDICT", lambda c, L, x: F('IF(COUNTIF(%s%d:%s%d,"FAIL")=0,"PASS","FAIL")' % (L, g[0], L, g[-1]), pf(x["pass"])), "key")
    cc.verdicts.append("B%d:%s%d" % (first, col(1 + len(cfgs)), cc.r))
    line("Largest residual contributor when generated", lambda c, L, x: "%s (%.5f FIT)" % (x["worst"][1], x["worst"][0]) if x["worst"][1] else "none", "cell")
    line("Credited mechanisms at integration", lambda c, L, x: ", ".join(m.integration(model, m.index(model, "configs")[c])) or "none", "cell")
    alone = {c["id"]: m.compute_config(model, m.element_only(model, c)) for c in cfgs}
    line("Element alone when generated", lambda c, L, x: "%s, score %.1f" % (pf(alone[c]["pass"]), alone[c]["score"]), "cell")
    cc.r += 1
    if m.integration(model):
        cc.row(["Mechanisms at integration are implemented outside this element and credited under their Assumption of Use (%s). Set their "
                "columns in SM_Catalog to 0 to see the element alone." % ", ".join(
                    "%s: %s" % (s["id"], s["aou"]) for s in model["mechanisms"] if s.get("location") == "integration")], "plain")
    cc.row(["The verdict uses the gates only. The score ranks configurations and never turns a failed gate into a pass."], "plain")

    # Traceability
    tr = Sheet("Traceability", [12, 10, 60, 18, 26, 30], (2, 1))
    tr.row(["Traceability"], "title")
    tr.row(["ID", "Level", "Text", "Parents", "Mechanisms / blocks", "Verification"], "head")
    for x in model["malfunctions"]:
        tr.row([x["id"], "MF", x["text"], "", "", ""])
    for x in model["safety_goals"]:
        tr.row([x["id"], "SG", x["text"], ", ".join(x["malfunctions"]), "", ""])
    for x in model["requirements"]:
        tr.row([x["id"], x["level"], x["text"], ", ".join(x["parents"]),
                ", ".join(x.get("mechanisms", []) + x.get("blocks", [])), x.get("verification", "")])

    # Sheets with values of the time of generation; the live results are in Goals and Config_Compare
    sel, info = cfgs[0], []

    def note(name, title, parts, widths):
        s = Sheet(name, widths, (2, 1))
        s.row([title], "title")
        for k, (head, rows) in enumerate(parts):
            if k:
                s.r += 1
            s.row(head, "head")
            for x in rows:
                s.row(x)
        info.append(s)
    wide = [30, 34, 20, 20, 20, 22, 22, 26, 26, 26, 26, 20, 30, 26]
    note("Blocks", "Result of each block, %s, when generated" % sel["id"], [report.blocks(model, sel)], [12, 30, 14, 14, 16, 18, 34])
    note("Sensitivity", "How the verdict of %s depends on the inputs, when generated" % sel["id"], report.sensitivity(model, sel), wide)
    note("Base_FIT", "Base failure rates and their conditions", [report.fit_record(model)], [40, 100])
    note("DC_Evidence", "Evidence of the diagnostic coverage", [report.evidence(model)], [10, 30, 14, 14, 14, 14, 18, 50, 18, 14])
    if model.get("fault_injection"):
        note("Fault_Injection", "Fault injection campaigns", [report.campaigns(model)], wide)
    note("DFA", "Dependent failure analysis", [report.dfa(model)], [10, 26, 26, 18, 30, 30, 40, 18, 34, 30, 30])
    note("Cost", "Least hardware for ASIL %s, when generated" % meta["asil"], [report.designs(model, sel), report.costs(model, sel)],
         [30, 34, 60, 16, 16, 18, 18, 18, 34])
    parts = [report.systematic(model)] + ([report.preserved(model)] if report.preserved(model)[1] else []) + ([report.interference(model)] if model.get("ffi") else [])
    note("Systematic", "Control of systematic faults", parts, [50, 18, 60, 30, 40, 40, 40])

    # Summary
    su = Sheet("Summary", [34, 90])
    su.row(["%s - FMEDA summary" % meta["ip"]], "title")
    for k, v in (("IP", meta["ip"]), ("Version", meta["version"]), ("Date", meta["date"]),
                 ("Target", "ASIL %s" % meta["asil"]), ("Source specification", meta["source_spec"]),
                 ("Evidence level", m.evidence_level(model)),
                 ("Meaning", "ESTIMATE: usable to compare configurations, not for sign-off. EVIDENCED: every input is supplier data or measured.")):
        su.row([k, v], ["key", "cell"])
    su.r += 1
    su.row(["Configuration", "Verdict"], "head")
    start = su.r
    for i, c in enumerate(cfgs):
        su.row(["%s %s" % (c["id"], c["name"]), F("Config_Compare!%s%d" % (col(i + 2), R["v"]), pf(res[c["id"]]["pass"]))], ["key", "cell"])
    su.verdicts.append("B%d:B%d" % (start, su.r - 1))
    su.r += 1
    su.row(["Safety goals of %s when generated" % sel["id"], "Verdict"], "head")
    for g, x in res[sel["id"]]["goals"].items():
        su.row([g, ("%s, SPFM %s / %s, LFM %s, PMHF %.4f FIT" % (
            pf(all(x["gates"].values())) if x["limits"] else "no target", report.pct(x["spfm_p"]), report.pct(x["spfm_t"]),
            report.pct(x["lfm"]), x["pmhf"]))], ["key", "cell"])
    return [su, a, bf, sc, ei] + fsheets + [gs, cc] + info + [tr]
