#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_skill_semantics.py
# Function : audit and improve the AI-readable structure of a skill without changing its rules, scripts or meaning
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Make a skill easier for an AI model to navigate while keeping its content equivalent.

Actions:
  audit     report structure findings: backslash paths, long reference files without contents,
            missing workflow checklist, missing rule map, description without "Use when",
            reference files that SKILL.md does not link, date strings in SKILL.md
  apply     add or refresh generated blocks (idempotent, between VLSIT_* markers); verbatim copies,
            templates, examples and canonical VLSIT_*.md files are never edited:
            --checklist  progress checklist in SKILL.md built from its workflow steps and their rule IDs
            --toc        contents list in every reference Markdown file longer than 100 lines
            --rule-map   compact section map (section, ID range, count) at the top of rule.md
            --slashes    forward slashes in the command paths of SKILL.md
  snapshot  record what must not change: every rule text, every script hash, every link, name and description
  compare   compare a skill with a snapshot; any change of a rule, a script or a lost link is an ERROR

Exit codes: 0 pass, 1 findings, 2 bad input. Standard library only (Python 3.8 or later).
"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

RULE_ID = r"[A-Z][A-Z0-9]{0,3}-\d{3}"
RULE_HEAD = re.compile(r"^### (%s)\b(.*)$" % RULE_ID)
RULE_BULLET = re.compile(r"^- (%s)\b(.*)$" % RULE_ID)
LINK = re.compile(r"\]\(([^)#\s]+)(?:#[^)]*)?\)")
STEP_HEAD = re.compile(r"^### (\d+[a-z]?)\. (.+)$")
STEP_ROW = re.compile(r"^\| *(\d+[a-z]?) *\| *([^|]+)\|")
STEP_LIST = re.compile(r"^(\d+)\. \*\*([^*]+)\*\*")
ID_MENTION = re.compile(r"\b%s(?:\s*(?:\.\.|to|–|-)\s*(?:%s|\d{3}))?" % (RULE_ID, RULE_ID))
BLOCK = "<!-- VLSIT_%s_START -->"
END = "<!-- VLSIT_%s_END -->"
TOC_MIN_LINES = 100   # the best-practice threshold for a contents list in a reference file
MAX_IDS_PER_STEP = 8  # beyond this the checklist points to the step instead of listing IDs


def read(path):
    return Path(path).read_text(encoding="utf-8")


def write(path, text):
    Path(path).write_text(text, encoding="utf-8", newline="")


def replace_block(text, name, body, anchor_index):
    """Replace the marked block, or insert it at anchor_index when absent."""
    start, end = BLOCK % name, END % name
    block = "%s\n%s\n%s\n" % (start, body.rstrip("\n"), end)
    if start in text and end in text:
        a = text.index(start)
        b = text.index(end) + len(end)
        tail = text[b:]
        return text[:a] + block.rstrip("\n") + (tail if tail.startswith("\n") else "\n" + tail)
    return text[:anchor_index] + block + "\n" + text[anchor_index:]


def strip_blocks(text):
    return re.sub(r"<!-- VLSIT_(CHECKLIST|TOC|RULE_MAP)_START -->.*?<!-- VLSIT_\1_END -->\n?\n?", "", text, flags=re.S)


# ----------------------------------------------------------------------------- rules

def rule_texts(skill):
    """ID -> normalized text of the rule (heading form or bullet form), generated blocks removed."""
    path = Path(skill) / "rule.md"
    if not path.is_file():
        return {}
    lines = strip_blocks(read(path)).splitlines()
    rules, current = {}, None
    for line in lines:
        head = RULE_HEAD.match(line)
        bullet = RULE_BULLET.match(line)
        if head:
            current = head.group(1)
            rules[current] = [line]
        elif bullet:
            current = bullet.group(1)
            rules[current] = [line]
        elif line.startswith("#"):
            current = None
        elif current:
            rules[current].append(line)
    return {k: re.sub(r"\s+", " ", " ".join(v)).strip() for k, v in rules.items()}


def rule_sections(skill):
    """[(section heading, [ids])] in file order."""
    lines = strip_blocks(read(Path(skill) / "rule.md")).splitlines()
    sections, title = [], None
    for line in lines:
        if line.startswith("## "):
            title = line[3:].strip()
            sections.append([title, []])
            continue
        m = RULE_HEAD.match(line) or RULE_BULLET.match(line)
        if m:
            if not sections:
                sections.append(["Rules", []])
            sections[-1][1].append(m.group(1))
    return [(t, ids) for t, ids in sections if ids]


# ----------------------------------------------------------------------------- steps

