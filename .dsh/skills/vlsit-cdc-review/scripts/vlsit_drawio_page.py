#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_drawio_page.py
# Function : build a small draw.io figure from boxes, lines and text with VLSIT library symbols
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Draw a figure as an editable draw.io page and export it to SVG (every diagram is draw.io).

The figure scripts describe a figure with three primitives in a 900 by 420 drawing space:
  box(x, y, w, h, label)            a block (library entry 32)
  text(x, y, value, size, anchor)   a text line, y is its baseline (library entry 0)
  line(x1, y1, x2, y2, dash)        a connection drawn as an arrow from (x1, y1) to (x2, y2)
                                    (library entry 1; dashed when dash is true)
Coordinates are scaled by SCALE so that the library's fixed 18 pt text fits.
write(primitives, drawio_path) writes the .drawio file, validates every cell against the
VLSIT library and writes the same-stem .svg with vlsit_drawio_to_svg.py.
This file is shared by the skills vlsit-cdc-review and vlsit-rdc-review; keep the copies identical.
"""
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_library_symbols as LIB  # noqa: E402
import vlsit_drawio_to_svg as SVG  # noqa: E402

SCALE = 1.5
CHAR_W = 10.0


def box(x, y, w, h, label, fill=None):
    return ("box", x, y, w, h, label)


def text(x, y, value, size=12, anchor="start"):
    return ("text", x, y, value, anchor)


def line(x1, y1, x2, y2, dash=False):
    return ("line", x1, y1, x2, y2, bool(dash))


def stroke(x1, y1, x2, y2, dash=False):
    return line(x1, y1, x2, y2, dash)


def _set_style(cell, **extra):
    style = LIB.style_map(cell.get("style"))
    style.update(extra)
    cell.set("style", ";".join(k if v is None else k + "=" + v for k, v in style.items()) + ";")


def build(primitives, page_name="FIGURE"):
    digest, prototypes = LIB.load_library()
    root = ET.Element("root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    order = sorted(range(len(primitives)), key=lambda i: {"box": 0, "text": 1, "line": 2}[primitives[i][0]])
    for n, index in enumerate(order):
        item = primitives[index]
        kind = item[0]
        entry = {"box": 32, "text": 0, "line": 1}[kind]
        label = None
        if kind == "box":
            label = escape(item[5], quote=False)
        elif kind == "text":
            label = escape(item[3], quote=False)
        model = LIB.clone_template(digest, prototypes, entry, "F%d" % n, label if kind != "line" else None)
        cell = [c for c in model.find("root") if c.get("id") not in ("0", "1")][0]
        geo = cell.find("mxGeometry")
        if kind == "box":
            _, x, y, w, h, _label = item
            values = (x * SCALE, y * SCALE, w * SCALE, h * SCALE)
            for key, val in zip(("x", "y", "width", "height"), values):
                geo.set(key, "%g" % val)
        elif kind == "text":
            _, x, y, value, anchor = item
            width = len(value) * CHAR_W + 16
            left = x * SCALE - (width / 2 if anchor == "middle" else 0)
            for key, val in zip(("x", "y", "width", "height"), (left, y * SCALE - 22, width, 28)):
                geo.set(key, "%g" % val)
            _set_style(cell, align="center" if anchor == "middle" else "left")
        else:
            _, x1, y1, x2, y2, dash = item
            if dash:
                _set_style(cell, dashed="1")
            for child in list(geo):
                geo.remove(child)
            for key in ("width", "height"):
                geo.attrib.pop(key, None)
            geo.set("relative", "1")
            ET.SubElement(geo, "mxPoint", x="%g" % (x1 * SCALE), y="%g" % (y1 * SCALE), **{"as": "sourcePoint"})
            ET.SubElement(geo, "mxPoint", x="%g" % (x2 * SCALE), y="%g" % (y2 * SCALE), **{"as": "targetPoint"})
        root.append(cell)
    mxfile = ET.Element("mxfile", host="vlsit_drawio_page.py")
    diagram = ET.SubElement(mxfile, "diagram", name=page_name, id=page_name)
    model = ET.SubElement(diagram, "mxGraphModel", dx="1400", dy="700", grid="1", gridSize="10", guides="1",
                          tooltips="1", connect="1", arrows="1", fold="1", page="1", pageScale="1",
                          pageWidth="1400", pageHeight="700", math="0", shadow="0")
    model.append(root)
    LIB.validate_pages([model], digest, prototypes)
    ET.indent(mxfile)
    return mxfile


def write(primitives, drawio_path, page_name="FIGURE"):
    """Write the .drawio and the same-stem .svg; returns the two paths."""
    drawio_path = Path(drawio_path)
    mxfile = build(primitives, page_name)
    drawio_path.write_text(ET.tostring(mxfile, encoding="unicode") + "\n", encoding="utf-8")
    svg_path = drawio_path.with_suffix(".svg")
    svg_path.write_text(SVG.render_page(mxfile.find("diagram")).render(), encoding="utf-8")
    return drawio_path, svg_path
