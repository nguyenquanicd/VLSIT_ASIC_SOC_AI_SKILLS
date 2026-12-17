#!/usr/bin/env python3
# Function: Validate a positioned logic model and build a one-tab draw.io diagram.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS

"""Usage: vlsit_idea_logic_diagram.py check MODEL.json or build MODEL.json --out DESIGN.drawio."""

import argparse
from collections import defaultdict
from html import escape
import json
import math
from pathlib import Path
import re
import runpy
import sys
from xml.etree import ElementTree as ET


SYMBOLS = {
    "input": 0, "output": 0, "net_in": 0, "net_out": 0, "constant": 0, "note": 0,
    "pad": 5, "dff": 6, "sync2": 7, "mux2": 8, "mux2_left": 9,
    "or": 11, "xor": 18, "nor": 19, "xnor": 23, "buffer": 21, "not": 22,
    "dff_clear": 24, "dff_pins": 25, "rs_ff": 26, "block": 32,
    "decrement": 35, "increment": 36, "shift_right": 37, "shift_left": 38,
}
TERMINALS = {"input": "outputs", "net_in": "outputs",
             "output": "inputs", "net_out": "inputs"}
EPSILON = 1e-6


def pair(value, count, name):
    if (not isinstance(value, list) or len(value) != count
            or any(type(n) not in (int, float) or not math.isfinite(n) or n < 0 for n in value)):
        raise ValueError(f"{name}: expected {count} finite nonnegative coordinates")
    return tuple(value)


def intersects(first, second):
    x, y, width, height = first
    a, b, other_width, other_height = second
    return x < a + other_width and a < x + width and y < b + other_height and b < y + height


def root_vertex(prototypes, entry):
    return next(cell for cell in prototypes[entry].values() if cell.get("parent") == "1")


def style_update(cell, style_map, **values):
    style = style_map(cell.get("style"))
    style.update(values)
    cell.set("style", ";".join(key if value is None else f"{key}={value}"
                               for key, value in style.items()) + ";")


def place(api, root, library, entry, instance, box, label=None):
    digest, prototypes = library
    safe = escape(label).replace("\n", "<br>") if label is not None else None
    cells = api["clone_template"](digest, prototypes, entry, instance, safe).find("root")
    placed = next(cell for cell in cells if cell.get("parent") == "1")
    geom = placed.find("mxGeometry")
    for key, value in zip(("x", "y", "width", "height"), box):
        geom.set(key, str(value))
    root.extend(list(cells)[2:])
    return placed


def load_nodes(cluster, size, title_area, prototypes, nets):
    nodes = {}
    for node in cluster["nodes"]:
        key = node["id"]
        kind = node["kind"]
        if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", key) or key in nodes:
            raise ValueError(f"invalid or duplicate node ID {key!r}")
        if kind not in SYMBOLS:
            raise ValueError(f"{key}: unknown symbol kind {kind!r}")
        prototype = root_vertex(prototypes, SYMBOLS[kind])
        geom = prototype.find("mxGeometry")
        native = tuple(float(geom.get(name)) for name in ("width", "height"))
        dimensions = pair(node["size"], 2, key) if "size" in node else native
        grouped = prototype.get("style", "").split(";")[0] == "group"
        if grouped and dimensions != native:
            raise ValueError(f"{key}: grouped symbols use their library size")
        x, y = pair(node["at"], 2, key)
        width, height = dimensions
        box = (x, y, width, height)
        if min(dimensions) <= 0 or x < 12 or y < title_area or x + width > size[0] - 12 or y + height > size[1] - 12:
            raise ValueError(f"{key}: symbol outside the cluster drawing area")
        if any(intersects(box, previous["box"]) for previous in nodes.values()):
            raise ValueError(f"{key}: symbol overlaps another node")
        inputs, outputs = node.get("inputs", {}), node.get("outputs", {})
        for pins in (inputs, outputs):
            for name, anchor in pins.items():
                px, py = pair(anchor, 2, f"{key}.{name}")
                if px > width + EPSILON or py > height + EPSILON:
                    raise ValueError(f"{key}.{name}: anchor is outside the symbol bounds")
        if kind in TERMINALS:
            ports = inputs if TERMINALS[kind] == "inputs" else outputs
            opposite = outputs if TERMINALS[kind] == "inputs" else inputs
            if len(ports) != 1 or opposite or node.get("net") not in nets or "label" in node:
                raise ValueError(f"{key}: a terminal needs one directional pin and a declared net")
        elif "net" in node:
            raise ValueError(f"{key}: only terminals declare a net on the node")
        if kind == "note" and (inputs or outputs):
            raise ValueError(f"{key}: a note cannot be wired")
        label = node.get("label", node.get("net"))
        if kind in {"note", "block", "constant"} and (not isinstance(label, str) or not label.strip()):
            raise ValueError(f"{key}: a visible label is required")
        if grouped and label is not None:
            raise ValueError(f"{key}: place a separate note beside a grouped symbol")
        nodes[key] = dict(node, box=box, label=label, inputs=inputs, outputs=outputs)
    return nodes