def workflow_steps(text):
    """[(number, title, body)] from '### N. Title' headings, a step table, or a bold numbered list."""
    lines = text.splitlines()
    steps = []
    heads = [(i, STEP_HEAD.match(l)) for i, l in enumerate(lines) if STEP_HEAD.match(l)]
    if heads:
        for k, (i, m) in enumerate(heads):
            stop = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
            for j in range(i + 1, stop):
                if lines[j].startswith("## "):
                    stop = j
                    break
            steps.append((m.group(1), m.group(2).strip(), "\n".join(lines[i + 1:stop])))
        return steps
    in_workflow = False
    for line in lines:
        if line.startswith("## "):
            in_workflow = "workflow" in line.lower()
            continue
        if not in_workflow:
            continue
        row = STEP_ROW.match(line)
        item = STEP_LIST.match(line)
        if row:
            steps.append((row.group(1), row.group(2).strip(), line))
        elif item:
            steps.append((item.group(1), item.group(2).strip().rstrip("."), line))
    return steps


def short_title(title):
    title = re.sub(r"\s*\([^)]*\)", "", title).strip().rstrip(".:")
    words = title.split()
    return " ".join(words[:12]) + ("..." if len(words) > 12 else "")


def checklist_body(text):
    steps = workflow_steps(strip_blocks(text))
    if not steps:
        return None
    out = ["## Progress checklist", "",
           "Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it."]
    out.append("")
    for number, title, body in steps:
        ids = []
        for m in ID_MENTION.finditer(title + " " + body):
            if m.group(0) not in ids:
                ids.append(m.group(0))
        if len(ids) > MAX_IDS_PER_STEP:
            ids_text = " (rules: see step %s)" % number
        elif ids:
            ids_text = " (rules: %s)" % ", ".join(ids)
        else:
            ids_text = ""
        out.append("- [ ] %s. %s%s" % (number, short_title(title), ids_text))
    return "\n".join(out)


# ----------------------------------------------------------------------------- toc

def anchor(heading):
    text = heading.strip().lower()
    text = re.sub(r"[`*_]", "", text)
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    return text.replace(" ", "-")


def toc_body(text):
    clean = strip_blocks(text)
    body = re.sub(r"```.*?```", "", clean, flags=re.S)
    h2 = re.findall(r"(?m)^## (.+)$", body)
    h3 = re.findall(r"(?m)^### (.+)$", body)
    heads = [("##", h) for h in h2]
    if len(h2) < 3 and h3:
        heads = re.findall(r"(?m)^(##|###) (.+)$", body)
    if len(heads) < 2:
        return None
    out = ["**Contents**", ""]
    for level, h in heads:
        indent = "" if level == "##" else "  "
        out.append("%s- [%s](#%s)" % (indent, h.strip(), anchor(h)))
    return "\n".join(out)


def toc_anchor_index(text):
    """After the H1 line and an immediately following terminology block, if any."""
    m = re.search(r"(?m)^# .*\n", text)
    index = m.end() if m else 0
    term = re.search(r"<!-- VLSIT_TERMINOLOGY_END -->\n", text[index:])
    if term and text[index:index + term.start()].strip().startswith("<!-- VLSIT_TERMINOLOGY_START") or \
            (term and text[index:].lstrip().startswith("<!-- VLSIT_TERMINOLOGY_START")):
        index += term.end()
    while text[index:index + 1] == "\n":
        index += 1
    return index


# ----------------------------------------------------------------------------- rule map

def rule_map_body(skill):
    sections = rule_sections(skill)
    if len(sections) < 2:
        return None
    out = ["**Rule map** (generated; the rules below are the authority)", "",
           "| Section | Rules | Count |", "|---|---|---:|"]
    for title, ids in sections:
        span = ids[0] if len(ids) == 1 else "%s .. %s" % (ids[0], ids[-1])
        out.append("| %s | %s | %d |" % (title.replace("|", "/"), span, len(ids)))
    return "\n".join(out)


def rule_map_anchor(text):
    first = re.search(r"(?m)^## ", text)
    return first.start() if first else len(text)


# ----------------------------------------------------------------------------- slashes

COMMAND_LINE = re.compile(r"<skill folder>|<output>|scripts\\|reference\\|<python>")


def forward_slashes(text):
    changed = 0
    out = []
    in_code = False
    for line in text.split("\n"):
        if line.strip().startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        def fix(segment):
            return re.sub(r'(?<=[\w>.\]"*])\\(?=[\w<.*"])', "/", segment)
        if COMMAND_LINE.search(line):
            if in_code:
                new = fix(line)
            else:
                new = re.sub(r"`[^`]*`", lambda m: fix(m.group(0)), line)
            if new != line:
                changed += 1
            line = new
        out.append(line)
    return "\n".join(out), changed


# ----------------------------------------------------------------------------- audit

