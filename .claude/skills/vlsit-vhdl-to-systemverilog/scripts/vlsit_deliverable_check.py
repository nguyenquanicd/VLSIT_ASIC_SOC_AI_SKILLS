#!/usr/bin/env python3
# Function: Check a conversion output folder against the V2S-053 deliverable set.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Check a conversion output folder against the V2S-053 deliverable set before Gate 2.

Usage: python vlsit_deliverable_check.py <output_dir> [--summary FILE] [--json FILE]
  <output_dir>  the run folder (rtl/, filelists/, verification/, logs/, conversion_*.*)
  --summary     diffsim regression summary to read (default: newest verification/**/summary*.log)
  --json        also write the findings as JSON
Checks (each prints PASS, WARN or FAIL with the offending items):
  D1 required deliverables exist and are not empty (V2S-053)
  D2 no unfilled placeholders (@@NAME@@, TBD-FILL) in the top-level reports and manifests
  D3 every rtl/**/*.sv is listed in conversion_manifest.json ("sv_file") and every listed file exists
  D4 every .sv starts with the VLSIT header block (Project, Author, Description, Source); an author
     still "TBD" is a WARN for Gate 2
  D5 every SV module is the "sv_module" of at least one diffsim spec (WARN: covered only through a
     parent, which must be stated in the report); every spec in the summary is PASS (FAIL otherwise)
  D6 rule_compliance.json has been assessed: no top-level "assessment": "NOT_RUN" and every entry has
     a status other than NOT_RUN or an evidence/reason text
  D7 every file named in filelists/*.f exists (paths relative to the list or to <output_dir>)
  D8 every review or conflict item in the manifest carries an "id"
  D9 conversion_report.md starts with a glossary or terminology table
Exit codes: 0 no FAIL, 1 at least one FAIL, 2 bad arguments.
The script reads only; it never edits the output (V2S-092). A PASS here is a completeness check,
not evidence of functional correctness.
"""
import json
import re
import sys
from pathlib import Path

REQ = ['rtl', 'filelists', 'verification', 'logs', 'conversion_plan.md', 'conversion_manifest.json',
       'rule_compliance.json', 'conversion_report.md']
HDR = ['Project', 'Author', 'Description', 'Source']


def walk(o, key):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == key:
                yield v
            yield from walk(v, key)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v, key)


def items_without_id(o, out, path=''):
    if isinstance(o, dict):
        for k, v in o.items():
            if re.search(r'review|conflict', k, re.I) and isinstance(v, list):
                for j, it in enumerate(v):
                    if isinstance(it, dict) and not it.get('id'):
                        out.append(f"{path}{k}[{j}]: {str(it.get('item', it))[:70]}")
            else:
                items_without_id(v, out, f'{path}{k}.')
    elif isinstance(o, list):
        for v in o:
            items_without_id(v, out, path)


def main(argv):
    if not argv or argv[0].startswith('-'):
        print(__doc__)
        return 2
    root = Path(argv[0])
    opt = dict(zip(argv[1::2], argv[2::2]))
    res = []

    def rep(cid, status, text, items=()):
        res.append({'check': cid, 'status': status, 'text': text, 'items': list(items)})

    # D1
    miss = [r for r in REQ if not (root / r).exists() or ((root / r).is_dir() and not any((root / r).iterdir()))]
    rep('D1', 'FAIL' if miss else 'PASS', 'required deliverables' + (' missing or empty' if miss else ' present'), miss)
    # D2
    ph = []
    for p in list(root.glob('*.md')) + list(root.glob('*.json')):
        for k, line in enumerate(p.read_text(encoding='utf-8', errors='replace').splitlines(), 1):
            if re.search(r'@@[A-Z_0-9]+@@|TBD-FILL', line):
                ph.append(f'{p.name}:{k}')
    rep('D2', 'FAIL' if ph else 'PASS', f'{len(ph)} unfilled placeholders', ph[:20])
    # D3
    svs = sorted(str(p.relative_to(root)).replace('\\', '/') for p in (root / 'rtl').rglob('*.sv')) if (root / 'rtl').exists() else []
    man = {}
    if (root / 'conversion_manifest.json').exists():
        man = json.loads((root / 'conversion_manifest.json').read_text(encoding='utf-8'))
    listed = {str(v).replace('\\', '/') for v in walk(man, 'sv_file')}
    unl = [s for s in svs if s not in listed]
    ghost = sorted(s for s in listed if not (root / s).exists())
    rep('D3', 'FAIL' if unl or ghost else 'PASS',
        f'{len(svs)} SV files, {len(unl)} not in manifest, {len(ghost)} listed but missing', unl[:20] + ghost[:20])
    # D4
    bad, tbd, mods = [], [], {}
    for s in svs:
        t = (root / s).read_text(encoding='utf-8', errors='replace')
        head = t[:3000]
        if not head.lstrip().startswith('/*') or any(not re.search(rf'^\s*\*\s*{h}\s*:', head, re.M) for h in HDR):
            bad.append(s)
        elif re.search(r'^\s*\*\s*Author\s*:\s*TBD', head, re.M):
            tbd.append(s)
        for m in re.finditer(r'^\s*module\s+(\w+)', t, re.M):
            mods[m.group(1)] = s
    rep('D4', 'FAIL' if bad else ('WARN' if tbd else 'PASS'),
        f'{len(bad)} files without a complete header, {len(tbd)} with author TBD', bad[:20] or tbd[:3])
    # D5
    tested = set()
    for p in (root / 'verification').rglob('*.json') if (root / 'verification').exists() else []:
        try:
            d = json.loads(p.read_text(encoding='utf-8'))
        except (ValueError, UnicodeDecodeError):
            continue
        if isinstance(d, dict) and 'sv_module' in d:
            tested.add(d['sv_module'])
    untested = sorted(m for m in mods if m not in tested)
    summ = Path(opt['--summary']) if '--summary' in opt else None
    if summ is None:
        cands = sorted((root / 'verification').rglob('summary*.log'), key=lambda p: p.stat().st_mtime) \
            if (root / 'verification').exists() else []
        summ = cands[-1] if cands else None
    notpass = []
    if summ and summ.exists():
        notpass = [l for l in summ.read_text(encoding='utf-8', errors='replace').splitlines() if l.strip() and ': PASS' not in l]
    st = 'FAIL' if notpass or summ is None else ('WARN' if untested else 'PASS')
    rep('D5', st, f'{len(mods) - len(untested)}/{len(mods)} modules have their own diffsim spec; '
        f'summary {summ.name if summ else "missing"}: {len(notpass)} not PASS',
        notpass[:20] + [f'no own spec: {m}' for m in untested[:30]])
    # D6
    rc = {}
    if (root / 'rule_compliance.json').exists():
        rc = json.loads((root / 'rule_compliance.json').read_text(encoding='utf-8'))
    ents = rc.get('entries', [])
    open_ = [e.get('id', '?') for e in ents if e.get('status', 'NOT_RUN') == 'NOT_RUN' and not (e.get('evidence') or e.get('reason'))]
    st = 'FAIL' if rc.get('assessment') == 'NOT_RUN' or open_ else 'PASS'
    rep('D6', st, f"assessment {rc.get('assessment')}; {len(open_)}/{len(ents)} entries NOT_RUN without evidence or reason", open_[:10])
    # D7
    missing = []
    for f in (root / 'filelists').glob('*.f') if (root / 'filelists').exists() else []:
        for line in f.read_text(encoding='utf-8').splitlines():
            line = line.strip()
            if not line or line.startswith(('//', '#', '+', '-')):
                continue
            if not ((f.parent / line).exists() or (root / line).exists()):
                missing.append(f'{f.name}: {line}')
    rep('D7', 'FAIL' if missing else 'PASS', f'{len(missing)} file-list entries do not exist', missing[:20])
    # D8
    noid = []
    items_without_id(man, noid)
    rep('D8', 'WARN' if noid else 'PASS', f'{len(noid)} review or conflict items without an id', noid[:20])
    # D9
    cr = root / 'conversion_report.md'
    ok = cr.exists() and re.search(r'(?im)^#+\s*(glossary|terminology)', cr.read_text(encoding='utf-8', errors='replace')[:4000])
    rep('D9', 'PASS' if ok else 'WARN', 'glossary table at the start of conversion_report.md' + ('' if ok else ' not found'))

    for r in res:
        print(f"{r['status']:4} {r['check']} {r['text']}")
        for it in r['items'][:20]:
            print('       ' + it)
    nf = sum(r['status'] == 'FAIL' for r in res)
    print(f"RESULT {'FAIL' if nf else 'PASS'}: {nf} FAIL, {sum(r['status'] == 'WARN' for r in res)} WARN")
    if '--json' in opt:
        Path(opt['--json']).write_text(json.dumps(res, indent=1), encoding='utf-8')
    return 1 if nf else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
