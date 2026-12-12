#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_review_report.py
# Function : build and check the final review report with a per-item fix proposal
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Build or check `vlsit_<review>_<YYYY-MM-DD>.md` (rule: named final report with a fix proposal).

Purpose : one shared report shape for every review skill. Each finding carries an
          assessment, a verdict (waive, fix or none) and, when it can be fixed, the RTL
          change and the reason it works, with a short snippet when it fits.
          The spec and impl reviews add two sections: the review items, checked one by
          one with a detailed behaviour analysis (RI-NN), and the potential bugs found
          by that analysis (PB-NN), each with its trigger, behaviour, impact and the test
          that would confirm it.
          Every report carries one findings register: a table with one row per finding
          (F-NN) and per potential bug (PB-NN) and the columns `Engineer Confirmation`,
          `Engineer`, `Date` and `Resolution`. The AI writes `Pending`; only a named
          engineer sets the decision (Fix RTL, Update document, Waive, Need more info or
          the values of the review), with a name and an ISO date.
Usage   : vlsit_review_report.py build --review spec --date 2026-11-14 --out DIR [--design IP]
          vlsit_review_report.py check DIR/vlsit_spec_2026-11-14.md [--require-confirmation]
          --require-confirmation fails while any row is still Pending (use at sign-off).