# Files that must stay byte-identical: verbatim standard copies (md_doc, org_doc), exact templates,
# example outputs, report or document templates, and canonical upper-case VLSIT_* documents whose hash
# other skills record.
PROTECTED_DIRS = {"md_doc", "org_doc", "templates", "example", "examples", "vlsit_example"}


def protected(path, skill):
    rel = path.relative_to(skill)
    # a "*template*" file is copied into deliverables, so a generated contents list must not appear in it
    return bool(PROTECTED_DIRS & set(rel.parts[:-1])) or rel.name.startswith("VLSIT_") or "template" in rel.name.lower()


def reference_files(skill, include_protected=False):
    files = []
    for folder in ("reference", "references"):
        root = Path(skill) / folder
        if root.is_dir():
            files += [p for p in root.rglob("*.md") if p.is_file() and (include_protected or not protected(p, Path(skill)))]
    return files


def audit(skill):
    skill = Path(skill)
    text = read(skill / "SKILL.md")
    findings = []
    desc = re.search(r"(?m)^description: (.*)$", text)
    if desc and not re.search(r"\buse (it )?when\b", desc.group(1), re.I):
        findings.append(("WARN", "description", "the description has no 'Use when ...' trigger sentence"))
    _, slashes = forward_slashes(text)
    if slashes:
        findings.append(("WARN", "slashes", "%d command line(s) use backslash paths; use forward slashes" % slashes))
    if BLOCK % "CHECKLIST" not in text and workflow_steps(text):
        findings.append(("WARN", "checklist", "SKILL.md has no progress checklist"))
    if (skill / "rule.md").is_file() and BLOCK % "RULE_MAP" not in read(skill / "rule.md") and len(rule_sections(skill)) >= 2:
        findings.append(("INFO", "rule-map", "rule.md has no section map"))
    for path in reference_files(skill):
        content = read(path)
        if content.count("\n") > TOC_MIN_LINES and BLOCK % "TOC" not in content and not re.search(r"(?im)^(#+ )?(\*\*)?(contents|table of contents)", content[:3000]):
            findings.append(("WARN", "toc", "%s has %d lines and no contents list" % (path.relative_to(skill).as_posix(), content.count("\n"))))
    linked = {Path(m).as_posix() for m in LINK.findall(text)}
    # a path written in code (`reference/x.md`) also tells the model where to read
    linked |= set(re.findall(r"((?:reference|references)/[\w./-]+\.md)", text))
    for path in reference_files(skill, include_protected=True):
        rel = path.relative_to(skill).as_posix()
        if rel not in linked and not any(rel.startswith(l.rstrip("/") + "/") for l in linked if l.endswith("/")):
            findings.append(("INFO", "one-level", "%s is not linked from SKILL.md" % rel))
    if re.search(r"\b20\d\d-\d\d-\d\d\b", text):
        findings.append(("INFO", "dates", "SKILL.md contains a date; keep time-sensitive facts out of the workflow"))
    lines = text.count("\n")
    if lines > 500:
        findings.append(("WARN", "length", "SKILL.md has %d lines; keep it under 500" % lines))
    return findings


def action_audit(args):
    total = 0
    for skill in args.skills:
        findings = audit(skill)
        counts = {}
        for severity, code, _m in findings:
            counts[code] = counts.get(code, 0) + 1
        print("%s: %s" % (Path(skill).name, ", ".join("%s=%d" % kv for kv in sorted(counts.items())) or "clean"))
        if args.verbose:
            for severity, code, message in findings:
                print("  %s %s %s" % (severity, code, message))
        total += sum(1 for f in findings if f[0] == "WARN")
    print("RESULT: %d warning(s)" % total)
    return 1 if total else 0


# ----------------------------------------------------------------------------- apply

def action_apply(args):
    skill = Path(args.skill)
    changed = []
    if args.checklist:
        path = skill / "SKILL.md"
        text = read(path)
        body = checklist_body(text)
        if body:
            m = re.search(r"(?m)^## Workflow.*$", text)
            index = m.start() if m else len(text)
            new = replace_block(text, "CHECKLIST", body, index)
            if new != text:
                write(path, new)
                changed.append("SKILL.md checklist")
    if args.slashes:
        path = skill / "SKILL.md"
        text = read(path)
        new, count = forward_slashes(text)
        if count:
            write(path, new)
            changed.append("SKILL.md slashes (%d lines)" % count)
    if args.rule_map and (skill / "rule.md").is_file():
        path = skill / "rule.md"
        text = read(path)
        body = rule_map_body(skill)
        if body:
            new = replace_block(text, "RULE_MAP", body, rule_map_anchor(text))
            if new != text:
                write(path, new)
                changed.append("rule.md map")
    if args.toc:
        for path in reference_files(skill):
            text = read(path)
            if text.count("\n") <= TOC_MIN_LINES and BLOCK % "TOC" not in text:
                continue
            if BLOCK % "TOC" not in text and re.search(r"(?im)^(#+ )?(\*\*)?(contents|table of contents)", text[:3000]):
                continue
            body = toc_body(text)
            if not body:
                continue
            new = replace_block(text, "TOC", body, toc_anchor_index(text))
            if new != text:
                write(path, new)
                changed.append(path.relative_to(skill).as_posix() + " contents")
    for item in changed:
        print("CHANGED %s" % item)
    print("RESULT: %d change(s) in %s" % (len(changed), skill.name))
    return 0


