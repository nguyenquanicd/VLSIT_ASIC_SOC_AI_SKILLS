#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_xlsx.py
# Function : Neutral sheet model, theme and Excel writers (standard library and optional openpyxl) for vlsit-soc-architecture, plus insertion of a Summary sheet into an existing workbook
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Excel support for vlsit_soc_architecture.py.

A workbook is a list of Sheet objects. Each cell holds a value (text, number or a
formula string starting with "=") and a style key from THEME. Two writers produce
the same cells, fills, fonts, merges, widths, frozen panes and defined names:
write_stdlib (standard library only) and write_openpyxl (optional package).
insert_summary_sheet adds or replaces the first sheet "Summary" of a workbook made
by another tool, editing the package text directly so that every other part stays
byte-identical.
"""
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

# Theme: light purple, white, black (rule R-022).
PURPLE = 'E4DFEC'      # header fill
PURPLE_SECTION = 'CDBFE3'
PURPLE_KEY = 'F3EFF9'
BLACK = '000000'
THEME = {
    # key: (bold, size, fill or None, border, wrap, number format id)
    'plain': (False, 10, None, False, True, 0),
    'title': (True, 14, None, False, False, 0),
    'section': (True, 11, PURPLE_SECTION, True, False, 0),
    'head': (True, 10, PURPLE, True, True, 0),
    'cell': (False, 10, None, True, True, 0),
    'key': (True, 10, PURPLE_KEY, True, True, 0),
    'num': (False, 10, None, True, False, 2),       # 0.00
    'int': (False, 10, None, True, False, 1),       # 0
    'pct': (False, 10, None, True, False, 10),      # 0.00%
    'input': (False, 10, PURPLE_KEY, True, True, 0),
}
STYLE_KEYS = list(THEME)


def col_letter(c):
    s = ''
    while c:
        c, r = divmod(c - 1, 26)
        s = chr(65 + r) + s
    return s


class Sheet:
    def __init__(self, name):
        self.name = name[:31]
        self.cells = {}          # (row, col) -> (value, style)
        self.widths = {}         # col -> width
        self.merges = []         # 'A1:D1'
        self.freeze = None       # (rows, cols) frozen above / left
        self.lists = []          # (sqref, [choices]) data validation

    def put(self, r, c, v, st='cell'):
        self.cells[(r, c)] = (v, st)

    def row(self, r, vals, st='cell', c0=1):
        for i, v in enumerate(vals):
            if v is not None or st in ('head', 'section'):
                self.put(r, c0 + i, v, st)

    def max_row(self):
        return max([k[0] for k in self.cells] or [0])


def summary_block(sh, r, title, items, ncol=6):
    """Write a titled list (inputs, assumptions, requests) starting at row r; return next free row."""
    sh.put(r, 1, title, 'section')
    sh.merges.append('A%d:%s%d' % (r, col_letter(ncol), r))
    r += 1
    sh.row(r, ['#', 'Item', 'Detail', 'Source / reason', 'Status', 'Owner / due'], 'head')
    r += 1
    if not items:
        sh.row(r, ['-', 'None recorded', '', '', '', ''])
        return r + 2
    for i, it in enumerate(items, 1):
        if isinstance(it, str):
            it = {'item': it}
        sh.row(r, [i, it.get('item', ''), it.get('detail', ''), it.get('source', ''),
                   it.get('status', ''), it.get('owner', '')])
        r += 1
    return r + 1


def build_summary_sheet(meta, info, kind_title):
    """Summary sheet: header, input conditions, assumptions, information requested, extra rows."""
    sh = Sheet('Summary')
    sh.widths = {1: 6, 2: 34, 3: 60, 4: 34, 5: 14, 6: 18}
    sh.put(1, 1, '%s - %s - Summary' % (meta.get('soc', 'SoC'), kind_title), 'title')
    hdr = [('SoC', meta.get('soc', '')), ('Document', kind_title), ('Version', meta.get('version', '')),
           ('Date', meta.get('date', '')), ('Author', meta.get('author', '')),
           ('Status', meta.get('status', 'Proposal - not approved')),
           ('Architecture data', meta.get('arch_file', ''))]
    r = 3
    for k, v in hdr:
        sh.put(r, 1, k, 'key')
        sh.merges.append('A%d:B%d' % (r, r))
        sh.put(r, 3, v, 'cell')
        sh.merges.append('C%d:F%d' % (r, r))
        r += 1
    r += 1
    r = summary_block(sh, r, '1. Input conditions (what this workbook was built from)', info.get('inputs', []))
    r = summary_block(sh, r, '2. Analysis and assumptions (used where the input was missing)', info.get('assumptions', []))
    r = summary_block(sh, r, '3. Information requested (please provide or confirm)', info.get('requests', []))
    sh.freeze = (2, 0)
    return sh, r


# ------------------------------------------------------------------ stdlib writer
def _styles_xml():
    fonts = ['<font><sz val="10"/><color rgb="FF000000"/><name val="Arial"/></font>']
    fills = ['<fill><patternFill patternType="none"/></fill>', '<fill><patternFill patternType="gray125"/></fill>']
    borders = ['<border><left/><right/><top/><bottom/><diagonal/></border>',
               '<border><left style="thin"><color rgb="FF000000"/></left><right style="thin"><color rgb="FF000000"/>'
               '</right><top style="thin"><color rgb="FF000000"/></top><bottom style="thin"><color rgb="FF000000"/>'
               '</bottom><diagonal/></border>']
    xfs = ['<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>']
    for k in STYLE_KEYS:
        bold, size, fill, border, wrap, fmt = THEME[k]
        fonts.append('<font>%s<sz val="%d"/><color rgb="FF000000"/><name val="Arial"/></font>' % ('<b/>' if bold else '', size))
        fid = len(fonts) - 1
        flid = 0
        if fill:
            fills.append('<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/><bgColor indexed="64"/>'
                         '</patternFill></fill>' % fill)
            flid = len(fills) - 1
        xfs.append('<xf numFmtId="%d" fontId="%d" fillId="%d" borderId="%d" xfId="0" applyFont="1" applyFill="1" '
                   'applyBorder="1" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"%s/></xf>'
                   % (fmt, fid, flid, 1 if border else 0, ' wrapText="1"' if wrap else ''))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="%d">%s</fonts><fills count="%d">%s</fills><borders count="%d">%s</borders>'
            '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
            '<cellXfs count="%d">%s</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/>'
            '</cellStyles></styleSheet>'
            % (len(fonts), ''.join(fonts), len(fills), ''.join(fills), len(borders), ''.join(borders),
               len(xfs), ''.join(xfs)))


def _cell_xml(r, c, v, sidx):
    ref = '%s%d' % (col_letter(c), r)
    if v is None or v == '':
        return '<c r="%s" s="%d"/>' % (ref, sidx)
    if isinstance(v, bool):
        v = str(v)
    if isinstance(v, (int, float)):
        return '<c r="%s" s="%d"><v>%s</v></c>' % (ref, sidx, repr(v) if isinstance(v, float) else v)
    v = str(v)
    if v.startswith('='):
        return '<c r="%s" s="%d"><f>%s</f></c>' % (ref, sidx, escape(v[1:]))
    return '<c r="%s" s="%d" t="inlineStr"><is><t xml:space="preserve">%s</t></is></c>' % (ref, sidx, escape(v))


def sheet_xml(sh, style_index):
    p = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
         '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
         'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">']
    if sh.freeze and (sh.freeze[0] or sh.freeze[1]):
        fr, fc = sh.freeze
        attrs = ''
        if fc:
            attrs += ' xSplit="%d"' % fc
        if fr:
            attrs += ' ySplit="%d"' % fr
        pane = 'bottomRight' if fr and fc else ('bottomLeft' if fr else 'topRight')
        p.append('<sheetViews><sheetView workbookViewId="0"><pane%s topLeftCell="%s%d" activePane="%s" state="frozen"/>'
                 '</sheetView></sheetViews>' % (attrs, col_letter(fc + 1), fr + 1, pane))
    if sh.widths:
        p.append('<cols>' + ''.join('<col min="%d" max="%d" width="%s" customWidth="1"/>' % (c, c, w)
                                    for c, w in sorted(sh.widths.items())) + '</cols>')
    p.append('<sheetData>')
    rows = {}
    for (r, c), (v, st) in sh.cells.items():
        rows.setdefault(r, []).append((c, v, st))
    for r in sorted(rows):
        p.append('<row r="%d">' % r)
        for c, v, st in sorted(rows[r], key=lambda x: x[0]):
            p.append(_cell_xml(r, c, v, style_index(st)))
        p.append('</row>')
    p.append('</sheetData>')
    if sh.merges:
        p.append('<mergeCells count="%d">%s</mergeCells>' % (len(sh.merges), ''.join('<mergeCell ref="%s"/>' % m for m in sh.merges)))
    if sh.lists:
        p.append('<dataValidations count="%d">' % len(sh.lists))
        for sq, choices in sh.lists:
            p.append('<dataValidation type="list" allowBlank="1" sqref="%s"><formula1>"%s"</formula1></dataValidation>'
                     % (sq, escape(','.join(choices))))
        p.append('</dataValidations>')
    p.append('</worksheet>')
    return ''.join(p)


def write_stdlib(sheets, out, names=None):
    names = names or {}
    idx = {k: i + 1 for i, k in enumerate(STYLE_KEYS)}
    rel = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/'
    with zipfile.ZipFile(str(out), 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml',
                   '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/>'
                   '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                   'spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.'
                   'spreadsheetml.styles+xml"/>'
                   + ''.join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.'
                             'openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1)
                             for i in range(len(sheets))) + '</Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Id="rId1" Type="%sofficeDocument" Target="xl/workbook.xml"/></Relationships>' % rel)
        dn = ''
        if names:
            dn = '<definedNames>' + ''.join('<definedName name="%s">%s</definedName>' % (k, escape(v))
                                            for k, v in sorted(names.items())) + '</definedNames>'
        z.writestr('xl/workbook.xml', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
                   'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
                   + ''.join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (escape(sh.name, {'"': '&quot;'}), i + 1, i + 1)
                             for i, sh in enumerate(sheets)) + '</sheets>' + dn
                   + '<calcPr calcId="191029" fullCalcOnLoad="1"/></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels', '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                   '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   + ''.join('<Relationship Id="rId%d" Type="%sworksheet" Target="worksheets/sheet%d.xml"/>'
                             % (i + 1, rel, i + 1) for i in range(len(sheets)))
                   + '<Relationship Id="rId%d" Type="%sstyles" Target="styles.xml"/></Relationships>'
                   % (len(sheets) + 1, rel))
        z.writestr('xl/styles.xml', _styles_xml())
        for i, sh in enumerate(sheets):
            z.writestr('xl/worksheets/sheet%d.xml' % (i + 1), sheet_xml(sh, lambda st: idx.get(st, idx['cell'])))


# ------------------------------------------------------------------ openpyxl writer
def write_openpyxl(sheets, out, names=None):
    from openpyxl import Workbook  # optional, only when the user chose this writer
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.datavalidation import DataValidation
    side = Side(style='thin', color='FF000000')
    fmts = {0: 'General', 1: '0', 2: '0.00', 10: '0.00%'}
    wb = Workbook()
    wb.remove(wb.active)
    for sh in sheets:
        ws = wb.create_sheet(sh.name)
        for (r, c), (v, st) in sh.cells.items():
            bold, size, fill, border, wrap, fmt = THEME.get(st, THEME['cell'])
            cell = ws.cell(row=r, column=c, value=v if v != '' else None)
            cell.font = Font(name='Arial', bold=bold, size=size, color='FF000000')
            if fill:
                cell.fill = PatternFill('solid', fgColor='FF' + fill)
            if border:
                cell.border = Border(left=side, right=side, top=side, bottom=side)
            cell.alignment = Alignment(vertical='top', wrap_text=wrap)
            cell.number_format = fmts.get(fmt, 'General')
        for c, w in sh.widths.items():
            ws.column_dimensions[col_letter(c)].width = w
        for m in sh.merges:
            ws.merge_cells(m)
        if sh.freeze and (sh.freeze[0] or sh.freeze[1]):
            ws.freeze_panes = '%s%d' % (col_letter(sh.freeze[1] + 1), sh.freeze[0] + 1)
        for sq, choices in sh.lists:
            dv = DataValidation(type='list', formula1='"%s"' % ','.join(choices), allow_blank=True)
            dv.add(sq)
            ws.add_data_validation(dv)
    for k, v in (names or {}).items():
        try:
            wb.defined_names[k] = DefinedName(k, attr_text=v)
        except TypeError:
            wb.defined_names.append(DefinedName(k, attr_text=v))
    wb.save(str(out))


def pick_writer(choice):
    """Return (name, function) for 'auto', 'stdlib' or 'openpyxl'; raise RuntimeError if openpyxl is missing."""
    if choice in ('auto', 'openpyxl'):
        try:
            import openpyxl  # noqa: F401  optional
            return 'openpyxl', write_openpyxl
        except ImportError:
            if choice == 'openpyxl':
                raise RuntimeError('openpyxl is not installed; use --writer stdlib or install it')
    return 'stdlib', write_stdlib


# ------------------------------------------------------------------ read and insert (standard library)
NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'


def read_xlsx(path):
    """Return ([sheet names in order], {sheet: {(row, col): text}}) using the standard library."""
    import xml.etree.ElementTree as ET
    out, order = {}, []
    with zipfile.ZipFile(str(path)) as z:
        shared = []
        if 'xl/sharedStrings.xml' in z.namelist():
            for si in ET.fromstring(z.read('xl/sharedStrings.xml')).findall('{%s}si' % NS):
                shared.append(''.join(t.text or '' for t in si.iter('{%s}t' % NS)))
        rels = {}
        for rr in ET.fromstring(z.read('xl/_rels/workbook.xml.rels')):
            rels[rr.get('Id')] = rr.get('Target')
        wbx = ET.fromstring(z.read('xl/workbook.xml'))
        for s in wbx.find('{%s}sheets' % NS):
            name = s.get('name')
            rid = s.get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id')
            tgt = rels[rid].lstrip('/')
            tgt = tgt if tgt.startswith('xl/') else 'xl/' + tgt
            order.append(name)
            cells = {}
            for c in ET.fromstring(z.read(tgt)).iter('{%s}c' % NS):
                m = re.match(r'([A-Z]+)(\d+)', c.get('r'))
                col = 0
                for ch in m.group(1):
                    col = col * 26 + ord(ch) - 64
                t = c.get('t')
                if t == 'inlineStr':
                    txt = ''.join(x.text or '' for x in c.iter('{%s}t' % NS))
                else:
                    v = c.find('{%s}v' % NS)
                    f = c.find('{%s}f' % NS)
                    txt = v.text if v is not None else ('=' + f.text if f is not None and f.text else '')
                    if t == 's' and txt:
                        txt = shared[int(txt)]
                cells[(int(m.group(2)), col)] = txt or ''
            out[name] = cells
    return order, out


def _append_items(xml, tag, items):
    """Append items inside <tag ...>...</tag> and update its count attribute; return (xml, first new index)."""
    m = re.search(r'<%s\b([^>]*)/>' % tag, xml)
    if m:  # empty element
        xml = xml[:m.start()] + '<%s%s></%s>' % (tag, m.group(1), tag) + xml[m.end():]
    m = re.search(r'<%s\b([^>]*)>(.*?)</%s>' % (tag, tag), xml, re.S)
    inner = m.group(2)
    child = {'fonts': 'font', 'fills': 'fill', 'borders': 'border', 'cellXfs': 'xf'}[tag]
    n = len(re.findall(r'<%s\b' % child, inner))
    attrs = re.sub(r'\s*count="\d+"', '', m.group(1))
    new = '<%s count="%d"%s>%s%s</%s>' % (tag, n + len(items), attrs, inner, ''.join(items), tag)
    return xml[:m.start()] + new + xml[m.end():], n


def _theme_into_styles(styles):
    """Add the theme fonts, fills, border and xfs to an existing styles.xml; return (xml, {style key: xf index})."""
    if '<fonts' not in styles:
        raise RuntimeError('styles.xml has no fonts element')
    fonts, fills, xfs = [], [], []
    styles, f0 = _append_items(styles, 'fonts', ['<font>%s<sz val="%d"/><color rgb="FF000000"/><name val="Arial"/></font>'
                                                 % ('<b/>' if THEME[k][0] else '', THEME[k][1]) for k in STYLE_KEYS])
    fill_keys = [k for k in STYLE_KEYS if THEME[k][2]]
    styles, fl0 = _append_items(styles, 'fills', ['<fill><patternFill patternType="solid"><fgColor rgb="FF%s"/>'
                                                  '<bgColor indexed="64"/></patternFill></fill>' % THEME[k][2] for k in fill_keys])
    styles, b0 = _append_items(styles, 'borders', ['<border><left style="thin"><color rgb="FF000000"/></left><right style="thin">'
                                                   '<color rgb="FF000000"/></right><top style="thin"><color rgb="FF000000"/></top>'
                                                   '<bottom style="thin"><color rgb="FF000000"/></bottom><diagonal/></border>'])
    for i, k in enumerate(STYLE_KEYS):
        bold, size, fill, border, wrap, fmt = THEME[k]
        flid = fl0 + fill_keys.index(k) if fill else 0
        xfs.append('<xf numFmtId="%d" fontId="%d" fillId="%d" borderId="%d" xfId="0" applyFont="1" applyFill="1" '
                   'applyBorder="1" applyNumberFormat="1" applyAlignment="1"><alignment vertical="top"%s/></xf>'
                   % (fmt, f0 + i, flid, b0 if border else 0, ' wrapText="1"' if wrap else ''))
    styles, x0 = _append_items(styles, 'cellXfs', xfs)
    return styles, {k: x0 + i for i, k in enumerate(STYLE_KEYS)}


def insert_summary_sheet(path, sheet, out, rename_existing='Previous_Summary'):
    """Insert `sheet` as the first sheet named Summary of the workbook at `path`, writing `out`.

    A sheet already named Summary is replaced when its A1 ends with ' - Summary' (written by this
    tool before), otherwise it is renamed to `rename_existing` and formula references follow.
    """
    with zipfile.ZipFile(str(path)) as z:
        files = {n: z.read(n) for n in z.namelist()}
    wb = files['xl/workbook.xml'].decode('utf-8')
    rels = files['xl/_rels/workbook.xml.rels'].decode('utf-8')
    order, cells = read_xlsx(path)
    replace_target = None
    if 'Summary' in order:
        a1 = cells['Summary'].get((1, 1), '')
        m = re.search(r'<sheet\b[^>]*name="Summary"[^>]*/>', wb)
        rid = re.search(r'r:id="([^"]+)"', m.group(0)) or re.search(r'\bid="([^"]+)"', m.group(0))
        if a1.endswith(' - Summary'):
            tgt = re.search(r'<Relationship\b[^>]*Id="%s"[^>]*Target="([^"]+)"' % rid.group(1), rels) or \
                re.search(r'<Relationship\b[^>]*Target="([^"]+)"[^>]*Id="%s"' % rid.group(1), rels)
            replace_target = tgt.group(1).lstrip('/')
            replace_target = replace_target if replace_target.startswith('xl/') else 'xl/' + replace_target
        else:
            if rename_existing in order:
                raise RuntimeError('both Summary and %s exist; rename one first' % rename_existing)
            wb = wb.replace(m.group(0), m.group(0).replace('name="Summary"', 'name="%s"' % rename_existing))
            for n in list(files):
                if n.startswith('xl/worksheets/') or n == 'xl/workbook.xml':
                    t = files[n].decode('utf-8') if n != 'xl/workbook.xml' else wb
                    t = t.replace("'Summary'!", "%s!" % rename_existing).replace('Summary!', '%s!' % rename_existing)
                    if n == 'xl/workbook.xml':
                        wb = t
                    else:
                        files[n] = t.encode('utf-8')
    styles, sidx = _theme_into_styles(files['xl/styles.xml'].decode('utf-8'))
    files['xl/styles.xml'] = styles.encode('utf-8')
    body = sheet_xml(sheet, lambda st: sidx.get(st, sidx['cell'])).encode('utf-8')
    if replace_target:
        files[replace_target] = body
    else:
        k = 1
        while 'xl/worksheets/sheet%d.xml' % k in files:
            k += 1
        part = 'xl/worksheets/sheet%d.xml' % k
        files[part] = body
        ids = [int(x) for x in re.findall(r'Id="rId(\d+)"', rels)]
        rid = 'rId%d' % (max(ids or [0]) + 1)
        rels = rels.replace('</Relationships>', '<Relationship Id="%s" Type="http://schemas.openxmlformats.org/'
                            'officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>'
                            '</Relationships>' % (rid, k))
        ids = [int(x) for x in re.findall(r'sheetId="(\d+)"', wb)]
        wb = re.sub(r'<sheets>', '<sheets><sheet name="Summary" sheetId="%d" r:id="%s"/>' % (max(ids) + 1, rid), wb, 1)
        start = wb.find('<workbook')
        if 'xmlns:r="' not in wb[start:wb.find('>', start)]:
            wb = wb.replace('<workbook ', '<workbook xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" ', 1)
        wb = re.sub(r'localSheetId="(\d+)"', lambda mm: 'localSheetId="%d"' % (int(mm.group(1)) + 1), wb)
        wb = re.sub(r'(<workbookView\b[^>]*?)\s(activeTab|firstSheet)="\d+"', r'\1', wb)
        ct = files['[Content_Types].xml'].decode('utf-8')
        ct = ct.replace('</Types>', '<Override PartName="/%s" ContentType="application/vnd.openxmlformats-'
                        'officedocument.spreadsheetml.worksheet+xml"/></Types>' % part)
        files['[Content_Types].xml'] = ct.encode('utf-8')
        files['xl/_rels/workbook.xml.rels'] = rels.encode('utf-8')
        files.pop('xl/calcChain.xml', None)
        ct = files['[Content_Types].xml'].decode('utf-8')
        files['[Content_Types].xml'] = re.sub(r'<Override PartName="/xl/calcChain.xml"[^>]*/>', '', ct).encode('utf-8')
        rels = files['xl/_rels/workbook.xml.rels'].decode('utf-8')
        files['xl/_rels/workbook.xml.rels'] = re.sub(r'<Relationship\b[^>]*calcChain[^>]*/>', '', rels).encode('utf-8')
    files['xl/workbook.xml'] = wb.encode('utf-8')
    tmp = Path(str(out) + '.tmp')
    with zipfile.ZipFile(str(tmp), 'w', zipfile.ZIP_DEFLATED) as z:
        if '[Content_Types].xml' in files:
            z.writestr('[Content_Types].xml', files.pop('[Content_Types].xml'))
        for n, data in files.items():
            z.writestr(n, data)
    tmp.replace(out)
