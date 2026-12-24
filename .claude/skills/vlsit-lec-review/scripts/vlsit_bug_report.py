#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_bug_report.py
# Function : create, check and summarise the bug reports of one IP
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""One bug report per step and one overall bug report per IP.

Files, below the IP root folder:
  bug_report/vlsit_<ip>_<step>.md    the bugs one step found (the only copy of each analysis)
  spec/VLSIT_<IP>_BUG_REPORT.md      the overall report: every bug, its history, links

Actions:
  init     create the step report; an existing file is kept
  add      append one bug skeleton with the next free BUG-NNN of the IP
  sync     rebuild the index and the summary of a step report from its bug tables
  check    check a step report (--source: every open finding of a review report is published)
  summary  check every step report, then update the overall report and its history

Examples:
  vlsit_bug_report.py init --root . --ip can_fd_controller --step cdc_review
  vlsit_bug_report.py add bug_report/vlsit_can_fd_controller_cdc_review.md --title "Pulse lost"
  vlsit_bug_report.py sync bug_report/vlsit_can_fd_controller_cdc_review.md
  vlsit_bug_report.py check bug_report/vlsit_can_fd_controller_cdc_review.md --source vlsit_cdc_2026-12-24.md
  vlsit_bug_report.py summary --root . --ip can_fd_controller --step cdc_review