# ----------------------------------------------------------------------------- snapshot / compare

def links_of(skill):
    result = {}
    for path in Path(skill).rglob("*.md"):
        rel = path.relative_to(skill).as_posix()
        targets = set()
        for target in LINK.findall(read(path)):
            if target.startswith(("http://", "https://", "mailto:")):
                continue
            targets.add(target)
        result[rel] = sorted(targets)
    return result


def snapshot(skill):
    skill = Path(skill)
    text = read(skill / "SKILL.md")
    scripts = {}
    for folder in ("scripts", "tests", "assets"):
        root = skill / folder
        if root.is_dir():
            for p in sorted(root.rglob("*")):
                if p.is_file() and "__pycache__" not in p.parts:
                    scripts[p.relative_to(skill).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()
    return {"name": re.search(r"(?m)^name: (.*)$", text).group(1),
            "description": re.search(r"(?m)^description: (.*)$", text).group(1),
            "rules": rule_texts(skill), "files": scripts, "links": links_of(skill)}


def action_snapshot(args):
    data = snapshot(args.skill)
    Path(args.out).write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    print("WROTE %s (%d rules, %d script/test/asset files)" % (args.out, len(data["rules"]), len(data["files"])))
    return 0


def action_compare(args):
    old = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    new = snapshot(args.skill)
    errors, notes = [], []
    for key in ("name",):
        if old[key] != new[key]:
            errors.append("%s changed" % key)
    if old["description"] != new["description"]:
        notes.append("description changed (review the trigger wording)")
    for rid in sorted(set(old["rules"]) | set(new["rules"])):
        if rid not in new["rules"]:
            errors.append("rule %s disappeared" % rid)
        elif rid not in old["rules"]:
            errors.append("rule %s is new" % rid)
        elif old["rules"][rid] != new["rules"][rid]:
            errors.append("rule %s text changed" % rid)
    for name in sorted(set(old["files"]) | set(new["files"])):
        if old["files"].get(name) != new["files"].get(name):
            errors.append("file %s changed, added or removed" % name)
    skill = Path(args.skill)
    for doc, targets in old["links"].items():
        now = set(new["links"].get(doc, []))
        for target in targets:
            if target not in now:
                errors.append("%s lost the link %s" % (doc, target))
    known_broken = 0
    for doc, targets in new["links"].items():
        base = (skill / doc).parent
        before = set(old["links"].get(doc, []))
        for target in targets:
            if not (base / target).exists():
                if target in before:
                    known_broken += 1   # broken already in the snapshot (placeholder or upstream copy)
                else:
                    errors.append("%s has a new link to a missing file %s" % (doc, target))
    if known_broken:
        notes.append("%d link(s) were already unresolved before the change (placeholders or upstream copies)" % known_broken)
    for message in errors:
        print("ERROR %s" % message)
    for message in notes:
        print("NOTE %s" % message)
    print("RULES: %d compared, FILES: %d compared" % (len(new["rules"]), len(new["files"])))
    print("RESULT: %s" % ("EQUIVALENT" if not errors else "CHANGED"))
    return 1 if errors else 0


def main():
    parser = argparse.ArgumentParser(description="Audit and improve the AI-readable structure of skills.")
    sub = parser.add_subparsers(dest="action", required=True)
    au = sub.add_parser("audit", help="report structure findings")
    au.add_argument("skills", nargs="+")
    au.add_argument("-v", "--verbose", action="store_true")
    ap = sub.add_parser("apply", help="add or refresh the generated blocks")
    ap.add_argument("skill")
    ap.add_argument("--checklist", action="store_true")
    ap.add_argument("--toc", action="store_true")
    ap.add_argument("--rule-map", action="store_true")
    ap.add_argument("--slashes", action="store_true")
    sn = sub.add_parser("snapshot", help="record rules, script hashes and links")
    sn.add_argument("skill")
    sn.add_argument("--out", required=True)
    cp = sub.add_parser("compare", help="compare a skill with its snapshot")
    cp.add_argument("snapshot")
    cp.add_argument("skill")
    args = parser.parse_args()
    return {"audit": action_audit, "apply": action_apply, "snapshot": action_snapshot,
            "compare": action_compare}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
