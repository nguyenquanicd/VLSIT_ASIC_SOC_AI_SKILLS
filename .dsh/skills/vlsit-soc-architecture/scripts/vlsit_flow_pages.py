#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_flow_pages.py
# Function : Check the boot and clock data of an SoC architecture and draw the Booting Flow and Clock Reset Network pages for vlsit-soc-architecture
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Booting Flow and Clock Reset Network pages of an SoC architecture.

Booting Flow: time columns and actor lanes, one box per step, arrows from the step that triggers to the step that
starts, dashed bars for actors held in reset, then the step table, the comparison with other SoCs and the notes.
Clock Reset Network: the floorplan outline with every CRM and PLL inside its block, links from parent to child, the
reset scheme inside one example block, the CRM table and the notes. Imported by vlsit_soc_architecture.py.
"""
import heapq
import html
import math

import vlsit_floorplan as FP

BOOT_PAGE, CRM_PAGE = 'Booting Flow', 'Clock Reset Network'
GRID = 10                                  # routing grid in px
STEP_W, COL_W, LANE_W = 290, 370, 220      # booting page geometry in px
LINE_H = 17
BOX = {'strokeWidth': 2, 'fontSize': 13}


def esc(text):
    return html.escape(str(text))


def wrapped(text, chars):
    return max(1, int(math.ceil(len(str(text)) / float(chars))))


# ------------------------------------------------------------------ orthogonal router
def route(width, height, boxes, src, dst, used, taken):
    """Shortest path with few turns from box src to box dst on a grid. Boxes are (x, y, w, h) in px.

    Returns (points [(x, y)...] from the src border to the dst border, exit fraction, entry fraction) or None.
    used {cell: set of axes} is updated so that later wires keep apart from this one.
    """
    nx, ny = int(width // GRID) + 2, int(height // GRID) + 2
    blocked = set()
    for x, y, w, h in boxes:
        for i in range(int(math.ceil((x - 6) / GRID)), int((x + w + 6) // GRID) + 1):
            for j in range(int(math.ceil((y - 6) / GRID)), int((y + h + 6) // GRID) + 1):
                blocked.add((i, j))

    def ports(box):
        x, y, w, h = box
        out = []
        for side, dx, dy in (('L', -1, 0), ('R', 1, 0), ('T', 0, -1), ('B', 0, 1)):
            for f in (0.5, 0.25, 0.75):
                if side in 'LR':
                    px, py = (x if side == 'L' else x + w), round((y + h * f) / GRID) * GRID
                    cell = (int(px // GRID), int(py // GRID))
                    frac = (0 if side == 'L' else 1, (py - y) / h)
                    point = (px, py)
                else:
                    px, py = round((x + w * f) / GRID) * GRID, (y if side == 'T' else y + h)
                    cell = (int(px // GRID), int(py // GRID))
                    frac = ((px - x) / w, 0 if side == 'T' else 1)
                    point = (px, py)
                if not (0 <= frac[0] <= 1 and 0 <= frac[1] <= 1):
                    continue
                stub = []                       # straight run that leaves the box, at least 2 grid cells
                i, j = cell
                while len(stub) < 4:
                    i, j = i + dx, j + dy
                    stub.append((i, j))
                    if len(stub) >= 2 and (i, j) not in blocked:
                        break
                if stub[-1] not in blocked:       # a second wire on the same port would hide an arrowhead
                    out.append((stub[-1], (dx, dy), point, frac, (0 if f == 0.5 else 3) + (60 if point in taken else 0)))
        return out

    goals = {}
    for cell, (dx, dy), point, frac, cost in ports(dst):
        goals.setdefault(cell, []).append(((-dx, -dy), point, frac, cost))
    queue, best, count = [], {}, 0
    for cell, d, point, frac, cost in ports(src):
        state = (cell, d)
        best[state] = cost
        heapq.heappush(queue, (cost, count, state, [point, cell], frac))
        count += 1
    done = None
    while queue:
        cost, _, (cell, d), path, exit_frac = heapq.heappop(queue)
        if done and cost >= done[0]:
            break
        if cost > best.get((cell, d), 1e18):
            continue
        for need, point, frac, extra in goals.get(cell, []):
            total = cost + extra + (0 if need == d else 6)
            if need != (-d[0], -d[1]) and (not done or total < done[0]):
                done = (total, path + [point], exit_frac, frac)
        for nd in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if nd == (-d[0], -d[1]):
                continue
            nxt = (cell[0] + nd[0], cell[1] + nd[1])
            if nxt in blocked or not (0 <= nxt[0] < nx and 0 <= nxt[1] < ny):
                continue
            axis, side = ('h', (0, 1)) if nd[1] == 0 else ('v', (1, 0))
            step = 1 + (6 if nd != d else 0)
            here = used.get(nxt, ())
            if axis in here:
                step += 30                      # running on top of another wire
            elif here:
                step += 4                       # crossing
            for k in (-1, 1):
                if axis in used.get((nxt[0] + side[0] * k, nxt[1] + side[1] * k), ()):
                    step += 5                   # too close beside another wire
            state = (nxt, nd)
            if cost + step < best.get(state, 1e18):
                best[state] = cost + step
                count += 1
                heapq.heappush(queue, (cost + step, count, state, path + [nxt], exit_frac))
    if not done:
        return None
    _, path, exit_frac, entry_frac = done
    cells = path[1:-1]
    taken.update((path[0], path[-1]))
    ends = [(int(path[0][0] // GRID), int(path[0][1] // GRID))] + cells + [(int(path[-1][0] // GRID), int(path[-1][1] // GRID))]
    for a, b in zip(ends, ends[1:]):
        axis = 'h' if a[1] == b[1] else 'v'
        for i in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
            for j in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
                used.setdefault((i, j), set()).add(axis)
    points = [path[0]] + [(c[0] * GRID, c[1] * GRID) for c in cells] + [path[-1]]
    corners = [points[0]]
    for a, b, c in zip(points, points[1:], points[2:]):
        if not (abs((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])) < 1e-6):
            corners.append(b)
    corners.append(points[-1])
    return corners, exit_frac, entry_frac


def connect(pg, ids, boxes, links, width, height):
    """Route links [(source key, target key, label)] around all boxes; return the keys that found no path."""
    used, taken, lost = {}, set(), []
    order = sorted(links, key=lambda l: abs(boxes[l[0]][0] - boxes[l[1]][0]) + abs(boxes[l[0]][1] - boxes[l[1]][1]))
    for src, dst, label in order:
        hit = route(width, height, list(boxes.values()), boxes[src], boxes[dst], used, taken)
        if not hit:
            lost.append((src, dst))
            hit = ([], (1, 0.5), (0, 0.5))
        points, ex, en = hit
        pg.edge(ids[src], ids[dst], label, points[1:-1], ex, en)
    return lost


# ------------------------------------------------------------------ tables
def table_html(title, columns, rows):
    """columns [(head, width px)]; returns (html, height estimate)."""
    td = '<td style="border:1px solid #000000;padding:2px 5px;width:%dpx;vertical-align:top;%s">%s</td>'
    out = '<b>%s</b><table style="border-collapse:collapse;table-layout:fixed;text-align:left;">' % esc(title)
    out += '<tr>' + ''.join(td % (w, 'background-color:#d9d9d9;', '<b>%s</b>' % esc(h)) for h, w in columns) + '</tr>'
    height = 52
    for r in rows:
        out += '<tr>' + ''.join(td % (w, '', esc(c)) for c, (_, w) in zip(r, columns)) + '</tr>'
        height += 6 + LINE_H * max(wrapped(c, max((w - 12) / 6.2, 4)) for c, (_, w) in zip(r, columns))
    return out + '</table>', height


def add_table(pg, x, y, title, columns, rows):
    text, height = table_html(title, columns, rows)
    pg.text(x, y, sum(w for _, w in columns) + 14 * len(columns), height, text, size=11, verticalAlign='top',
            whiteSpace='wrap')
    return y + height + 24


def notes_block(pg, x, y, w, lines):
    height = 40 + LINE_H * (1 + sum(wrapped(t, (w - 20) / 6.3) for t in lines))
    pg.add(x, y, w, height, '<b>Notes</b><br>' + '<br>'.join('%d. %s' % (i + 1, esc(t)) for i, t in enumerate(lines)),
           align='left', verticalAlign='top', spacingLeft=8, fontSize=12, strokeWidth=2)


# ------------------------------------------------------------------ booting flow
def actor_names(boot):
    return [a['name'] if isinstance(a, dict) else a for a in boot.get('actors', [])]


def boot_columns(boot):
    """Time columns; without boot.times every step takes the next column."""
    if boot.get('times'):
        return boot['times'], {s['id']: s.get('time') for s in boot.get('steps', [])}
    steps = boot.get('steps', [])
    return ([{'id': 'c%d' % i, 'label': '', 'duration': ''} for i in range(len(steps))],
            {s['id']: 'c%d' % i for i, s in enumerate(steps)})


def next_of(step):
    return [n if isinstance(n, dict) else {'to': n} for n in step.get('next', [])]


def check_boot(arch):
    boot = arch.get('boot', {})
    err, warn = [], []
    actors, steps = actor_names(boot), boot.get('steps', [])
    if not actors or not steps:
        return ['boot: actors and steps are needed'], warn
    times, at = boot_columns(boot)
    col = {t['id']: i for i, t in enumerate(times)}
    ids = [s.get('id') for s in steps]
    taken = {}
    for s in steps:
        sid = s.get('id')
        if ids.count(sid) > 1:
            err.append('boot: duplicate step %s' % sid)
        if s.get('actor') not in actors:
            err.append('boot step %s: actor %s is not in boot.actors' % (sid, s.get('actor')))
            continue
        if at.get(sid) not in col:
            err.append('boot step %s: time %s is not in boot.times' % (sid, at.get(sid)))
            continue
        for c in range(col[at[sid]], col[at[sid]] + s.get('span', 1)):
            key = (s['actor'], c)
            if key in taken:
                err.append('boot: steps %s and %s share the lane %s at the same time' % (taken[key], sid, s['actor']))
            taken[key] = sid
        for n in next_of(s):
            if n['to'] not in ids:
                err.append('boot step %s: next step %s not found' % (sid, n['to']))
            elif col.get(at.get(n['to']), 1e9) < col[at[sid]]:
                err.append('boot step %s: next step %s runs earlier in time' % (sid, n['to']))
        missing = [k for k in ('trigger', 'result', 'handshake', 'on_failure') if not s.get(k)]
        if missing:
            warn.append('boot step %s has no %s' % (sid, ', '.join(missing)))
    for h in boot.get('holds', []):
        if h.get('actor') not in actors or h.get('from') not in col or h.get('to') not in col:
            err.append('boot hold "%s": unknown actor or time' % h.get('text'))
            continue
        for c in range(col[h['from']], col[h['to']] + 1):
            if (h['actor'], c) in taken:
                err.append('boot hold "%s" covers step %s' % (h.get('text'), taken[(h['actor'], c)]))
    if not boot.get('comparison'):
        warn.append('boot: no comparison with other SoCs (boot.comparison)')
    for r in boot.get('comparison', []):
        if not r.get('source'):
            err.append('boot comparison %s has no source' % r.get('soc'))
    return err, warn


def step_lines(step):
    """[(prefix, text)] shown inside a step box."""
    out = []
    if step.get('trigger'):
        out.append(('Trigger: ', step['trigger']))
    out += [('- ', t) for t in step.get('actions', step.get('lines', []))]
    for key, prefix in (('result', 'Result: '), ('next_action', 'Next: ')):
        if step.get(key):
            out.append((prefix, step[key]))
    return out


def build_booting(arch):
    boot = arch['boot']
    actors, steps = actor_names(boot), boot['steps']
    detail = {a['name']: a.get('detail', '') for a in boot['actors'] if isinstance(a, dict)}
    times, at = boot_columns(boot)
    col = {t['id']: i for i, t in enumerate(times)}
    pg = FP.Page()
    x0 = LANE_W + 50
    width = x0 + len(times) * COL_W
    pg.text(0, 0, width, 30, '<b>%s BOOTING FLOW</b> - boot sequence (proposal; times are estimates)' % esc(arch['soc']),
            size=20)
    pg.text(0, 44, width, 26, '<b>1. Who boots first, when, and the handshake to the next step</b> (time runs left to right)',
            size=14)
    pg.text(0, 82, LANE_W, 40, '<b>Time</b>', size=13, align='center')
    for i, t in enumerate(times):
        label = ('<b>%s</b> %s<br>%s' % (esc(t['id']), esc(t.get('label', '')), esc(t.get('duration', '')))
                 if boot.get('times') else '')
        pg.text(x0 + i * COL_W, 82, STEP_W, 40, label, size=13, align='center')

    def height_of(s):
        chars = (STEP_W * s.get('span', 1) + (COL_W - STEP_W) * (s.get('span', 1) - 1) - 18) / 6.6
        title = wrapped(s.get('title', s['id']), chars)
        return 14 + LINE_H * (title + sum(wrapped(p + t, chars) for p, t in step_lines(s)))

    lane_h = {a: max([height_of(s) for s in steps if s['actor'] == a] + [70]) for a in actors}
    top, y = {}, 140
    boxes, ids = {}, {}
    for a in actors:
        top[a] = y
        pg.add(0, y, LANE_W, lane_h[a], '<b>%s</b>%s' % (esc(a), '<br>' + esc(detail[a]) if detail.get(a) else ''),
               **BOX)
        boxes['lane ' + a] = (0, y, LANE_W, lane_h[a])
        y += lane_h[a] + 50
        pg.add(0, y - 26, width, 2, shape='line', dashed=1, fillColor='none', strokeWidth=2)
    bottom = y
    for s in steps:
        span = s.get('span', 1)
        box = (x0 + col[at[s['id']]] * COL_W, top[s['actor']], STEP_W + COL_W * (span - 1), height_of(s))
        boxes[s['id']] = box
        head = '<b>%s%s</b>' % ('Step %s - ' % esc(s['no']) if s.get('no') is not None else '', esc(s.get('title', s['id'])))
        ids[s['id']] = pg.add(*box, label=head + ''.join('<br>' + esc(p + t) for p, t in step_lines(s)), align='left',
                              verticalAlign='top', spacingLeft=8, **BOX)
    for i, h in enumerate(boot.get('holds', [])):
        box = (x0 + col[h['from']] * COL_W, top[h['actor']] + lane_h[h['actor']] / 2 - 18,
               (col[h['to']] - col[h['from']]) * COL_W + STEP_W, 36)
        boxes['hold %d' % i] = box
        pg.add(*box, label=esc(h.get('text', 'held in reset')), dashed=1, **BOX)
    links = [(s['id'], n['to'], esc(n.get('label', ''))) for s in steps for n in next_of(s)]
    lost = connect(pg, ids, boxes, links, width + 60, bottom)

    y = bottom + 10
    pg.text(0, y, width, 26, '<b>2. Step by step</b>', size=14)
    rows = [[' '.join(str(v) for v in (s.get('no'), s.get('title', s['id'])) if v is not None),
             s.get('runs_on', s['actor']), s.get('trigger', 'TBD'),
             '; '.join(s.get('actions', s.get('lines', []))), s.get('result', 'TBD'), s.get('handshake', 'TBD'),
             s.get('on_failure', 'TBD')] for s in steps]
    cols = [('Step', 150), ('Runs on, from', 150), ('Starts when', 170), ('Main actions', 420), ('Result', 250),
            ('Handshake to next step', 250), ('On failure', 200)]
    y = add_table(pg, 0, y + 30, 'Table 1 - Trigger, result, handshake and failure action of every step', cols, rows)
    if boot.get('comparison'):
        pg.text(0, y, width, 26, '<b>3. Comparison with other SoCs</b> (from public documentation; check the current '
                'datasheet)', size=14)
        keys = ('soc', 'first', 'chain', 'keys', 'rollback', 'debug', 'takes', 'source')
        rows = [[str(r.get(k, 'TBD')) for k in keys] for r in boot['comparison']]
        cols = [('SoC', 150), ('Runs first after reset', 190), ('Boot chain', 340), ('Keys and algorithm', 220),
                ('Anti-rollback', 160), ('Debug protection', 170), ('What %s takes' % arch['soc'], 250), ('Source', 90)]
        y = add_table(pg, 0, y + 30, 'Table 2 - Boot chains', cols, rows)
    notes = list(boot.get('notes', []))
    notes.append('The boxes on the left are lane titles. Dashed horizontal lines only separate the lanes. An arrow points '
                 'from the step that triggers to the step that starts. A dashed box is an actor held in reset.')
    notes_block(pg, 0, y + 10, width, notes)
    return pg, lost


# ------------------------------------------------------------------ clock reset network
def check_crm(ctx):
    arch = ctx['arch']
    err, warn = [], []
    plls = {p['name']: p for p in arch.get('plls', [])}
    for b in arch.get('blocks', []):
        crm = b.get('crm', {})
        if not crm.get('clocks'):
            warn.append('%s has no crm.clocks' % b['name'])
        name = crm.get('pll')
        if name and name not in plls:
            err.append('%s crm.pll %s is not in plls' % (b['name'], name))
    ex = arch.get('crm_example_block')
    if ex and ex not in [b['name'] for b in arch.get('blocks', [])]:
        err.append('crm_example_block %s is not a block' % ex)
    return err, warn


def pll_text(arch, name):
    p = next((q for q in arch.get('plls', []) if q['name'] == name), None)
    osc = arch.get('oscillator', {}).get('mhz')
    if not p or not osc or not p.get('ndiv'):
        return name
    return '%s (VCO %g, ODIV %s)' % (name, osc / float(p['ndiv']) * p['mdiv'], p.get('odiv', 1))


def build_crm(ctx):
    arch, W, H = ctx['arch'], ctx['W'], ctx['H']
    blocks = arch.get('blocks', [])
    by = {b['name']: b for b in blocks}
    drawing = arch.get('drawing', {})
    narrow = min(max((r[2] - r[0]) for r in ctx['rects'][b['name']]) for b in blocks)
    low = min(max((r[3] - r[1]) for r in ctx['rects'][b['name']]) for b in blocks)
    S = drawing.get('crm_px_per_mm', int(round(max(1200.0 / max(W, H * 1.35), 150 / narrow, 60 / low))))
    ox, oy = 0, 130
    pg = FP.Page()
    cw, ch = 104, 40
    pg.text(ox, 30, 1400, 30, '<b>%s CRM NETWORK</b> - clock and reset managers on the floorplan (core %.1f x %.1f mm, '
            '1 mm = %d px)' % (esc(arch['soc']), W, H, S), size=20)
    place = {}
    for b in blocks:
        name = b['name']
        rects = ctx['rects'][name]
        main = max(rects, key=FP.size)
        px = (ox + main[0] * S, oy + main[1] * S, (main[2] - main[0]) * S, (main[3] - main[1]) * S)
        place[name] = px
        for r in rects:
            pg.add(ox + r[0] * S, oy + r[1] * S, (r[2] - r[0]) * S, (r[3] - r[1]) * S,
                   esc(ctx['label'](b)) if r == main else '', align='left', verticalAlign='bottom', spacingLeft=6,
                   strokeWidth=2, fontSize=12, fillColor='none')

    root = next(b['name'] for b in blocks if b.get('crm', {}).get('parent') is None)
    boxes, ids = {}, {}
    for b in blocks:
        name, crm = b['name'], b.get('crm', {})
        x, y, w, h = place[name]
        cx, cy = x + w / 2.0, y + h / 2.0
        if crm.get('at'):
            cx, cy = ox + crm['at'][0] * S, oy + crm['at'][1] * S
        pll = crm.get('pll')
        bh = min(ch, max(h - 16, 24))
        crm_xy, pll_xy = (cx - cw / 2, cy - bh / 2), None
        if pll:
            if w >= 2 * cw + 70:
                crm_xy, pll_xy = (cx + 25, cy - bh / 2), (cx - cw - 25, cy - bh / 2)
            else:
                crm_xy, pll_xy = (cx - cw / 2, cy - bh - 25), (cx - cw / 2, cy + 25)
        role = 'root' if name == root else ('with PLL' if pll else 'no PLL')
        if name == root:
            role += ', with PLL' if pll else ', no PLL'
        boxes[name] = (crm_xy[0], crm_xy[1], cw, bh)
        ids[name] = pg.add(*boxes[name], label='%sCRM<br>%s' % (esc(name), role), **BOX)
        if pll:
            p = next((q for q in arch.get('plls', []) if q['name'] == pll), {})
            boxes['pll ' + name] = (pll_xy[0], pll_xy[1], cw, bh)
            ids['pll ' + name] = pg.add(*boxes['pll ' + name], label='%s<br>%s MHz' % (esc(pll), p.get('out_mhz', 'TBD')),
                                        fillColor=FP.PAD_FILL, **BOX)
    osc = arch.get('oscillator', {})
    rx = boxes.get('pll ' + root, boxes[root])
    boxes['osc'] = (rx[0], oy - 56, cw, ch)
    ids['osc'] = pg.add(*boxes['osc'], label='%s<br>%s MHz' % (esc(osc.get('name', 'XTAL OSC')), osc.get('mhz', 'TBD')),
                        fillColor=FP.PAD_FILL, **BOX)
    links = [('osc', 'pll ' + root if 'pll ' + root in boxes else root, '')]
    links += [('pll ' + b['name'], b['name'], '') for b in blocks if 'pll ' + b['name'] in boxes]
    links += [(b['crm']['parent'], b['name'], '') for b in blocks if b.get('crm', {}).get('parent')]
    right, bottom = ox + W * S, oy + H * S
    lost = connect(pg, ids, boxes, links, right + 20, bottom + 20)

    # inside one block: the CRM sends asynchronous resets and every IP synchronises them
    ex = by[arch.get('crm_example_block') or max(blocks, key=lambda b: len(b.get('ips', [])))['name']]
    policy = arch.get('crm_policy', {})
    px, py = right + 80, oy - 40
    ips = [ip for ip in ex.get('ips', []) if not ip.get('macro_mm2')][:6]
    clocks = [c['name'] for c in ex.get('crm', {}).get('clocks', [])] or ['TBD']
    pg.text(px, py - 40, 900, 30, '<b>Inside a block</b> (example %s): the CRM sends asynchronous resets; every IP '
            'synchronises them' % esc(ctx['label'](ex)), size=14)
    fh = max(len(ips), 3) * 74 + 50
    pg.add(px, py, 520, fh, '%s (example)' % esc(ctx['label'](ex)), verticalAlign='bottom', strokeWidth=2)
    inner, iid = {}, {}
    inner['crm'] = (px + 20, py + fh / 2 - 45, 160, 76)
    iid['crm'] = pg.add(*inner['crm'], label='%sCRM<br>%s, clocks, enables' % (esc(ex['name']), 'async reset'), **BOX)
    for i, ip in enumerate(ips):
        inner[i] = (px + 290, py + 20 + i * 74, 210, 52)
        iid[i] = pg.add(*inner[i], label='%s<br>RSYNC @ %s' % (esc(ip['name']), esc(ip.get('clock') or clocks[0])), **BOX)
    inlinks = [('crm', i, '') for i in range(len(ips))]
    port = next((p for p in ex.get('ports', []) if p.get('bus') in by and p['bus'] != ex['name']), None)
    if port:
        bus = by[port['bus']]
        bclk = [c['name'] for c in bus.get('crm', {}).get('clocks', [])] or ['TBD']
        pg.add(px + 550, py, 300, fh, esc(ctx['label'](bus)), verticalAlign='bottom', strokeWidth=2)
        inner['half'] = (px + 580, py + fh / 2 - 36, 240, 60)
        iid['half'] = pg.add(*inner['half'], label='Bridge half (%s side)<br>RSYNC @ %s' % (esc(bus['name']), esc(bclk[0])),
                             **BOX)
        inlinks.append(('crm', 'half', ''))
    parent = ex.get('crm', {}).get('parent')
    inner['up'] = (px + 20, py + fh + 30, 160, 50)
    iid['up'] = pg.add(*inner['up'], label='From parent CRM<br>(%s)' % (esc(parent) + 'CRM' if parent else
                                                                      esc(osc.get('name', 'oscillator'))),
                       dashed=1, **BOX)
    inlinks.append(('up', 'crm', ''))
    lost += connect(pg, iid, inner, inlinks, px + 880, py + fh + 100)

    y = py + fh + 110
    wait = policy.get('release_wait_cycles')
    text = ('RSYNC = reset synchroniser in the IP: %s flip-flops on the IP clock, asynchronous assert, synchronous '
            'de-assert, bypass in scan mode; one RSYNC per clock the IP uses.<br>CRM release sequence: enable the clock, '
            'wait %s, then release the block reset.') % (
        esc(policy.get('rsync_stages', '2 or more')), '%s cycles' % wait if wait else 'a number of cycles (TBD)')
    pg.text(px, y, 850, 60, text, size=12, whiteSpace='wrap', verticalAlign='top')
    y += 76
    rows = []
    for b in blocks:
        crm = b.get('crm', {})
        rows.append(['%sCRM' % b['name'], ctx['label'](b), pll_text(arch, crm['pll']) if crm.get('pll') else '-',
                     '%sCRM' % crm['parent'] if crm.get('parent') else '%s %s MHz' % (osc.get('name', 'OSC'),
                                                                                   osc.get('mhz', 'TBD')),
                     ', '.join('%s %s' % (c.get('name'), c.get('mhz', 'TBD')) for c in crm.get('clocks', [])) or 'TBD'])
    y = add_table(pg, px, y, 'Table 1 - CRM tree', [('CRM', 90), ('Block', 90), ('PLL', 180), ('Parent', 130),
                                                   ('Main clocks (MHz)', 290)], rows)
    pg.text(px, y, 850, 40, 'A gray PLL box is an analog hard macro beside its CRM; every CRM box says "with PLL" or '
            '"no PLL". An arrow is a CRM link from parent to child.', size=12, whiteSpace='wrap', verticalAlign='top')

    kids = {}
    for b in blocks:
        p = b.get('crm', {}).get('parent')
        if p:
            kids.setdefault(p, []).append(b['name'])
    notes = ['Tree from the oscillator and the root CRM (%sCRM): %s.' % (root, '; '.join(
        '%sCRM drives %s' % (p, ', '.join(c + 'CRM' for c in cs)) for p, cs in kids.items())),
        'One CRM link carries: %s. It is drawn as one arrow; clock nets inside a block are not drawn.'
        % ', '.join(policy.get('link_signals', ['reference clock', 'source clock', 'asynchronous reset',
                                                'clock enable', 'ready and reset-request back to the parent'])),
        'CRMs with a PLL: %s. CRMs without a PLL divide or gate the clock of their parent.'
        % (', '.join(b['name'] + 'CRM' for b in blocks if b.get('crm', {}).get('pll')) or 'none'),
        'A CRM does not synchronise a reset to a block clock: it asserts and releases an asynchronous reset to every IP of '
        'its block and to the bridge halves of its block on the buses; each IP synchronises it.',
        'CRM positions follow the Draft Floorplan.']
    notes += arch.get('crm_notes', [])
    notes_block(pg, ox, max(bottom, y + 40) + 30, px + 850 - ox, notes)
    return pg, lost