Output  : build writes the skeleton; check prints one line per problem and RESULT.
Exit    : 0 success or pass, 1 error or fail.
"""
import argparse
import datetime
import re
import sys
from pathlib import Path

REVIEWS = {'spec': 'Specification review', 'impl': 'Implementation review',
           'sdc': 'SDC and timing review', 'rdc': 'Reset domain crossing review',
           'lec': 'Equivalence check review', 'cdc': 'Clock domain crossing review',
           'soc': 'SoC integration review', 'lint': 'Lint review'}
NAME = re.compile(r'^vlsit_(%s)_(\d{4}-\d{2}-\d{2})\.md$' % '|'.join(REVIEWS))
# Engineer decision on each finding (gate policy section 8). The AI writes `Pending`;
# only a named engineer replaces it with one of the values of the review.
PENDING = 'Pending'
CONFIRMATIONS = {
    'spec': ('Update specification', 'Fix RTL', 'Waive', 'Need more info'),
    'impl': ('Fix RTL', 'Update document', 'Waive', 'Need more info'),
    'sdc': ('Fix SDC', 'Fix RTL', 'Waive', 'Need more info'),
    'rdc': ('Fix RTL', 'Fix SDC', 'Waive', 'Need more info'),
    'cdc': ('Fix RTL', 'Fix SDC', 'Waive', 'Need more info'),
    'lec': ('Fix setup', 'Fix RTL', 'Waive', 'Need more info'),
    'soc': ('Fix RTL', 'Update HAS', 'Waive', 'Need more info'),
    'lint': ('Fix RTL', 'Fix lint setup', 'Waive', 'Need more info'),
}
REGISTER_COLUMNS = ('ID', 'Severity', 'Title', 'Evidence', 'Proposed verdict',
                    'Engineer Confirmation', 'Engineer', 'Date', 'Resolution')
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
VERDICTS = {'waive', 'fix', 'none'}
FIELDS = ('Evidence', 'Assessment', 'Verdict')
ITEM_REVIEWS = ('spec', 'impl')          # reviews that need review items and potential bugs
ITEM_RESULTS = ('pass', 'issue', 'not-assessable')
RTL_LOC = re.compile(r'[\w./\\-]+\.(?:sv|svh|v|vh|vhd|vhdl):\d+')
MIN_ANALYSIS = 150                       # characters of a behaviour analysis
MIN_EXPLAIN = 40                         # characters of a trigger, impact or confirmation
# fields of a review item and of a potential bug, per review
ITEM_FIELDS = {'spec': ('Scope', 'Behaviour', 'Expected', 'Result', 'Related'),
               'impl': ('Scope', 'RTL', 'Behaviour', 'Expected', 'Result', 'Related')}
BUG_FIELDS = ('Location', 'Trigger', 'Behaviour', 'Expected', 'Impact', 'Severity',
              'Confidence', 'Confirm', 'Verdict')
NO_BUG = 'No potential bug found'


def headings(review):
    if review in ITEM_REVIEWS:
        return ('## 1. Summary', '## 2. Review items', '## 3. Potential bugs', '## 4. Findings',
                '## 5. Actions', '## 6. Limits')
    return ('## 1. Summary', '## 2. Findings', '## 3. Actions', '## 4. Limits')


def item_skeleton(review):
    lines = [
        '## 2. Review items', '',
        'Every review point is checked one by one. Each item names its scope, the behaviour',
        'analysed in detail, what is expected, the result and the related findings.', '',
        '| Item | Title | Result | Related |', '|---|---|---|---|',
        '| RI-01 | <title> | pass / issue / not-assessable | PB-01, F-01 or none |', '',
        '### RI-01 <review point>', '',
        '- Scope: <specification section, requirement IDs and the feature this item covers>',
    ]
    if review == 'impl':
        lines.append('- RTL: `<file>.sv:<line>-<line>` <every always block, assign and instance involved>')
    lines += [
        '- Behaviour: <step by step, what the %s does: reset, normal flow, back-pressure,'
        % ('RTL' if review == 'impl' else 'specification'),
        '  simultaneous events, error and boundary values, with the cycle or the condition of each step>',
        '- Expected: <what the specification, the standard or the application requires>',
        '- Result: `pass` | `issue` | `not-assessable`',
        '- Related: <PB-.. and F-.. IDs, or none>', '',
        '## 3. Potential bugs', '',
        'Each potential bug found by the item analysis: the scenario that triggers it, what',
        'happens, what should happen, the consequence and how to confirm it. Write',
        '"%s" with the reason when the analysis found none.' % NO_BUG, '',
        '### PB-01 <short title>', '',
        '- Location: <%s>' % ('`<file>.sv:<line>`' if review == 'impl' else 'section or requirement ID'),
        '- Trigger: <the input sequence, state or configuration that reaches the defect>',
        '- Behaviour: <what the %s does in that scenario, cycle by cycle>'
        % ('RTL' if review == 'impl' else 'specification lets the RTL do'),
        '- Expected: <what it should do, with its source>',
        '- Impact: <the consequence for the system: hang, data loss, wrong response, protocol violation>',
        '- Severity: `Critical` | `High` | `Medium` | `Low`',
        '- Confidence: `FACT` (shown by code, trace or log) | `INFERENCE` (reasoned, not yet shown)',
        '- Confirm: <the directed test, assertion or formal property that would show it>',
        '- Verdict: `fix` | `waive` | `none`',
        '- Fix: <the change, when the verdict is fix>',
        '- Why: <why the fix removes the problem, when the verdict is fix>', '',
    ]
    return lines


def build(review, date, out, design):
    if review not in REVIEWS:
        raise SystemExit('ERROR: unknown review %r, expected one of %s' % (review, ', '.join(REVIEWS)))
    try:
        datetime.date.fromisoformat(date)
    except ValueError:
        raise SystemExit('ERROR: date must be YYYY-MM-DD, got %r' % date)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    target = out / ('vlsit_%s_%s.md' % (review, date))
    if target.exists():
        raise SystemExit('ERROR: %s exists; remove it or choose another date' % target)
    items = review in ITEM_REVIEWS
    num = 4 if items else 2
    lines = [
        '# %s of %s - %s' % (REVIEWS[review], design or '<design>', date), '',
        '## 1. Summary', '',
        '| Item | Value |', '|---|---|',
        '| Design | `%s` |' % (design or '<design>'),
        '| Review | %s |' % REVIEWS[review],
        '| Date | %s |' % date,
    ]
    if items:
        lines += ['| Review items | 0 |', '| Items with issues | 0 |', '| Potential bugs | 0 |']
    lines += ['| Findings | 0 |', '| Critical | 0 |', '| High | 0 |', '| Medium | 0 |', '| Low | 0 |',
              '| Waivable | 0 |', '| Fixable | 0 |', '| Engineer confirmed | 0 |',
              '| Pending confirmation | 0 |', '']
    if items:
        lines += item_skeleton(review)
    lines += [
        '## %d. Findings' % num, '',
        'Each finding has an assessment, a verdict and, when it can be fixed, the RTL change',
        'and the reason it works.', '',
        '**Findings register.** One row per finding%s. The AI fills the first five columns' % (
            ' and per potential bug' if items else ''),
        'and writes `%s` in `Engineer Confirmation`; the engineer replaces it with one of' % PENDING,
        '%s and fills Engineer, Date (YYYY-MM-DD) and Resolution' % ', '.join(
            '`%s`' % value for value in CONFIRMATIONS[review]),
        '(commit, document revision or waiver ID).', '',
        '| %s |' % ' | '.join(REGISTER_COLUMNS),
        '|%s' % ('---|' * len(REGISTER_COLUMNS)),
        '| F-01 | <severity> | <short title> | `<file>:<line>` | <fix / waive / none> | %s |  |  |  |' % PENDING,
    ]
    if items:
        lines.append('| PB-01 | <severity> | <short title> | <location> | <fix / waive / none> | %s |  |  |  |'
                     % PENDING)
    lines += [
        '',
        '### F-01 <short title>', '',
        '- Evidence: `<file>:<line>`',
        '- Assessment: <what is wrong and why it matters>',
        '- Verdict: `fix` | `waive` | `none`',
        '- Fix: <the RTL change, when the verdict is fix>',
        '- Why: <why the fix removes the problem, when the verdict is fix>',
        '',
        '```systemverilog',
        '// short snippet only when the change fits in a few lines',
        '```', '',
        '## %d. Actions' % (num + 1), '',
        '| Action | Owner | Blocks sign-off |', '|---|---|---|', '',
        '## %d. Limits' % (num + 2), '',
        '- <what was not checked and why>',
    ]
    target.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('RESULT: built %s' % target)
    return 0


def field(block, name):
    """Return the text of `- Name:` with its indented continuation lines, or None."""
    found = re.search(r'^- %s:[ \t]*(.*(?:\n(?![ \t]*- [A-Z][\w ]*:|#).+)*)' % re.escape(name), block, re.M)
    return None if not found else re.sub(r'\s+', ' ', found.group(1)).strip()


def placeholder(value):
    return value is None or not value or bool(re.search(r'<[^<>]+>', value))


def check_fix(kind, title, block, problems, warnings, counts):
    verdict = re.search(r'^- Verdict:\s*`?(fix|waive|none)`?', block, re.M)
    if not verdict:
        problems.append('%s %r has no verdict of fix, waive or none' % (kind, title[:40]))
        return
    counts[verdict.group(1)] += 1
    if verdict.group(1) == 'fix':
        if len(field(block, 'Fix') or '') < 20:
            problems.append('%s %r is a fix without a described change' % (kind, title[:40]))
        if len(field(block, 'Why') or '') < 20:
            problems.append('%s %r is a fix without a reason' % (kind, title[:40]))
    if verdict.group(1) == 'waive' and field(block, 'Why') is None:
        warnings.append('%s %r is waived without a reason' % (kind, title[:40]))


def check_items(review, text, problems):
    """Check the review items and the potential bugs; return (items, issues, bugs)."""
    sec_items = section(text, '## 2. Review items')
    sec_bugs = section(text, '## 3. Potential bugs')
    items = [b for b in re.split(r'^### ', sec_items, flags=re.M)[1:] if re.match(r'RI-\d+', b)]
    bugs = [b for b in re.split(r'^### ', sec_bugs, flags=re.M)[1:] if re.match(r'PB-\d+', b)]
    ids = set(re.findall(r'^### (F-\d+)', text, re.M)) | {b.split()[0] for b in bugs}
    if not items:
        problems.append('no review item (### RI-NN) in section 2; review the points one by one')
    referenced, issues = set(), 0
    for block in items:
        title = block.splitlines()[0].strip()
        for name in ITEM_FIELDS[review]:
            if placeholder(field(block, name)):
                problems.append('review item %r has no %s field' % (title[:40], name))
        behaviour = field(block, 'Behaviour') or ''
        if behaviour and len(behaviour) < MIN_ANALYSIS:
            problems.append('review item %r: the behaviour analysis has %d characters, expected at least %d'
                            % (title[:40], len(behaviour), MIN_ANALYSIS))
        if review == 'impl' and not RTL_LOC.search(field(block, 'RTL') or ''):
            problems.append('review item %r: the RTL field names no <file>.sv:<line>' % title[:40])
        result = re.search(r'`?(%s)`?' % '|'.join(ITEM_RESULTS), field(block, 'Result') or '')
        related = set(re.findall(r'\b(?:PB|F)-\d+\b', field(block, 'Related') or ''))
        referenced |= related
        for ref in sorted(related - ids):
            problems.append('review item %r refers to %s, which the report does not define' % (title[:40], ref))
        if not result:
            problems.append('review item %r has no result of %s' % (title[:40], ', '.join(ITEM_RESULTS)))
        elif result.group(1) == 'issue':
            issues += 1
            if not related:
                problems.append('review item %r is an issue without a related PB or F ID' % title[:40])
    if not bugs and NO_BUG.lower() not in sec_bugs.lower():
        problems.append('section 3 has no potential bug (### PB-NN) and no "%s" statement' % NO_BUG)
    for block in bugs:
        title = block.splitlines()[0].strip()
        for name in BUG_FIELDS:
            if placeholder(field(block, name)):
                problems.append('potential bug %r has no %s field' % (title[:40], name))
        for name in ('Trigger', 'Impact', 'Confirm'):
            value = field(block, name) or ''
            if value and len(value) < MIN_EXPLAIN:
                problems.append('potential bug %r: %s is too short to explain (%d characters, expected %d)'
                                % (title[:40], name, len(value), MIN_EXPLAIN))
        if len(field(block, 'Behaviour') or '') < MIN_EXPLAIN * 2:
            problems.append('potential bug %r: the behaviour needs a detailed explanation (at least %d characters)'
                            % (title[:40], MIN_EXPLAIN * 2))
        if not re.search(r'`?(FACT|INFERENCE)`?', field(block, 'Confidence') or ''):
            problems.append('potential bug %r: Confidence must be FACT or INFERENCE' % title[:40])
        if review == 'impl' and not RTL_LOC.search(field(block, 'Location') or ''):
            problems.append('potential bug %r: the location names no <file>.sv:<line>' % title[:40])
        if block.split()[0] not in referenced:
            problems.append('potential bug %r is not related to any review item' % title[:40])
    return len(items), issues, bugs


def register_rows(text):
    """Return (header, rows) of the findings register: the table whose header has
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


