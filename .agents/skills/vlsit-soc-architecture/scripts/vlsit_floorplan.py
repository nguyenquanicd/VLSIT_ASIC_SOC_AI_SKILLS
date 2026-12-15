#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_floorplan.py
# Function : Check the placement of an SoC architecture and draw the to-scale Draft Floorplan page for vlsit-soc-architecture
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Draft Floorplan page of an SoC architecture: a to-scale picture of the physical placement.

The page shows the die with its IO ring and pad groups, the physical blocks in their core positions, the hard
macros, memory banks and CPU cores inside them, the bus spines, the routing channels, the async bridge halves on
the edges that face a bus, a legend, the assumption table, the area table and the notes. All geometry is in mm,
origin at the top-left corner of the core, y downwards. Imported by vlsit_soc_architecture.py.
"""
import html
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

PAGE = 'Draft Floorplan'
EPS = 0.02                       # mm: two edges closer than this touch
IO_RING_MM = 0.3                 # default width of the IO ring (assumption)
PAD_PITCH_UM = 60                # default pad pitch (assumption)
EDGES = ('N', 'S', 'E', 'W')
# block fill by kind; an unknown kind takes 'other'
FILL = {'cpu': '#a9d18e', 'accel': '#00b050', 'secure': '#bf9000', 'bus': '#c55a11', 'dram': '#9dc3e6',
        'mem': '#ffe699', 'peri': '#bdd7ee', 'media': '#c5e0b4', 'analog': '#d9d9d9', 'other': '#e2f0d9'}
# fill and text colour of a region inside a block
REGION = {'macro': ('#bfbfbf', '#000000'), 'memory': ('#ffffff', '#000000'), 'core': ('#548235', '#ffffff'),
          'logic': ('#ffffff', '#000000'), 'hub': ('#f4b183', '#000000')}
PAD_FILL, BRIDGE_FILL, DIE_FILL, CHANNEL_FILL = '#bfbfbf', '#ffff00', '#f2f2f2', '#d9d9d9'


# ------------------------------------------------------------------ geometry
def rects_of(block, placed):
    """All rectangles of a block: the main one and, for a rectilinear block, its extra ones."""
    return [tuple(placed)] + [tuple(r) for r in block.get('place_extra', [])]


def size(r):
    return (r[2] - r[0]) * (r[3] - r[1])


def overlap(a, b):
    return min(a[2], b[2]) - max(a[0], b[0]) > 1e-6 and min(a[3], b[3]) - max(a[1], b[1]) > 1e-6


def inside(r, outer, tol=EPS):
    return r[0] >= outer[0] - tol and r[1] >= outer[1] - tol and r[2] <= outer[2] + tol and r[3] <= outer[3] + tol


def shared_edge(a, b):
    """(side of a that faces b, start, end of the shared segment), or None when they do not abut."""
    for side, near, lo, hi in (('E', abs(a[2] - b[0]), 1, 3), ('W', abs(a[0] - b[2]), 1, 3),
                               ('S', abs(a[3] - b[1]), 0, 2), ('N', abs(a[1] - b[3]), 0, 2)):
        start, end = max(a[lo], b[lo]), min(a[hi], b[hi])
        if near <= EPS and end - start > EPS:
            return side, start, end
    return None


def touches(rects, edge, W, H):
    at = {'N': lambda r: r[1] <= EPS, 'S': lambda r: r[3] >= H - EPS,
          'W': lambda r: r[0] <= EPS, 'E': lambda r: r[2] >= W - EPS}[edge]
    return [r for r in rects if at(r)]


# ------------------------------------------------------------------ pads
def pad_groups(ctx):
    """Place every pad group on its edge. Returns ([group with 'from' and 'to'], errors, warnings)."""
    arch, W, H = ctx['arch'], ctx['W'], ctx['H']
    pitch = arch.get('die', {}).get('pad_pitch_um', PAD_PITCH_UM) / 1000.0
    err, warn, out = [], [], []
    for edge in EDGES:
        limit = W if edge in 'NS' else H
        along = (0, 2) if edge in 'NS' else (1, 3)
        groups = []
        for p in arch.get('pads', []):
            if p.get('edge') != edge:
                continue
            length = p.get('count', 0) * pitch
            if length <= 0:
                err.append('pads %s on edge %s: count is missing' % (p.get('label'), edge))
                continue
            centre = limit / 2.0
            name = p.get('block')
            if name:
                if name not in ctx['rects']:
                    err.append('pads %s: unknown block %s' % (p.get('label'), name))
                    continue
                hit = touches(ctx['rects'][name], edge, W, H)
                if not hit:
                    warn.append('floorplan: %s has pads on edge %s but does not touch it' % (name, edge))
                base = hit or ctx['rects'][name]
                centre = (min(r[along[0]] for r in base) + max(r[along[1]] for r in base)) / 2.0
            start = p['at_mm'] if p.get('at_mm') is not None else centre - length / 2.0
            groups.append(dict(p, length=length, start=max(0.0, min(start, limit - length))))
        total = sum(g['length'] for g in groups)
        if total > limit + EPS:
            err.append('floorplan: edge %s needs %.2f mm of pads and has %.2f mm (pad limited)' % (edge, total, limit))
            continue
        groups.sort(key=lambda g: g['start'])
        cursor = 0.0
        for g in groups:                      # push right so that groups do not overlap
            g['from'] = max(g['start'], cursor)
            cursor = g['from'] + g['length']
        end = limit
        for g in reversed(groups):            # then pull back the ones pushed off the edge
            g['from'] = min(g['from'], end - g['length'])
            end = g['from']
            g['to'] = g['from'] + g['length']
        out += groups
    return out, err, warn


# ------------------------------------------------------------------ regions inside a block
def slice_and_dice(items, r):
    """items [(area, data)] fill rectangle r, each in proportion to its area."""
    if len(items) == 1:
        return [(r, items[0][1])]
    total = sum(a for a, _ in items)
    head, k = 0.0, 0
    while k < len(items) - 1 and head + items[k][0] / 2.0 < total / 2.0:
        head += items[k][0]
        k += 1
    if k == 0:
        head, k = items[0][0], 1
    f = head / total
    if r[2] - r[0] >= r[3] - r[1]:
        cut = r[0] + (r[2] - r[0]) * f
        first, second = (r[0], r[1], cut, r[3]), (cut, r[1], r[2], r[3])
    else:
        cut = r[1] + (r[3] - r[1]) * f
        first, second = (r[0], r[1], r[2], cut), (r[0], cut, r[2], r[3])
    return slice_and_dice(items[:k], first) + slice_and_dice(items[k:], second)


def regions_of(ctx, block, S):
    """Explicit 'regions' of a block, or regions derived from its hard macros, memories and CPU cores."""
    if block.get('regions') is not None:
        return [dict(g, rect=tuple(g['rect'])) for g in block['regions']], []
    main = max(ctx['rects'][block['name']], key=size)
    band = min(40.0 / S, (main[3] - main[1]) * 0.35)       # room for the two-line block label
    free = [main[0] + 0.04, main[1] + band, main[2] - 0.04, main[3] - 0.04]
    if free[2] - free[0] <= 0.1 or free[3] - free[1] <= 0.1:
        return [], []
    warn, out = [], []
    # hard macros: along the die edge of the block's pads, else the first die edge it touches
    pads = [p['edge'] for p in ctx['arch'].get('pads', []) if p.get('block') == block['name'] and p.get('edge') in EDGES]
    edge = next((e for e in pads + list('WENS') if touches([main], e, ctx['W'], ctx['H'])), 'W')
    macros = [(ip.get('qty', 1) * ip['macro_mm2'], ip) for ip in block.get('ips', []) if ip.get('macro_mm2')]
    if macros:
        area = sum(a for a, _ in macros)
        vertical = edge in 'WE'
        length = (free[3] - free[1]) if vertical else (free[2] - free[0])
        depth = min(area / length if area > length * length / 6 else math.sqrt(area / len(macros)),
                    (free[2] - free[0]) if vertical else (free[3] - free[1]))
        used = min(length, area / depth)
        strip = list(free)
        if edge == 'W':
            strip = [free[0], free[1], free[0] + depth, free[1] + used]
            free[0] += depth + 0.04
        elif edge == 'E':
            strip = [free[2] - depth, free[1], free[2], free[1] + used]
            free[2] -= depth + 0.04
        elif edge == 'N':
            strip = [free[0], free[1], free[0] + used, free[1] + depth]
            free[1] += depth + 0.04
        else:
            strip = [free[0], free[3] - depth, free[0] + used, free[3]]
            free[3] -= depth + 0.04
        for r, ip in slice_and_dice(sorted(macros, key=lambda t: -t[0]), tuple(strip)):
            out.append({'name': ip['name'], 'kind': 'macro', 'rect': r})
    # memories and CPU cores fill the lower part of what is left, to scale
    e = ctx['est']
    soft = []
    for ip in block.get('ips', []):
        q = ip.get('qty', 1)
        if ip.get('sram_kb'):
            area = q * ip['sram_kb'] * 8 / 1024.0 * (e['sram_mm2_per_mbit'] or 0) * (1 + e['sram_halo'])
            banks = max(1, min(4, int(math.ceil(area / 1.5))))
            for k in range(banks):
                label = '%s %s' % (ip['name'], 'bank %d' % k if banks > 1 else '')
                soft.append((area / banks, {'name': label.strip(), 'kind': 'memory'}))
        elif re.search(r'cpu|core', ip.get('category', ''), re.I) and (ip.get('kge') or ip.get('area_um2')):
            um2 = ip['area_um2'] if ip.get('area_um2') is not None else ip['kge'] * 1000 * (e['ge_area_um2'] or 0)
            for k in range(q):
                soft.append((um2 / (e['util'] or 1) / 1e6, {'name': ip['name'], 'kind': 'core'}))
    soft = [t for t in soft if t[0] > 0]
    if soft and free[2] - free[0] > 0.1 and free[3] - free[1] > 0.1:
        need, room = sum(a for a, _ in soft), size(free)
        if need > room * 1.02:
            warn.append('floorplan: %s memories and cores need %.2f mm2, %.2f mm2 is free' % (block['name'], need, room))
        height = (free[3] - free[1]) * min(1.0, need / room)
        width = free[2] - free[0]
        low = min(18.0 / S, free[3] - free[1])       # a small memory keeps a readable height, to the same area
        if height < low:
            height, width = low, min(width, need / low)
        area_rect = (free[0], free[3] - height, free[0] + width, free[3])
        for r, data in slice_and_dice(sorted(soft, key=lambda t: -t[0]), area_rect):
            out.append(dict(data, rect=r))
    return out, warn


# ------------------------------------------------------------------ bridges
def bridges_of(ctx):
    """Block-side half of an async bridge: on the edge of a block that faces the bus of each of its ports."""
    by_name = {b['name']: b for b in ctx['arch'].get('blocks', [])}
    marks, warn = [], []
    for name, block in by_name.items():
        used = {}
        for port in block.get('ports', []):
            bus = port.get('bus')
            if bus not in ctx['rects'] or bus == name:
                continue
            found = None
            for a in ctx['rects'][name]:
                for b in ctx['rects'][bus]:
                    hit = shared_edge(a, b)
                    if hit and (not found or hit[2] - hit[1] > found[1][2] - found[1][1]):
                        found = (a, hit)
            if not found:
                warn.append('floorplan: %s does not abut its bus %s; the link needs a channel' % (name, bus))
                continue
            a, (side, start, end) = found
            key = (side, round(start, 3))
            k = used.get(key, 0)
            used[key] = k + 1
            length = min((end - start) * 0.3, 0.5)
            first = 0.2 if side == 'N' else 0.5      # the top edge carries the block label in its middle
            centre = start + (end - start) * (first + 0.32 * ((k + 1) // 2) * (1 if k % 2 or side == 'N' else -1))
            t = 0.07
            lo, hi = centre - length / 2.0, centre + length / 2.0
            rect = {'E': (a[2] - t, lo, a[2], hi), 'W': (a[0], lo, a[0] + t, hi),
                    'S': (lo, a[3] - t, hi, a[3]), 'N': (lo, a[1], hi, a[1] + t)}[side]
            marks.append(rect)
    return marks, list(dict.fromkeys(warn))


# ------------------------------------------------------------------ checks
def check(ctx):
    """Physical plausibility of the placement. Returns (errors, warnings)."""
    arch, W, H = ctx['arch'], ctx['W'], ctx['H']
    err, warn = [], []
    core = (0, 0, W, H)
    items = [(n, r) for n, rs in ctx['rects'].items() for r in rs]
    items += [('channel %s' % c.get('name'), tuple(c['rect'])) for c in arch.get('die', {}).get('channels', [])]
    for i, (n, r) in enumerate(items):
        if not inside(r, core, 1e-6):
            err.append('floorplan: %s %s outside the core %sx%s mm' % (n, list(r), W, H))
        for m, s in items[i + 1:]:
            if overlap(r, s):
                err.append('floorplan: %s overlaps %s' % (n, m))
    for b in arch.get('blocks', []):
        need = ctx['area'][b['name']]['per_inst_mm2']
        drawn = sum(size(r) for r in ctx['rects'][b['name']])
        if need > 0 and drawn < 0.9 * need:
            warn.append('floorplan: %s drawn %.2f mm2 < estimate %.2f mm2' % (b['name'], drawn, need))
        for g in b.get('regions', []) or []:
            if g.get('kind') not in REGION:
                err.append('floorplan: %s region %s has no kind of %s' % (b['name'], g.get('name'), '/'.join(REGION)))
            elif not any(inside(tuple(g['rect']), r) for r in ctx['rects'][b['name']]):
                err.append('floorplan: %s region %s is outside its block' % (b['name'], g.get('name')))
        warn += regions_of(ctx, b, 100.0)[1]
    for p in arch.get('pads', []):
        if p.get('edge') not in EDGES:
            err.append('pads %s: edge must be N, S, E or W' % p.get('label'))
    if not arch.get('pads'):
        warn.append('floorplan: no pads given; the pad ring is empty and the die may be pad limited')
    _, e, w = pad_groups(ctx)
    err += e
    warn += w + bridges_of(ctx)[1]
    return err, warn


# ------------------------------------------------------------------ page
class Page:
    def __init__(self):
        self.cells = []
        self.edges = []

    def edge(self, source, target, label, points, exit_frac, entry_frac):
        self.edges.append((source, target, label, points, exit_frac, entry_frac))

    def add(self, x, y, w, h, label='', **style):
        base = {'rounded': 0, 'whiteSpace': 'wrap', 'html': 1, 'fontSize': 12, 'fontColor': '#000000',
                'fillColor': '#ffffff', 'strokeColor': '#000000', 'strokeWidth': 1, 'align': 'center',
                'verticalAlign': 'middle'}
        base.update(style)
        self.cells.append((label, ''.join('%s=%s;' % kv for kv in base.items()),
                           (round(x, 1), round(y, 1), round(w, 1), round(h, 1))))
        return 'fp%d' % (len(self.cells) - 1)

    def text(self, x, y, w, h, label, size=12, **style):
        style.setdefault('align', 'left')
        self.add(x, y, w, h, label, fillColor='none', strokeColor='none', fontSize=size, **style)

    def model(self):
        model = ET.Element('mxGraphModel', dx='1600', dy='900', grid='1', gridSize='10', page='0', math='0')
        root = ET.SubElement(model, 'root')
        ET.SubElement(root, 'mxCell', id='0')
        ET.SubElement(root, 'mxCell', id='1', parent='0')
        for i, (label, style, (x, y, w, h)) in enumerate(self.cells):
            cell = ET.SubElement(root, 'mxCell', id='fp%d' % i, value=label, style=style, vertex='1', parent='1')
            ET.SubElement(cell, 'mxGeometry', {'x': str(x), 'y': str(y), 'width': str(w), 'height': str(h),
                                               'as': 'geometry'})
        for i, (source, target, label, points, ex, en) in enumerate(self.edges):
            style = 'html=1;rounded=0;strokeWidth=2;strokeColor=#000000;fontSize=12;labelBackgroundColor=#ffffff;'
            attr = {'id': 'e%d' % i, 'value': label, 'edge': '1', 'parent': '1'}
            style += ('edgeStyle=orthogonalEdgeStyle;jumpStyle=arc;jumpSize=10;endArrow=classic;endFill=1;'
                      'exitX=%.4f;exitY=%.4f;exitDx=0;exitDy=0;entryX=%.4f;entryY=%.4f;entryDx=0;entryDy=0;' % (ex + en))
            attr.update(source=source, target=target)
            cell = ET.SubElement(root, 'mxCell', dict(attr, style=style))
            geo = ET.SubElement(cell, 'mxGeometry', {'relative': '1', 'as': 'geometry'})
            if points:
                array = ET.SubElement(geo, 'Array', {'as': 'points'})
                for x, y in points:
                    ET.SubElement(array, 'mxPoint', {'x': str(round(x, 1)), 'y': str(round(y, 1))})
        return model


def table(title, head, rows):
    td = '<td style="border:1px solid #000000;padding:2px 5px;%s">%s</td>'
    out = '<b>%s</b><table style="border-collapse:collapse;text-align:left;">' % title
    if head:
        out += '<tr>' + ''.join(td % ('background-color:#d9d9d9;', '<b>%s</b>' % h) for h in head) + '</tr>'
    return out + ''.join('<tr>' + ''.join(td % ('', c) for c in r) + '</tr>' for r in rows) + '</table>'


def build(ctx):
    """Draw the page. ctx: arch, W, H, rects {name: [rect]}, area {name: estimate}, est, label(block)."""
    arch, W, H = ctx['arch'], ctx['W'], ctx['H']
    die = arch.get('die', {})
    ring = die.get('io_ring_mm', IO_RING_MM)
    DW, DH = W + 2 * ring, H + 2 * ring
    drawing = arch.get('drawing', {})
    S = drawing.get('floorplan_px_per_mm', max(40, min(400, round(820.0 / max(DW, DH)))))
    ox, oy = 90, 110                                     # top-left corner of the die
    cx, cy = ox + ring * S, oy + ring * S                # top-left corner of the core
    pg = Page()

    def box(r, label='', **style):
        pg.add(cx + r[0] * S, cy + r[1] * S, (r[2] - r[0]) * S, (r[3] - r[1]) * S, label, **style)

    pg.text(30, 20, 1400, 36, '%s - Draft Floorplan (proposal, estimate, not a physical design result)'
            % html.escape(arch['soc']), size=24, fontStyle=1)
    pg.text(30, 60, 1100, 30, 'Die %.1f x %.1f mm = %.1f mm2; core %.1f x %.1f mm; 1 mm = %d px'
            % (DW, DH, DW * DH, W, H, S), size=14)
    pg.add(ox, oy, DW * S, DH * S, fillColor=DIE_FILL, strokeWidth=2)
    pg.add(cx, cy, W * S, H * S, strokeWidth=2)

    # pad groups on the IO ring; side groups are labelled outside the die
    groups, _, _ = pad_groups(ctx)
    depth = max(ring * S - 4, 8)
    for g in groups:
        text = html.escape('%s (%d)' % (g.get('label', ''), g.get('count', 0)))
        a, length = g['from'] * S, (g['to'] - g['from']) * S
        style = {'fillColor': PAD_FILL, 'strokeColor': '#7f7f7f', 'fontSize': 9}
        if g['edge'] in 'NS':
            y = oy + 2 if g['edge'] == 'N' else oy + DH * S - 2 - depth
            pg.add(cx + a, y, length, depth, text, **style)
        else:
            x = ox + 2 if g['edge'] == 'W' else ox + DW * S - 2 - depth
            pg.add(x, cy + a, depth, length, '', **style)
            if g['edge'] == 'W':
                pg.text(ox - 84, cy + a, 80, length, text, size=9, align='right')
            else:
                pg.text(ox + DW * S + 4, cy + a, 80, length, text, size=9)

    for ch in die.get('channels', []):
        box(tuple(ch['rect']), html.escape(ch.get('name', '')), fillColor=CHANNEL_FILL, fontSize=10, fontStyle=1)

    # blocks: a rectilinear block is drawn as its rectangles, labelled once on the largest
    for b in arch.get('blocks', []):
        name, kind = b['name'], b.get('kind', 'other')
        fill = b.get('color') or FILL.get(kind, FILL['other'])
        rects = ctx['rects'][name]
        main = max(rects, key=size)
        drawn = sum(size(r) for r in rects)
        wpx, hpx = (main[2] - main[0]) * S, (main[3] - main[1]) * S
        label = '<b>%s</b>' % html.escape(ctx['label'](b))
        regions, _ = regions_of(ctx, b, S)
        if wpx >= 70 and hpx >= 36:
            label += (' - ' if hpx < (115 if regions else 52) else '<br>') + '%.1f mm2' % drawn
        for r in rects:
            box(r, label if r == main else '', fillColor=fill, strokeWidth=2,
                fontSize=13 if min(wpx, hpx) >= 45 else 9,
                fontColor='#ffffff' if kind in ('bus', 'accel') else '#000000',
                verticalAlign='top' if regions else 'middle')
        for i, a in enumerate(rects):        # erase the seam between the rectangles of a rectilinear block
            for c in rects[i + 1:]:
                hit = shared_edge(a, c)
                if not hit:
                    continue
                side, start, end = hit
                at = a[{'E': 2, 'W': 0, 'S': 3, 'N': 1}[side]]
                t = 2.0 / S
                seam = (at - t, start + t, at + t, end - t) if side in 'EW' else (start + t, at - t, end - t, at + t)
                box(seam, fillColor=fill, strokeColor='none')
        for g in regions:
            fill_g, text = REGION[g['kind']]
            r = g['rect']
            shown = (r[2] - r[0]) * S >= 40 and (r[3] - r[1]) * S >= 14
            box(r, html.escape(g['name']) if shown else '', fillColor=fill_g, fontColor=text, fontSize=9)
            if not shown:
                pg.cells[-1] = (pg.cells[-1][0], pg.cells[-1][1] + 'vlsitName=%s;' % re.sub(r'[;=]', ' ', g['name']),
                                pg.cells[-1][2])
    for r in bridges_of(ctx)[0]:
        box(r, fillColor=BRIDGE_FILL, strokeColor=BRIDGE_FILL)

    # legend
    y = oy + DH * S + 16
    for i, (fill, stroke, text) in enumerate((
            (BRIDGE_FILL, BRIDGE_FILL, 'Block-side half of an async bridge'),
            (PAD_FILL, '#7f7f7f', 'Hard macro or IO pads (pad count)'),
            ('#ffffff', '#000000', 'Memory bank (to scale)'),
            (REGION['core'][0], '#000000', 'CPU core (to scale)'))):
        x = 30 + (i % 2) * 380
        pg.add(x, y + (i // 2) * 26, 30, 12, fillColor=fill, strokeColor=stroke)
        pg.text(x + 36, y + (i // 2) * 26 - 8, 320, 28, text, size=11)

    # tables and notes on the right of the die
    tx, tw = ox + DW * S + 110, 1250
    e = ctx['est']
    tech = arch.get('technology', 'TBD')
    if isinstance(tech, dict):
        tech = tech.get('node', 'TBD')
    rows = [['<b>Technology</b>', html.escape(str(tech))],
            ['<b>1 gate (GE)</b>', '%s um2; utilisation %s' % (e['ge_area_um2'], e['util'])],
            ['<b>SRAM</b>', '%s mm2/Mbit + %s halo' % (e['sram_mm2_per_mbit'], e['sram_halo'])],
            ['<b>Block overhead</b>', '%s' % e['block_overhead']],
            ['<b>IO ring</b>', '%.2f mm wide; pad pitch %s um%s' % (
                ring, die.get('pad_pitch_um', PAD_PITCH_UM),
                '' if 'pad_pitch_um' in die and 'io_ring_mm' in die else ' (default assumption)')],
            ['<b>Source</b>', html.escape(arch.get('estimation', {}).get('source', 'TBD'))]]
    ty = oy
    pg.text(tx, ty, tw, 30 + 22 * len(rows), table('Table 1 - Assumptions', None, rows), size=11, verticalAlign='top')
    ty += 50 + 22 * len(rows)
    head = ['Block', 'Contents', 'Logic (kGE)', 'SRAM (KB)', 'Hard macros (mm2)', 'Est. (mm2)', 'Drawn mm2 (% die)',
            'Shape W x H (mm)', 'Position and reason']
    rows, totals = [], [0.0, 0.0, 0.0, 0.0]
    for b in arch.get('blocks', []):
        a = ctx['area'][b['name']]
        rects = ctx['rects'][b['name']]
        main = max(rects, key=size)
        drawn = sum(size(r) for r in rects)
        names = ', '.join(ip.get('name', '') for ip in b.get('ips', []))
        rows.append(['<b>%s</b>' % html.escape(ctx['label'](b)),
                     html.escape(b.get('summary') or names[:90]), '%.0f' % a['kge'], '%.0f' % a['sram_kb'],
                     '%.2f' % a['macro_mm2'], '%.2f' % a['per_inst_mm2'], '%.2f (%.0f%%)' % (drawn, 100 * drawn / (DW * DH)),
                     '%.1f x %.1f%s' % (main[2] - main[0], main[3] - main[1], ' + %d' % (len(rects) - 1) if len(rects) > 1
                                        else ''), html.escape(b.get('place_reason', 'TBD'))])
        for i, v in enumerate((a['kge'], a['sram_kb'], a['per_inst_mm2'], drawn)):
            totals[i] += v
    rows.append(['<b>Total</b>', '', '<b>%.0f</b>' % totals[0], '<b>%.0f</b>' % totals[1], '', '<b>%.2f</b>' % totals[2],
                 '<b>%.2f (%.0f%% of core)</b>' % (totals[3], 100 * totals[3] / (W * H)), '', ''])
    height = 40 + 38 * (len(rows) + 1)
    pg.text(tx, ty, tw, height, table('Table 2 - Gate size, area and shape per physical block', head, rows), size=11,
            verticalAlign='top', whiteSpace='wrap')
    ty += height + 20
    notes = arch.get('floorplan_notes', [])
    pg.text(tx, ty, tw, 40 + 20 * (len(notes) + 2), '<b>Notes</b><br>' + '<br>'.join(
        '%d. %s' % (i + 1, html.escape(str(n))) for i, n in enumerate(notes)), size=11, verticalAlign='top')
    return pg


def write_page(page, name, out, after=()):
    """Put page under tab name into a draw.io file, keeping every other tab.

    The tab goes right after the last tab named in after that exists, else first when after is empty, else last.
    """
    out = Path(out)
    if out.exists():
        mxfile = ET.parse(str(out)).getroot()
        for d in mxfile.findall('diagram'):
            if d.get('name') == name:
                mxfile.remove(d)
    else:
        mxfile = ET.Element('mxfile', host='app.diagrams.net')
    diagram = ET.Element('diagram', id='vlsit-' + name.lower().replace(' ', '-'), name=name)
    diagram.append(page.model())
    tabs = mxfile.findall('diagram')
    index = 0
    if after:
        found = [i + 1 for i, d in enumerate(tabs) if d.get('name') in after]
        index = max(found) if found else len(tabs)
    mxfile.insert(index, diagram)
    out.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(mxfile).write(str(out), encoding='utf-8', xml_declaration=False)
    return len(page.cells)
