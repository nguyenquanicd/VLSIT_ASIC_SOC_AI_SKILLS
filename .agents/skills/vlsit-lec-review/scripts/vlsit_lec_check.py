#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_lec_check.py
# Function : verify the LEC report, its language blocks, severities and counts
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check the delivered report against the rules (rule R-019, R-029 to R-031, R-034, R-035, R-041).

Usage   : vlsit_lec_check.py OUT --data OUT/lec_data.json --path RTL_ROOT [--require-confirmation]
          The findings register of the report needs one row per finding, risk and traced
          fail of lec_data.json, with Engineer Confirmation `Pending` or one of Fix setup,
          Fix RTL, Waive, Need more info; a decided row needs the engineer name and a
          YYYY-MM-DD date. --require-confirmation also fails every row still Pending (sign-off).
Output  : one line per problem, then the RESULT line.
Exit    : 0 pass, 1 error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SECTIONS = ['## 1. Environment', '## 2. Configuration risks', '## 3. Logs',
            '## 4. Five failing points', '## 5. Summary and actions']
VI_BLOCKS = ['Tiếng Việt']
SEVERITIES = {'Critical', 'High', 'Medium', 'Low'}
CITE = re.compile(r'([\w.\-]+\.(?:sv|v|tcl|do|log|rpt)):(\d+)')
# Findings register (rule R-041, gate policy section 8). The AI writes `Pending`; only the
# named engineer sets a decision, with a name and a YYYY-MM-DD date.
PENDING = 'Pending'
CONFIRMATIONS = ('Fix setup', 'Fix RTL', 'Waive', 'Need more info')
REGISTER_COLUMNS = ('ID', 'Severity', 'Title', 'Evidence', 'Proposed verdict',
                    'Engineer Confirmation', 'Engineer', 'Date', 'Resolution')
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')