Exit codes: 0 success or pass, 1 fail (the reason is printed), 2 usage error.
The script checks structure and decisions, not the truth of an analysis. Standard library only.
"""
import argparse
import datetime
import os
import re
import sys
from pathlib import Path

STEPS = ('spec_review', 'impl_review', 'cdc_review', 'rdc_review', 'lec_review', 'sdc_review',
         'soc_review', 'lint_review', 'formal_verification', 'verification', 'rtl_generation',
         'rtl_change', 'bug_fix')
FOLDER = 'bug_report'
PENDING = 'Pending'
DECISIONS = ('Fix RTL', 'Fix SDC', 'Fix setup', 'Update document', 'Waive', 'Need more info')
ALIASES = {'ignore (waive)': 'Waive', 'update specification': 'Update document',
           'update has': 'Update document', 'fix lint setup': 'Fix setup'}
CLASSES = ('RTL defect', 'Specification defect', 'Specification ambiguity', 'Constraint defect',
           'Testbench defect', 'Tool or flow issue', 'Not a defect')
DEFECTS = ('RTL defect', 'Specification defect', 'Constraint defect', 'Testbench defect')
SEVERITIES = ('Critical', 'High', 'Medium', 'Low')
STATUSES = ('Open', 'Fixed - awaiting regression', 'Closed')
REQUIRED = ('ID', 'Title', 'Level', 'Found by', 'Testcase', 'Seed', 'Log', 'Reproduction', 'Symptom',
            'Expected', 'Root-cause analysis', 'Evidence', 'Classification', 'Confidence', 'Severity',
            'Proposed action', 'Conclusion', 'Engineer Confirmation', 'Status')
ADDED = ('Source ID', 'Found on')          # a report written before these fields only gets a WARN
ENGINEER = ('Engineer', 'Date', 'Resolution')
# proposed verdicts of the review skills that ask for no change
NO_CHANGE = ('waive', 'none', 'not cdc', 'not rdc', 'intent-ok', 'style', 'setup-or-false-positive')
PLACEHOLDER = re.compile(r'<[A-Za-z][^<>\n]*>')
FILE_LINE = re.compile(r'[\w./\\-]+\.\w+:\d+')
ISO_DATE = re.compile(r'^\d{4}-\d{2}-\d{2}$')
BUG_ID = re.compile(r'^BUG-\d{3,}$')
STEP_FILE = re.compile(r'^vlsit_(.+?)_(%s)\.md$' % '|'.join(sorted(STEPS, key=len, reverse=True)))
INDEX = ('Bug ID', 'Title', 'Severity', 'Classification', 'Proposed action', 'Engineer Confirmation', 'Status')
BEGIN, END = '<!-- VLSIT_BUG_SUMMARY_START -->', '<!-- VLSIT_BUG_SUMMARY_END -->'
BUGS_HEAD = ('Bug ID', 'Title', 'Severity', 'Classification', 'Step', 'Found on', 'Decision',
             'Engineer', 'Decided on', 'Status', 'Resolution')
HISTORY_HEAD = ('Date', 'Step', 'Item', 'Event', 'Detail')


# ----------------------------------------------------------------- Markdown helpers

def read(path):
    return Path(path).read_text(encoding='utf-8-sig')


def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding='utf-8')


def cells(line):
    line = re.sub(r'^\||(?<!\\)\|$', '', line.strip())
    return [c.strip() for c in re.split(r'(?<!\\)\|', line)]


def first_table(body):
    """Return (header, rows) of the first Markdown table in `body`."""
    header, rows = None, []
    for line in body.splitlines():
        if line.strip().startswith('|'):
            row = cells(line)
            if header is None:
                header = row
            elif not all(re.fullmatch(r':?-{3,}:?', c) for c in row if c) or not any(row):
                rows.append(row + [''] * (len(header) - len(row)))
        elif header is not None:
            break
    return header or [], rows


def table(header, rows):
    out = ['| %s |' % ' | '.join(header), '|%s' % ('---|' * len(header))]
    return out + ['| %s |' % ' | '.join(str(c) for c in row) for row in rows]


def section_span(text, heading):
    """Return the (start, end) of the body of `## <heading>`, or None."""
    found = re.search(r'^## %s\b.*$' % re.escape(heading), text, re.M)
    if not found:
        return None
    stop = re.search(r'^## ', text[found.end():], re.M)
    return found.end(), found.end() + stop.start() if stop else len(text)


def section(text, heading):
    span = section_span(text, heading)
    return text[span[0]:span[1]] if span else ''


def one_of(value, choices):
    value = value.strip('` ').lower()
    return next((c for c in choices if value == c.lower()), None)


def decision_of(value):
    """Canonical decision; the older spellings of ALIASES are still read."""
    value = value.strip('` ')
    return ALIASES.get(value.lower()) or one_of(value, (PENDING,) + DECISIONS)


def slug(ip):
    return re.sub(r'[^a-z0-9]+', '_', ip.lower()).strip('_')


# ----------------------------------------------------------------- bug tables

def bug_blocks(text):
    """Return [(bug_id, heading line, fields)] in file order."""
    body = section(text, '3. Bugs') or text
    parts = re.split(r'^### (BUG-\d+\b.*)$', body, flags=re.M)
    out = []
    for head, block in zip(parts[1::2], parts[2::2]):
        rows = first_table(block)[1]
        out.append((head.split()[0], head.strip(), {r[0].strip('* '): r[1] if len(r) > 1 else '' for r in rows}))
    return out


def severity_of(fields):
    found = re.match(r'`?(%s)\b' % '|'.join(SEVERITIES), fields.get('Severity', '').strip())
    return found.group(1) if found else None


def count_bugs(bugs):
    """Counts of a list of field dictionaries, in the order of the summary table."""
    decisions = [decision_of(f.get('Engineer Confirmation', '')) for f in bugs]
    counts = {'Bugs': len(bugs)}
    for level in SEVERITIES:
        counts[level] = sum(1 for f in bugs if severity_of(f) == level)
    counts['Pending confirmation'] = decisions.count(PENDING)
    counts['Engineer confirmed'] = sum(1 for d in decisions if d not in (None, PENDING))
    counts['Closed'] = sum(1 for f in bugs if one_of(f.get('Status', ''), STATUSES) == 'Closed')
    return counts


def check_bug(bug_id, fields, require, errors, warnings):
    if not fields:
        errors.append('%s has no field table' % bug_id)
        return
    for name in REQUIRED + ADDED:
        value = fields.get(name)
        if value is None:
            (warnings if name in ADDED else errors).append('%s has no %r row' % (bug_id, name))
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
    if fields.get('Severity') and not severity_of(fields):
        errors.append('%s: Severity must start with %s' % (bug_id, ', '.join(SEVERITIES)))
    if fields.get('Found on') and not ISO_DATE.match(fields['Found on'].strip('` ')) \
            and not PLACEHOLDER.search(fields['Found on']):
        errors.append('%s: Found on must be a YYYY-MM-DD date' % bug_id)
    log = fields.get('Log', '')
    if not FILE_LINE.search(log) and not re.search(r'not run|not applicable', log, re.I):
        warnings.append('%s: the Log row names no log:line of the first failure' % bug_id)

    raw = fields.get('Engineer Confirmation', '').strip('` ')
    decision = decision_of(raw)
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


def check_text(text, require=False):
    """Check one step report; return (bug blocks, errors, warnings)."""
    errors, warnings = [], []
    blocks = bug_blocks(text)
    seen = {}
    for bug_id, _, fields in blocks:
        if bug_id in seen:
            errors.append('%s is defined twice' % bug_id)
        seen[bug_id] = fields
        check_bug(bug_id, fields, require, errors, warnings)
    if not blocks and 'no bug' not in text.lower():
        errors.append('the report has no bug table (### BUG-NNN) and does not say "No bug found"')

    header, rows = first_table(section(text, '1. Index'))
    if not header:
        errors.append('the index table of section 1 is missing')
    else:
        lower = [h.lower() for h in header]
        col = {n: lower.index(n.lower()) if n.lower() in lower else None
               for n in ('Bug ID', 'Engineer Confirmation', 'Status')}
        if col['Engineer Confirmation'] is None:
            errors.append('the index table has no Engineer Confirmation column')
        indexed = set()
        for row in rows:
            bid = row[col['Bug ID'] or 0].strip('` ')
            if not BUG_ID.match(bid):
                continue
            indexed.add(bid)
            if bid not in seen:
                errors.append('the index lists %s, which has no bug table' % bid)
                continue
            for name, canon in (('Engineer Confirmation', decision_of),
                                ('Status', lambda v: one_of(v, STATUSES))):
                want = canon(seen[bid].get(name, ''))
                if col[name] is not None and want and canon(row[col[name]]) != want:
                    errors.append('the index says %s %s %r and its table says %r'
                                  % (bid, name, row[col[name]], want))
        for bid in sorted(set(seen) - indexed):
            errors.append('%s is not in the index' % bid)

    summary = section(text, '2. Summary')
    for key, value in count_bugs(list(seen.values())).items():
        found = re.search(r'^\|\s*%s\s*\|\s*`?(\d+)`?' % re.escape(key), summary, re.M)
        if found and int(found.group(1)) != value:
            errors.append('the summary says %s=%s and the bug tables give %d' % (key, found.group(1), value))
    return blocks, errors, warnings


# ----------------------------------------------------------------- files of one IP

def step_files(folder, ip=None):
    """Return {step: path} of the reports of one IP in the bug report folder."""
    out = {}
    for path in sorted(Path(folder).glob('*.md')):
        found = STEP_FILE.match(path.name)
        if found and (ip is None or found.group(1) == ip):
            out[found.group(2)] = path
    return out


def ip_of(path):
    found = STEP_FILE.match(Path(path).name)
    return found.group(1) if found else None


def unpublished(source, folder, ip):
    """IDs of the findings registers of a review report that no bug report cites.

    A lint report restarts its group IDs in every `## Phase NN` section, so there the ID is `PNN-<ID>`.
    """
    text = read(source)
    cited = ' '.join(f.get('Source ID', '') for p in step_files(folder, ip).values()
                     for _, _, f in bug_blocks(read(p)))
    missing, rows_seen, lines, i, phase = [], 0, text.splitlines(), 0, ''
    while i < len(lines):
        if not lines[i].strip().startswith('|'):
            head = re.match(r'## (?:Phase (\d+))?', lines[i])
            if head:
                phase = 'P%s-' % head.group(1) if head.group(1) else ''
            i += 1
            continue
        j = i
        while j < len(lines) and lines[j].strip().startswith('|'):
            j += 1
        header, rows = first_table('\n'.join(lines[i:j]))
        i = j
        if 'ID' not in header or 'Proposed verdict' not in header or 'Engineer Confirmation' not in header:
            continue
        for row in rows:
            rid = row[header.index('ID')].strip('` ')
            verdict = row[header.index('Proposed verdict')].strip('` ').lower()
            decision = decision_of(row[header.index('Engineer Confirmation')])
            if not rid:
                continue
            rid = phase + rid
            rows_seen += 1
            if decision == 'Waive' or (decision in (None, PENDING) and verdict.startswith(NO_CHANGE)):
                continue
            if not re.search(r'%s#%s(?![\w-])' % (re.escape(Path(source).name), re.escape(rid)), cited):
                missing.append(rid)
    return rows_seen, missing


# ----------------------------------------------------------------- actions

def report_result(errors, warnings, tail):
    for line in ['ERROR %s' % e for e in errors] + ['WARN %s' % w for w in warnings]:
        print(line)
    print('RESULT: %s (%d error(s), %d warning(s)%s)'
          % ('FAIL' if errors else 'PASS', len(errors), len(warnings), tail))
    return 1 if errors else 0


def template():
    return read(Path(__file__).resolve().parent.parent / 'reference' / 'templates' / 'vlsit_bug_report.md.tpl')


def action_init(args):
    ip = slug(args.ip)
    path = Path(args.root) / FOLDER / ('vlsit_%s_%s.md' % (ip, args.step))
    if path.exists():
        print('RESULT: KEPT %s' % path)
        return 0
    text = template()
    start, end = section_span(text, '3. Bugs')
    text = text[:start] + '\n\nNo bug found.\n\n' + text[end:]
    for old, new in (('<ip>', ip), ('<step>', args.step), ('<IP name>', args.ip),
                     ('<YYYY-MM-DD>', args.date), ('<version>', '1')):
        text = text.replace(old, new)
    write(path, sync_text(text))
    print('RESULT: CREATED %s' % path)
    return 0


def sync_text(text):
    """Rebuild sections 1 and 2 from the bug tables of section 3."""
    blocks = bug_blocks(text)
    index = []
    for bug_id, _, f in blocks:
        action = f.get('Proposed action', '')
        short = next((d for d in DECISIONS if action.lower().startswith(d.lower())), action.split(':')[0][:60])
        index.append([bug_id, f.get('Title', ''), severity_of(f) or f.get('Severity', ''), f.get('Classification', ''),
                      short, f.get('Engineer Confirmation', ''), f.get('Status', '')])
    counts = count_bugs([f for _, _, f in blocks])
    for heading, lines in (('1. Index', table(INDEX, index)), ('2. Summary', table(('Item', 'Count'), counts.items()))):
        span = section_span(text, heading)
        if not span:
            raise ValueError('section "## %s" is missing' % heading)
        text = text[:span[0]] + '\n\n' + '\n'.join(lines) + '\n\n' + text[span[1]:]
    return text


def action_sync(args):
    write(args.report, sync_text(read(args.report)))
    print('RESULT: SYNCED %s' % args.report)
    return 0


def action_add(args):
    path = Path(args.report)
    ip = ip_of(path)
    if not ip:
        print('ERROR: %s is not named vlsit_<ip>_<step>.md' % path.name)
        return 1
    used = [int(b.split('-')[1]) for p in step_files(path.parent, ip).values() for b, _, _ in bug_blocks(read(p))]
    bug_id = 'BUG-%03d' % (max(used or [0]) + 1)
    tpl = section(template(), '3. Bugs')
    block = tpl[tpl.index('### BUG-001'):].replace('BUG-001', bug_id).rstrip().rstrip('-').rstrip()
    block = block.replace('<short title>', args.title.replace('|', '\\|')).replace('<YYYY-MM-DD>', args.date)
    text = read(path)
    span = section_span(text, '3. Bugs')
    if not span:
        print('ERROR: %s has no "## 3. Bugs" section' % path)
        return 1
    body = text[span[0]:span[1]].replace('No bug found.', '').strip()
    body = '\n\n'.join(x for x in (body, block) if x)
    write(path, sync_text(text[:span[0]] + '\n\n' + body + '\n\n' + text[span[1]:]))
    print('RESULT: ADDED %s to %s' % (bug_id, path))
    return 0


def action_check(args):
    path = Path(args.report)
    blocks, errors, warnings = check_text(read(path), args.require_confirmation)
    ip = ip_of(path)
    if not ip or path.resolve().parent.name != FOLDER:
        warnings.append('expected %s/vlsit_<ip>_<step>.md, got %s' % (FOLDER, path))
    if args.source:
        rows, missing = unpublished(args.source, path.parent, ip)
        if not rows:
            errors.append('%s has no findings register row' % args.source)
        for rid in missing:
            errors.append('%s of %s needs a change but no bug cites it in Source ID (%s#%s)'
                          % (rid, args.source, Path(args.source).name, rid))
    counts = count_bugs([f for _, _, f in blocks])
    return report_result(errors, warnings, ', %d bug(s): %d pending, %d confirmed, %d closed'
                         % (counts['Bugs'], counts['Pending confirmation'], counts['Engineer confirmed'], counts['Closed']))


def anchor(heading):
    """GitHub anchor of a heading."""
    return re.sub(r'[^\w\- ]', '', heading.lower()).replace(' ', '-')


def plain(cell):
    """Text of a cell that may be a Markdown link."""
    return re.sub(r'^\[([^\]]*)\]\(.*\)$', r'\1', cell)


def previous_state(block):
    """Bugs and history rows of the generated block written by the last run."""
    header, rows = first_table(section(block, '3. All bugs'))
    old = {plain(r[0]): dict(zip(header, r)) for r in rows if BUG_ID.match(plain(r[0]))}
    return old, [r for r in first_table(section(block, '5. History'))[1] if any(r)]


def action_summary(args):
    root, ip = Path(args.root), slug(args.ip)
    files = step_files(root / FOLDER, ip)
    errors, warnings, bugs, owner = [], [], [], {}
    if args.step not in files and args.step != 'bug_fix':
        errors.append('%s has no report of step %s; run init first' % (root / FOLDER, args.step))
    for path in sorted((root / FOLDER).glob('*.md')):
        if not STEP_FILE.match(path.name):
            warnings.append('%s is not named vlsit_<ip>_<step>.md and is not summarised' % path.name)
    for step in [s for s in STEPS if s in files]:
        blocks, errs, warns = check_text(read(files[step]))
        errors += ['%s: %s' % (files[step].name, e) for e in errs]
        warnings += ['%s: %s' % (files[step].name, w) for w in warns]
        for bug_id, head, fields in blocks:
            if bug_id in owner:
                errors.append('%s is used in %s and in %s' % (bug_id, owner[bug_id], files[step].name))
            owner[bug_id] = files[step].name
            bugs.append((bug_id, head, step, fields))
    target = Path(args.output) if args.output else root / 'spec' / ('VLSIT_%s_BUG_REPORT.md' % ip.upper())
    text = read(target) if target.exists() else ''
    if text and (BEGIN not in text or END not in text) and not args.adopt:
        errors.append('%s exists and was not written by this script; --adopt keeps its text and appends the summary'
                      % target)
    if errors:
        return report_result(errors, warnings, '; the overall report was not changed')

    head_text, tail_text, block = text, '', ''
    if BEGIN in text:
        head_text, rest = text.split(BEGIN, 1)
        block, tail_text = rest.split(END, 1)
    old, history = previous_state(block)

    def link(path, fragment=''):
        return os.path.relpath(path, target.parent).replace(os.sep, '/').replace(' ', '%20') + fragment

    rows, events = [], []
    for bug_id, head, step, f in sorted(bugs, key=lambda b: int(b[0].split('-')[1])):
        row = ['[%s](%s)' % (bug_id, link(files[step], '#' + anchor(head))), f['Title'], severity_of(f),
               f['Classification'], step, f.get('Found on') or '-', decision_of(f['Engineer Confirmation']),
               f['Engineer'] or '-', f['Date'] or '-', one_of(f['Status'], STATUSES), f['Resolution'] or '-']
        rows.append(row)
        now, was = dict(zip(BUGS_HEAD, row)), old.get(bug_id)
        if was is None:
            events.append([args.date, args.step, bug_id, 'New', '%s, %s, found by %s' % (now['Severity'], now['Classification'], step)])
            was = {'Decision': PENDING, 'Status': 'Open'}
        for name in ('Severity', 'Classification', 'Decision', 'Status', 'Resolution'):
            if name in was and was[name] != now[name]:
                events.append([args.date, args.step, bug_id, name, '%s -> %s' % (was[name], now[name])])
    for bug_id in sorted(set(old) - set(owner)):
        warnings.append('%s was in the overall report and is in no step report any more' % bug_id)
        events.append([args.date, args.step, bug_id, 'Removed', 'was %s' % old[bug_id].get('Status', '-')])

    mine = count_bugs([f for _, _, s, f in bugs if s == args.step])
    run = [args.date, args.step, '[report](%s)' % link(files[args.step]) if args.step in files else '-', 'Step run',
           '%d bug(s), %d pending, %d closed%s' % (mine['Bugs'], mine['Pending confirmation'], mine['Closed'],
                                                 '; ' + args.note.replace('|', '\\|') if args.note else '')]
    if events or run not in history:
        history += [run] + events

    total = count_bugs([f for _, _, _, f in bugs])
    per_step = []
    for step in [s for s in STEPS if s in files]:
        n = count_bugs([f for _, _, s, f in bugs if s == step])
        runs = [r[0] for r in history if r[1] == step and r[3] == 'Step run']
        per_step.append([step, '[%s](%s)' % (files[step].name, link(files[step])), runs[-1] if runs else '-', n['Bugs'],
                         n['Bugs'] - n['Closed'], n['Pending confirmation'], n['Closed']])
    todo = [r[:3] + [r[4], r[6], r[9]] for r in sorted(rows, key=lambda r: SEVERITIES.index(r[2])) if r[9] != 'Closed']
    lines = [BEGIN, '<!-- Generated by vlsit_bug_report.py summary. Edit the step reports, not this block. -->', '',
             'Last update: %s by step `%s`.' % (args.date, args.step), '',
             '## 1. Overview', ''] + table(('Item', 'Count'), list(total.items()) + [('Open', total['Bugs'] - total['Closed'])])
    lines += ['', '## 2. Step reports', ''] + table(
        ('Step', 'Report', 'Last run', 'Bugs', 'Open', 'Pending', 'Closed'), per_step)
    lines += ['', '## 3. All bugs', ''] + table(BUGS_HEAD, rows)
    lines += ['', '## 4. Open bugs by severity', ''] + (
        table(('Bug ID', 'Title', 'Severity', 'Step', 'Decision', 'Status'), todo) if todo else ['No open bug.'])
    lines += ['', '## 5. History', '', 'Oldest first; rows are only appended.', ''] + table(HISTORY_HEAD, history) + ['', END]
    if not text:
        head_text = ('# %s - Overall Bug Report\n\nEvery bug of the IP, its decision, status and history, with a link to '
                     'the step report that holds the full analysis. Text outside the generated block is kept.\n\n' % args.ip)
    elif not block:
        head_text = head_text.rstrip() + '\n\n'
    write(target, head_text + '\n'.join(lines) + (tail_text or '\n'))
    print('UPDATED %s' % target)
    return report_result([], warnings, ', %d bug(s) in %d step report(s), %d history row(s)'
                         % (len(bugs), len(files), len(history)))


def iso_date(value):
    try:
        return datetime.date.fromisoformat(value).isoformat()
    except ValueError:
        raise argparse.ArgumentTypeError('expected YYYY-MM-DD, got %r' % value)


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='action', required=True)
    today = datetime.date.today().isoformat()
    p = sub.add_parser('init', help='create the report of one step')
    q = sub.add_parser('summary', help='update the overall report and its history')
    for s in (p, q):
        s.add_argument('--root', required=True, help='root folder of the IP')
        s.add_argument('--ip', required=True, help='IP name, for example can_fd_controller')
        s.add_argument('--step', required=True, choices=STEPS)
        s.add_argument('--date', default=today, type=iso_date)
    q.add_argument('--output', help='overall report (default spec/VLSIT_<IP>_BUG_REPORT.md)')
    q.add_argument('--note', default='', help='one line added to the history row of this run')
    q.add_argument('--adopt', action='store_true', help='append the summary to an existing hand-written report')
    p = sub.add_parser('add', help='append one bug skeleton')
    p.add_argument('report')
    p.add_argument('--title', required=True)
    p.add_argument('--date', default=today, type=iso_date)
    p = sub.add_parser('sync', help='rebuild index and summary from the bug tables')
    p.add_argument('report')
    p = sub.add_parser('check', help='check one step report')
    p.add_argument('report')
    p.add_argument('--require-confirmation', action='store_true',
                   help='fail while any bug is still Pending the engineer decision (sign-off)')
    p.add_argument('--source', help='review report whose findings register must be published')
    args = parser.parse_args(argv)
    handlers = {'init': action_init, 'add': action_add, 'sync': action_sync, 'check': action_check,
                'summary': action_summary}
    try:
        return handlers[args.action](args)
    except (OSError, ValueError, KeyError) as exc:
        print('ERROR: %s: %s' % (type(exc).__name__, exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
