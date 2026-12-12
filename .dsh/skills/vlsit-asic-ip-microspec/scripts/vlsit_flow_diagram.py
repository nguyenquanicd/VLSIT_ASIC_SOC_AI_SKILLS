#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_flow_diagram.py
# Function : build an editable draw.io flowchart and its SVG from a JSON flowchart spec
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Create an editable VLSIT flowchart (draw.io, VLSIT library) and an SVG image.

Actions:
  template [--out FILE]   print or save a starter flowchart JSON
  check FILE              validate a flowchart JSON
  build FILE              create .drawio, .json, .svg and a layout report (RESULT PASS/FAIL)
  insert SPEC.md          put a checked flowchart into a Markdown section, replacing a Mermaid
                          flowchart block of that section when one is present

Every shape is a clone of the VLSIT library: process step entry 32, start/end entry 33,
decision entry 34, arrows entry 1 (polyline through orthogonal waypoints), labels entry 0.
The layout ranks the steps top-down, routes every arrow on an orthogonal grid and then
checks the result independently: no arrow crosses, touches or runs along another arrow,
no arrow passes through a shape and no label overlaps a shape, an arrow or another label.

Exit codes: 0 success, 1 validation or file error, 2 command-line usage error.
Standard library only. All text files use UTF-8. Existing outputs require --force.
"""
import argparse
import heapq
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vlsit_library_symbols as LIB  # noqa: E402
import vlsit_drawio_to_svg as SVG  # noqa: E402

GRID = 10
CHAR_W = 10.0
LINE_H = 22
STEP_WRAP = 30
DECISION_WRAP = 22
COL_GAP = 160
ROW_GAP = 100
LABEL_H = 26
MIN_CLEAR = 8.0
KINDS = {"start": 33, "end": 33, "step": 32, "decision": 34, "block": 32}
SIDES = {"top": (0, -1), "bottom": (0, 1), "left": (-1, 0), "right": (1, 0)}
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

TEMPLATE = {
    "title": "Programming flow of m_x_top",
    "out_name": "x_programming_flow.drawio",
    "nodes": [
        {"id": "BEGIN", "kind": "start", "text": "Start"},
        {"id": "S01", "kind": "step", "option": "M", "text": "Release reset and read the version register"},
        {"id": "S02", "kind": "decision", "option": "O", "text": "Interrupt wanted?"},
        {"id": "S03", "kind": "step", "option": "O", "text": "Enable the interrupt"},
        {"id": "S04", "kind": "step", "option": "M", "text": "Start the operation"},
        {"id": "FINISH", "kind": "end", "text": "End"},
    ],
    "edges": [
        {"src": "BEGIN", "dst": "S01"},
        {"src": "S01", "dst": "S02"},
        {"src": "S02", "dst": "S03", "label": "yes"},
        {"src": "S02", "dst": "S04", "label": "no"},
        {"src": "S03", "dst": "S04"},
        {"src": "S04", "dst": "FINISH"},
    ],
}


# --------------------------------------------------------------------------- validation
def validate(spec):
    errors = []
    if not isinstance(spec, dict):
        return ["the flowchart spec must be a JSON object"]
    nodes = spec.get("nodes")
    edges = spec.get("edges")
    if not isinstance(nodes, list) or not nodes:
        return ["nodes must be a non-empty list"]
    if not isinstance(edges, list):
        return ["edges must be a list"]
    out_name = spec.get("out_name", "vlsit_flow_diagram.drawio")
    if not isinstance(out_name, str) or Path(out_name).name != out_name or not out_name.endswith(".drawio"):
        errors.append("out_name must be a simple .drawio file name")
    ids = {}
    for node in nodes:
        nid = node.get("id")
        if not isinstance(nid, str) or not ID_RE.match(nid):
            errors.append("node id %r must start with a letter and use letters, digits or _" % (nid,))
            continue
        if nid in ids:
            errors.append("node id %s is not unique" % nid)
        ids[nid] = node
        kind = node.get("kind", "step")
        if kind not in KINDS:
            errors.append("node %s: kind must be start, end, step, decision or block" % nid)
        if kind in ("step", "decision") and node.get("option") not in ("M", "O"):
            errors.append("node %s: option must be M or O (rule R-060)" % nid)
        if kind in ("step", "decision") and not str(node.get("text", "")).strip():
            errors.append("node %s: text is empty" % nid)
    succ = {nid: [] for nid in ids}
    pred = {nid: [] for nid in ids}
    seen = set()
    for edge in edges:
        src, dst = edge.get("src"), edge.get("dst")
        if src not in ids or dst not in ids:
            errors.append("edge %s -> %s: unknown node" % (src, dst))
            continue
        if src == dst:
            errors.append("edge %s -> %s: a flowchart step cannot point to itself; add a decision" % (src, dst))
        if (src, dst) in seen:
            errors.append("edge %s -> %s is duplicated" % (src, dst))
        seen.add((src, dst))
        for key in ("exit", "entry"):
            if key in edge and edge[key] not in SIDES:
                errors.append("edge %s -> %s: %s must be top, bottom, left or right" % (src, dst, key))
        succ[src].append(dst)
        pred[dst].append(src)
    if errors:
        return errors
    for nid, node in ids.items():
        kind = node.get("kind", "step")
        if kind == "start" and pred[nid]:
            errors.append("start node %s has an incoming arrow" % nid)
        if kind == "end" and succ[nid]:
            errors.append("end node %s has an outgoing arrow" % nid)
        if kind == "decision":
            outs = [e for e in edges if e.get("src") == nid]
            if len(outs) < 2:
                errors.append("decision %s needs at least two outgoing arrows" % nid)
            if any(not str(e.get("label", "")).strip() for e in outs):
                errors.append("decision %s: every outgoing arrow needs a label (for example yes / no)" % nid)
    roots = [nid for nid in ids if not pred[nid]]
    if not roots:
        errors.append("no first step: every node has an incoming arrow")
    reach, stack = set(), list(roots)
    while stack:
        cur = stack.pop()
        if cur not in reach:
            reach.add(cur)
            stack.extend(succ[cur])
    missing = [nid for nid in ids if nid not in reach]
    if missing:
        errors.append("nodes not reachable from a first step: %s" % ", ".join(missing))
    return errors


# --------------------------------------------------------------------------- sizing
def wrap_text(text, cap):
    lines, cur = [], ""
    for word in str(text).split():
        if cur and len(cur) + 1 + len(word) > cap:
            lines.append(cur)
            cur = word
        else:
            cur = (cur + " " + word) if cur else word
    if cur:
        lines.append(cur)
    return lines or [""]


def node_lines(node):
    kind = node.get("kind", "step")
    if kind in ("start", "end"):
        return [str(node.get("text") or ("Start" if kind == "start" else "End"))]
    if kind == "block":
        return [part for line in str(node.get("text", node["id"])).split("\n") for part in wrap_text(line, STEP_WRAP)]
    head = "%s [%s]" % (node.get("label_id", node["id"]), node["option"])
    return [head] + wrap_text(node["text"], DECISION_WRAP if kind == "decision" else STEP_WRAP)


def snap(value, step=2 * GRID):
    return int(-(-value // step) * step)


def node_size(node):
    lines = node_lines(node)
    text_w = max(len(line) for line in lines) * CHAR_W + 24
    text_h = len(lines) * LINE_H + 16
    kind = node.get("kind", "step")
    if kind == "decision":
        return snap(max(200, text_w / 0.62)), snap(max(100, text_h / 0.5))
    if kind in ("start", "end"):
        return snap(max(140, text_w)), 60
    return snap(max(180, text_w)), snap(max(60, text_h))


# --------------------------------------------------------------------------- layout
def layout(spec):
    nodes = {n["id"]: n for n in spec["nodes"]}
    order = [n["id"] for n in spec["nodes"]]
    edges = spec["edges"]
    succ = {nid: [] for nid in order}
    for index, edge in enumerate(edges):
        succ[edge["src"]].append(index)
    # back edges: edges into a node on the DFS stack
    back, state = set(), {}

    def dfs(nid):
        state[nid] = 1
        for index in succ[nid]:
            dst = edges[index]["dst"]
            if state.get(dst) == 1:
                back.add(index)
            elif dst not in state:
                dfs(dst)
        state[nid] = 2

    sys.setrecursionlimit(10000)
    roots = [nid for nid in order if not any(e["dst"] == nid for e in edges)]
    for nid in roots + order:
        if nid not in state:
            dfs(nid)
    forward = [i for i in range(len(edges)) if i not in back]
    rank = {nid: 0 for nid in order}
    for _ in range(len(order)):
        changed = False
        for index in forward:
            e = edges[index]
            if rank[e["dst"]] < rank[e["src"]] + 1:
                rank[e["dst"]] = rank[e["src"]] + 1
                changed = True
        if not changed:
            break
    rank.update({k: int(v) for k, v in spec.get("layout", {}).get("ranks", {}).items() if k in rank})
    height = {nid: 0 for nid in order}
    for _ in range(len(order)):
        changed = False
        for index in forward:
            e = edges[index]
            if height[e["src"]] < height[e["dst"]] + 1:
                height[e["src"]] = height[e["dst"]] + 1
                changed = True
        if not changed:
            break
    # main edge of each node: the forward edge towards the longest remaining flow
    main = {}
    for nid in order:
        outs = [i for i in succ[nid] if i not in back and rank[edges[i]["dst"]] > rank[nid]]
        if outs:
            main[nid] = max(outs, key=lambda i: (height[edges[i]["dst"]], -outs.index(i)))
    col = dict((k, int(v)) for k, v in spec.get("layout", {}).get("columns", {}).items() if k in nodes)
    taken = {(rank[k], v) for k, v in col.items()}

    def place(nid, want):
        c = max(0, want)
        while (rank[nid], c) in taken:
            c += 1
        col[nid] = c
        taken.add((rank[nid], c))

    for nid in sorted(order, key=lambda k: (rank[k], order.index(k))):
        if nid in col:
            continue
        preds = [i for i in forward if edges[i]["dst"] == nid and edges[i]["src"] in col]
        if not preds:
            place(nid, 0)
            continue
        mains = [i for i in preds if main.get(edges[i]["src"]) == i]
        if mains:
            place(nid, col[edges[mains[0]]["src"]])
        else:
            place(nid, col[edges[preds[0]]["src"]] + 1)
    sizes = {nid: node_size(nodes[nid]) for nid in order}
    # room for the ports: at least 40 px per arrow on a side (top: forward inputs; bottom: main output;
    # right: other outputs and both ends of back arrows), so that neighbouring arrows never touch
    top = {nid: 0 for nid in order}
    right = {nid: 0 for nid in order}
    for index, e in enumerate(edges):
        if index in back:
            right[e["src"]] += 1
            right[e["dst"]] += 1
        else:
            top[e["dst"]] += 1
            if main.get(e["src"]) != index:
                right[e["src"]] += 1
    for nid in order:
        if nodes[nid].get("kind", "step") in ("step", "block"):
            w, h = sizes[nid]
            sizes[nid] = (max(w, snap(40 * (top[nid] + 1))), max(h, snap(40 * (right[nid] + 1))))
    ncols = max(col.values()) + 1
    nranks = max(rank.values()) + 1
    col_w = [max([sizes[n][0] for n in order if col[n] == c] or [180]) for c in range(ncols)]
    row_h = [max([sizes[n][1] for n in order if rank[n] == r] or [60]) for r in range(nranks)]
    longest = max([len(str(e.get("label", ""))) for e in edges] or [0])
    gap_x = int(spec.get("layout", {}).get("col_gap", max(COL_GAP, snap(longest * CHAR_W + 80))))
    gap_y = int(spec.get("layout", {}).get("row_gap", ROW_GAP if longest <= 12 else ROW_GAP + 2 * LABEL_H))
    xs, x = [], 200
    for c in range(ncols):
        xs.append(snap(x + col_w[c] / 2))
        x += col_w[c] + gap_x
    ys, y = [], 100
    for r in range(nranks):
        ys.append(snap(y + row_h[r] / 2))
        y += row_h[r] + gap_y
    boxes = {}
    for nid in order:
        w, h = sizes[nid]
        cx, cy = xs[col[nid]], ys[rank[nid]]
        boxes[nid] = (cx - w // 2, cy - h // 2, w, h)
    return boxes, back, main


# --------------------------------------------------------------------------- ports
def assign_ports(spec, boxes, back, main):
    nodes = {n["id"]: n for n in spec["nodes"]}
    edges = spec["edges"]
    exits, entries = {}, {}
    for index, e in enumerate(edges):
        src, dst = e["src"], e["dst"]
        sx = boxes[src][0] + boxes[src][2] / 2
        dx = boxes[dst][0] + boxes[dst][2] / 2
        sy, dy = boxes[src][1], boxes[dst][1]
        if "exit" in e:
            exits[index] = e["exit"]
        elif index in back:
            exits[index] = "right"
        elif main.get(src) == index:
            exits[index] = "bottom"
        elif abs(dx - sx) < 1 and dy > sy:
            exits[index] = "bottom"
        else:
            exits[index] = "right" if dx >= sx else "left"
        if "entry" in e:
            entries[index] = e["entry"]
        elif index in back:
            entries[index] = "right" if exits[index] == "right" else "left"
        else:
            entries[index] = "top"
    # a decision has one port per corner: move clashing arrows to a free corner
    for nid, node in nodes.items():
        if node.get("kind", "step") != "decision":
            continue
        used = {}
        mine = [("x", i) for i in exits if edges[i]["src"] == nid] + [("n", i) for i in entries if edges[i]["dst"] == nid]
        for role, i in mine:
            table = exits if role == "x" else entries
            side = table[i]
            if side in used:
                free = [s for s in ("right", "left", "bottom", "top") if s not in used]
                if not free:
                    continue
                side = free[0]
                table[i] = side
            used[side] = i
    ports = {}
    groups = {}
    for i, side in exits.items():
        groups.setdefault((edges[i]["src"], side), []).append((i, "x"))
    for i, side in entries.items():
        groups.setdefault((edges[i]["dst"], side), []).append((i, "n"))
    for (nid, side), members in groups.items():
        x, y, w, h = boxes[nid]
        cx, cy = x + w / 2, y + h / 2
        if nodes[nid].get("kind", "step") == "decision":
            point = {"top": (cx, y), "bottom": (cx, y + h), "left": (x, cy), "right": (x + w, cy)}[side]
            for i, role in members:
                ports[(i, role)] = (point, side)
            continue
        horizontal = side in ("top", "bottom")
        length = w if horizontal else h

        def other_pos(item):
            i, role = item
            other = edges[i]["dst"] if role == "x" else edges[i]["src"]
            ox, oy, ow, oh = boxes[other]
            return (ox + ow / 2) if horizontal else (oy + oh / 2)

        centre_items = [m for m in members if (m[1] == "x" and main.get(nid) == m[0])
                        or (m[1] == "n" and main.get(edges[m[0]]["src"]) == m[0]
                            and abs(other_pos(m) - (cx if horizontal else cy)) < 1)]
        rest = sorted([m for m in members if m not in centre_items], key=other_pos)
        slots = []
        if centre_items:
            slots.append((centre_items[0], 0.0))
            rest = sorted(rest + centre_items[1:], key=other_pos)
            low = [m for m in rest if other_pos(m) < (cx if horizontal else cy)]
            high = [m for m in rest if m not in low]
            for k, m in enumerate(low):
                slots.append((m, -(length / 2) * (len(low) - k) / (len(low) + 1)))
            for k, m in enumerate(high):
                slots.append((m, (length / 2) * (k + 1) / (len(high) + 1)))
        else:
            for k, m in enumerate(rest):
                slots.append((m, length * ((k + 1) / (len(rest) + 1) - 0.5)))
        for (i, role), offset in slots:
            offset = round(offset / GRID) * GRID
            if horizontal:
                point = (cx + offset, y if side == "top" else y + h)
            else:
                point = (x if side == "left" else x + w, cy + offset)
            ports[(i, role)] = (point, side)
    return ports


# --------------------------------------------------------------------------- routing
def route_all(spec, boxes, ports, back):
    edges = spec["edges"]
    cross_cost = 60 if spec.get("layout", {}).get("allow_crossings") else 300
    xs = [b[0] for b in boxes.values()] + [b[0] + b[2] for b in boxes.values()]
    ys = [b[1] for b in boxes.values()] + [b[1] + b[3] for b in boxes.values()]
    gx0, gy0 = (min(xs) - 300) // GRID, (min(ys) - 160) // GRID
    gx1, gy1 = (max(xs) + 300) // GRID, (max(ys) + 160) // GRID
    blocked = set()
    for x, y, w, h in boxes.values():
        for cx in range(int(x // GRID) - 1, int((x + w) // GRID) + 2):
            for cy in range(int(y // GRID) - 1, int((y + h) // GRID) + 2):
                blocked.add((cx, cy))
    occupied = {}
    dirs = [(1, 0), (-1, 0), (0, 1), (0, -1)]

    def orient(d):
        return "H" if d[1] == 0 else "V"

    def mark(cell, tag, index):
        occupied.setdefault(cell, set()).add((index, tag))

    def others(cell, index):
        return {tag for owner, tag in occupied.get(cell, ()) if owner != index}

    order = sorted(range(len(edges)), key=lambda i: (
        i in back,
        abs(boxes[edges[i]["dst"]][1] - boxes[edges[i]["src"]][1]) + abs(boxes[edges[i]["dst"]][0] - boxes[edges[i]["src"]][0])))
    routes = {}
    failures = []
    for index in order:
        (p, ps), (q, qs) = ports[(index, "x")], ports[(index, "n")]
        pd, qd = SIDES[ps], SIDES[qs]
        pc = (int(round(p[0] / GRID)), int(round(p[1] / GRID)))
        qc = (int(round(q[0] / GRID)), int(round(q[1] / GRID)))
        start = (pc[0] + 2 * pd[0], pc[1] + 2 * pd[1])
        goal = (qc[0] + 2 * qd[0], qc[1] + 2 * qd[1])
        arrive = (-qd[0], -qd[1])
        heap = [(0, 0, start, pd)]
        best = {(start, pd): 0}
        parent = {}
        found = None
        limit = 400000
        while heap and limit:
            limit -= 1
            _f, g, cell, d = heapq.heappop(heap)
            if best.get((cell, d), 1e18) < g:
                continue
            if cell == goal:
                found = (cell, d)
                if d == arrive:
                    break
                g2 = g + 10
                if best.get(("END",), 1e18) > g2:
                    best[("END",)] = g2
                continue
            for nd in dirs:
                if nd == (-d[0], -d[1]):
                    continue
                turn = nd != d
                if turn and others(cell, index):
                    continue
                nxt = (cell[0] + nd[0], cell[1] + nd[1])
                if not (gx0 <= nxt[0] <= gx1 and gy0 <= nxt[1] <= gy1) or nxt in blocked:
                    continue
                tags = others(nxt, index)
                if "C" in tags or orient(nd) in tags:
                    continue
                cost = 1 + (10 if turn else 0) + (cross_cost if tags else 0)
                side = (nd[1], nd[0])
                for s in (1, -1):
                    near = others((nxt[0] + side[0] * s, nxt[1] + side[1] * s), index)
                    if orient(nd) in near or "C" in near:
                        cost += 6
                g2 = g + cost
                if g2 < best.get((nxt, nd), 1e18):
                    best[(nxt, nd)] = g2
                    parent[(nxt, nd)] = (cell, d)
                    h = abs(nxt[0] - goal[0]) + abs(nxt[1] - goal[1])
                    heapq.heappush(heap, (g2 + h, g2, nxt, nd))
        if found is None:
            failures.append(index)
            routes[index] = [p, q]
            continue
        cells = [found]
        while cells[-1] in parent:
            cells.append(parent[cells[-1]])
        cells.reverse()
        path_cells = [c for c, _d in cells]
        full = [pc, (pc[0] + pd[0], pc[1] + pd[1])] + path_cells + [(qc[0] + qd[0], qc[1] + qd[1]), qc]
        # occupancy
        for k, cell in enumerate(full):
            prev = full[k - 1] if k else None
            nxt = full[k + 1] if k + 1 < len(full) else None
            if prev is None or nxt is None:
                mark(cell, "C", index)
                continue
            a = (cell[0] - prev[0], cell[1] - prev[1])
            b = (nxt[0] - cell[0], nxt[1] - cell[1])
            mark(cell, orient(a) if a == b else "C", index)
        pts = [full[0]]
        for k in range(1, len(full) - 1):
            a = (full[k][0] - full[k - 1][0], full[k][1] - full[k - 1][1])
            b = (full[k + 1][0] - full[k][0], full[k + 1][1] - full[k][1])
            if a != b:
                pts.append(full[k])
        pts.append(full[-1])
        routes[index] = [(c[0] * GRID, c[1] * GRID) for c in pts]
        routes[index][0], routes[index][-1] = p, q
    return routes, failures


# --------------------------------------------------------------------------- labels
def segments(points):
    return [(points[k], points[k + 1]) for k in range(len(points) - 1)]


def rect_hits_segment(rect, seg, pad=0.0):
    x, y, w, h = rect
    (x1, y1), (x2, y2) = seg
    lo_x, hi_x = min(x1, x2), max(x1, x2)
    lo_y, hi_y = min(y1, y2), max(y1, y2)
    return not (hi_x < x - pad or lo_x > x + w + pad or hi_y < y - pad or lo_y > y + h + pad)


def rects_overlap(a, b, pad=0.0):
    return not (a[0] + a[2] + pad <= b[0] or b[0] + b[2] + pad <= a[0]
                or a[1] + a[3] + pad <= b[1] or b[1] + b[3] + pad <= a[1])


def place_labels(spec, boxes, routes):
    labels = {}
    placed = []
    for index, edge in enumerate(spec["edges"]):
        text = str(edge.get("label", "")).strip()
        if not text:
            continue
        w = len(text) * CHAR_W + 12
        h = LABEL_H
        pts = routes[index]
        candidates = []
        for seg_no, ((x1, y1), (x2, y2)) in enumerate(segments(pts)):
            length = abs(x2 - x1) + abs(y2 - y1)
            for t in (8, 30, 60, length / 2, length * 0.25, length * 0.75, length - h - 12):
                if t > length - 4:
                    continue
                for off in (6, 24, 48):
                    if x1 == x2:
                        yy = y1 + (t if y2 > y1 else -t - h)
                        candidates += [(x1 + off, yy, w, h), (x1 - off - w, yy, w, h)]
                    else:
                        xx = x1 + (t if x2 > x1 else -t - w)
                        candidates += [(xx, y1 - off - h, w, h), (xx, y1 + off, w, h)]
        chosen = None
        for rect in candidates:
            if any(rects_overlap(rect, b, 4) for b in boxes.values()):
                continue
            if any(rect_hits_segment(rect, s, 2) for r in routes.values() for s in segments(r)):
                continue
            if any(rects_overlap(rect, other, 4) for other in placed):
                continue
            chosen = rect
            break
        if chosen is None:
            chosen = candidates[0] if candidates else (pts[0][0] + 6, pts[0][1] + 6, w, h)
        labels[index] = chosen
        placed.append(labels[index])
    return labels


# --------------------------------------------------------------------------- checks
def seg_interaction(a, b):
    """None, "cross" (a proper perpendicular crossing, drawn as a jump when allowed) or "touch"."""
    if not seg_intersect(a, b):
        return None
    (p1, p2), (p3, p4) = a, b
    if (p1[1] == p2[1]) == (p3[1] == p4[1]):
        return "touch"
    h, v = (a, b) if p1[1] == p2[1] else (b, a)
    hy, vx = h[0][1], v[0][0]
    inside_h = min(h[0][0], h[1][0]) + MIN_CLEAR <= vx <= max(h[0][0], h[1][0]) - MIN_CLEAR
    inside_v = min(v[0][1], v[1][1]) + MIN_CLEAR <= hy <= max(v[0][1], v[1][1]) - MIN_CLEAR
    return "cross" if inside_h and inside_v else "touch"


def seg_intersect(a, b):
    (p1, p2), (p3, p4) = a, b
    a_h, b_h = p1[1] == p2[1], p3[1] == p4[1]
    if a_h == b_h:
        if a_h and abs(p1[1] - p3[1]) < MIN_CLEAR:
            return min(max(p1[0], p2[0]), max(p3[0], p4[0])) >= max(min(p1[0], p2[0]), min(p3[0], p4[0])) - MIN_CLEAR
        if not a_h and abs(p1[0] - p3[0]) < MIN_CLEAR:
            return min(max(p1[1], p2[1]), max(p3[1], p4[1])) >= max(min(p1[1], p2[1]), min(p3[1], p4[1])) - MIN_CLEAR
        return False
    h, v = (a, b) if a_h else (b, a)
    hy = h[0][1]
    vx = v[0][0]
    return (min(h[0][0], h[1][0]) - 0.5 <= vx <= max(h[0][0], h[1][0]) + 0.5
            and min(v[0][1], v[1][1]) - 0.5 <= hy <= max(v[0][1], v[1][1]) + 0.5)


def geometry_report(spec, boxes, routes, labels, failures):
    edges = spec["edges"]
    lines = []
    allow = bool(spec.get("layout", {}).get("allow_crossings"))
    crossings, jumps = [], []
    keys = sorted(routes)
    for a_i, a in enumerate(keys):
        for b in keys[a_i + 1:]:
            kinds = {seg_interaction(s, t) for s in segments(routes[a]) for t in segments(routes[b])} - {None}
            if "touch" in kinds or (kinds and not allow):
                crossings.append((a, b))
            elif kinds:
                jumps.append((a, b))
    node_hits = []
    for index, pts in routes.items():
        e = edges[index]
        for nid, box in boxes.items():
            inner = (box[0] + 1, box[1] + 1, box[2] - 2, box[3] - 2)
            segs = segments(pts)
            if nid == e["src"]:
                segs = segs[1:]
            if nid == e["dst"]:
                segs = segs[:-1]
            if any(rect_hits_segment(inner, s, 4) for s in segs):
                node_hits.append((index, nid))
    label_conf = []
    for index, rect in labels.items():
        if any(rects_overlap(rect, b, 2) for b in boxes.values()):
            label_conf.append((index, "shape"))
        if any(rect_hits_segment(rect, s, 1) for r in routes.values() for s in segments(r)):
            label_conf.append((index, "arrow"))
        if any(rects_overlap(rect, labels[o], 2) for o in labels if o != index):
            label_conf.append((index, "label"))
    overlap = [(a, b) for a in boxes for b in boxes if a < b and rects_overlap(boxes[a], boxes[b], 20)]
    name = lambda i: "%s -> %s" % (edges[i]["src"], edges[i]["dst"])
    lines.append("NODES: %d" % len(boxes))
    lines.append("ARROWS: %d" % len(edges))
    lines.append("UNROUTED: %d" % len(failures))
    lines.append("CROSSINGS: %d" % len(crossings))
    if allow:
        lines.append("JUMPED CROSSINGS: %d (allowed by layout.allow_crossings; drawn as arc jumps)" % len(jumps))
    lines.append("NODE HITS: %d" % len(node_hits))
    lines.append("LABEL CONFLICTS: %d" % len(label_conf))
    lines.append("SHAPE OVERLAPS: %d" % len(overlap))
    for i in failures:
        lines.append("ERROR: arrow %s could not be routed; add layout.columns or exit/entry hints" % name(i))
    for a, b in crossings:
        lines.append("ERROR: arrows cross, touch or run closer than %d px: %s / %s" % (MIN_CLEAR, name(a), name(b)))
    for i, nid in node_hits:
        lines.append("ERROR: arrow %s passes through shape %s" % (name(i), nid))
    for i, what in label_conf:
        lines.append("ERROR: label of arrow %s overlaps a %s" % (name(i), what))
    for a, b in overlap:
        lines.append("ERROR: shapes %s and %s are closer than 20 px" % (a, b))
    ok = not (failures or crossings or node_hits or label_conf or overlap)
    lines.append("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return ok, lines


# --------------------------------------------------------------------------- draw.io
def esc_label(lines, bold_first):
    from html import escape
    parts = [escape(line, quote=False) for line in lines]
    if bold_first and parts:
        parts[0] = "<b>%s</b>" % parts[0]
    return "<br>".join(parts)


def build_drawio(spec, boxes, routes, labels, ports, title):
    digest, prototypes = LIB.load_library()
    nodes = {n["id"]: n for n in spec["nodes"]}
    root = ET.Element("root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    cell_id = {}

    def add(entry, instance, label=None):
        model = LIB.clone_template(digest, prototypes, entry, instance, label)
        cells = [c for c in model.find("root") if c.get("id") not in ("0", "1")]
        for c in cells:
            root.append(c)
        return cells

    for nid, (x, y, w, h) in boxes.items():
        node = nodes[nid]
        kind = node.get("kind", "step")
        lines = node_lines(node)
        cell = add(KINDS[kind], "N_" + nid, esc_label(lines, False))[0]
        geo = cell.find("mxGeometry")
        for key, val in (("x", x), ("y", y), ("width", w), ("height", h)):
            geo.set(key, "%g" % val)
        cell_id[nid] = cell.get("id")
    for index, edge in enumerate(spec["edges"]):
        pts = routes[index]
        cell = add(1, "E_%d" % index)[0]
        cell.set("source", cell_id[edge["src"]])
        cell.set("target", cell_id[edge["dst"]])
        style = LIB.style_map(cell.get("style"))
        sx, sy, sw, sh = boxes[edge["src"]]
        dx, dy, dw, dh = boxes[edge["dst"]]
        style["exitX"] = "%.4g" % ((pts[0][0] - sx) / sw)
        style["exitY"] = "%.4g" % ((pts[0][1] - sy) / sh)
        style["entryX"] = "%.4g" % ((pts[-1][0] - dx) / dw)
        style["entryY"] = "%.4g" % ((pts[-1][1] - dy) / dh)
        if spec.get("layout", {}).get("allow_crossings"):
            style["jumpStyle"] = "arc"
        style["exitPerimeter"] = "0"
        style["entryPerimeter"] = "0"
        cell.set("style", ";".join(k if v is None else k + "=" + v for k, v in style.items()) + ";")
        geo = cell.find("mxGeometry")
        for child in list(geo):
            geo.remove(child)
        for key in ("width", "height"):
            geo.attrib.pop(key, None)
        geo.set("relative", "1")
        ET.SubElement(geo, "mxPoint", x="%g" % pts[0][0], y="%g" % pts[0][1], **{"as": "sourcePoint"})
        ET.SubElement(geo, "mxPoint", x="%g" % pts[-1][0], y="%g" % pts[-1][1], **{"as": "targetPoint"})
        if len(pts) > 2:
            arr = ET.SubElement(geo, "Array", **{"as": "points"})
            for px, py in pts[1:-1]:
                ET.SubElement(arr, "mxPoint", x="%g" % px, y="%g" % py)
    for index, rect in labels.items():
        from html import escape
        text = escape(str(spec["edges"][index]["label"]).strip(), quote=False)
        cell = add(0, "L_%d" % index, text)[0]
        geo = cell.find("mxGeometry")
        for key, val in zip(("x", "y", "width", "height"), rect):
            geo.set(key, "%g" % val)
    mxfile = ET.Element("mxfile", host="vlsit_flow_diagram.py")
    diagram = ET.SubElement(mxfile, "diagram", name="FLOWCHART", id="FLOWCHART")
    model = ET.SubElement(diagram, "mxGraphModel", dx="1200", dy="800", grid="1", gridSize="10",
                          guides="1", tooltips="1", connect="1", arrows="1", fold="1", page="1",
                          pageScale="1", pageWidth="1169", pageHeight="1654", math="0", shadow="0")
    model.append(root)
    ET.indent(mxfile)
    return ET.tostring(mxfile, encoding="unicode") + "\n"


# --------------------------------------------------------------------------- actions
def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print("ERROR: cannot read %s: %s" % (path, exc))
        return None


def action_template(args):
    text = json.dumps(TEMPLATE, indent=2) + "\n"
    if args.out:
        out = Path(args.out)
        if out.exists() and not args.force:
            print("ERROR: %s exists; pass --force" % out)
            return 1
        out.write_text(text, encoding="utf-8")
        print("OK: wrote %s" % out)
    else:
        sys.stdout.write(text)
    return 0


def action_check(args):
    spec = load(args.spec)
    if spec is None:
        return 1
    errors = validate(spec)
    for error in errors:
        print("ERROR:", error)
    print("PASS" if not errors else "FAIL: %d error(s)" % len(errors))
    return 0 if not errors else 1


def render(spec, out_dir, force=False, source=None):
    """Lay out, route, check and write one flowchart; returns (ok, report lines, draw.io path)."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    drawio = out_dir / spec.get("out_name", "vlsit_flow_diagram.drawio")
    report_path = drawio.with_name(drawio.stem + "_layout_report.txt")
    same_source = source is not None and drawio.with_suffix(".json").resolve() == Path(source).resolve()
    outputs = [drawio, drawio.with_suffix(".json"), drawio.with_suffix(".svg"), report_path]
    existing = [p for p in outputs if p.exists() and not (same_source and p == drawio.with_suffix(".json"))]
    if existing and not force:
        return None, ["ERROR: output already exists: %s; pass --force to overwrite" % existing[0]], drawio
    boxes, back, main = layout(spec)
    ports = assign_ports(spec, boxes, back, main)
    routes, failures = route_all(spec, boxes, ports, back)
    labels = place_labels(spec, boxes, routes)
    ok, report = geometry_report(spec, boxes, routes, labels, failures)
    drawio.write_text(build_drawio(spec, boxes, routes, labels, ports, spec.get("title", "")), encoding="utf-8")
    if not same_source:
        drawio.with_suffix(".json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    try:
        checked = LIB.validate_pages([ET.parse(drawio).getroot().find("diagram").find("mxGraphModel")],
                                     *LIB.load_library())
        report.insert(0, "LIBRARY: PASS (%d library-derived cells)" % checked)
    except ValueError as exc:
        report = ["LIBRARY: FAIL (%s)" % exc] + [r for r in report if not r.startswith("RESULT:")] + ["RESULT: FAIL"]
        ok = False
    page = ET.parse(drawio).getroot().find("diagram")
    drawio.with_suffix(".svg").write_text(SVG.render_page(page).render(), encoding="utf-8")
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    return ok, report, drawio


def action_build(args):
    spec = load(args.spec)
    if spec is None:
        return 1
    errors = validate(spec)
    if errors:
        for error in errors:
            print("ERROR:", error)
        print("FAIL: fix the flowchart spec first (check)")
        return 1
    ok, report, drawio = render(spec, args.out_dir, args.force, args.spec)
    print("\n".join(report))
    if ok is None:
        return 1
    print("OK: wrote %s, %s and the layout report" % (drawio, drawio.with_suffix(".svg")))
    return 0 if ok else 1


def action_insert(args):
    path = Path(args.spec)
    raw = path.read_bytes()
    bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig")
    crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    figure_path, source_path = Path(args.figure), Path(args.source)
    report = source_path.with_name(source_path.stem + "_layout_report.txt")
    if figure_path.suffix.lower() != ".svg" or not figure_path.is_file() or not source_path.is_file() \
            or not report.is_file():
        print("error: insert requires the built SVG, draw.io source and layout report", file=sys.stderr)
        return 1
    if "RESULT: PASS" not in report.read_text(encoding="utf-8").splitlines():
        print("error: rebuild the flowchart and resolve every geometry finding before insertion", file=sys.stderr)
        return 1
    json_path = Path(args.json_source) if args.json_source else source_path.with_suffix(".json")
    if not json_path.is_file():
        print("error: flowchart JSON source not found: %s" % json_path, file=sys.stderr)
        return 1
    heading = re.search(r"(?m)^(#{2,6}) %s(?:\s.*)?$" % re.escape(args.section), text)
    if not heading:
        print("error: section %s heading not found" % args.section, file=sys.stderr)
        return 1
    level = len(heading.group(1))
    nxt = re.compile(r"(?m)^#{1,%d} " % level).search(text, heading.end())
    sec_end = nxt.start() if nxt else len(text)
    rel = lambda p: Path(os.path.relpath(p.resolve(), path.resolve().parent)).as_posix()
    chapter = args.section.split(".")[0]
    caption = args.caption or ("Sequence diagram" if getattr(args, "tool_name", "").startswith("vlsit_seq") else "Flowchart")
    tool = getattr(args, "tool_name", "vlsit_flow_diagram.py")
    tag = "SEQ-DIAGRAM" if tool == "vlsit_sequence_diagram.py" else "FLOW-DIAGRAM"
    mermaid_kind = getattr(args, "mermaid_kind", "flowchart|graph")
    marker, end_marker = "<!-- %s:%s -->" % (tag, args.id), "<!-- /%s:%s -->" % (tag, args.id)
    json_text = json.dumps(json.loads(json_path.read_text(encoding="utf-8-sig")), indent=2)
    body = "\n".join([
        marker,
        "![%s](%s)" % (caption, rel(figure_path)),
        "",
        "```json",
        json_text,
        "```",
        "",
        "*Figure %s-1. %s. Source: `%s` (draw.io, VLSIT library, generated by `%s`).*"
        % (chapter, caption, rel(source_path), tool),
        end_marker,
    ])
    section = text[heading.end():sec_end]
    start = section.find(marker)
    if start >= 0:
        end = section.find(end_marker, start)
        if end < 0:
            print("error: the start marker has no end marker", file=sys.stderr)
            return 1
        section = section[:start] + body + section[end + len(end_marker):]
    else:
        mermaid = re.search(r"```mermaid\n(?:%s)\b.*?\n```" % mermaid_kind, section, flags=re.S)
        if mermaid:
            section = section[:mermaid.start()] + body + section[mermaid.end():]
        else:
            table = re.search(r"(?m)^\|", section)
            where = table.start() if table else len(section.rstrip("\n"))
            section = section[:where].rstrip("\n") + "\n\n" + body + "\n\n" + section[where:].lstrip("\n")
    text = text[:heading.end()] + section + text[sec_end:]
    counter = [0]

    def renumber(match):
        counter[0] += 1
        return "*Figure %s-%d." % (chapter, counter[0])

    text = re.sub(r"(?m)^\*Figure %s-\d+\." % re.escape(chapter), renumber, text)
    if crlf:
        text = text.replace("\n", "\r\n")
    if bom:
        text = "﻿" + text
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(text)
    print("OK: section %s of %s now shows %s" % (args.section, args.spec, rel(figure_path)))
    return 0


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="action", required=True)
    template = sub.add_parser("template")
    template.add_argument("--out")
    template.add_argument("--force", action="store_true")
    check = sub.add_parser("check")
    check.add_argument("spec")
    build = sub.add_parser("build")
    build.add_argument("spec")
    build.add_argument("--out-dir", default="figures")
    build.add_argument("--force", action="store_true")
    insert = sub.add_parser("insert")
    insert.add_argument("spec")
    insert.add_argument("--section", required=True, help="heading number, for example 11.2.1")
    insert.add_argument("--id", required=True, help="unique figure identifier used in the markers")
    insert.add_argument("--figure", required=True)
    insert.add_argument("--source", required=True)
    insert.add_argument("--json-source")
    insert.add_argument("--caption")
    args = parser.parse_args()
    return {"template": action_template, "check": action_check, "build": action_build,
            "insert": action_insert}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
