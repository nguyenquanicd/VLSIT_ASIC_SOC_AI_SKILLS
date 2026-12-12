#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_sequence_diagram.py
# Function : build an editable draw.io sequence diagram and its SVG from a JSON spec
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Create an editable VLSIT sequence (message-flow) diagram in draw.io and an SVG image.

Actions:
  template [--out FILE]   print or save a starter sequence JSON
  check FILE              validate a sequence JSON
  build FILE              create .drawio, .json, .svg and a layout report (RESULT PASS/FAIL)
  insert SPEC.md          put a checked diagram into a Markdown section, replacing a Mermaid
                          sequenceDiagram block of that section when one is present

Every shape is a clone of the VLSIT library: participant boxes and notes entry 32, lifelines
entry 28 (a dashed partial rectangle that shows only its left border), messages entry 1
(requests solid, replies dashed) and message text entry 0. Columns are spaced so that every
message text fits between its two lifelines; a lifeline is interrupted where a text crosses it.

Exit codes: 0 success, 1 validation or file error, 2 command-line usage error.
Standard library only. All text files use UTF-8. Existing outputs require --force.
"""
import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import vlsit_library_symbols as LIB  # noqa: E402
import vlsit_drawio_to_svg as SVG  # noqa: E402
import vlsit_flow_diagram as FLOW  # noqa: E402

CHAR_W = 10.0
LINE_H = 22
BOX_H = 60
ROW = 64
SELF_ROW = 84
GAP = 40
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

TEMPLATE = {
    "title": "Register write through the bridge",
    "out_name": "x_write_sequence.drawio",
    "participants": [
        {"id": "SW", "label": "Software"},
        {"id": "BR", "label": "u_bridge"},
        {"id": "DEV", "label": "Device"},
    ],
    "messages": [
        {"src": "SW", "dst": "BR", "text": "APB write"},
        {"src": "BR", "dst": "DEV", "text": "TL-UL PutFullData"},
        {"src": "DEV", "dst": "BR", "text": "AccessAck", "kind": "reply"},
        {"src": "BR", "dst": "SW", "text": "PREADY = 1", "kind": "reply"},
        {"kind": "note", "over": ["SW", "DEV"], "text": "One transfer is outstanding at a time"},
    ],
}


def validate(spec):
    errors = []
    parts = spec.get("participants") if isinstance(spec, dict) else None
    msgs = spec.get("messages") if isinstance(spec, dict) else None
    if not isinstance(parts, list) or len(parts) < 2:
        return ["participants must list at least two entries"]
    if not isinstance(msgs, list) or not msgs:
        return ["messages must be a non-empty list"]
    out_name = spec.get("out_name", "vlsit_sequence_diagram.drawio")
    if not isinstance(out_name, str) or Path(out_name).name != out_name or not out_name.endswith(".drawio"):
        errors.append("out_name must be a simple .drawio file name")
    ids = set()
    for p in parts:
        pid = p.get("id")
        if not isinstance(pid, str) or not ID_RE.match(pid):
            errors.append("participant id %r must start with a letter and use letters, digits or _" % (pid,))
        elif pid in ids:
            errors.append("participant id %s is not unique" % pid)
        ids.add(pid)
        if not str(p.get("label", "")).strip():
            errors.append("participant %s: label is empty" % pid)
    for k, m in enumerate(msgs, 1):
        kind = m.get("kind", "call")
        if kind not in ("call", "reply", "note"):
            errors.append("message %d: kind must be call, reply or note" % k)
        if not str(m.get("text", "")).strip():
            errors.append("message %d: text is empty" % k)
        if kind == "note":
            over = m.get("over")
            if not isinstance(over, list) or not over or any(o not in ids for o in over):
                errors.append("message %d: a note needs over = a list of known participant ids" % k)
        elif m.get("src") not in ids or m.get("dst") not in ids:
            errors.append("message %d: src and dst must be known participant ids" % k)
    return errors


def text_w(text):
    return len(text) * CHAR_W + 16


def layout(spec):
    parts = spec["participants"]
    index = {p["id"]: i for i, p in enumerate(parts)}
    labels = [FLOW.wrap_text(p["label"], 20) for p in parts]
    widths = [FLOW.snap(max(140, max(len(x) for x in lab) * CHAR_W + 30)) for lab in labels]
    heights = [max(BOX_H, len(lab) * LINE_H + 16) for lab in labels]
    gaps = [widths[i] / 2 + widths[i + 1] / 2 + GAP for i in range(len(parts) - 1)]
    needs = []
    for m in spec["messages"]:
        if m.get("kind") == "note":
            continue
        a, b = sorted((index[m["src"]], index[m["dst"]]))
        if a == b:
            if a < len(gaps):
                needs.append((a, a + 1, 60 + text_w(m["text"])))
        else:
            needs.append((a, b, text_w(m["text"]) + 2 * GAP))
    for a, b, need in sorted(needs, key=lambda n: n[1] - n[0]):
        have = sum(gaps[a:b])
        if have < need:
            extra = (need - have) / (b - a)
            for i in range(a, b):
                gaps[i] += extra
    xs = [200 + widths[0] / 2]
    for g in gaps:
        xs.append(xs[-1] + g)
    xs = [FLOW.snap(x, 10) for x in xs]
    top = 60
    box_h = max(heights)
    y = top + box_h + 50
    rows = []
    for m in spec["messages"]:
        kind = m.get("kind", "call")
        if kind == "note":
            cols = sorted(index[o] for o in m["over"])
            lines = FLOW.wrap_text(m["text"], 60)
            h = len(lines) * LINE_H + 16
            x0 = xs[cols[0]] - 70
            x1 = xs[cols[-1]] + 70
            w = max(x1 - x0, max(len(t) for t in lines) * CHAR_W + 24)
            cx = (x0 + x1) / 2
            rows.append({"kind": "note", "rect": (cx - w / 2, y, w, h), "lines": lines})
            y += h + 30
            continue
        s, d = index[m["src"]], index[m["dst"]]
        w = text_w(m["text"])
        if s == d:
            x = xs[s]
            pts = [(x, y), (x + 50, y), (x + 50, y + 34), (x, y + 34)]
            label = (x + 58, y + 4, w, 26)
            rows.append({"kind": kind, "pts": pts, "label": label, "text": m["text"]})
            y += SELF_ROW
        else:
            pts = [(xs[s], y), (xs[d], y)]
            label = ((xs[s] + xs[d]) / 2 - w / 2, y - 30, w, 26)
            rows.append({"kind": kind, "pts": pts, "label": label, "text": m["text"]})
            y += ROW
    bottom = y + 10
    boxes = [(xs[i] - widths[i] / 2, top, widths[i], box_h) for i in range(len(parts))]
    lifelines = []
    for i in range(len(parts)):
        cuts = []
        for r in rows:
            rect = r.get("rect") if r["kind"] == "note" else r["label"]
            if rect[0] < xs[i] < rect[0] + rect[2]:
                cuts.append((rect[1] - 4, rect[1] + rect[3] + 4))
        y0 = top + box_h
        pieces = []
        for c0, c1 in sorted(cuts):
            if c0 > y0:
                pieces.append((y0, c0))
            y0 = max(y0, c1)
        if bottom > y0:
            pieces.append((y0, bottom))
        lifelines.append((xs[i], pieces))
    return boxes, labels, rows, lifelines


def report_lines(spec, boxes, rows, lifelines):
    findings = []
    texts = [r["label"] for r in rows if r["kind"] != "note"] + [r["rect"] for r in rows if r["kind"] == "note"]
    for k, a in enumerate(texts):
        for b in texts[k + 1:]:
            if FLOW.rects_overlap(a, b, 2):
                findings.append("ERROR: two message texts overlap at y = %g" % a[1])
        if any(FLOW.rects_overlap(a, b, 2) for b in boxes):
            findings.append("ERROR: a message text overlaps a participant box at y = %g" % a[1])
    for r in rows:
        if r["kind"] == "note":
            continue
        for other in rows:
            if other is r or other["kind"] == "note":
                continue
            if any(FLOW.rect_hits_segment(r["label"], s, 1) for s in FLOW.segments(other["pts"])):
                findings.append("ERROR: the text '%s' touches another message arrow" % r["text"])
        (x1, _), (x2, _) = r["pts"][0], r["pts"][1]
        if len(r["pts"]) == 2 and r["label"][2] > abs(x2 - x1) - 20:
            findings.append("ERROR: the text '%s' is wider than its arrow" % r["text"])
    lines = ["PARTICIPANTS: %d" % len(boxes), "MESSAGES: %d" % len(spec["messages"]),
             "TEXT CONFLICTS: %d" % len(findings)] + findings
    ok = not findings
    lines.append("RESULT: %s" % ("PASS" if ok else "FAIL"))
    return ok, lines


def build_drawio(spec, boxes, labels, rows, lifelines):
    digest, prototypes = LIB.load_library()
    root = ET.Element("root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")

    def add(entry, instance, label=None, geometry=None, style_extra=None):
        model = LIB.clone_template(digest, prototypes, entry, instance, label)
        cell = [c for c in model.find("root") if c.get("id") not in ("0", "1")][0]
        if style_extra:
            style = LIB.style_map(cell.get("style"))
            style.update(style_extra)
            cell.set("style", ";".join(k if v is None else k + "=" + v for k, v in style.items()) + ";")
        if geometry:
            geo = cell.find("mxGeometry")
            for key, val in zip(("x", "y", "width", "height"), geometry):
                geo.set(key, "%g" % val)
        root.append(cell)
        return cell

    for i, (p, box) in enumerate(zip(spec["participants"], boxes)):
        add(32, "P_" + p["id"], "<br>".join(escape(t, quote=False) for t in labels[i]), box)
    for i, (x, pieces) in enumerate(lifelines):
        for k, (y0, y1) in enumerate(pieces):
            add(28, "LL_%d_%d" % (i, k), "", (x, y0, 1, y1 - y0), {"dashed": "1"})
    for k, r in enumerate(rows):
        if r["kind"] == "note":
            add(32, "NOTE_%d" % k, "<br>".join(escape(t, quote=False) for t in r["lines"]), r["rect"])
            continue
        cell = add(1, "M_%d" % k, None, None, {"dashed": "1"} if r["kind"] == "reply" else None)
        geo = cell.find("mxGeometry")
        for child in list(geo):
            geo.remove(child)
        for key in ("width", "height"):
            geo.attrib.pop(key, None)
        geo.set("relative", "1")
        pts = r["pts"]
        ET.SubElement(geo, "mxPoint", x="%g" % pts[0][0], y="%g" % pts[0][1], **{"as": "sourcePoint"})
        ET.SubElement(geo, "mxPoint", x="%g" % pts[-1][0], y="%g" % pts[-1][1], **{"as": "targetPoint"})
        if len(pts) > 2:
            arr = ET.SubElement(geo, "Array", **{"as": "points"})
            for px, py in pts[1:-1]:
                ET.SubElement(arr, "mxPoint", x="%g" % px, y="%g" % py)
        add(0, "T_%d" % k, escape(r["text"], quote=False), r["label"])
    mxfile = ET.Element("mxfile", host="vlsit_sequence_diagram.py")
    diagram = ET.SubElement(mxfile, "diagram", name="SEQUENCE", id="SEQUENCE")
    model = ET.SubElement(diagram, "mxGraphModel", dx="1200", dy="800", grid="1", gridSize="10",
                          guides="1", tooltips="1", connect="1", arrows="1", fold="1", page="1",
                          pageScale="1", pageWidth="1654", pageHeight="1169", math="0", shadow="0")
    model.append(root)
    ET.indent(mxfile)
    return ET.tostring(mxfile, encoding="unicode") + "\n"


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
    spec = FLOW.load(args.spec)
    if spec is None:
        return 1
    errors = validate(spec)
    for error in errors:
        print("ERROR:", error)
    print("PASS" if not errors else "FAIL: %d error(s)" % len(errors))
    return 0 if not errors else 1


def action_build(args):
    spec = FLOW.load(args.spec)
    if spec is None:
        return 1
    errors = validate(spec)
    if errors:
        for error in errors:
            print("ERROR:", error)
        print("FAIL: fix the sequence spec first (check)")
        return 1
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    drawio = out_dir / spec.get("out_name", "vlsit_sequence_diagram.drawio")
    report_path = drawio.with_name(drawio.stem + "_layout_report.txt")
    outputs = [drawio, drawio.with_suffix(".json"), drawio.with_suffix(".svg"), report_path]
    same_source = drawio.with_suffix(".json").resolve() == Path(args.spec).resolve()
    existing = [p for p in outputs if p.exists() and not (same_source and p == drawio.with_suffix(".json"))]
    if existing and not args.force:
        print("ERROR: output already exists: %s; pass --force to overwrite" % existing[0])
        return 1
    boxes, labels, rows, lifelines = layout(spec)
    ok, report = report_lines(spec, boxes, rows, lifelines)
    drawio.write_text(build_drawio(spec, boxes, labels, rows, lifelines), encoding="utf-8")
    if not same_source:
        drawio.with_suffix(".json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    try:
        checked = LIB.validate_pages([ET.parse(drawio).getroot().find("diagram").find("mxGraphModel")],
                                     *LIB.load_library())
        report.insert(0, "LIBRARY: PASS (%d library-derived cells)" % checked)
    except ValueError as exc:
        report = [r for r in report if not r.startswith("RESULT:")]
        report = ["LIBRARY: FAIL (%s)" % exc] + report + ["RESULT: FAIL"]
        ok = False
    page = ET.parse(drawio).getroot().find("diagram")
    drawio.with_suffix(".svg").write_text(SVG.render_page(page).render(), encoding="utf-8")
    report_path.write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))
    print("OK: wrote %s, %s, %s" % (drawio, drawio.with_suffix(".svg"), report_path))
    return 0 if ok else 1


def action_insert(args):
    # Same placement and numbering as the flowchart tool; a Mermaid sequenceDiagram is replaced.
    args.mermaid_kind = "sequenceDiagram"
    args.tool_name = "vlsit_sequence_diagram.py"
    return FLOW.action_insert(args)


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
    insert.add_argument("--section", required=True, help="heading number, for example 5.3")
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