def check_register(review, text, ids, problems, warnings, require):
    """Check the findings register; return (confirmed, pending)."""
    header, rows = register_rows(text)
    if not header:
        if ids:
            problems.append('no findings register: add the table with the columns %s'
                            % ', '.join(REGISTER_COLUMNS))
        return 0, 0
    lower = [h.lower() for h in header]
    missing = [name for name in REGISTER_COLUMNS if name.lower() not in lower]
    if missing:
        problems.append('the findings register has no column %s' % ', '.join(missing))
        return 0, 0
    col = {name: lower.index(name.lower()) for name in REGISTER_COLUMNS}
    allowed = CONFIRMATIONS.get(review, sorted({v for vals in CONFIRMATIONS.values() for v in vals}))
    allowed_lower = {value.lower(): value for value in allowed}
    seen, confirmed, pending = set(), 0, 0
    for row in rows:
        rid = row[col['ID']].strip('` ')
        if not rid or placeholder(rid):
            continue
        seen.add(rid)
        decision = row[col['Engineer Confirmation']].strip('` ')
        engineer = row[col['Engineer']].strip()
        date = row[col['Date']].strip('` ')
        if decision.lower() == PENDING.lower() or not decision:
            pending += 1
            if not decision:
                problems.append('register row %s has an empty Engineer Confirmation; write %s' % (rid, PENDING))
            if require:
                problems.append('register row %s is still waiting for the engineer decision' % rid)
            continue
        if decision.lower() not in allowed_lower:
            problems.append('register row %s: Engineer Confirmation %r is not one of %s or %s'
                            % (rid, decision, ', '.join(allowed), PENDING))
            continue
        confirmed += 1
        if placeholder(engineer) or engineer in ('-', ''):
            problems.append('register row %s is decided (%s) without the engineer name' % (rid, decision))
        if not ISO_DATE.match(date):
            problems.append('register row %s is decided (%s) without a YYYY-MM-DD date' % (rid, decision))
        if decision.lower() not in ('need more info',) and not row[col['Resolution']].strip():
            warnings.append('register row %s is decided (%s) without a resolution (commit, revision or waiver ID)'
                            % (rid, decision))
    for rid in sorted(ids - seen):
        problems.append('%s is not listed in the findings register' % rid)
    for rid in sorted(seen - ids):
        problems.append('the findings register lists %s, which the report does not define' % rid)
    return confirmed, pending


