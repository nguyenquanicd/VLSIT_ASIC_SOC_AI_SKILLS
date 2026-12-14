#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_physical_block_diagram.py
# Function : Generate, check and render a physical block diagram page in draw.io with the VLSIT library
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Generate, check and render a physical block diagram page in draw.io with the VLSIT library.

Actions:
  generate  build a draw.io page from a spec JSON, into a new file or into an existing file
  check     check one page: library styles, connector length, overlap, one-way arrows,
            async boundary crossing and the generic structure items
  render    export one page to PNG with the draw.io desktop application

Exit codes: 0 success (check: PASS), 1 error or check FAIL, 3 a prerequisite is missing.

Standard library only. Text files are always read and written as UTF-8.

Examples:
  vlsit_physical_block_diagram.py generate spec.json --new-file out.drawio
  vlsit_physical_block_diagram.py generate spec.json --into DEMO1.drawio
  vlsit_physical_block_diagram.py check DEMO1.drawio --page "Secure Block" --spec spec.json
  vlsit_physical_block_diagram.py render DEMO1.drawio --page "Secure Block" --out page.png
"""
import argparse
import datetime
import hashlib
import html
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
LIB_NAME = 'VLSIT_DRAWIO_LIB_V1.drawio.xml'
MIN_CONNECTOR = 40.0
MAX_CROSSINGS = 2       # R-016 crossings of one connector with other connectors
MAX_BENDS = 4           # R-017 bends of one connector
MIN_PARALLEL = 10.0     # R-017 gap between two parallel connector segments
LABEL_PAD = 4.0         # R-018 clear space between a label and its border
FONT = 18.0
CHAR_W = 0.55   # average character width as a fraction of the font size
LINE_H = 1.25   # line height as a fraction of the font size
EDITABLE = {
    'fontSize', 'fontColor', 'strokeColor', 'fillColor', 'strokeWidth',
    'dashed', 'dashPattern', 'align', 'verticalAlign', 'whiteSpace', 'overflow',
    'labelPosition', 'verticalLabelPosition', 'spacing', 'spacingTop',
    'spacingBottom', 'spacingLeft', 'spacingRight', 'entryX', 'entryY',
    'entryDx', 'entryDy', 'exitX', 'exitY', 'exitDx', 'exitDy',
    'entryPerimeter', 'exitPerimeter', 'jumpStyle', 'jumpSize', 'labelBackgroundColor',
}
BLACK = {'#000000', '#000', 'black'}
WHITE = {'#ffffff', '#fff', 'white'}
GRAY = {'fillColor': '#f5f5f5', 'strokeColor': '#666666', 'fontColor': '#333333'}   # R-015 outside parts
ENTRY = {'text': 0, 'box': 32, 'edge': 1, 'ortho': 27}
SIDES = {'L': (0.0, 0.5), 'R': (1.0, 0.5), 'T': (0.5, 0.0), 'B': (0.5, 1.0)}


# ----------------------------------------------------------------- library
def find_library(explicit):
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    if os.environ.get('VLSIT_DRAWIO_LIB'):
        candidates.append(Path(os.environ['VLSIT_DRAWIO_LIB']))
    candidates.append(HERE.parent.parent / 'vlsit-rtl-hierarchy-diagram' / 'assets' / LIB_NAME)
    for path in candidates:
        if path.is_file():
            return path
    return None


def load_library(explicit):
    path = find_library(explicit)
    if path is None:
        raise FileNotFoundError('VLSIT library not found; pass --library <%s>' % LIB_NAME)
    raw = path.read_bytes()
    root = ET.fromstring(raw)
    entries = json.loads(root.text or '')
    templates = {}
    for index in set(ENTRY.values()):
        model = ET.fromstring(entries[index]['xml'])
        cells = [c for c in model.find('root') if c.get('id') not in ('0', '1')]
        templates[index] = (cells[0].get('id'), cells[0].get('style'))
    return hashlib.sha256(raw).hexdigest().upper(), templates


def style_map(style):
    out = {}
    for part in (style or '').split(';'):
        if part:
            key, sep, value = part.partition('=')
            out[key] = value if sep else None
    return out


def style_text(mapping):
    return ''.join(('%s=%s;' % (k, v)) if v is not None else '%s;' % k for k, v in mapping.items())


# ----------------------------------------------------------------- generate
def is_notes(node):
    return node.get('id') == 'notes' or node.get('label', '').lstrip().startswith('<b>Notes')


def outside_block(node, frame):
    """R-015: a box outside the frame of the drawn block (not the Notes panel) is drawn gray."""
    if node.get('kind', 'box') == 'text' or frame is None or node is frame or is_notes(node):
        return False
    if 'gray' in node:
        return bool(node['gray'])
    r = (node['x'], node['y'], node['w'], node['h'])
    return not contains((frame['x'], frame['y'], frame['w'], frame['h']), r)


def node_style(template, node, gray=False):
    s = style_map(template)
    if node.get('kind', 'box') == 'text':
        s.update({'fontColor': '#000000', 'fontSize': '18'})
    elif gray:
        s.update(dict(GRAY, fontSize='18'))
    else:
        s.update({'fontColor': '#000000', 'strokeColor': '#000000', 'fillColor': '#ffffff', 'fontSize': '18'})
    if node.get('dashed'):
        s['dashed'] = '1'
    for key in ('align', 'verticalAlign', 'spacingLeft'):
        if key in node:
            s[key] = str(node[key])
    return style_text(s)


def edge_anchor(src, dst, edge):
    """Return exit/entry fractions so that a straight connector stays straight."""
    es, ts = edge.get('from_side', 'R'), edge.get('to_side', 'L')
    ex, ey = SIDES[es]
    tx, ty = SIDES[ts]
    at = edge.get('at')
    if es in 'LR' and ts in 'LR':
        if at is None:
            lo, hi = max(src['y'], dst['y']), min(src['y'] + src['h'], dst['y'] + dst['h'])
            at = (lo + hi) / 2.0 if hi > lo else src['y'] + src['h'] / 2.0
        ey, ty = (at - src['y']) / src['h'], (at - dst['y']) / dst['h']
    elif es in 'TB' and ts in 'TB':
        if at is None:
            lo, hi = max(src['x'], dst['x']), min(src['x'] + src['w'], dst['x'] + dst['w'])
            at = (lo + hi) / 2.0 if hi > lo else src['x'] + src['w'] / 2.0
        ex, tx = (at - src['x']) / src['w'], (at - dst['x']) / dst['w']
    if 'exit' in edge:
        ex, ey = edge['exit']
    if 'entry' in edge:
        tx, ty = edge['entry']
    values = [round(float(v), 4) for v in (ex, ey, tx, ty)]
    if any(v < 0 or v > 1 for v in values):
        raise ValueError('edge %s -> %s: anchor outside its shape (%s); set "at", "exit" or "entry"'
                         % (edge['from'], edge['to'], values))
    return values


def build_page(spec, sha, templates):
    nodes = {n['id']: n for n in spec['nodes']}
    cells = ['<mxCell id="0"/>', '<mxCell id="1" parent="0"/>']

    def meta(entry, inst):
        return (' vlsit_library_sha256="%s" vlsit_library_entry="%d" vlsit_library_cell="%s"'
                ' vlsit_library_instance="%s"' % (sha, entry, templates[entry][0], inst))

    frame = nodes.get((spec.get('block') or {}).get('frame'))
    # containers first, so that a filled frame never hides the shapes inside it
    ordered = sorted(spec['nodes'], key=lambda n: (n.get('kind') == 'text', -n['w'] * n['h']))
    for n in ordered:
        entry = ENTRY['text' if n.get('kind') == 'text' else 'box']
        gray = outside_block(n, frame)
        extra = (' vlsit_pbd_physical="1"' if n.get('physical') else '') + (' vlsit_pbd_outside="1"' if gray else (' vlsit_pbd_outside="0"' if n.get('gray') is False else ''))
        cells.append('<mxCell id="%s" value="%s" style="%s" vertex="1" parent="1"%s%s>'
                     '<mxGeometry x="%s" y="%s" width="%s" height="%s" as="geometry"/></mxCell>'
                     % (n['id'], html.escape(n.get('label', ''), quote=True), node_style(templates[entry][1], n, gray),
                        meta(entry, n['id']), extra, n['x'], n['y'], n['w'], n['h']))
    for i, e in enumerate(spec.get('edges', [])):
        src, dst = nodes[e['from']], nodes[e['to']]
        entry = ENTRY['ortho' if e.get('points') else 'edge']
        s = style_map(templates[entry][1])
        ex, ey, tx, ty = edge_anchor(src, dst, e)
        s.update({'fontColor': '#000000', 'strokeColor': '#000000', 'fillColor': 'none',
                  'exitX': ex, 'exitY': ey, 'exitDx': 0, 'exitDy': 0,
                  'entryX': tx, 'entryY': ty, 'entryDx': 0, 'entryDy': 0})
        if e.get('jump', True):   # R-016: every crossing is drawn as an arc
            s.update({'jumpStyle': 'arc', 'jumpSize': 12})
        pts = ''.join('<mxPoint x="%s" y="%s"/>' % (p[0], p[1]) for p in e.get('points', []))
        pts = '<Array as="points">%s</Array>' % pts if pts else ''
        eid = e.get('id', 'e%d' % (i + 1))
        cells.append('<mxCell id="%s" value="" style="%s" edge="1" parent="1" source="%s" target="%s"'
                     ' vlsit_pbd_kind="%s"%s><mxGeometry relative="1" as="geometry">%s</mxGeometry></mxCell>'
                     % (eid, style_text(s), e['from'], e['to'], e.get('kind', 'bus'), meta(entry, eid), pts))
    for i, b in enumerate(spec.get('boundaries', [])):
        cells.append('<mxCell id="bnd%d" value="" style="endArrow=none;html=1;rounded=0;fontSize=18;strokeWidth=2;'
                     'endFill=0;dashed=1;strokeColor=#000000;" edge="1" parent="1" vlsit_pbd_boundary="1">'
                     '<mxGeometry relative="1" as="geometry"><mxPoint x="%s" y="%s" as="sourcePoint"/>'
                     '<mxPoint x="%s" y="%s" as="targetPoint"/></mxGeometry></mxCell>'
                     % (i + 1, b[0], b[1], b[2], b[3]))
    model = ('<mxGraphModel dx="1600" dy="1200" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" '
             'arrows="1" fold="1" page="0" pageScale="1" pageWidth="1654" pageHeight="1169" math="0" shadow="0">'
             '<root>%s</root></mxGraphModel>' % ''.join(cells))
    ET.fromstring(model)
    page_id = 'pbd_' + re.sub(r'[^A-Za-z0-9]+', '_', spec['page'])
    return '<diagram id="%s" name="%s">%s</diagram>' % (page_id, html.escape(spec['page'], quote=True), model)


def action_generate(args):
    spec = json.loads(Path(args.spec).read_text(encoding='utf-8'))
    if args.page:
        spec['page'] = args.page
    ids = [n['id'] for n in spec['nodes']]
    if len(ids) != len(set(ids)):
        print('ERROR: duplicated node id in spec')
        return 1
    for e in spec.get('edges', []):
        if e['from'] not in ids or e['to'] not in ids:
            print('ERROR: edge %s -> %s names an unknown node' % (e['from'], e['to']))
            return 1
    sha, templates = load_library(args.library)
    page = build_page(spec, sha, templates)
    name_attr = 'name="%s"' % html.escape(spec['page'], quote=True)
    if args.new_file:
        out = Path(args.new_file)
        if out.exists() and not args.force:
            print('ERROR: %s already exists; pass --force to overwrite it' % out)
            return 1
        out.write_text('<mxfile host="vlsit">%s</mxfile>' % page, encoding='utf-8', newline='')
        print('OK: wrote page "%s" to new file %s' % (spec['page'], out))
        return 0
    target = Path(args.into)
    if not target.is_file():
        print('ERROR: %s not found' % target)
        return 1
    text = target.read_text(encoding='utf-8')
    pattern = re.compile(r'<diagram\b[^>]*%s[^>]*>.*?</diagram>' % re.escape(name_attr), re.S)
    if pattern.search(text) and not args.force:
        print('ERROR: page "%s" already exists in %s; pass --force to replace it' % (spec['page'], target))
        return 1
    stamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    backup = target.with_name('%s.bak_%s%s' % (target.stem, stamp, target.suffix))
    shutil.copy2(target, backup)
    if pattern.search(text):
        text = pattern.sub(lambda _m: page, text, count=1)
        verb = 'replaced'
    else:
        pos = text.rindex('</mxfile>')
        text = text[:pos] + page + text[pos:]
        verb = 'added'
    ET.fromstring(text.encode('utf-8'))
    target.write_text(text, encoding='utf-8', newline='')
    print('OK: %s page "%s" in %s (backup %s)' % (verb, spec['page'], target, backup.name))
    return 0


# ----------------------------------------------------------------- read page
def read_page(path, page_name):
    root = ET.parse(path).getroot()
    pages = list(root.iter('diagram'))
    for d in pages:
        if d.get('name') == page_name:
            model = d.find('mxGraphModel')
            if model is None:
                raise ValueError('page "%s" is compressed; save it uncompressed in draw.io first' % page_name)
            return d, model
    raise ValueError('page "%s" not found; pages: %s' % (page_name, ', '.join(p.get('name', '') for p in pages)))


LOCAL_SUFFIXES = ('CFGBUS', 'SBUS', 'PBUS', 'CSR', 'CRM')


def char_width(ch):
    """Width of one character as a fraction of the font size (Helvetica-like, for R-018)."""
    if ch.isupper() or ch in 'mwMW@%':
        return 0.68
    if ch.isdigit() or ch in '_#$&?':
        return 0.56
    if ch.islower():
        return 0.52
    if ch == ' ':
        return 0.28
    return 0.36


def word_width(word, size=FONT):
    return sum(char_width(ch) for ch in word) * size


def label_lines(value):
    text = html.unescape(re.sub(r'<br\s*/?>|</div>|</p>', '\n', value or '', flags=re.I))
    text = re.sub(r'<[^>]+>', '', text)
    return [ln.strip() for ln in text.split('\n') if ln.strip()]


def text_bbox(geo, style, value):
    """Estimate the rendered box of a text cell inside its geometry."""
    x, y, w, h = geo
    size = float(style.get('fontSize') or FONT)
    lines = label_lines(value)
    if not lines:
        return None
    cw = CHAR_W * size
    n_lines, width = 0, 0.0
    for ln in lines:
        lw = len(ln) * cw
        wraps = max(1, math.ceil(lw / max(w, 1.0))) if style.get('whiteSpace') == 'wrap' else 1
        n_lines += wraps
        width = max(width, min(lw, w) if wraps > 1 else lw)
    height = n_lines * LINE_H * size
    align, valign = style.get('align', 'center'), style.get('verticalAlign', 'middle')
    bx = x if align == 'left' else (x + w - width if align == 'right' else x + (w - width) / 2.0)
    by = y if valign == 'top' else (y + h - height if valign == 'bottom' else y + (h - height) / 2.0)
    return (bx, by, width, height)


def collect(model):
    cells = {c.get('id'): c for c in model.iter('mxCell')}
    geos = {}

    def absolute(cid):
        if cid in geos:
            return geos[cid]
        c = cells[cid]
        g = c.find('mxGeometry')
        x, y = float(g.get('x', 0)), float(g.get('y', 0))
        parent = c.get('parent')
        if parent in cells and cells[parent].get('vertex') == '1':
            px, py, _, _ = absolute(parent)
            x, y = x + px, y + py
        geos[cid] = (x, y, float(g.get('width', 0)), float(g.get('height', 0)))
        return geos[cid]

    vertices = [c for c in cells.values() if c.get('vertex') == '1' and c.find('mxGeometry') is not None]
    for c in vertices:
        absolute(c.get('id'))
    return cells, vertices, geos


def edge_path(cell, geos):
    s = style_map(cell.get('style'))
    g = cell.find('mxGeometry')
    pts = []
    arr = g.find('Array') if g is not None else None
    mids = [(float(p.get('x', 0)), float(p.get('y', 0))) for p in arr.iter('mxPoint')] if arr is not None else []

    def anchor(cid, kx, ky, role):
        if cid in geos:
            x, y, w, h = geos[cid]
            fx, fy = s.get(kx), s.get(ky)
            if fx is None or fy is None:
                return None
            return (x + float(fx) * w, y + float(fy) * h)
        for p in (g.iter('mxPoint') if g is not None else []):
            if p.get('as') == role:
                return (float(p.get('x', 0)), float(p.get('y', 0)))
        return None

    a = anchor(cell.get('source'), 'exitX', 'exitY', 'sourcePoint')
    b = anchor(cell.get('target'), 'entryX', 'entryY', 'targetPoint')
    if a is None or b is None:
        return None
    pts = [a] + mids + [b]
    return pts


def overlap(a, b, tol=1.0):
    return (a[0] + tol < b[0] + b[2] and b[0] + tol < a[0] + a[2] and
            a[1] + tol < b[1] + b[3] and b[1] + tol < a[1] + a[3])


def contains(outer, inner, tol=1.0):
    return (outer[0] - tol <= inner[0] and outer[1] - tol <= inner[1] and
            inner[0] + inner[2] <= outer[0] + outer[2] + tol and inner[1] + inner[3] <= outer[1] + outer[3] + tol)


def seg_hits_rect(p, q, r, tol=1.0):
    """True if segment p-q passes through the interior of rectangle r (Liang-Barsky clip)."""
    x0, y0, x1, y1 = r[0] + tol, r[1] + tol, r[0] + r[2] - tol, r[1] + r[3] - tol
    if x1 <= x0 or y1 <= y0:
        return False
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for pv, qv in ((-dx, p[0] - x0), (dx, x1 - p[0]), (-dy, p[1] - y0), (dy, y1 - p[1])):
        if pv == 0:
            if qv < 0:
                return False
        else:
            t = qv / pv
            if pv < 0:
                t0 = max(t0, t)
            else:
                t1 = min(t1, t)
    return t0 < t1


def seg_cross(p, q, a, b):
    def orient(u, v, w):
        return (v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0])
    d1, d2, d3, d4 = orient(a, b, p), orient(a, b, q), orient(p, q, a), orient(p, q, b)
    return d1 * d2 < 0 and d3 * d4 < 0


def name_of(cell):
    lines = label_lines(cell.get('value'))
    return '%s "%s"' % (cell.get('id'), ' '.join(lines)[:40]) if lines else cell.get('id')


# ----------------------------------------------------------------- check
def action_check(args):
    skip = set(args.skip or [])
    try:
        _diagram, model = read_page(args.drawio, args.page)
    except (ValueError, ET.ParseError, OSError) as exc:
        print('ERROR: %s' % exc)
        return 1
    cells, vertices, geos = collect(model)
    edges = [c for c in cells.values() if c.get('edge') == '1']
    errors, warns = [], []

    def is_boundary(c):
        s = style_map(c.get('style'))
        return c.get('vlsit_pbd_boundary') == '1' or (
            s.get('endArrow') == 'none' and s.get('dashed') == '1' and not c.get('source') and not c.get('target'))

    boundaries = [c for c in edges if is_boundary(c)]
    connectors = [c for c in edges if not is_boundary(c)]

    # R-008 library styles
    if 'library' not in skip:
        try:
            sha, templates = load_library(args.library)
        except (FileNotFoundError, ValueError) as exc:
            print('ERROR: %s' % exc)
            return 3
        for c in vertices + connectors:
            entry = c.get('vlsit_library_entry')
            if entry is None:
                errors.append('R-008 %s is not a library clone' % name_of(c))
                continue
            entry = int(entry)
            if c.get('vlsit_library_sha256') != sha or entry not in templates:
                errors.append('R-008 %s has a wrong library hash or entry' % name_of(c))
                continue
            tpl, cur = style_map(templates[entry][1]), style_map(c.get('style'))
            changed = sorted(k for k in set(tpl) | set(cur)
                             if k not in EDITABLE and tpl.get(k, '<absent>') != cur.get(k, '<absent>'))
            if changed:
                errors.append('R-008 %s changes protected style keys: %s' % (name_of(c), ', '.join(changed)))
            if cur.get('fontColor', '#000000').lower() not in BLACK | {GRAY['fontColor']} \
                    or str(cur.get('fontSize', '18')) != '18':
                errors.append('R-008 %s text is not black (or R-015 gray) 18 px' % name_of(c))
            if cur.get('strokeColor', '#000000').lower() not in BLACK | {'none', GRAY['strokeColor']}:
                errors.append('R-008 %s border is not black (or R-015 gray)' % name_of(c))
            if cur.get('fillColor', 'none').lower() not in WHITE | {'none', GRAY['fillColor']}:
                errors.append('R-008 %s fill is not white, transparent or R-015 gray' % name_of(c))

    # R-011 one-way arrows
    spec_dir, spec = {}, {}
    if args.spec:
        spec = json.loads(Path(args.spec).read_text(encoding='utf-8'))
        spec_dir = {(e['from'], e['to']) for e in spec.get('edges', [])}
    for c in connectors:
        s = style_map(c.get('style'))
        if s.get('startArrow', 'none') != 'none':
            errors.append('R-011 %s has two arrowheads' % name_of(c))
        if s.get('endArrow', 'classic') == 'none':
            warns.append('R-011 %s has no arrowhead' % name_of(c))
        if spec_dir and c.get('source') and (c.get('source'), c.get('target')) not in spec_dir:
            errors.append('R-011 connector %s -> %s differs from the spec direction'
                          % (c.get('source'), c.get('target')))

    # R-009 connector length, R-010 connectors through shapes or texts
    texts = {}
    for v in vertices:
        st = style_map(v.get('style'))
        if 'text' in st:
            bb = text_bbox(geos[v.get('id')], st, v.get('value'))
            if bb:
                texts[v.get('id')] = bb
    shapes = {v.get('id'): geos[v.get('id')] for v in vertices
              if 'text' not in style_map(v.get('style')) and 'group' not in style_map(v.get('style'))}
    paths = {}
    for c in connectors:
        path = edge_path(c, geos)
        if path is None:
            warns.append('R-009 %s: cannot compute the path (no exit/entry anchors)' % name_of(c))
            continue
        paths[c.get('id')] = path
        length = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(path, path[1:]))
        if length < MIN_CONNECTOR:
            errors.append('R-009 connector %s -> %s is %.0f px (< %.0f)'
                          % (c.get('source'), c.get('target'), length, MIN_CONNECTOR))
        ends = [geos[k] for k in (c.get('source'), c.get('target')) if k in geos]
        for sid, r in shapes.items():
            if sid in (c.get('source'), c.get('target')) or any(contains(r, e) for e in ends):
                continue
            if any(seg_hits_rect(a, b, r) for a, b in zip(path, path[1:])):
                errors.append('R-010 connector %s -> %s passes through %s'
                              % (c.get('source'), c.get('target'), name_of(cells[sid])))
        for tid, r in texts.items():
            if any(seg_hits_rect(a, b, r) for a, b in zip(path, path[1:])):
                errors.append('R-010 connector %s -> %s crosses text %s'
                              % (c.get('source'), c.get('target'), name_of(cells[tid])))

    # R-016 crossings: few per connector, each one drawn with a jump arc on the later connector
    order_e = {c.get('id'): i for i, c in enumerate(connectors)}
    segs = {cid: list(zip(pth, pth[1:])) for cid, pth in paths.items()}
    crossings = {cid: 0 for cid in paths}
    total = 0

    def shares_end(c1, c2):
        return bool({c1.get('source'), c1.get('target')} & {c2.get('source'), c2.get('target')})

    cids = list(paths)
    for i, a in enumerate(cids):
        for b in cids[i + 1:]:
            ca, cb = cells[a], cells[b]
            hit = any(seg_cross(p, q, u, v) for p, q in segs[a] for u, v in segs[b])
            if not hit or shares_end(ca, cb):
                continue
            crossings[a] += 1
            crossings[b] += 1
            total += 1
            later = ca if order_e[a] > order_e[b] else cb
            if style_map(later.get('style')).get('jumpStyle', 'none') == 'none':
                errors.append('R-016 connectors %s and %s cross without a jump arc'
                              % (name_of(ca), name_of(cb)))
    for cid, n in crossings.items():
        if n > MAX_CROSSINGS:
            errors.append('R-016 connector %s crosses %d other connectors (max %d)'
                          % (name_of(cells[cid]), n, MAX_CROSSINGS))

    # R-017 routing: at most 4 bends, straight between facing shapes, no merged or crowded lines
    for cid, pth in paths.items():
        c = cells[cid]
        bends = sum(1 for p0, p1, p2 in zip(pth, pth[1:], pth[2:])
                    if abs((p1[0] - p0[0]) * (p2[1] - p1[1]) - (p1[1] - p0[1]) * (p2[0] - p1[0])) > 1e-6)
        if bends > MAX_BENDS:
            errors.append('R-017 connector %s has %d bends (max %d)' % (name_of(c), bends, MAX_BENDS))
        sa, ta = geos.get(c.get('source')), geos.get(c.get('target'))
        if sa and ta and bends:
            lo, hi = max(sa[1], ta[1]), min(sa[1] + sa[3], ta[1] + ta[3])
            left, right = (sa, ta) if sa[0] < ta[0] else (ta, sa)
            gap_x = right[0] - (left[0] + left[2])
            if hi - lo > 1 and gap_x > 0:
                y = (lo + hi) / 2.0
                p0, p1 = (left[0] + left[2], y), (right[0], y)
                blocked = any(seg_hits_rect(p0, p1, r) for k, r in shapes.items()
                              if k not in (c.get('source'), c.get('target')) and not contains(r, sa) and not contains(r, ta))
                if not blocked:
                    errors.append('R-017 connector %s bends although its two shapes face each other' % name_of(c))
    for i, a in enumerate(cids):
        for b in cids[i + 1:]:
            for p, q in segs[a]:
                for u, v in segs[b]:
                    if p[1] == q[1] and u[1] == v[1]:          # both horizontal
                        d = abs(p[1] - u[1])
                        ov = min(max(p[0], q[0]), max(u[0], v[0])) - max(min(p[0], q[0]), min(u[0], v[0]))
                    elif p[0] == q[0] and u[0] == v[0]:        # both vertical
                        d = abs(p[0] - u[0])
                        ov = min(max(p[1], q[1]), max(u[1], v[1])) - max(min(p[1], q[1]), min(u[1], v[1]))
                    else:
                        continue
                    if ov > 1 and d < MIN_PARALLEL:
                        errors.append('R-017 connectors %s and %s run %.0f px apart over %.0f px (merged or crowded)'
                                      % (name_of(cells[a]), name_of(cells[b]), d, ov))
                        break
                else:
                    continue
                break

    # R-018 every label fits inside its shape
    for sid, rs in shapes.items():
        lines = label_lines(cells[sid].get('value'))
        size = float(style_map(cells[sid].get('style')).get('fontSize') or FONT)
        for ln in lines:
            for word in ln.split():
                if word_width(word, size) > rs[2] - 2 * LABEL_PAD:
                    errors.append('R-018 "%s" in %s is about %.0f px wide; the shape is %.0f px'
                                  % (word, name_of(cells[sid]), word_width(word, size), rs[2]))

    # R-019 every solid box takes part in at least one connection
    linked = {c.get('source') for c in connectors} | {c.get('target') for c in connectors}
    for sid, rs in shapes.items():
        v = cells[sid]
        st = style_map(v.get('style'))
        if sid in linked or st.get('dashed') == '1' or v.get('vlsit_pbd_physical') == '1' \
                or label_lines(v.get('value'))[:1] == ['Notes'] or any(contains(rs, r) for k, r in shapes.items() if k != sid) \
                or any(k in linked and contains(r, rs) and not cells[k].get('vlsit_pbd_physical') == '1'
                       for k, r in shapes.items() if k != sid):
            continue
        warns.append('R-019 %s has no connector; connect it or say why in the Notes panel' % name_of(v))

    # R-010 a filled shape must not be drawn above a shape it contains
    order = {c.get('id'): i for i, c in enumerate(model.iter('mxCell'))}
    for a, ra in shapes.items():
        if style_map(cells[a].get('style')).get('fillColor', 'none').lower() == 'none':
            continue
        for b, rb in shapes.items():
            if a != b and contains(ra, rb) and not contains(rb, ra) and order[a] > order[b]:
                errors.append('R-010 filled shape %s is drawn above %s and hides it' % (name_of(cells[a]), name_of(cells[b])))

    # R-010 overlaps between shapes and texts
    sids = list(shapes)
    for i, a in enumerate(sids):
        for b in sids[i + 1:]:
            ra, rb = shapes[a], shapes[b]
            if overlap(ra, rb) and not contains(ra, rb) and not contains(rb, ra):
                errors.append('R-010 shapes %s and %s overlap' % (name_of(cells[a]), name_of(cells[b])))
    tids = list(texts)
    for i, t in enumerate(tids):
        rt = texts[t]
        for sid, rs in shapes.items():
            if overlap(rt, rs) and not contains(rs, rt):
                errors.append('R-010 text %s overlaps shape %s' % (name_of(cells[t]), name_of(cells[sid])))
        for u in tids[i + 1:]:
            if overlap(rt, texts[u]):
                errors.append('R-010 texts %s and %s overlap' % (name_of(cells[t]), name_of(cells[u])))
    for sid, rs in shapes.items():
        st = style_map(cells[sid].get('style'))
        lines = label_lines(cells[sid].get('value'))
        if lines and len(lines) * LINE_H * float(st.get('fontSize') or FONT) > rs[3] + 1:
            warns.append('R-010 label of %s may overflow its box' % name_of(cells[sid]))

    # R-006 inter-block connectors must cross an async boundary
    frames = {v.get('id'): geos[v.get('id')] for v in vertices if v.get('vlsit_pbd_physical') == '1'}
    if frames:
        def frame_of(cid):
            if cid not in geos:
                return None
            hits = [f for f, r in frames.items() if contains(r, geos[cid])]
            return min(hits, key=lambda f: frames[f][2] * frames[f][3]) if hits else None
        lines = [edge_path(b, geos) for b in boundaries]
        for c in connectors:
            fa, fb = frame_of(c.get('source')), frame_of(c.get('target'))
            if fa == fb or c.get('id') not in paths:
                continue
            path = paths[c.get('id')]
            if not any(ln and seg_cross(p, q, ln[0], ln[-1]) for p, q in zip(path, path[1:]) for ln in lines):
                errors.append('R-006 connector %s -> %s links two blocks without crossing an async boundary'
                              % (c.get('source'), c.get('target')))
    else:
        warns.append('R-006 skipped: no frame is marked physical (vlsit_pbd_physical)')

    # R-004 generic structure items
    labels = ' | '.join(' '.join(label_lines(v.get('value'))) for v in vertices)
    # R-015 outside parts gray, inside parts white
    rblock = dict(spec.get('block') or {})
    if args.block_frame:
        rblock['frame'] = args.block_frame
    if rblock.get('frame') in geos:
        fr = geos[rblock['frame']]
        for sid, rs in shapes.items():
            v = cells[sid]
            if sid == rblock['frame'] or label_lines(v.get('value'))[:1] == ['Notes']:
                continue
            fill = style_map(v.get('style')).get('fillColor', 'none').lower()
            inside = contains(fr, rs)
            if inside and fill == GRAY['fillColor']:
                errors.append('R-015 %s is inside the block but drawn gray' % name_of(v))
            elif not inside and fill != GRAY['fillColor'] and v.get('vlsit_pbd_outside') != '0':
                errors.append('R-015 %s is outside the block but not gray' % name_of(v))
    else:
        warns.append('R-015 skipped: no block frame (spec "block" or --block-frame)')

    for item, pattern in (('async bridge', r'(^|\W)async bridge(\W|$)'), ('<block>CRM', r'\w*CRM\b'),
                          ('<block>CSR', r'\w*CSR\b'), ('Notes', r'(^|\W)Notes(\W|$)'), ('P', r'(^|\W)P(\W|$)')):
        if not re.search(pattern, labels, re.I if item in ('async bridge', 'Notes') else 0):
            warns.append('R-004 no "%s" found on the page' % item)

    # R-014 block-local names: <block>CSR, <block>CRM, <block>SBUS, <block>CFGBUS, <block>PBUS
    block = dict(spec.get('block') or {})
    if args.block:
        block['name'] = args.block
    if args.block_frame:
        block['frame'] = args.block_frame
    if not block.get('name') or not block.get('frame'):
        warns.append('R-014 skipped: no block name and frame (spec "block" or --block/--block-frame)')
    elif block['frame'] not in geos:
        errors.append('R-014 block frame "%s" is not on the page' % block['frame'])
    else:
        outer = geos[block['frame']]
        for v in vertices:
            vid = v.get('id')
            lines = label_lines(v.get('value'))
            if vid == block['frame'] or not lines or not contains(outer, geos[vid]):
                continue
            token = re.split(r'[\s(]', lines[0])[0]
            m = re.fullmatch(r'([A-Za-z0-9_]*?)(%s)' % '|'.join(LOCAL_SUFFIXES), token)
            if m and m.group(1) != block['name']:
                errors.append('R-014 "%s" (%s) in block %s must be named "%s%s"'
                              % (token, vid, block['name'], block['name'], m.group(2)))
    if not boundaries:
        warns.append('R-004 no async boundary line found')

    for line in errors[:args.max_lines]:
        print('ERROR ' + line)
    for line in warns[:args.max_lines]:
        print('WARN  ' + line)
    hidden = max(0, len(errors) - args.max_lines) + max(0, len(warns) - args.max_lines)
    if hidden:
        print('... %d more lines not shown (raise --max-lines)' % hidden)
    print('RESULT: %s (%d errors, %d warnings, %d shapes, %d connectors, %d boundaries, %d crossings)'
          % ('PASS' if not errors else 'FAIL', len(errors), len(warns), len(vertices), len(connectors),
             len(boundaries), total))
    return 0 if not errors else 1


# ----------------------------------------------------------------- render
def find_drawio(explicit):
    candidates = [explicit] if explicit else []
    local = os.environ.get('LOCALAPPDATA', '')
    candidates += [
        os.path.join(local, 'Programs', 'draw.io', 'draw.io.exe') if local else '',
        r'C:\Program Files\draw.io\draw.io.exe',
        '/Applications/draw.io.app/Contents/MacOS/draw.io',
        shutil.which('drawio') or '', shutil.which('draw.io') or '',
    ]
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def action_render(args):
    exe = find_drawio(args.drawio_exe)
    if not exe:
        print('NOT READY: draw.io desktop not found; install it or pass --drawio-exe')
        return 3
    out = Path(args.out)
    if out.exists() and not args.force:
        print('ERROR: %s already exists; pass --force to overwrite it' % out)
        return 1
    try:
        diagram, _model = read_page(args.drawio, args.page)
    except (ValueError, ET.ParseError, OSError) as exc:
        print('ERROR: %s' % exc)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        single = Path(tmp) / 'page.drawio'
        single.write_text('<mxfile>%s</mxfile>' % ET.tostring(diagram, encoding='unicode'), encoding='utf-8')
        tmp_png = Path(tmp) / 'page.png'
        cmd = [exe, '-x', '-f', 'png', '-s', str(args.scale), '-o', str(tmp_png), str(single)]
        if sys.platform.startswith('linux'):
            cmd.insert(1, '--no-sandbox')
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print('ERROR: draw.io export failed: %s' % exc)
            return 1
        if not tmp_png.is_file():
            print('ERROR: draw.io produced no PNG')
            return 1
        shutil.copyfile(tmp_png, out)
    print('OK: rendered page "%s" to %s' % (args.page, out))
    return 0


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='action', required=True)
    g = sub.add_parser('generate', help='build a draw.io page from a spec JSON')
    g.add_argument('spec', help='spec JSON (see reference/vlsit_spec_format.md)')
    where = g.add_mutually_exclusive_group(required=True)
    where.add_argument('--new-file', help='write a new .drawio file')
    where.add_argument('--into', help='add the page to an existing .drawio file (a backup is written first)')
    g.add_argument('--page', help='page name; overrides "page" of the spec')
    g.add_argument('--library', help='path to %s' % LIB_NAME)
    g.add_argument('--force', action='store_true', help='overwrite the new file or replace a page of the same name')
    c = sub.add_parser('check', help='check one page of a .drawio file')
    c.add_argument('drawio')
    c.add_argument('--page', required=True)
    c.add_argument('--spec', help='spec JSON, to compare connector directions')
    c.add_argument('--library', help='path to %s' % LIB_NAME)
    c.add_argument('--block', help='block name for R-014 (overrides "block.name" of the spec)')
    c.add_argument('--block-frame', help='id of the block frame for R-014 (overrides "block.frame" of the spec)')
    c.add_argument('--skip', nargs='*', choices=['library'], help='skip a check group (legacy pages)')
    c.add_argument('--max-lines', type=int, default=40)
    r = sub.add_parser('render', help='export one page to PNG with draw.io desktop')
    r.add_argument('drawio')
    r.add_argument('--page', required=True)
    r.add_argument('--out', required=True)
    r.add_argument('--scale', type=float, default=1.0)
    r.add_argument('--drawio-exe', help='path to the draw.io executable')
    r.add_argument('--force', action='store_true', help='overwrite an existing PNG')
    args = parser.parse_args()
    try:
        return {'generate': action_generate, 'check': action_check, 'render': action_render}[args.action](args)
    except (FileNotFoundError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print('ERROR: %s' % exc)
        return 1


if __name__ == '__main__':
    sys.exit(main())