def register_rows(text):
    """Return (header, rows) of the table whose header has an `Engineer Confirmation` column."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.strip().startswith('|') and 'engineer confirmation' in line.lower():
            header = [cell.strip() for cell in line.strip().strip('|').split('|')]
            rows = []
            for row in lines[index + 1:]:
                if not row.strip().startswith('|'):
                    break
                cells = [cell.strip() for cell in row.strip().strip('|').split('|')]
                if all(re.fullmatch(r':?-{3,}:?', cell) for cell in cells if cell):
                    continue
                rows.append(cells + [''] * (len(header) - len(cells)))
            return header, rows
    return [], []


def decision_problems(label, decision, engineer, date, require):
    """Return the problems of one engineer decision; an empty decision reads as Pending."""
    decision = (decision or PENDING).strip()
    if decision.lower() == PENDING.lower():
        return ['%s is still waiting for the engineer decision' % label] if require else []
    if decision not in CONFIRMATIONS:
        return ['%s: Engineer Confirmation %r is not one of %s or %s'
                % (label, decision, ', '.join(CONFIRMATIONS), PENDING)]
    problems = []
    if not str(engineer or '').strip() or str(engineer).strip() in ('-', '<name>'):
        problems.append('%s is decided (%s) without the engineer name' % (label, decision))
    if not ISO_DATE.match(str(date or '').strip('` ')):
        problems.append('%s is decided (%s) without a YYYY-MM-DD date' % (label, decision))
    return problems


def check_register(text, ids, problems, require):
    """Check the findings register of the report; return (rows, pending)."""
    header, rows = register_rows(text)
    if not header:
        if ids:
            problems.append('no findings register: add the table with the columns %s'
                            % ', '.join(REGISTER_COLUMNS))
        return 0, 0
    lower = [name.lower() for name in header]
    missing = [name for name in REGISTER_COLUMNS if name.lower() not in lower]
    if missing:
        problems.append('the findings register has no column %s' % ', '.join(missing))
        return 0, 0
    col = {name: lower.index(name.lower()) for name in REGISTER_COLUMNS}
    seen, pending = set(), 0
    for row in rows:
        rid = row[col['ID']].strip('` ')
        if not rid or rid.startswith('<'):
            continue
        seen.add(rid)
        decision = row[col['Engineer Confirmation']].strip('` ')
        if not decision:
            problems.append('register row %s has an empty Engineer Confirmation; write %s' % (rid, PENDING))
        if not decision or decision.lower() == PENDING.lower():
            pending += 1
        problems.extend(decision_problems('register row %s' % rid, decision, row[col['Engineer']],
                                          row[col['Date']], require))
    for rid in sorted(ids - seen):
        problems.append('%s is not listed in the findings register' % rid)
    return len(seen), pending


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('out')
    parser.add_argument('--data', required=True)
    parser.add_argument('--path', default='')
    parser.add_argument('--require-confirmation', action='store_true',
                        help='fail while any findings-register row is still Pending (sign-off)')
    args = parser.parse_args()
    out = Path(args.out)
    problems, warnings = [], []
    reports = list(out.glob('LEC_REVIEW_*.md'))
    if not reports:
        problems.append('no LEC_REVIEW_<design>.md in %s' % out)
    data_path = Path(args.data)
    if not data_path.exists():
        problems.append('no lec_data.json at %s' % args.data)
        data = {}
    else:
        data = json.loads(data_path.read_text(encoding='utf-8'))
    if not (out / 'checks.json').exists():
        problems.append('no checks.json in %s' % out)
    svg = sorted((out / 'svg').glob('*.svg')) if (out / 'svg').is_dir() else []
    if not svg:
        problems.append('no cone figure in %s/svg' % out)

    registered, pending = 0, 0
    if reports:
        text = reports[0].read_text(encoding='utf-8')
        ids = {str(entry.get('id')) for key in ('findings', 'risks', 'traced')
               for entry in data.get(key, []) if isinstance(entry, dict) and entry.get('id')}
        registered, pending = check_register(text, ids, problems, args.require_confirmation)
        position = -1
        for heading in SECTIONS:
            found = text.find(heading)
            if found < 0:
                problems.append('missing section %r' % heading)
            elif found < position:
                problems.append('section %r is out of order' % heading)
            else:
                position = found
        if len(re.findall('Tiếng Việt', text)) < 5:
            problems.append('the report has %d Vietnamese block(s), the five sections need one each'
                            % len(re.findall('Tiếng Việt', text)))
        for fail in data.get('traced', []):
            figure = '%s_cone.svg' % fail.get('id')
            if figure not in text:
                problems.append('cone figure %s is not linked from the report' % figure)
            if ('`%s`' % fail.get('id', '')) not in text:
                warnings.append('fail %s has no table row in the report' % fail.get('id'))
        counts = data.get('counts', {})
        summary = text.split('## 2.')[0]
        for key in ('fails', 'errors', 'warnings', 'traced'):
            if key in counts:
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
                    warnings.append('citation %s:%s points at a file outside the RTL root' % (name, line))
                elif int(line) > total:
                    problems.append('citation %s:%s is past the end of the file (%d lines)' % (name, line, total))

    for finding in data.get('findings', []):
        if finding.get('severity') not in SEVERITIES:
            problems.append('finding %s has severity %r' % (finding.get('id'), finding.get('severity')))
        problems.extend(decision_problems('finding %s' % finding.get('id'), finding.get('engineer_confirmation'),
                                          finding.get('engineer'), finding.get('date'), False))
    if data.get('traced') and len(data['traced']) > 5:
        problems.append('%d fails are traced; the rule allows five before asking (rule R-024)' % len(data['traced']))

    for problem in problems:
        print('ERROR: %s' % problem)
    for warning in warnings:
        print('WARN: %s' % warning)
    print('REGISTER: %d row(s), engineer confirmed %d, pending %d' % (registered, registered - pending, pending))
    print('RESULT: %s (%d error(s), %d warning(s), %d section(s), %d figure(s), %d traced fail(s))'
          % ('PASS' if not problems else 'FAIL', len(problems), len(warnings), len(SECTIONS),
             len(svg), len(data.get('traced', []))))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
