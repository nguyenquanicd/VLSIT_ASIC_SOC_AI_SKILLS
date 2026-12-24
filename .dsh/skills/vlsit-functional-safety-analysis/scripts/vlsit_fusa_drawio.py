#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_drawio.py
# Function : Draw the safety pages (legend, top, one page per protected sub-block, data routes, fault reaction) as draw.io
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""draw.io writer with its own grid layout, wire channels and geometry check.

Every wire gets its own vertical track and port, so two wires never share a line.
geometry() proves that no wire crosses a block and that no label covers another item.
"""
import re
from xml.sax.saxutils import escape, quoteattr

import vlsit_fusa_model as m

# Only white, black, grey and light purple are allowed (rule R-018), so states also differ by fill
# pattern, border and text, and lines by width, dash pattern and tag.
WHITE, BLACK, GREY, PALE, MID = "#FFFFFF", "#000000", "#808080", "#F2F2F2", "#D0D0D0"
PURPLE, PURPLE_LINE = "#E4DFEC", "#B8A2D9"
PALETTE = {WHITE, BLACK, GREY, PALE, MID, PURPLE, PURPLE_LINE}
ROUTE_COLOURS = [PURPLE_LINE, GREY, BLACK]
GAP, DOT = "6 6", "1 3"      # dash patterns
BW, LINE, PORT, TRACK, CH = 230, 15, 24, 14, 6.4   # block width, text line, port pitch, track pitch, char width
STATE = {"full": (PURPLE, BLACK), "part": (PURPLE, BLACK), "none": (WHITE, BLACK),
         "nsr": (PALE, GREY), "sm": (MID, BLACK), "ext": (WHITE, GREY)}
BORDER = {"part": "gradientColor=#FFFFFF;gradientDirection=east;strokeWidth=2;", "none": "strokeWidth=3;"}
DOUBLE = "shape=ext;double=1;strokeWidth=2;"
MAX_WIRES = 40      # above this number a tab is hard to read


def esc(s):
    return escape(str(s))


def wrap(text, width):
    """Split plain text into lines of at most `width` pixels."""
    n, out, cur = int(width / CH), [], ""
    for w in str(text).split():
        while len(w) > n:
            if cur:
                out.append(cur)
                cur = ""
            out.append(w[:n])
            w = w[n:]
        if len(cur) + len(w) + 1 > n and cur:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + ([cur] if cur else [])


class Page(object):
    def __init__(self, pid, name):
        self.id, self.name = pid, name
        self.boxes, self.wires, self.texts, self.n = [], [], [], 0

    def nid(self):
        self.n += 1
        return "%s-%d" % (self.id, self.n)

    def box(self, x, y, w, h, lines, fill, stroke, link=None, extra="", bold_first=True, dashed=False, solid=True):
        """lines are plain text; the first one is bold."""
        body = "<br>".join(("<b>%s</b>" % esc(t)) if i == 0 and bold_first else esc(t) for i, t in enumerate(lines))
        style = ("rounded=0;whiteSpace=wrap;html=1;fontSize=11;verticalAlign=middle;fillColor=%s;strokeColor=%s;%s%s"
                 % (fill, stroke, "dashed=1;" if dashed else "", extra))
        i = self.nid()
        self.boxes.append({"id": i, "x": x, "y": y, "w": w, "h": h, "html": body, "style": style, "link": link,
                           "solid": solid, "lines": lines})
        return i

    def text(self, x, y, w, h, value, style="", check=True):
        self.texts.append({"id": self.nid(), "x": x, "y": y, "w": w, "h": h, "html": esc(value), "check": check,
                           "style": "text;html=1;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;"
                                    "spacing=0;fontSize=11;" + style})

    def wire(self, pts, colour=BLACK, width=1, dashed=False, arrow=True, both=False):
        self.wires.append({"id": self.nid(), "pts": pts, "style":
                           "html=1;rounded=0;edgeStyle=none;strokeColor=%s;strokeWidth=%s;%sendArrow=%s;startArrow=%s;"
                           % (colour, width, "dashed=1;dashPattern=%s;" % (dashed if isinstance(dashed, str) else "4 4") if dashed else "", "block" if arrow else "none",
                              "block" if both else "none")})

    def xml(self):
        out = ['<diagram id=%s name=%s><mxGraphModel dx="1200" dy="800" grid="1" gridSize="10" page="0" '
               'math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>'
               % (quoteattr(self.id), quoteattr(self.name))]
        for b in self.boxes + self.texts:
            geo = '<mxGeometry x="%g" y="%g" width="%g" height="%g" as="geometry"/>' % (b["x"], b["y"], b["w"], b["h"])
            val, sty = quoteattr(b["html"]), quoteattr(b["style"])
            if b.get("link"):
                out.append('<UserObject id="%s" label=%s link=%s><mxCell style=%s vertex="1" parent="1">%s</mxCell>'
                           '</UserObject>' % (b["id"], val, quoteattr("data:page/id," + b["link"]), sty, geo))
            else:
                out.append('<mxCell id="%s" value=%s style=%s vertex="1" parent="1">%s</mxCell>' % (b["id"], val, sty, geo))
        for w in self.wires:
            p = w["pts"]
            mid = "".join('<mxPoint x="%g" y="%g"/>' % q for q in p[1:-1])
            out.append('<mxCell id="%s" style=%s edge="1" parent="1"><mxGeometry relative="1" as="geometry">'
                       '<mxPoint x="%g" y="%g" as="sourcePoint"/><mxPoint x="%g" y="%g" as="targetPoint"/>%s'
                       '</mxGeometry></mxCell>' % (w["id"], quoteattr(w["style"]), p[0][0], p[0][1], p[-1][0], p[-1][1],
                                                  '<Array as="points">%s</Array>' % mid if mid else ""))
        return "".join(out) + "</root></mxGraphModel></diagram>"


def palette(page):
    """Return every colour of the page outside the allowed set."""
    return ["colour %s is not allowed" % c for c in sorted(set(re.findall(r"#[0-9A-Fa-f]{6}", page.xml()))) if c not in PALETTE]


def geometry(page):
    """Return a list of layout defects."""
    bad = []

    def hit(a, b, pad=0):
        return (a["x"] + pad < b["x"] + b["w"] and b["x"] + pad < a["x"] + a["w"]
                and a["y"] + pad < b["y"] + b["h"] and b["y"] + pad < a["y"] + a["h"])
    solid = [b for b in page.boxes if b["solid"]]
    texts = [t for t in page.texts if t["check"]]
    for i, a in enumerate(solid):
        if len(a["lines"]) * LINE > a["h"] + 1:
            bad.append("text is taller than its box: %s" % a["lines"][0])
        for b in solid[i + 1:]:
            if hit(a, b):
                bad.append("boxes overlap: %s / %s" % (a["lines"][0], b["lines"][0]))
        for t in texts:
            if hit(a, t, 0.5):
                bad.append("label %s covers box %s" % (t["html"], a["lines"][0]))
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if hit(a, b, 0.5):
                bad.append("labels overlap: %s / %s" % (a["html"], b["html"]))
    segs = []
    for w in page.wires:
        for p, q in zip(w["pts"], w["pts"][1:]):
            s = {"x": min(p[0], q[0]), "y": min(p[1], q[1]), "w": abs(p[0] - q[0]), "h": abs(p[1] - q[1]), "id": w["id"]}
            segs.append(s)
            for b in solid:
                if (s["x"] < b["x"] + b["w"] - 0.5 and s["x"] + s["w"] > b["x"] + 0.5
                        and s["y"] < b["y"] + b["h"] - 0.5 and s["y"] + s["h"] > b["y"] + 0.5):
                    bad.append("wire crosses box %s" % b["lines"][0])
    for i, a in enumerate(segs):
        for b in segs[i + 1:]:
            if a["id"] == b["id"]:
                continue
            if a["w"] == b["w"] == 0 and a["x"] == b["x"] and min(a["y"] + a["h"], b["y"] + b["h"]) > max(a["y"], b["y"]):
                bad.append("two wires share a vertical line at x=%g" % a["x"])
            if a["h"] == b["h"] == 0 and a["y"] == b["y"] and min(a["x"] + a["w"], b["x"] + b["w"]) > max(a["x"], b["x"]):
                bad.append("two wires share a horizontal line at y=%g" % a["y"])
    return bad


# ------------------------------------------------------------------ protection state
def block_rows(model, bid):
    blocks = m.index(model, "blocks")
    return [r for r in model["fmeda"] if bid in m.lineage(blocks, r["block"])]


def protection(model, cfg, b):
    """Return (state, [active mechanisms], [failure modes left without a mechanism])."""
    if b.get("kind") == "external":
        return "ext", [], []
    rows = [r for r in block_rows(model, b["id"]) if m.exists(m.index(model, "blocks")[r["block"]], cfg)]
    if b.get("sm"):
        return "sm", [], []
    single = [r for r in rows if r["violation"] == "single" and r["f_safe"] < 1]
    if not rows:
        return "nsr", [], []
    used, open_rows = [], []
    for r in single:
        on = [e["sm"] for e in r.get("sm_rf", []) if e["sm"] in cfg["mechanisms"]]
        used += [s for s in on if s not in used]
        if m.coverage(model, r, cfg, "rf") <= 0:
            open_rows.append(r["id"])
    state = "full" if not open_rows else ("part" if used else "none")
    return state, sorted(used), open_rows


def span_word(span, end):
    """What a block does at the end of a span; a memory only holds the code for a later check."""
    if span.get(end + "_stored"):
        return "stores code of" if end == "to" else "returns code of"
    return "generates" if end == "from" else "checks"


def visible(model, cfg, b):
    return m.exists(b, cfg)


def has_deep_protection(model, cfg, bid):
    """True when a mechanism, a protected failure mode or a route span ends below this block."""
    blocks = m.index(model, "blocks")
    under = {i for i in blocks if bid in m.lineage(blocks, i) and i != bid}
    if any(blocks[i].get("sm") in cfg["mechanisms"] for i in under if blocks[i].get("sm")):
        return True
    if any(r["block"] in under and m.coverage(model, r, cfg, "rf") > 0 for r in model["fmeda"]):
        return True
    return any(s[k] in under for r in model["routes"] for s in m.active_spans(r, cfg) for k in ("from", "to"))


def sub_pages(model, cfg):
    """Blocks that get their own page, parents first, at any depth."""
    out = []

    def walk(parent):
        for b in m.children(model, parent):
            if m.children(model, b["id"]):
                if has_deep_protection(model, cfg, b["id"]):
                    out.append(b["id"])
                walk(b["id"])
    walk(None)
    return out


def page_id(bid):
    return "blk_" + bid


# ------------------------------------------------------------------ block pages
def layers(nodes, edges, fixed):
    """Longest-path layering; feedback wires are ignored for the ranking."""
    succ = {n: [] for n in nodes}
    for a, b in edges:
        if a != b and b not in succ[a]:
            succ[a].append(b)
    state, back = {}, set()

    def dfs(n):
        state[n] = 1
        for k in succ[n]:
            if state.get(k) == 1:
                back.add((n, k))
            elif k not in state:
                dfs(k)
        state[n] = 2
    for n in nodes:
        if n not in state:
            dfs(n)
    rank = {n: 0 for n in nodes}
    for _ in nodes:
        for a in nodes:
            for b in succ[a]:
                if (a, b) not in back:
                    rank[b] = max(rank[b], rank[a] + 1)
    for n in nodes:
        if n in fixed:
            rank[n] = fixed[n]
    used = sorted(set(rank.values()))
    return {n: used.index(r) for n, r in rank.items()}


def block_page(model, cfg, parent, title, pages):
    blocks = m.index(model, "blocks")
    page = Page(page_id(parent) if parent else "top", title)
    inside = [b["id"] for b in m.children(model, parent) if visible(model, cfg, b)]

    def at_level(i):
        """Node of this page that stands for block i, or None when i is this block or hidden."""
        if not all(visible(model, cfg, blocks[k]) for k in m.lineage(blocks, i)):
            return None
        line = m.lineage(blocks, i)
        for k in line:
            if k in inside:
                return k
        if parent in line:
            return None
        # Outside this page: use the sibling at the first level where the two lines part.
        for k in line:
            if k not in m.lineage(blocks, parent):
                return "@" + k
        return None

    routes = {r["id"]: ROUTE_COLOURS[i % len(ROUTE_COLOURS)] for i, r in enumerate(model["routes"])}
    hop = {}
    for r in model["routes"]:
        for (a, b), sm in zip(zip(r["path"], r["path"][1:]), m.route_hops(r, cfg)):
            na, nb = at_level(a), at_level(b)
            if na and nb and na != nb:
                hop.setdefault((na, nb), []).append((a, b, r["id"], sm))
    wires, seen, left_out = [], set(), set()
    alarms = {}
    for s in model["mechanisms"]:
        alarms[s["alarm"]] = alarms.get(s["alarm"], False) or s["id"] in cfg["mechanisms"]
    for c in model["connections"]:
        if c.get("kind") == "alarm" and not alarms.get(c.get("label"), True):
            continue  # the mechanism that raises this alarm is not in the configuration
        a, b = at_level(c["from"]), at_level(c["to"])
        if not a or not b or a == b or (a[0] == "@" and b[0] == "@"):
            continue
        key = (a, b, c.get("label", ""), c.get("kind", "data"))
        if key in seen:
            continue
        seen.add(key)
        on = [(rid, sm) for x, y, rid, sm in hop.get((a, b), []) if m.related(blocks, x, c["from"]) and m.related(blocks, y, c["to"])]
        if c.get("draw", True) is False and not on:
            left_out.add((a, b))
            continue
        wires.append({"a": a, "b": b, "label": c.get("label", ""), "kind": c.get("kind", "data"), "routes": on})
    if len(wires) > MAX_WIRES:
        # One wire for each pair of blocks and kind; the label keeps the first name and the number of the others.
        groups = {}
        for w in wires:
            groups.setdefault((w["a"], w["b"], w["kind"], str(w["routes"])), []).append(w)
        wires = [dict(g[0], label=g[0]["label"] + (" (and %d more)" % (len(g) - 1) if len(g) > 1 else "")) for g in groups.values()]
    left_out -= {(w["a"], w["b"]) for w in wires}
    # An external block that both drives and receives is drawn once on each side.
    for w in wires:
        if w["a"][0] == "@":
            w["a"] = "in:" + w["a"][1:]
        if w["b"][0] == "@":
            w["b"] = "out:" + w["b"][1:]
    nodes = list(inside)
    for w in wires:
        for n in (w["a"], w["b"]):
            if n not in nodes:
                nodes.append(n)
    if not nodes:
        return page
    fixed = {n: blocks[n]["col"] for n in inside if "col" in blocks[n]}
    rank = layers(nodes, [(w["a"], w["b"]) for w in wires], fixed)
    lo = min([rank[n] for n in inside] or [0])
    hi = max([rank[n] for n in inside] or [0])
    for n in nodes:
        if n.startswith("in:"):
            rank[n] = lo - 1
        if n.startswith("out:"):
            rank[n] = hi + 1
    vals = sorted(set(rank.values()))
    rank = {n: vals.index(v) for n, v in rank.items()}
    cols = [[n for n in nodes if rank[n] == i] for i in range(len(vals))]
    # Order each column by the mean row of its drivers so that wires cross less.
    pos = {}
    for c in cols:
        def key(n):
            up = [pos[w["a"]] for w in wires if w["b"] == n and w["a"] in pos]
            return blocks[n].get("row", 0) if n in blocks and "row" in blocks[n] else (sum(up) / len(up) if up else 0)
        c.sort(key=key)
        for i, n in enumerate(c):
            pos[n] = i

    spec = {}
    for n in nodes:
        bid = n.split(":", 1)[-1]
        b = blocks[bid]
        ext = ":" in n
        state, sms, opened = protection(model, cfg, b)
        lines = [b["name"]]
        link = None
        if ext:
            lines.append("outside this block")
            state = "ext"
        elif b.get("kind") == "external":
            lines += wrap("external: " + b.get("function", ""), BW - 16)
        else:
            if b.get("sm"):
                lines += wrap("implements %s %s" % (b["sm"], m.index(model, "mechanisms")[b["sm"]]["name"]), BW - 16)
            if sms:
                lines.append("Protected by:")
                for s in sms:
                    lines += wrap("%s %s" % (s, m.index(model, "mechanisms")[s]["name"]), BW - 16)
            if opened:
                more = "" if len(opened) <= 6 else " and %d more rows of the FMEDA" % (len(opened) - 6)
                lines += wrap("NOT protected: " + ", ".join(opened[:6]) + more, BW - 16)
            if state == "nsr":
                lines.append("not safety related")
            for r in model["routes"]:
                for s in m.active_spans(r, cfg):
                    for end, word in (("from", span_word(s, "from")), ("to", span_word(s, "to"))):
                        if s[end] == bid or bid in m.lineage(blocks, s[end])[:-1]:
                            lines += wrap("%s: %s %s" % (r["id"], word, s["sm"]), BW - 16)
            if bid in pages:
                link = page_id(bid)
                lines += wrap("[+] details in tab " + pages[bid], BW - 16)
        ports = max(sum(w["b"] == n for w in wires), sum(w["a"] == n for w in wires))
        spec[n] = {"lines": lines, "state": state, "link": link, "h": max(len(lines) * LINE + 14, ports * PORT + 16, 50)}

    rows = max(len(c) for c in cols)
    row_h = [max([spec[c[i]]["h"] for c in cols if i < len(c)]) for i in range(rows)]
    far = [w for w in wires if rank[w["b"]] != rank[w["a"]] + 1]
    # The gap below a row carries the wires that skip columns or run backwards.
    gap_of = {id(w): pos[w["a"]] for w in far}
    gap_n = [sum(1 for w in far if gap_of[id(w)] == i) for i in range(rows)]
    y0, ys = 90, []
    for i in range(rows):
        ys.append(y0)
        y0 += row_h[i] + 30 + TRACK * gap_n[i]
    # Channel i lies left of column i; channel len(cols) lies right of the last column.
    chan = [[] for _ in range(len(cols) + 1)]
    for w in wires:
        near = rank[w["b"]] == rank[w["a"]] + 1
        chan[rank[w["b"]]].append(("in", w))
        if not near:
            chan[rank[w["a"]] + 1].append(("out", w))

    def text_of(w):
        tag = "".join("[%s%s]" % (rid, "" if sm else " GAP") for rid, sm in w["routes"])
        return (tag + " " + w["label"]).strip()
    x, xs, track, stub = 40, [], {}, []
    for i, c in enumerate(chan):
        for j, (d, w) in enumerate(c):
            track[(d, id(w))] = x + 14 + j * TRACK
        lab = max([len(text_of(w)) * CH for d, w in c if d == "in"] or [0])
        stub.append(x + 14 + len(c) * TRACK)
        x += (14 + len(c) * TRACK + lab + 20) if c else (0 if i in (0, len(cols)) else 40)
        if i < len(cols):
            xs.append(x)
            x += BW
    for n in nodes:
        s = spec[n]
        s["x"], s["y"] = xs[rank[n]], ys[pos[n]]
        fill, stroke = STATE[s["state"]]
        page.box(s["x"], s["y"], BW, s["h"], s["lines"], fill, stroke, s["link"], dashed=s["state"] == "ext",
                 extra=BORDER.get(s["state"], ""))
    out_n, in_n, gap_i = {}, {}, {}
    for w in wires:
        s, d = spec[w["a"]], spec[w["b"]]
        oi, ii = out_n.get(w["a"], 0), in_n.get(w["b"], 0)
        out_n[w["a"]], in_n[w["b"]] = oi + 1, ii + 1
        ya, yb = s["y"] + 12 + oi * PORT, d["y"] + 24 + ii * PORT
        xa, xb = s["x"] + BW, d["x"]
        ti = track[("in", id(w))]
        if ("out", id(w)) in track:
            g = gap_of[id(w)]
            k = gap_i.get(g, 0)
            gap_i[g] = k + 1
            yg = ys[g] + row_h[g] + 15 + k * TRACK
            to = track[("out", id(w))]
            pts = [(xa, ya), (to, ya), (to, yg), (ti, yg), (ti, yb), (xb, yb)]
        else:
            pts = [(xa, ya), (ti, ya), (ti, yb), (xb, yb)]
        colour, width, dashed = BLACK, 1, w["kind"] == "control"
        if w["kind"] == "alarm":
            colour, dashed = GREY, DOT
        if w["routes"]:
            rid, _ = w["routes"][0]
            open_hop = any(not sm for _, sm in w["routes"])
            colour, width, dashed = (BLACK, 3, GAP) if open_hop else (routes[rid], 4, False)
        page.wire(pts, colour, width, dashed)
        if text_of(w):
            tw = len(text_of(w)) * CH
            page.text(stub[rank[w["b"]]] + 2, yb - 14, tw, 12, text_of(w))
    page.text(40, 10, 1100, 22, "%s - configuration %s %s - ASIL %s" % (
        title, cfg["id"], cfg["name"], model["meta"]["asil"]), "fontSize=16;fontStyle=1;", check=False)
    where = " / ".join(blocks[k]["name"] for k in m.lineage(blocks, parent)) if parent else "whole design"
    page.text(40, 34, 1100, 18, "Hierarchy: %s. Symbols and colours are explained in tab LEGEND.%s" % (
        where, " Not drawn: %d minor connections between blocks." % len(left_out) if left_out else ""), check=False)
    if parent:
        up = blocks[parent].get("parent")
        page.box(40, 56, 190, 22, ["Back to the parent tab"], WHITE, GREY, page_id(up) if up in pages else "top")
    return page


# ------------------------------------------------------------------ route, reaction and legend pages
def route_page(model, cfg):
    page, blocks, sms = Page("routes", "DATA_ROUTES"), m.index(model, "blocks"), m.index(model, "mechanisms")
    page.text(40, 10, 1100, 22, "End-to-end protection of each data route - configuration %s %s" % (cfg["id"], cfg["name"]),
              "fontSize=16;fontStyle=1;", check=False)
    page.text(40, 34, 1200, 18, "A bar runs from the block that generates the code to the block that checks it. "
              "A black dashed bar is a hop without protection.", check=False)
    y, bw, step = 70, 180, 240
    for n, r in enumerate(model["routes"]):
        colour = ROUTE_COLOURS[n % len(ROUTE_COLOURS)]
        spans = m.active_spans(r, cfg)
        page.text(40, y, 1200, 18, "%s  %s: %s -> %s" % (r["id"], r["name"], blocks[r["path"][0]]["name"],
                                                        blocks[r["path"][-1]]["name"]),
                  "fontSize=13;fontStyle=1;")
        texts = []
        for i, bid in enumerate(r["path"]):
            t = [blocks[bid]["name"]]
            up = m.lineage(blocks, bid)[:-1]
            if up:
                t += wrap("in " + "/".join(blocks[k]["name"] for k in up), bw - 14)
            t += [span_word(s, e) + " " + s["sm"] for e in ("from", "to") for s in spans if s[e] == bid]
            ends = [s["sm"] for s in spans if s["to"] == bid and not s.get("to_stored")]
            starts = [s["sm"] for s in spans if s["from"] == bid and not s.get("from_stored")]
            hand = ends and starts and not any(r["path"].index(s["from"]) < i < r["path"].index(s["to"]) for s in spans)
            if hand:
                t.append("HANDOVER")
            texts.append((t, hand))
        h = max(len(t) for t, _ in texts) * LINE + 14
        yb = y + 26
        for i, (bid, (t, hand)) in enumerate(zip(r["path"], texts)):
            state = protection(model, cfg, blocks[bid])[0]
            page.box(40 + i * step, yb, bw, h, t, *STATE[state], dashed=state == "ext",
                     extra=BORDER.get(state, "") + (DOUBLE if hand else ""))
        for i, sm in enumerate(m.route_hops(r, cfg)):
            page.wire([(40 + i * step + bw, yb + h / 2.0), (40 + (i + 1) * step, yb + h / 2.0)],
                      colour if sm else BLACK, 4 if sm else 3, False if sm else GAP)
        yl = yb + h + 30
        for s in spans:
            i, j = r["path"].index(s["from"]), r["path"].index(s["to"])
            x1, x2 = 40 + i * step + bw / 2.0, 40 + j * step + bw / 2.0
            page.text(x1 + 4, yl - 16, max(x2 - x1 - 8, 200), 14, "%s %s" % (s["sm"], sms[s["sm"]]["name"]))
            page.wire([(x1, yl), (x2, yl)], colour, 5, False, True)
            yl += 30
        gaps = [i for i, sm in enumerate(m.route_hops(r, cfg)) if not sm]
        for i in gaps:
            why = r.get("gaps", {}).get("%s>%s" % (r["path"][i], r["path"][i + 1]), "no active mechanism in this configuration")
            x1, x2 = 40 + i * step + bw / 2.0, 40 + (i + 1) * step + bw / 2.0
            page.text(x1 + 4, yl - 16, len(why) * CH + 80, 14, "UNPROTECTED: " + why, "fontStyle=1;")
            page.wire([(x1, yl), (x2, yl)], BLACK, 4, GAP, False)
            yl += 30
        y = yl + 20
    return page


def reaction_page(model, cfg):
    page, fr = Page("reaction", "FAULT_REACTION"), model["fault_reaction"]
    page.text(40, 10, 1100, 22, "Fault detection, collection and reaction", "fontSize=16;fontStyle=1;", check=False)
    y, act = 60, [s for s in model["mechanisms"] if s["id"] in cfg["mechanisms"]]
    top = y
    alarm_w = max([len(s["alarm"]) for s in act] or [10]) * CH + 30
    cx = 40 + 300 + alarm_w
    for s in act:
        lim = m.sm_ftti(model, s["id"])
        t = wrap("%s %s" % (s["id"], s["name"]), 286) + ["detect %g ms, react %g ms" % (s["fdti_ms"], s["frti_ms"])]
        late = lim is not None and s["fdti_ms"] + s["frti_ms"] > lim
        t.append("FTTI limit %g ms%s" % (lim, " - TOO SLOW" if late else "") if lim is not None
                 else "latent fault test, no FTTI limit")
        h = len(t) * LINE + 12
        page.box(40, y, 300, h, t, *STATE["none" if late else "sm"], extra=BORDER["none"] if late else "")
        page.wire([(340, y + h / 2.0), (cx, y + h / 2.0)], GREY, 1, DOT)
        page.text(350, y + h / 2.0 - 15, len(s["alarm"]) * CH, 13, s["alarm"])
        y += h + 14
    goals = model["safety_goals"]
    need = sum(len(wrap(g["safe_state"], 306)) * LINE + 52 for g in goals)
    height = max(y - top - 14, need, 90)
    page.box(cx, top, 220, height, wrap(fr["collector"], 200) + wrap(fr.get("reaction", ""), 200), PALE, BLACK)
    out_w = len(fr["output"]) * CH + 30
    gx, gy = cx + 220 + out_w, top
    for g in goals:
        t = ["%s safe state" % g["id"]] + wrap(g["safe_state"], 306) + ["FTTI %g ms" % g["ftti_ms"]]
        h = len(t) * LINE + 12
        page.box(gx, gy, 320, h, t, PURPLE, BLACK)
        page.wire([(cx + 220, gy + h / 2.0), (gx, gy + h / 2.0)], BLACK, 2)
        page.text(cx + 230, gy + h / 2.0 - 15, len(fr["output"]) * CH, 13, fr["output"])
        gy += h + 14
    return page


ABBR = [("ASIL", "Automotive Safety Integrity Level"), ("SM", "Safety Mechanism"), ("SG", "Safety Goal"),
        ("FSR / TSR / HSR", "Functional / Technical / Hardware Safety Requirement"),
        ("SEooC", "Safety Element out of Context"), ("FTTI", "Fault Tolerant Time Interval"),
        ("FDTI / FRTI", "Fault Detection / Fault Reaction Time Interval"), ("DC", "Diagnostic Coverage"),
        ("SPFM / LFM", "Single-Point / Latent Fault Metric"),
        ("PMHF", "Probabilistic Metric for random Hardware Failures"), ("FIT", "Failures In Time, 1 per 1e9 hours")]


def legend_page(model, cfg, pages):
    p = Page("legend", "LEGEND")
    p.text(40, 10, 900, 22, "Legend: symbols, colours and abbreviations", "fontSize=16;fontStyle=1;", check=False)
    head = "fontSize=13;fontStyle=1;"
    y = 50
    p.text(40, y, 300, 18, "Blocks", head)
    y += 26
    for st, name, why in (
            ("full", "Fully covered", "Light purple. Every single-point failure mode of the block has an active safety mechanism (coverage can be below 100 %)."),
            ("part", "Partly covered", "Purple fading to white, thick border. At least one single-point failure mode has no active mechanism; its FMEDA row IDs are listed in the block."),
            ("none", "Not covered", "White, very thick border. No active mechanism, although the block can violate a safety goal."),
            ("sm", "Safety mechanism", "Grey. The block itself implements a mechanism; its own faults are latent faults."),
            ("nsr", "Not safety related", "Pale grey, grey border. The block cannot violate a safety goal; the reason is in the safety specification."),
            ("ext", "External", "White, dashed grey border. Outside the analysed design, or outside the block shown in this tab.")):
        fill, stroke = STATE[st]
        p.box(40, y, 160, 30, [name], fill, stroke, dashed=st == "ext", extra=BORDER.get(st, ""))
        p.text(220, y + 6, len(why) * CH, 18, why)
        y += 40
    p.box(40, y, 160, 30, ["HANDOVER"], WHITE, BLACK, extra=DOUBLE)
    why = "Double border. One code is checked and the next one is generated in this block; data between the two is bare unless the spans overlap."
    p.text(220, y + 6, len(why) * CH, 18, why)
    y += 40
    p.box(40, y, 160, 30, ["stores / returns code"], WHITE, GREY)
    why = "The block only holds the code. The span continues in the route that reads the data, up to the block that checks it."
    p.text(220, y + 6, len(why) * CH, 18, why)
    y += 40
    p.box(40, y, 160, 30, ["[+] details in tab"], WHITE, GREY)
    why = "Protection sits deeper in the hierarchy. Click the block to open its own tab."
    p.text(220, y + 6, len(why) * CH, 18, why)
    y += 50
    p.text(40, y, 300, 18, "Lines", head)
    y += 30
    rows = [(BLACK, 1, False, "Data connection"), (BLACK, 1, True, "Control connection"),
            (GREY, 1, DOT, "Alarm to the fault collector"),
            (BLACK, 3, GAP, "[Rn GAP] hop of data route Rn without active protection")]
    for i, r in enumerate(model["routes"]):
        rows.append((ROUTE_COLOURS[i % len(ROUTE_COLOURS)], 4, False, "[%s] protected hop of route %s" % (r["id"], r["name"])))
    for c, w, d, why in rows:
        p.wire([(40, y), (200, y)], c, w, d)
        p.text(220, y - 9, len(why) * CH, 18, why)
        y += 26
    y += 10
    p.text(40, y, 500, 18, "Safety mechanisms (configuration %s)" % cfg["id"], head)
    y += 26
    for s in model["mechanisms"]:
        on = s["id"] in cfg["mechanisms"]
        t = wrap("%s%s: %s" % (s["name"], "" if on else " (not in this configuration)", s["principle"]), 900)
        p.box(40, y, 160, max(24, len(t) * LINE), [s["id"]], *(STATE["sm"] if on else STATE["nsr"]))
        for i, one in enumerate(t):
            p.text(220, y + i * LINE, len(one) * CH, 14, one)
        y += max(24, len(t) * LINE) + 10
    y += 10
    p.text(40, y, 300, 18, "Abbreviations", head)
    y += 26
    extra = [tuple(x) for x in model["meta"].get("abbreviations", [])]
    for a, b in ABBR + extra:
        p.text(40, y, 170, 16, a, "fontStyle=1;")
        p.text(220, y, len(b) * CH, 16, b)
        y += 20
    y += 14
    p.text(40, y, 300, 18, "Tabs", head)
    y += 26
    tabs = [("TOP", "Whole design at the highest level")] + [(n, "Inside %s" % " / ".join(
        m.index(model, "blocks")[k]["name"] for k in m.lineage(m.index(model, "blocks"), i))) for i, n in pages.items()]
    for a, b in tabs + [("DATA_ROUTES", "Where each code is generated and checked"), ("FAULT_REACTION", "From alarm to safe state")]:
        p.text(40, y, 170, 16, a, "fontStyle=1;")
        p.text(220, y, len(b) * CH, 16, b)
        y += 20
    return p


def build(model, cfg):
    """Return (pages, defects)."""
    blocks = m.index(model, "blocks")
    names, used = {}, {"LEGEND", "TOP", "DATA_ROUTES", "FAULT_REACTION"}
    for b in sub_pages(model, cfg):
        n = blocks[b]["name"].upper()[:26]
        while n in used:
            n += "_"
        used.add(n)
        names[b] = n
    pages = [legend_page(model, cfg, names), block_page(model, cfg, None, "TOP", names)]
    pages += [block_page(model, cfg, b, n, names) for b, n in names.items()]
    pages += [route_page(model, cfg), reaction_page(model, cfg)]
    bad = ["%s: %s" % (p.name, d) for p in pages for d in geometry(p) + palette(p)]
    return pages, bad


def save(pages, out):
    out.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<mxfile host="vlsit">%s</mxfile>\n'
                   % "\n".join(p.xml() for p in pages), encoding="utf-8")