def section(text, heading):
    if heading not in text:
        return ''
    body = text.split(heading, 1)[1]
    nxt = re.search(r'^## ', body, re.M)
    return body[:nxt.start()] if nxt else body


def check(path, require_confirmation=False):
    path = Path(path)
    problems, warnings = [], []
    match = NAME.match(path.name)
    if not match:
        problems.append('file name %r is not vlsit_<%s>_<YYYY-MM-DD>.md' % (path.name, '|'.join(REVIEWS)))
    if not path.exists():
        print('ERROR: %s does not exist' % path)
        return 1
    review = match.group(1) if match else ''
    text = path.read_text(encoding='utf-8')
    for heading in headings(review):
        if heading not in text:
            problems.append('missing section %r' % heading)

    counts = {'fix': 0, 'waive': 0, 'none': 0}
    severity_count = {level: 0 for level in ('Critical', 'High', 'Medium', 'Low')}
    findings = 0
    for block in re.split(r'^### ', text, flags=re.M)[1:]:
        title = block.splitlines()[0].strip()
        if not re.match(r'^F-\d+', title):
            continue
        findings += 1
        for name in FIELDS:
            if ('- %s:' % name) not in block:
                problems.append('finding %r has no %s field' % (title[:40], name))
        severity = re.search(r'^- Severity:\s*`?(Critical|High|Medium|Low)`?', block, re.M)
        if severity:
            severity_count[severity.group(1)] += 1
        check_fix('finding', title, block, problems, warnings, counts)

    rows = [('Findings', findings), ('Critical', severity_count['Critical']),
            ('High', severity_count['High']), ('Medium', severity_count['Medium']),
            ('Low', severity_count['Low'])]
    extra = ''
    if review in ITEM_REVIEWS:
        n_items, n_issues, bugs = check_items(review, text, problems)
        bug_counts = {'fix': 0, 'waive': 0, 'none': 0}
        for block in bugs:
            check_fix('potential bug', block.splitlines()[0].strip(), block, problems, warnings, bug_counts)
        rows += [('Review items', n_items), ('Items with issues', n_issues), ('Potential bugs', len(bugs))]
        extra = ', %d review item(s), %d with issues, %d potential bug(s)' % (n_items, n_issues, len(bugs))
    ids = set(re.findall(r'^### ((?:F|PB)-\d+)', text, re.M))
    confirmed, pending = check_register(review, text, ids, problems, warnings, require_confirmation)
    rows += [('Waivable', counts['waive']), ('Fixable', counts['fix']),
             ('Engineer confirmed', confirmed), ('Pending confirmation', pending)]
    extra += ', engineer confirmed %d, pending %d' % (confirmed, pending)
    summary = text.split('## 2.')[0]
    for key, value in rows:
        row = re.search(r'\|\s*%s\s*\|\s*`?(\d+)`?' % key, summary)
        if row and int(row.group(1)) != value:
            problems.append('summary says %s=%s and the body has %d' % (key, row.group(1), value))

    for problem in problems:
        print('ERROR: %s' % problem)
    for warning in warnings:
        print('WARN: %s' % warning)
    print('RESULT: %s (%d error(s), %d warning(s), %d finding(s): fix %d, waive %d, none %d%s)'
          % ('PASS' if not problems else 'FAIL', len(problems), len(warnings), findings,
             counts['fix'], counts['waive'], counts['none'], extra))
    return 0 if not problems else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='action', required=True)
    b = sub.add_parser('build')
    b.add_argument('--review', required=True, choices=sorted(REVIEWS))
    b.add_argument('--date', required=True)
    b.add_argument('--out', required=True)
    b.add_argument('--design', default='')
    c = sub.add_parser('check')
    c.add_argument('report')
    c.add_argument('--require-confirmation', action='store_true',
                   help='fail while any register row is still Pending (sign-off)')
    args = parser.parse_args()
    if args.action == 'build':
        return build(args.review, args.date, args.out, args.design)
    return check(args.report, args.require_confirmation)


if __name__ == '__main__':
    sys.exit(main())
