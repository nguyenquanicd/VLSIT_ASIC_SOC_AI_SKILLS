#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_soc_check.py
# Function : verify the SoC review report, its findings and its artefacts
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check the delivered SoC report against the rules (rule R-005, R-027 to R-031, R-036).

Usage   : vlsit_soc_check.py OUT --data OUT/soc_data.json [--path RTL_ROOT] [--require-confirmation]
          The findings register needs one row per F-NN with the engineer columns; a decided
          row needs the engineer name and a YYYY-MM-DD date. --require-confirmation also
          fails while any finding is Pending (use it at sign-off).
Output  : one line per problem, then the RESULT line.
Exit    : 0 pass, 1 error.
"""
import argparse
import json
import re
import sys
from pathlib import Path

SECTIONS = ['## 1. Summary', '## 2. Inputs', '## 3. HAS coverage', '## 4. System facts',
            '## 5. Hierarchy and connections', '## 6. Connection findings',
            '## 7. Tie, pulse and limitation findings', '## 8. Findings and fixes',
            '## 9. Actions and limits']
NAME = re.compile(r'^vlsit_soc_(\d{4}-\d{2}-\d{2})\.md$')
SEVERITIES = {'Critical', 'High', 'Medium', 'Low'}
# Engineer decision on each finding (reference/vlsit_gate_policy.md section 8). The AI
# writes `Pending`; only the named engineer replaces it with one of these values.
CONFIRMATIONS = ('Fix RTL', 'Update HAS', 'Waive', 'Need more info')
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
    reports = list(out.glob('vlsit_soc_*.md'))
    if not reports:
        problems.append('no vlsit_soc_<YYYY-MM-DD>.md in %s' % out)
    elif not NAME.match(reports[0].name):
        problems.append('file name %r is not vlsit_soc_<YYYY-MM-DD>.md' % reports[0].name)
    data = {}
    if Path(args.data).exists():
        data = json.loads(Path(args.data).read_text(encoding='utf-8'))
    else:
        problems.append('no soc_data.json at %s' % args.data)
    for artefact in ('has.md', 'has.json', 'rtl.json', 'findings.json'):
        if not (out / artefact).exists():
            problems.append('missing artefact %s' % artefact)
    if not (out / 'assets').is_dir():
        warnings.append('no assets/ folder; the HAS figures were not extracted')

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
        if len(re.findall('Tiếng Việt', text)) < 8:
            problems.append('the report has %d Vietnamese block(s); the sections need one each'
                            % len(re.findall('Tiếng Việt', text)))
        for block in re.split(r'^### F-', text, flags=re.M)[1:]:
            title = block.splitlines()[0].strip()
            for field in ('Severity', 'Evidence', 'Verdict'):
                if ('- %s:' % field) not in block:
                    problems.append('finding %r has no %s' % (title[:40], field))
            severity = re.search(r'^- Severity:\s*`?(Critical|High|Medium|Low)`?', block, re.M)
            if severity and severity.group(1) not in SEVERITIES:
                problems.append('finding %r has severity %r' % (title[:40], severity.group(1)))
            verdict = re.search(r'^- Verdict:\s*`?([a-z ]+)`?', block, re.M)
            if verdict and verdict.group(1).strip() == 'fix RTL':
                if '- Fix:' not in block or '- Why:' not in block:
                    problems.append('finding %r is a fix RTL without a change or a reason' % title[:40])
        ids = {'F-' + block.split()[0] for block in re.split(r'^### F-', text, flags=re.M)[1:] if block.split()}
        confirmed, pending = check_register(text, ids, args.require_confirmation, problems, warnings)
        counts = data.get('counts', {})
        summary = text.split('## 2.')[0]
        for key in ('instances', 'nets', 'findings'):
            if key in counts:
                value = re.search(r'\|\s*%s\s*\|\s*`?(\d+)`?' % key, summary, re.I)
                if value and int(value.group(1)) != counts[key]:
                    problems.append('summary says %s=%s and the data says %d' % (key, value.group(1), counts[key]))
        if args.path:
            for name in re.findall(r'([\w.\-]+\.(?:sv|v)):(\d+)', text):
                path = Path(args.path) / name[0]
                if path.exists() and int(name[1]) > path.read_text(encoding='utf-8', errors='replace').count('\n') + 1:
                    problems.append('citation %s:%s is past the end of the file' % name)

    for finding in data.get('findings', []):
        if isinstance(finding, dict) and 'engineer_confirmation' in finding:
            check_decision('finding %s in the data' % finding.get('id'), str(finding.get('engineer_confirmation') or ''),
                           str(finding.get('engineer') or ''), str(finding.get('date') or ''),
                           args.require_confirmation, problems)

    for problem in problems:
        print('ERROR: %s' % problem)
    for warning in warnings:
        print('WARN: %s' % warning)
    print('RESULT: %s (%d error(s), %d warning(s), %d section(s), %d finding(s) in data, '
          'engineer confirmed %d, pending %d)'
          % ('PASS' if not problems else 'FAIL', len(problems), len(warnings), len(SECTIONS),
             len(data.get('findings', [])), confirmed, pending))
    return 0 if not problems else 1


if __name__ == '__main__':
    sys.exit(main())
