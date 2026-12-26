#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_dv_spec_check.py
# Function : check a design verification specification against the template and rules R-248, R-249, R-290 to R-305, R-320
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check `dv_spec.md` written from `reference/templates/vlsit_dv_spec.md.tpl`.

Usage  : vlsit_dv_spec_check.py <dv_spec.md> --issue design|as-built
Checks : the document control table and the evidence paragraph (R-290); every section and
         subsection of the template; no placeholder left; two or more environment options and
         the recorded choice (R-249); the method allocation table (R-291); a purpose and a
         limitation per component (R-292); the test template, the rules and the review
         checklist (R-293); the oracle table with a filled "cannot detect" column, the oracle
         qualification and the pass rule (R-294); for the as-built issue, the inventory,
         results, coverage, gaps and recommendations with their sources (R-295); the
         environment and testbench structure figures, the legend, the diagram source, an internal
         diagram entry per component and the component names in the diagram sources (R-296);
         the superseded-documents table (R-297); the DUT boundary and the signal-level
         interface table (R-298); the independent build flow without scratch or personal
         paths (R-299); the testcase structure, seed and self-checking policy (R-300); the
         bind-able checker table with hit counting and the unexercised-checker rule (R-301);
         the scoreboard table (R-302); the independent model of every link (R-320, R-321); the coverage strategy (R-303); the regression tiers
         and branches (R-304); the generated traceability table (R-305).