def endpoint(raw, nodes, direction, net):
    key, pin = raw
    node = nodes[key]
    if node.get("net", net) != net:
        raise ValueError(f"{key}: terminal label {node['net']!r} differs from wire net {net!r}")
    px, py = node[direction][pin]
    x, y, width, height = node["box"]
    return (key, pin), (x + px, y + py), (px / width, py / height)


def check_route(points, nodes, endpoints, area):
    for x, y in points:
        if x < 12 or y < area[2] or x > area[0] - 12 or y > area[1] - 12:
            raise ValueError("wire leaves the cluster drawing area")
    for (x, y), (a, b) in zip(points, points[1:]):
        horizontal = abs(y - b) < EPSILON
        vertical = abs(x - a) < EPSILON
        if horizontal == vertical:
            raise ValueError("wire requires nonzero orthogonal segments")
        for key, node in nodes.items():
            if key in endpoints:
                continue
            left, top, width, height = node["box"]
            if horizontal:
                hit = top < y < top + height and max(x, a) > left and min(x, a) < left + width
            else:
                hit = left < x < left + width and max(y, b) > top and min(y, b) < top + height
            if hit:
                raise ValueError(f"wire crosses the interior of {key}")


def draw_wire(api, root, library, instance, wire, net, source, sink, anchors, points, ox, oy):
    digest, prototypes = library
    edge = api["clone_template"](digest, prototypes, 1, instance).find("root")[-1]
    edge.set("source", source)
    edge.set("target", sink)
    edge.set("vlsit_net", net)
    if wire.get("show_name"):
        edge.set("value", escape(net))
    (sx, sy), (tx, ty) = anchors
    style_update(edge, api["style_map"], exitX=str(sx), exitY=str(sy), entryX=str(tx), entryY=str(ty),
                 exitPerimeter="0", entryPerimeter="0", labelBackgroundColor="#FFFFFF",
                 jumpStyle="arc", jumpSize="8")
    geom = edge.find("mxGeometry")
    for child in list(geom):
        geom.remove(child)
    if len(points) > 2:
        via = ET.SubElement(geom, "Array", {"as": "points"})
        for x, y in points[1:-1]:
            ET.SubElement(via, "mxPoint", x=str(ox + x), y=str(oy + y))
    root.append(edge)


def draw_cluster(api, root, library, cluster, index, bounds, nets, connections):
    ox, oy, width, height = bounds
    prefix = f"c{index}"
    place(api, root, library, 32, prefix + "-frame", bounds, "")
    place(api, root, library, 0, prefix + "-title", (ox + 12, oy + 8, width - 24, 26), cluster["title"])
    nodes = load_nodes(cluster, (width, height), 42, library[1], nets)
    identifiers = {}
    used = {}
    for number, (key, node) in enumerate(nodes.items()):
        x, y, w, h = node["box"]
        cell = place(api, root, library, SYMBOLS[node["kind"]], f"{prefix}-n{number}",
                     (ox + x, oy + y, w, h), node["label"])
        identifiers[key] = cell.get("id")
    for number, wire in enumerate(cluster["wires"]):
        net = wire["net"]
        if net not in nets:
            raise ValueError(f"unknown net {net!r}")
        source, start, source_anchor = endpoint(wire["from"], nodes, "outputs", net)
        sink, end, sink_anchor = endpoint(wire["to"], nodes, "inputs", net)
        for direction, pin in (("out", source), ("in", sink)):
            identity = direction, pin
            if identity in used and (direction == "in" or used[identity] != net):
                raise ValueError(f"{pin}: multiple connections to one input or conflicting output nets")
            used[identity] = net
        path = [start] + [pair(point, 2, net) for point in wire.get("via", [])] + [end]
        check_route(path, nodes, {source[0], sink[0]}, (width, height, 42))
        connections[net][index].add((source, nodes[source[0]]["kind"], "out"))
        connections[net][index].add((sink, nodes[sink[0]]["kind"], "in"))
        draw_wire(api, root, library, f"{prefix}-e{number}", wire, net, identifiers[source[0]],
                  identifiers[sink[0]], (source_anchor, sink_anchor), path, ox, oy)
    for key, node in nodes.items():
        for direction, pins in (("in", node["inputs"]), ("out", node["outputs"])):
            for pin in pins:
                if (direction, (key, pin)) not in used:
                    raise ValueError(f"{key}.{pin}: unused modeled pin")


