#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_rdc_check.py
# Function : verify the RDC report, its counts, citations, figures and verdicts
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check the delivered report against the rules before it is reported (rule R-026 to R-028, R-031, R-032, R-037).

Usage   : vlsit_rdc_check.py OUT --data OUT/rdc_data.json --path RTL_ROOT [--require-confirmation]
          The findings register needs one row per group of rdc_data.json with the engineer
          columns; a decided row needs the engineer name and a YYYY-MM-DD date.
          --require-confirmation also fails while any row is Pending (use it at sign-off).
Output  : one line per problem, then the RESULT line.
Exit    : 0 pass, 1 error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SECTIONS = ['## 1. Summary', '## 2. Inputs', '## 3. Reset domains', '## 4. Reset domain crossings',
            '## 5. Reset mechanisms', '## 6. Tool violation summary', '## 7. Groups by root cause',
            '## 8. SDC gaps', '## 9. Open questions']
VERDICTS = {'fix RTL', 'fix SDC', 'waive', 'not RDC'}
CITE = re.compile(r'([\w.\-]+\.(?:sv|v|sdc)):(\d+)')
# Engineer decision on each finding (reference/vlsit_gate_policy.md section 8). The AI
# writes `Pending`; only the named engineer replaces it with one of these values.
CONFIRMATIONS = ('Fix RTL', 'Fix SDC', 'Waive', 'Need more info')
PENDING = 'Pending'
REGISTER_COLUMNS = ('ID', 'Severity', 'Title', 'Evidence', 'Proposed verdict',
                    'Engineer Confirmation', 'Engineer', 'Date', 'Resolution')
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def register_rows(text):
    """Return (header, rows) of the findings register: the first table whose header has
    an `Engineer Confirmation` column; ([], []) when the report has none."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith('|') and 'engineer confirmation' in line.lower():
            header = [c.strip() for c in line.strip().strip('|').split('|')]
            rows = []
            for row in lines[index + 1:]:
                if not row.strip().startswith('|'):
                    break
                cells = [c.strip() for c in row.strip().strip('|').split('|')]
                if all(re.fullmatch(r':?-{3,}:?', c) for c in cells if c):
                    continue
                rows.append(cells + [''] * (len(header) - len(cells)))
            return header, rows
    return [], []


def check_decision(rid, decision, engineer, date, require, problems):
    """Check one engineer decision; return 'pending', 'confirmed' or 'bad'."""
    decision, engineer, date = decision.strip('` '), engineer.strip(), date.strip('` ')
    if not decision or decision.lower() == PENDING.lower():
        if not decision:
            problems.append('%s has an empty Engineer Confirmation; write %s' % (rid, PENDING))
        if require:
            problems.append('%s is still waiting for the engineer decision' % rid)
        return 'pending'
    if decision.lower() not in {value.lower() for value in CONFIRMATIONS}:
        problems.append('%s: Engineer Confirmation %r is not one of %s or %s'
                        % (rid, decision, ', '.join(CONFIRMATIONS), PENDING))
        return 'bad'
    if engineer in ('', '-') or engineer.startswith('<'):
        problems.append('%s is decided (%s) without the engineer name' % (rid, decision))
    if not ISO_DATE.match(date):
        problems.append('%s is decided (%s) without a YYYY-MM-DD date' % (rid, decision))
    return 'confirmed'


def check_register(text, ids, require, problems, warnings):
    """Check the findings register against the finding IDs; return (confirmed, pending)."""
    header, rows = register_rows(text)
    if not header:
        if ids:
            problems.append('no findings register: add the table with the columns %s' % ', '.join(REGISTER_COLUMNS))
        return 0, 0
    lower = [name.lower() for name in header]
    missing = [name for name in REGISTER_COLUMNS if name.lower() not in lower]
    if missing:
        problems.append('the findings register has no column %s' % ', '.join(missing))
        return 0, 0
    col = {name: lower.index(name.lower()) for name in REGISTER_COLUMNS}
    seen, tally = set(), {'confirmed': 0, 'pending': 0, 'bad': 0}
    for row in rows:
        rid = row[col['ID']].strip('` ')
        if not rid or rid.startswith('<'):
            continue
        seen.add(rid)
        state = check_decision('register row %s' % rid, row[col['Engineer Confirmation']],
                               row[col['Engineer']], row[col['Date']], require, problems)
        tally[state] += 1
        if state == 'confirmed' and row[col['Engineer Confirmation']].strip('` ').lower() != 'need more info' \
                and not row[col['Resolution']].strip():
            warnings.append('register row %s is decided without a resolution (commit, revision or waiver ID)' % rid)
    for rid in sorted(ids - seen):
        problems.append('%s is not listed in the findings register' % rid)
    if ids:
        for rid in sorted(seen - ids):
            problems.append('the findings register lists %s, which the report does not define' % rid)
    return tally['confirmed'], tally['pending']


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('out')
    parser.add_argument('--data', required=True)
    parser.add_argument('--path', default='')
    parser.add_argument('--require-confirmation', action='store_true',
                        help='fail while any finding is still Pending (sign-off)')
    args = parser.parse_args()
    out = Path(args.out)
    problems, warnings = [], []
    confirmed = pending = 0

    reports = list(out.glob('RDC_REVIEW_*.md'))
    if not reports:
        problems.append('no RDC_REVIEW_<design>.md in %s' % out)
    data_path = Path(args.data)
    if not data_path.exists():
        problems.append('no rdc_data.json at %s' % args.data)
        data = {}
    else:
        data = json.loads(data_path.read_text(encoding='utf-8'))
    if not (out / 'violations.json').exists():
        problems.append('no violations.json in %s' % out)
    svg = sorted((out / 'svg').glob('*.svg')) if (out / 'svg').is_dir() else []
    if not svg:
        problems.append('no SVG figure in %s/svg' % out)

    for figure_path in svg:
        if not figure_path.with_suffix('.drawio').is_file():
            problems.append('figure %s has no draw.io source %s (R-018: every figure is a draw.io file)'
                            % (figure_path.name, figure_path.with_suffix('.drawio').name))

    if reports:
        text = reports[0].read_text(encoding='utf-8')
        position = -1
        for heading in SECTIONS:
            found = text.find(heading)
            if found < 0:
                problems.append('missing section %r' % heading)
            elif found < position:
                problems.append('section %r is out of order' % heading)
            else:
                position = found
        mechanisms = data.get('mechanisms', [])
        for entry in mechanisms:
            name = Path(entry.get('figure', '')).name
            if name and name not in text:
                problems.append('figure %s is not linked from the report' % name)
        groups = data.get('groups', [])
        listed = len(re.findall(r'^\|\s*G-\d+', text, re.M))
        if listed and groups and listed < len(groups):
            warnings.append('the report lists %d group row(s) and the data has %d' % (listed, len(groups)))
        ids = {str(group.get('id')) for group in groups if group.get('id')}
        confirmed, pending = check_register(text, ids, args.require_confirmation, problems, warnings)
        counts = data.get('counts', {})
        summary = text.split('## 2.')[0]
        for key in ('domains', 'crossings', 'groups'):
            if key in counts and ('| %s |' % key) in summary.lower():
                value = re.search(r'\|\s*%s\s*\|\s*`?(\d+)`?' % key, summary, re.I)
                if value and int(value.group(1)) != counts[key]:
                    problems.append('summary says %s=%s and the data says %d' % (key, value.group(1), counts[key]))
        if args.path:
            root = Path(args.path)
            cache = {}
            for name, line in CITE.findall(text):
                if name not in cache:
                    candidate = root / name
                    cache[name] = (candidate.read_text(encoding='utf-8', errors='replace').count('\n') + 1
                                   if candidate.exists() else None)
                total = cache[name]
                if total is None:
                    problems.append('citation %s:%s points at a missing file' % (name, line))
                elif int(line) > total:
                    problems.append('citation %s:%s is past the end of the file (%d lines)' % (name, line, total))

    for group in data.get('groups', []):
        if 'engineer_confirmation' in group:
            check_decision('group %s in the data' % group.get('id'), str(group.get('engineer_confirmation') or ''),
                           str(group.get('engineer') or ''), str(group.get('date') or ''),
                           args.require_confirmation, problems)
        verdict = group.get('verdict', '')
        if verdict not in VERDICTS:
            problems.append('group %s has verdict %r, not one of %s' % (group.get('id'), verdict, sorted(VERDICTS)))
        if verdict == 'waive' and not (group.get('mechanism') and group.get('risk')):
            problems.append('group %s is waived without a mechanism and a risk' % group.get('id'))
        if verdict == 'fix SDC' and not group.get('sdc_command'):
            problems.append('group %s is a fix SDC without a command' % group.get('id'))
    for entry in data.get('mechanisms', []):
        if entry.get('name') and Path(entry.get('figure', '')).name not in {p.name for p in svg}:
            warnings.append('mechanism %s has no figure file' % entry.get('name'))

    for problem in problems:
        print('ERROR: %s' % problem)
    for warning in warnings:
        print('WARN: %s' % warning)
    print('RESULT: %s (%d error(s), %d warning(s), %d section(s), %d figure(s), %d group(s), '
          'engineer confirmed %d, pending %d)'
          % ('PASS' if not problems else 'FAIL', len(problems), len(warnings), len(SECTIONS),
             len(svg), len(data.get('groups', [])), confirmed, pending))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