Output : one ERROR or WARN line per problem, then RESULT: PASS or FAIL.
Exit   : 0 pass, 1 fail, 2 usage error.
It checks the structure and the completeness, not the truth of the content: the human
approver judges that with the checklist of reference/vlsit_dv_spec_guide.md.
"""
import argparse
import re
import sys
from pathlib import Path

SECTIONS = [
    ('1', 'Introduction', ['1.1', '1.2', '1.3', '1.4', '1.5', '1.6']),
    ('2', 'Verification strategy', ['2.1', '2.2', '2.3', '2.4', '2.5', '2.6']),
    ('3', 'Environment options', ['3.1', '3.2', '3.3', '3.4']),
    ('4', 'Environment architecture', ['4.1', '4.2', '4.3', '4.4', '4.5', '4.6', '4.7']),
    ('5', 'Component description', []),
    ('6', 'Methodology', ['6.1', '6.2', '6.3', '6.4']),
    ('7', 'How to write a test', ['7.1', '7.2', '7.3', '7.4', '7.5', '7.6', '7.7', '7.8']),
    ('8', 'How correctness is ensured', ['8.1', '8.2', '8.3', '8.4', '8.5', '8.6', '8.7', '8.8', '8.9', '8.10', '8.11']),
    ('9', 'Test inventory', []),
    ('10', 'Results', []),
    ('11', 'Coverage and assertion status', []),
    ('12', 'Known gaps', ['12.1', '12.2']),
    ('13', 'Risks', []),
    ('14', 'Approval', []),
]
CONTROL_ROWS = ('Version', 'Issue', 'Date', 'Status', 'Diagram source')
PLACEHOLDER = re.compile(r'<[A-Za-z][^<>\n]*>')
CODE_PLACEHOLDER = re.compile(r'<[a-z][a-z ,./:()\'"-]{8,}>')
SOURCE_REF = re.compile(r'[\w./-]+\.(?:log|json|csv|txt|sv|svh|v|py|md|xml|yaml|dat)\b|`[^`]+:\d+')
NOT_RUN = re.compile(r'not run', re.I)
# a path that ties the build to one machine, one user or a scratch area (R-299)
LOCAL_PATH = re.compile(r'(?:\b[A-Za-z]:[\\/]|(?:^|[\s"\'=])/(?:tmp|home|Users|scratch)/|~/|\$HOME\b|%USERPROFILE%'
                        r'|\bAppData\b|\bscratch(?:pad)?\b|[\\/]tmp[\\/])', re.I)


class Report:
    def __init__(self):
        self.errors, self.warnings = [], []

    def error(self, rule, msg):
        self.errors.append('ERROR %s %s' % (rule, msg))

    def warn(self, rule, msg):
        self.warnings.append('WARN %s %s' % (rule, msg))


def strip_code(text):
    return re.sub(r'```.*?```', '', text, flags=re.S)


def find_section(text, number, level):
    """Return the body of the heading `## N.` (level 2) or `### N.M` (level 3), or None."""
    hashes = '#' * level
    pattern = r'^%s %s\.?\s.*$' % (hashes, re.escape(number))
    found = re.search(pattern, text, re.M)
    if not found:
        return None
    rest = text[found.end():]
    stop = re.search(r'^#{1,%d} ' % level, rest, re.M)
    return rest[:stop.start()] if stop else rest


def table_rows(body):
    """Data rows of the first Markdown table in `body`, as lists of cells."""
    rows, started = [], False
    for line in (body or '').splitlines():
        if line.strip().startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if not started:
                started, header = True, cells
                continue
            if all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                continue
            rows.append(cells)
        elif started:
            break
    return rows


def table_header(body):
    for line in (body or '').splitlines():
        if line.strip().startswith('|'):
            return [c.strip() for c in line.strip().strip('|').split('|')]
    return []


def empty(cell):
    return cell.strip() in ('', '-', '—', 'n/a', 'N/A', 'none', 'None')


def check_control(text, rep):
    head = text.split('\n## ', 1)[0]
    rows = {r[0]: r[1] if len(r) > 1 else '' for r in table_rows(head)}
    for name in CONTROL_ROWS:
        if empty(rows.get(name, '')):
            rep.error('R-290', 'the document control table has no %r row' % name)
    if 'sign-off' not in rows.get('Status', '').lower():
        rep.error('R-290', 'the Status row must say that the document is not a sign-off')
    if '**How to read this document.**' not in head:
        rep.error('R-290', 'the "How to read this document" paragraph is missing')
    return rows.get('Issue', '')


def check_structure(text, rep):
    for number, title, subs in SECTIONS:
        body = find_section(text, number, 2)
        if body is None:
            rep.error('R-248', 'section "## %s. %s" is missing' % (number, title))
            continue
        for sub in subs:
            sub_body = find_section(text, sub, 3)
            if sub_body is None:
                rep.error('R-248', 'subsection "### %s" is missing' % sub)
            elif not strip_code(sub_body).strip() and '```' not in sub_body:
                rep.error('R-248', 'subsection "### %s" is empty' % sub)
    if not re.search(r'^## Appendix A', text, re.M):
        rep.error('R-295', 'Appendix A (reproduction commands) is missing')


def check_placeholders(text, rep):
    for lineno, line in enumerate(strip_code(text).splitlines(), 1):
        for hit in PLACEHOLDER.findall(line):
            rep.error('R-248', 'placeholder left: %s' % hit[:60])
    for block in re.findall(r'```.*?```', text, flags=re.S):
        for hit in CODE_PLACEHOLDER.findall(block):
            rep.error('R-248', 'placeholder left in a code block: %s' % hit[:60])


def check_options(text, rep):
    sec = find_section(text, '3', 2) or ''
    options = re.findall(r'^#### Option\s+\S+', sec, re.M)
    if len(options) < 2:
        rep.error('R-249', 'section 3 has %d environment option(s); at least two are required' % len(options))
    comparison = table_rows(find_section(text, '3.2', 3))
    if len(comparison) < 10:
        rep.error('R-249', 'the comparison table of 3.2 has %d criteria; fill every criterion of the template' % len(comparison))
    choice = {r[0]: r[1] if len(r) > 1 else '' for r in table_rows(find_section(text, '3.4', 3))}
    for key in ('Chosen option', 'Date and person'):
        if empty(choice.get(key, '')):
            rep.error('R-249', 'the user\'s choice in 3.4 has no %r' % key)


def check_strategy(text, rep):
    goals = find_section(text, '2.1', 3) or ''
    if len(re.findall(r'^\s*\d+\.\s+\S', goals, re.M)) < 1:
        rep.error('R-291', 'section 2.1 has no numbered goal')
    if len(table_rows(find_section(text, '2.2', 3))) < 1:
        rep.error('R-291', 'section 2.2 has no level row')
    rows = table_rows(find_section(text, '2.4', 3))
    if not rows:
        rep.error('R-291', 'the method allocation table of 2.4 has no row')
    for row in rows:
        if empty(row[-1]):
            rep.error('R-291', 'method allocation row %r has no status' % row[0][:40])
    scope = find_section(text, '1.2', 3) or ''
    if 'out of scope' not in scope.lower():
        rep.error('R-291', 'section 1.2 does not list what is out of scope')


def check_components(text, rep):
    sec = find_section(text, '5', 2) or ''
    parts = re.split(r'^### (5\.\d+.*)$', sec, flags=re.M)
    names = parts[1::2]
    if not names:
        rep.error('R-292', 'section 5 describes no component (### 5.N)')
    for name, body in zip(names, parts[2::2]):
        for heading in ('**Purpose.**', '**Limitations.**'):
            if heading not in body:
                rep.error('R-292', 'component %r has no %s paragraph' % (name[:40], heading.strip('*')))
    if len(table_rows(find_section(text, '4.3', 3))) < 1:
        rep.error('R-292', 'the file map of 4.3 has no row')
    fig = find_section(text, '4.1', 3) or ''
    if '![' not in fig:
        rep.error('R-292', 'section 4.1 has no figure')


def find_file(name, base):
    """Resolve `name` relative to the document folder or one of its four parents."""
    for folder in [base] + list(base.parents)[:4]:
        candidate = folder / name
        if candidate.is_file():
            return candidate
    return None


def check_diagrams(text, path, rep):
    sec = find_section(text, '4.1', 3) or ''
    images = re.findall(r'!\[([^\]]*)\]\(([^)\s]+)\)', sec)
    labels = ' '.join(alt for alt, _ in images) + ' ' + ' '.join(
        line for line in sec.splitlines() if line.lstrip().startswith(('*Figure', '_Figure')))
    labels = labels.lower()
    if len(images) < 2:
        rep.error('R-296', 'section 4.1 has %d figure(s); the environment and the testbench structure figures are required'
                  % len(images))
    if 'testbench structure' not in labels:
        rep.error('R-296', 'section 4.1 has no figure captioned "Testbench structure"')
    if 'environment' not in labels:
        rep.error('R-296', 'section 4.1 has no figure captioned "Environment"')
    if 'legend' not in sec.lower():
        rep.error('R-296', 'section 4.1 does not require or describe a legend for the figures')

    head = text.split('\n## ', 1)[0]
    source_cell = next((r[1] for r in table_rows(head) if r and r[0] == 'Diagram source' and len(r) > 1), '')
    sources = re.findall(r'[\w./\\-]+\.drawio\b', source_cell)
    if not sources:
        rep.error('R-296', 'the Diagram source row names no .drawio source (every figure is a draw.io file)')
    for fence in re.findall(r'^```\s*(mermaid|tikz|latex|dot|graphviz|plantuml|puml)\b', text, flags=re.M | re.I):
        rep.error('R-296', 'a %s diagram block is used; every figure is a draw.io file' % fence)
    diagram_text = ''
    for name in sources:
        found = find_file(name, path.parent)
        if found is None:
            rep.warn('R-296', 'diagram source %s was not found next to the document' % name)
        else:
            diagram_text += '\n' + found.read_text(encoding='utf-8', errors='replace')

    comp = find_section(text, '5', 2) or ''
    parts = re.split(r'^### (5\.\d+.*)$', comp, flags=re.M)
    for title, body in zip(parts[1::2], parts[2::2]):
        if '**Internal diagram.**' not in body:
            rep.error('R-296', 'component %r has no "Internal diagram." paragraph (a figure, or "Not needed" and the reason)'
                      % title[:40])
    if not diagram_text.strip():
        rep.warn('R-296', 'no diagram source could be read; the component names in the figures were not compared')
        return
    for title in parts[1::2]:
        name = re.sub(r'^5\.\d+\s+', '', title).split(':')[0].strip().strip('`')
        stem = Path(name.split()[0]).stem if name else ''
        if stem and stem not in diagram_text:
            rep.warn('R-296', 'component %r is not named in any diagram source' % stem)


def check_test_writing(text, rep):
    tpl = find_section(text, '7.1', 3) or ''
    code = ''.join(re.findall(r'```.*?```', tpl, flags=re.S))
    for name in ('Purpose', 'Checks', 'Oracle', 'Defect', 'Replay'):
        if not re.search(r'\b%s\b\s*:' % name, code):
            rep.error('R-293', 'the file template of 7.1 has no %r header field' % name)
    rules = find_section(text, '7.4', 3) or ''
    if len(re.findall(r'^\s*\d+\.\s+\S', rules, re.M)) < 3:
        rep.error('R-293', 'section 7.4 has fewer than three numbered rules for a test')
    if len(table_rows(find_section(text, '7.7', 3))) < 5:
        rep.error('R-293', 'the review checklist of 7.7 has fewer than five questions')
    if '```' not in (find_section(text, '7.6', 3) or ''):
        rep.error('R-293', 'section 7.6 gives no command to run a test')


def check_correctness(text, rep):
    sec = find_section(text, '8.1', 3)
    header = [h.lower() for h in table_header(sec)]
    if not any('cannot detect' in h for h in header):
        rep.error('R-294', 'the oracle table of 8.1 has no "What it cannot detect" column')
    else:
        idx = next(i for i, h in enumerate(header) if 'cannot detect' in h)
        rows = table_rows(sec)
        if not rows:
            rep.error('R-294', 'the oracle table of 8.1 has no row')
        for row in rows:
            if len(row) <= idx or empty(row[idx]):
                rep.error('R-294', 'oracle %r states nothing it cannot detect' % row[0][:40])
    if len(table_rows(find_section(text, '8.2', 3))) < 1:
        rep.error('R-294', 'the oracle qualification table of 8.2 has no row')
    if len(strip_code(find_section(text, '8.4', 3) or '').strip()) < 40:
        rep.error('R-294', 'the pass rule of 8.4 is not described')
    if len(strip_code(find_section(text, '8.7', 3) or '').strip()) < 20:
        rep.error('R-294', 'the residual risk of 8.7 is not described')


def check_results(text, issue, rep):
    inventory = table_rows(find_section(text, '9', 2))
    if not inventory:
        rep.error('R-295', 'the test inventory of section 9 has no row')
    if len(table_rows(find_section(text, '14', 2))) < 1:
        rep.error('R-290', 'the approval table of section 14 has no row')
    if issue != 'as-built':
        return
    for number in ('10', '11'):
        body = find_section(text, number, 2) or ''
        if re.search(r'not run:\s*design issue', body, re.I):
            rep.error('R-295', 'section %s still says "Not run: design issue" in the as-built issue' % number)
    summary = table_rows(find_section(text, '10.1', 3) or find_section(text, '10', 2))
    if not summary:
        rep.error('R-295', 'the results summary of section 10 has no row')
    if not SOURCE_REF.search(find_section(text, '10', 2) or ''):
        rep.error('R-290', 'section 10 cites no run record (log, receipt or summary file)')
    if len(table_rows(find_section(text, '11', 2))) < 1:
        rep.error('R-295', 'the coverage and assertion status of section 11 has no row')
    gaps = find_section(text, '12.1', 3) or ''
    if not re.search(r'^\s*\d+\.\s+\S', gaps, re.M) and 'none found' not in gaps.lower():
        rep.error('R-295', 'section 12.1 lists no inconsistency and does not say "None found"')
    if len(table_rows(find_section(text, '12.2', 3))) < 1:
        rep.error('R-295', 'the gaps of the method in 12.2 have no row')
    if len(table_rows(find_section(text, '13', 2))) < 1:
        rep.error('R-295', 'section 13 has no risk or recommendation')
    not_run = [r[0] for r in inventory if r and NOT_RUN.search(r[-1])]
    if inventory and len(not_run) == len(inventory):
        rep.warn('R-295', 'every test of section 9 is "not run" in the as-built issue')


def tables(body):
    """Every Markdown table of `body` as (header, rows), in order."""
    out, header, rows = [], None, []
    for line in (body or '').splitlines() + ['']:
        if line.strip().startswith('|'):
            cells = [c.strip() for c in line.strip().strip('|').split('|')]
            if header is None:
                header = cells
            elif not all(re.fullmatch(r':?-{3,}:?', c) for c in cells):
                rows.append(cells + [''] * (len(header) - len(cells)))
        elif header is not None:
            out.append((header, rows))
            header, rows = None, []
    return out


def column(header, rows, word):
    """Cells of the first column whose header contains `word` (case-insensitive), or None."""
    for i, name in enumerate(header):
        if word.lower() in name.lower():
            return [row[i] if i < len(row) else '' for row in rows]
    return None


def require_columns(rule, where, body, words, rep, index=0):
    found = tables(body)
    if len(found) <= index or not found[index][1]:
        rep.error(rule, '%s has no table row' % where)
        return None
    header, rows = found[index]
    for word in words:
        cells = column(header, rows, word)
        if cells is None:
            rep.error(rule, '%s has no %r column' % (where, word))
            continue
        for row, cell in zip(rows, cells):
            if empty(cell):
                rep.error(rule, '%s row %r has no %s' % (where, row[0][:40], word))
    return header, rows


def check_environment_contract(text, rep):
    """R-297 to R-305: the sections that make the specification one complete, reusable description."""
    sup = table_rows(find_section(text, '1.6', 3))
    if not sup:
        rep.warn('R-297', 'the superseded-documents table of 1.6 has no row; write "None" when there is no earlier document')
    require_columns('R-298', 'the DUT boundary table of 1.5', find_section(text, '1.5', 3), ['Value'], rep)
    require_columns('R-298', 'the interface table of 4.6', find_section(text, '4.6', 3),
                    ['Signals', 'Direction', 'Clock', 'Reset'], rep)

    build = find_section(text, '4.7', 3) or ''
    if require_columns('R-299', 'the build table of 4.7', build, ['Filelist', 'Command'], rep):
        for lineno, line in enumerate(strip_code(build).splitlines(), 1):
            hit = LOCAL_PATH.search(line)
            if hit and line.strip().startswith('|'):
                rep.error('R-299', 'section 4.7 ties the build to a local, personal or scratch path: %r'
                          % line.strip()[:70])

    tc = (find_section(text, '7.8', 3) or '').lower()
    for word, what in (('seed', 'the seed policy'), ('replay', 'how to replay a seed'),
                       ('self-check', 'the self-checking rule')):
        if word not in tc:
            rep.error('R-300', 'section 7.8 does not state %s' % what)

    chk = find_section(text, '8.8', 3) or ''
    require_columns('R-301', 'the checker table of 8.8', chk, ['Bind', 'Requirement', 'Hit count'], rep)
    if 'unexercised' not in chk.lower():
        rep.error('R-301', 'section 8.8 does not state what happens to an unexercised assertion or checker')

    require_columns('R-302', 'the scoreboard table of 8.9', find_section(text, '8.9', 3),
                    ['Matching', 'End-of-test'], rep)

    links = require_columns('R-320', 'the independent model table of 8.10', find_section(text, '8.10', 3),
                            ['Peer', 'Verification model', 'Derived from', 'Compared'], rep)
    if links:
        for row, cell in zip(links[1], column(links[0], links[1], 'shares') or [''] * len(links[1])):
            if not re.match(r'no\b', cell.strip(), re.I):
                rep.error('R-321', 'the model of %r must share no code with the design; its "Shares code" cell is not "no"' % row[0][:40])

    ext = find_section(text, '8.11', 3)
    if not re.search(r'^\s*No external device:\s*(?!<)\S', ext or '', re.M | re.I):
        require_columns('R-323', 'the external device model table of 8.11', ext,
                        ['Model used', 'Origin', 'license', 'timing', 'Reason'], rep)

    cov = find_section(text, '6.3', 3) or ''
    require_columns('R-303', 'the coverage metric table of 6.3', cov, ['Target'], rep)
    for label in ('Merge:', 'Exclusions', 'Fast closure:'):
        found = re.search(r'^\s*-\s*%s[^\n]*' % re.escape(label), cov, re.M)
        if not found or len(found.group(0).strip()) < len(label) + 12:
            rep.error('R-303', 'section 6.3 does not describe %r' % label.rstrip(':'))

    reg = find_section(text, '6.4', 3) or ''
    require_columns('R-304', 'the regression tier table of 6.4', reg, ['Seeds', 'budget'], rep)
    branches = require_columns('R-304', 'the branch table of 6.4', reg, ['Applies'], rep, index=1)
    if branches:
        names = ' '.join(row[0] for row in branches[1]).lower()
        for name in ('rtl', 'netlist', 'metastab'):
            if name not in names:
                rep.error('R-304', 'the branch table of 6.4 has no %s branch row (write "no" and the reason when it does not apply)'
                          % name)

    trace = find_section(text, '2.6', 3) or ''
    if '```' not in trace:
        rep.error('R-305', 'section 2.6 gives no command that generates the traceability table')
    require_columns('R-305', 'the traceability table of 2.6', trace, ['Testcases', 'Checks'], rep)


def check_evidence(text, path, rep):
    refs = len(re.findall(r'`[^`\n]+:\d+(?:-\d+)?`|[\w./-]+\.\w+:\d+', text))
    if refs == 0:
        rep.warn('R-290', 'the document cites no `path:line`; every number needs its source')
    for target in re.findall(r'!\[[^\]]*\]\(([^)\s]+)\)', text):
        if not re.match(r'https?:', target) and not (path.parent / target).exists():
            rep.warn('R-248', 'figure %s does not exist next to the document' % target)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('spec')
    parser.add_argument('--issue', required=True, choices=('design', 'as-built'))
    args = parser.parse_args(argv)
    path = Path(args.spec)
    if not path.is_file():
        print('ERROR: %s does not exist' % path)
        return 2
    text = path.read_text(encoding='utf-8')
    rep = Report()
    issue_cell = check_control(text, rep)
    if args.issue == 'as-built' and 'as-built' not in issue_cell.lower():
        rep.warn('R-295', 'the Issue row says %r; an as-built check expects "as-built"' % issue_cell)
    check_structure(text, rep)
    check_placeholders(text, rep)
    check_options(text, rep)
    check_strategy(text, rep)
    check_components(text, rep)
    check_diagrams(text, path, rep)
    check_test_writing(text, rep)
    check_correctness(text, rep)
    check_results(text, args.issue, rep)
    check_environment_contract(text, rep)
    check_evidence(text, path, rep)
    for line in rep.errors + rep.warnings:
        print(line)
    print('RESULT: %s (%d error(s), %d warning(s), issue %s)'
          % ('PASS' if not rep.errors else 'FAIL', len(rep.errors), len(rep.warnings), args.issue))
    return 0 if not rep.errors else 1


if __name__ == '__main__':
    sys.exit(main())