def check_nets(nets, connections):
    for net in nets:
        regions = connections[net]
        sources = loads = imports = exports = 0
        for endpoints in regions.values():
            outgoing = [kind for _, kind, direction in endpoints if direction == "out"]
            incoming = [kind for _, kind, direction in endpoints if direction == "in"]
            if len(outgoing) != 1:
                raise ValueError(f"{net}: a cluster needs exactly one local driver or net_in")
            sources += outgoing[0] != "net_in"
            loads += sum(kind != "net_out" for kind in incoming)
            imports += outgoing[0] == "net_in"
            exports += incoming.count("net_out")
            if outgoing[0] == "net_in" and "net_out" in incoming:
                raise ValueError(f"{net}: put net_out in the actual driver cluster")
        if sources != 1 or not loads or exports != bool(imports):
            raise ValueError(f"{net}: expected one driver, at least one load and matched shared-net stubs")


def build(model, api):
    library = api["load_library"]()
    document = ET.Element("mxfile", host="app.diagrams.net")
    diagram = ET.SubElement(document, "diagram", id="logic", name="LOGIC_DIAGRAM")
    if not isinstance(model["title"], str) or not model["title"].strip():
        raise ValueError("diagram title must be nonempty text")
    page = ET.SubElement(diagram, "mxGraphModel", grid="0", page="0", background="#FFFFFF")
    root = ET.SubElement(page, "root")
    ET.SubElement(root, "mxCell", id="0")
    ET.SubElement(root, "mxCell", id="1", parent="0")
    nets = model["nets"]
    if not isinstance(nets, dict) or not nets or any(not name.strip() or name != name.strip() for name in nets):
        raise ValueError("nets must be a nonempty object keyed by exact names")
    bounds_list = []
    connections = defaultdict(lambda: defaultdict(set))
    for index, cluster in enumerate(model["clusters"], 1):
        bounds = pair(cluster["box"], 4, cluster["title"])
        if bounds[1] < 48 or bounds[2] < 80 or bounds[3] < 80 or any(
                intersects(bounds, used) for used in bounds_list):
            raise ValueError("clusters must fit below the title and have non-overlapping bounds")
        bounds_list.append(bounds)
        draw_cluster(api, root, library, cluster, index, bounds, nets, connections)
    if not bounds_list:
        raise ValueError("at least one cluster is required")
    page_width = max(x + width for x, _, width, _ in bounds_list)
    place(api, root, library, 0, "diagram-title", (0, 8, page_width, 32), model["title"])
    check_nets(nets, connections)
    api["validate_pages"]([page], *library)
    return document


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON keys")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("check").add_argument("model", type=Path)
    render = actions.add_parser("build")
    render.add_argument("model", type=Path)
    render.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        model = json.loads(args.model.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
        api = runpy.run_path(str(Path(__file__).resolve().with_name("vlsit_library_symbols.py")))
        document = build(model, api)
        if args.action == "build":
            if args.out.suffix.lower() != ".drawio":
                raise ValueError("--out must have a .drawio extension")
            with args.out.open("x", encoding="utf-8") as target:
                target.write(ET.tostring(document, encoding="unicode"))
                target.write("\n")
            print(f"Wrote {args.out}")
        print(f"RESULT: PASS ({len(model['clusters'])} clusters, {len(model['nets'])} nets, one tab)")
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, ET.ParseError) as error:
        print(f"RESULT: FAIL ({error})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
