#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_bug_report_check.py
# Function : check the unified bug report against rules R-310 to R-312
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check `sim/docs/bug_report.md` written from `reference/templates/vlsit_bug_report.md.tpl`.

Usage  : vlsit_bug_report_check.py <bug_report.md> [--require-confirmation]
Checks : one field table per bug (### BUG-NNN) with every required field filled and no
         placeholder (R-310); the classification, confidence and severity vocabularies, and a
         `file:line` root cause for a defect (R-311); the engineer decision: `Pending` or
         one of Fix RTL, Update document, Ignore (waive), Need more info, a decided bug
         with the engineer name and a YYYY-MM-DD date, and a closed bug with its resolution
         (R-312); the index and the summary agree with the bug tables.
         --require-confirmation also fails every bug still `Pending` (use at sign-off).
Output : one ERROR or WARN line per problem, then RESULT: PASS or FAIL with the counts.
Exit   : 0 pass, 1 fail, 2 usage error.
It checks the structure and the decisions, not the truth of the analysis: the engineer
judges that when filling the Engineer Confirmation row.
"""
import argparse
import re
import sys
from pathlib import Path

PENDING = 'Pending'
DECISIONS = ('Fix RTL', 'Update document', 'Ignore (waive)', 'Need more info')
CLASSES = ('RTL defect', 'Specification defect', 'Specification ambiguity', 'Testbench defect',
           'Tool or flow issue', 'Not a defect')
DEFECTS = ('RTL defect', 'Specification defect', 'Testbench defect')
SEVERITIES = ('Critical', 'High', 'Medium', 'Low')
STATUSES = ('Open', 'Fixed - awaiting regression', 'Closed')
REQUIRED = ('ID', 'Title', 'Level', 'Found by', 'Testcase', 'Seed', 'Log', 'Reproduction', 'Symptom',
            'Expected', 'Root-cause analysis', 'Evidence', 'Classification', 'Confidence', 'Severity',
            'Proposed action', 'Conclusion', 'Engineer Confirmation', 'Status')
ENGINEER = ('Engineer', 'Date', 'Resolution')
PLACEHOLDER = re.compile(r'<[A-Za-z][^<>\n]*>')
FILE_LINE = re.compile(r'[\w./\\-]+\.\w+:\d+')
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
BUG_ID = re.compile(r'^BUG-\d{3,}$')


def cells(line):
    return [c.strip() for c in line.strip().strip('|').split('|')]


def first_table(body):
    """Return (header, rows) of the first Markdown table in `body`."""
    header, rows = None, []
    for line in body.splitlines():
        if line.strip().startswith('|'):
            row = cells(line)
            if header is None:
                header = row
            elif not all(re.fullmatch(r':?-{3,}:?', c) for c in row if c):
                rows.append(row + [''] * (len(header) - len(row)))
        elif header is not None:
            break
    return header or [], rows


def section(text, heading):
    found = re.search(r'^## %s\b.*$' % re.escape(heading), text, re.M)
    if not found:
        return ''
    rest = text[found.end():]
    stop = re.search(r'^## ', rest, re.M)
    return rest[:stop.start()] if stop else rest


def one_of(value, choices):
    value = value.strip('` ').lower()
    return next((c for c in choices if value == c.lower()), None)


def check_bug(bug_id, body, require, errors, warnings):
    """Check one bug table; return a dict of its decision fields."""
    header, rows = first_table(body)
    fields = {row[0].strip('* '): row[1] if len(row) > 1 else '' for row in rows}
    if not rows:
        errors.append('%s has no field table' % bug_id)
        return {}
    for name in REQUIRED:
        value = fields.get(name)
        if value is None:
            errors.append('%s has no %r row' % (bug_id, name))
        elif not value.strip():
            errors.append('%s: %s is empty' % (bug_id, name))
        elif PLACEHOLDER.search(value):
            errors.append('%s: %s still holds a placeholder' % (bug_id, name))
    for name in ENGINEER:
        if name not in fields:
            errors.append('%s has no %r row' % (bug_id, name))
    if fields.get('ID', bug_id).strip('` ') != bug_id:
        errors.append('%s: the ID row says %r' % (bug_id, fields.get('ID')))

    cls = one_of(fields.get('Classification', ''), CLASSES)
    if fields.get('Classification') and not cls and not PLACEHOLDER.search(fields['Classification']):
        errors.append('%s: Classification %r is not one of %s' % (bug_id, fields['Classification'], ', '.join(CLASSES)))
    if cls in DEFECTS and not FILE_LINE.search(fields.get('Root-cause analysis', '')):
        errors.append('%s: a %s needs a root cause traced to a file:line' % (bug_id, cls))
    if fields.get('Confidence') and not re.search(r'\b(FACT|INFERENCE)\b', fields['Confidence']):
        errors.append('%s: Confidence must be FACT or INFERENCE' % bug_id)
    severity = re.match(r'`?(%s)\b' % '|'.join(SEVERITIES), fields.get('Severity', '').strip())
    if fields.get('Severity') and not severity:
        errors.append('%s: Severity must start with %s' % (bug_id, ', '.join(SEVERITIES)))
    if not FILE_LINE.search(fields.get('Log', '')) and 'not run' not in fields.get('Log', '').lower():
        warnings.append('%s: the Log row names no log:line of the first failure' % bug_id)

    raw = fields.get('Engineer Confirmation', '').strip('` ')
    decision = PENDING if raw.lower() == PENDING.lower() else one_of(raw, DECISIONS)
    engineer, date = fields.get('Engineer', '').strip(), fields.get('Date', '').strip('` ')
    resolution = fields.get('Resolution', '').strip()
    status = one_of(fields.get('Status', ''), STATUSES)
    if raw and not decision:
        errors.append('%s: Engineer Confirmation %r is not %s or one of %s'
                      % (bug_id, raw, PENDING, ', '.join(DECISIONS)))
    if decision == PENDING:
        if engineer or date or resolution:
            errors.append('%s is Pending but has Engineer, Date or Resolution filled; only the deciding engineer fills them'
                          % bug_id)
        if require:
            errors.append('%s is still Pending the engineer decision' % bug_id)
    elif decision:
        if not engineer or PLACEHOLDER.search(engineer):
            errors.append('%s is decided (%s) without the engineer name' % (bug_id, decision))
        if not ISO_DATE.match(date):
            errors.append('%s is decided (%s) without a YYYY-MM-DD date' % (bug_id, decision))
    if fields.get('Status') and not status:
        errors.append('%s: Status %r is not one of %s' % (bug_id, fields['Status'], ', '.join(STATUSES)))
    if status == 'Closed':
        if decision in (None, PENDING, 'Need more info'):
            errors.append('%s is Closed without an engineer decision that closes it' % bug_id)
        elif not resolution:
            errors.append('%s is Closed without a resolution' % bug_id)
        elif decision == 'Fix RTL' and not (re.search(r'before', resolution, re.I)
                                            and re.search(r'after', resolution, re.I)):
            warnings.append('%s is closed as Fix RTL without the fail-before and pass-after runs in its resolution'
                            % bug_id)
    return {'decision': decision, 'status': status, 'severity': severity.group(1) if severity else None}


def check(path, require):
    text = Path(path).read_text(encoding='utf-8-sig')
    errors, warnings = [], []
    bugs_sec = section(text, '3. Bugs') or text
    parts = re.split(r'^### (BUG-\d+)\b.*$', bugs_sec, flags=re.M)
    bugs = {}
    for bug_id, body in zip(parts[1::2], parts[2::2]):
        if bug_id in bugs:
            errors.append('%s is defined twice' % bug_id)
        bugs[bug_id] = check_bug(bug_id, body, require, errors, warnings)
    if not bugs and 'no bug' not in text.lower():
        errors.append('the report has no bug table (### BUG-NNN) and does not say "No bug found"')

    header, rows = first_table(section(text, '1. Index'))
    if not header:
        errors.append('the index table of section 1 is missing')
    else:
        lower = [h.lower() for h in header]
        col = {name: (lower.index(name.lower()) if name.lower() in lower else None)
               for name in ('Bug ID', 'Engineer Confirmation', 'Status')}
        if col['Engineer Confirmation'] is None:
            errors.append('the index table has no Engineer Confirmation column')
        indexed = set()
        for row in rows:
            bid = row[col['Bug ID'] or 0].strip('` ')
            if not BUG_ID.match(bid):
                continue
            indexed.add(bid)
            if bid not in bugs:
                errors.append('the index lists %s, which has no bug table' % bid)
                continue
            info = bugs[bid]
            if col['Engineer Confirmation'] is not None and info.get('decision'):
                cell = row[col['Engineer Confirmation']].strip('` ')
                if cell.lower() != info['decision'].lower():
                    errors.append('the index says %s is %r and its table says %r' % (bid, cell, info['decision']))
            if col['Status'] is not None and info.get('status'):
                cell = row[col['Status']].strip('` ')
                if cell.lower() != info['status'].lower():
                    errors.append('the index says %s status %r and its table says %r' % (bid, cell, info['status']))
        for bid in sorted(set(bugs) - indexed):
            errors.append('%s is not in the index' % bid)

    counts = {'Bugs': len(bugs),
              'Pending confirmation': sum(1 for b in bugs.values() if b.get('decision') == PENDING),
              'Engineer confirmed': sum(1 for b in bugs.values() if b.get('decision') not in (None, PENDING)),
              'Closed': sum(1 for b in bugs.values() if b.get('status') == 'Closed')}
    for level in SEVERITIES:
        counts[level] = sum(1 for b in bugs.values() if b.get('severity') == level)
    summary = section(text, '2. Summary')
    for key, value in counts.items():
        found = re.search(r'^\|\s*%s\s*\|\s*`?(\d+)`?' % re.escape(key), summary, re.M)
        if found and int(found.group(1)) != value:
            errors.append('the summary says %s=%s and the bug tables give %d' % (key, found.group(1), value))

    for line in ['ERROR %s' % e for e in errors] + ['WARN %s' % w for w in warnings]:
        print(line)
    print('RESULT: %s (%d error(s), %d warning(s), %d bug(s): %d pending, %d confirmed, %d closed)'
          % ('PASS' if not errors else 'FAIL', len(errors), len(warnings), counts['Bugs'],
             counts['Pending confirmation'], counts['Engineer confirmed'], counts['Closed']))
    return 0 if not errors else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('report')
    parser.add_argument('--require-confirmation', action='store_true',
                        help='fail while any bug is still Pending the engineer decision (sign-off)')
    args = parser.parse_args(argv)
    if not Path(args.report).is_file():
        print('ERROR: %s does not exist' % args.report)
        return 2
    return check(args.report, args.require_confirmation)


if __name__ == '__main__':
    sys.exit(main())
