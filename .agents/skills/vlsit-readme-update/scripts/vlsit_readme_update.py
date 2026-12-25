#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_readme_update.py
# Function : collect the facts for a README, create it from the section template and check it against the repository
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Collect the facts for a README, create its skeleton and check it.

Actions:
  scan ROOT [--top M] [--json]
        list what the repository holds: parameters of the RTL top, directories, documents, figures,
        verification evidence, install files, examples, logo, license and version tags (read-only)
  new --type ip|soc|tool|software --name NAME --root ROOT --out FILE [--top M] [--force]
        write a README from the template with contents, parameters, directory tree and documents filled
  check FILE --type ip|soc|tool|software [--root ROOT] [--top M] [--old FILE]
        check sections, contents, links, figures, parameters, directory tree, result evidence and
        language pairs; --root is the folder the README will stand in (default: the folder of FILE);
        --old lists the headings, links and code blocks of the previous README that are gone

The section list comes from reference/templates/vlsit_readme_<type>.md.tpl; software uses the tool template.
Web links are counted, not opened. Exit codes: 0 success, 1 findings or refused, 2 bad input.
Standard library only; every text file is UTF-8.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

TEMPLATES = Path(__file__).resolve().parent.parent / "reference" / "templates"
NOT_AVAILABLE = "Not available / Chưa có"
RTL_EXT = (".sv", ".v")
NOT_RTL = re.compile(r"(^|/)(verification|verif|tb|test|tests|testbench|sim|dv|uvm|archive|formal|examples?|docs?)/|(^|/)tb_|_tb\.", re.I)
DOC_EXT = (".md", ".pdf", ".docx", ".xlsx", ".html")
IMG_EXT = (".svg", ".png", ".jpg", ".jpeg", ".gif")
LIMIT = 25
DIRS = {
    "archive": ("Superseded material", "Tài liệu đã thay thế"),
    "bug_report": ("Bug reports", "Báo cáo bug"),
    "cdc": ("CDC runs and reviews", "Chạy và review CDC"),
    "constraints": ("Timing constraints", "Ràng buộc timing"),
    "doc": ("Documents", "Tài liệu"),
    "docs": ("Documents", "Tài liệu"),
    "example": ("Examples", "Ví dụ"),
    "examples": ("Examples", "Ví dụ"),
    "formal": ("Formal verification", "Kiểm chứng formal"),
    "lint": ("Lint runs and reviews", "Chạy và review lint"),
    "rdc": ("RDC runs and reviews", "Chạy và review RDC"),
    "research": ("Feature and reference study", "Nghiên cứu tính năng và tham khảo"),
    "review": ("Reviews", "Các bản review"),
    "rtl": ("Synthesizable RTL", "RTL tổng hợp được"),
    "scripts": ("Scripts", "Script"),
    "sdc": ("Timing constraints", "Ràng buộc timing"),
    "spec": ("Design specification", "Đặc tả thiết kế"),
    "src": ("Source code", "Mã nguồn"),
    "syn": ("Synthesis", "Tổng hợp"),
    "tests": ("Tests", "Test"),
    "verification": ("Testbench, tests and coverage", "Testbench, test và coverage"),
}


def read(path):
    return Path(path).read_text(encoding="utf-8-sig", errors="replace")


# ------------------------------------------------------------------- repository facts

def git(root, *args):
    here = Path(root).resolve()
    if not any((d / ".git").exists() for d in [here] + list(here.parents)):
        return None
    try:
        r = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.decode("utf-8", "replace") if r.returncode == 0 else None


def repo_files(root):
    """Relative paths ('/' separated) of the files of the repository; ignored files are left out."""
    root = Path(root)
    out = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    if out:
        # A submodule is listed as one entry that is a folder on disk.
        return sorted({p for p in out.split("\0") if p and (root / p).exists()})
    found = []
    for base, dirs, files in os.walk(str(root)):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "__pycache__")]
        found += [(Path(base) / f).relative_to(root).as_posix() for f in files]
    return sorted(found)


def top_folders(root, files):
    return sorted({p.split("/")[0] for p in files if ("/" in p or (Path(root) / p).is_dir()) and not p.startswith(".")})


def strip_comments(text):
    """Blank // and /* */ comments; the length and the line numbers stay the same."""
    return re.sub(r"//[^\n]*|/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group()), text, flags=re.S)


def close_paren(text, start):
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] in "([{") - (text[i] in ")]}")
        if depth == 0:
            return i
    return len(text)


def header_params(raw, code, name):
    """[(name, default, description)] of the overridable parameters in the header of module name."""
    m = re.search(r"\bmodule\s+(?:automatic\s+)?%s\b(?:\s*import\b[^;]*;)?\s*#\s*\(" % re.escape(name), code)
    if not m:
        return []
    start, end = m.end(), close_paren(code, m.end() - 1)
    parts, depth, last = [], 0, start
    for i in range(start, end):
        depth += (code[i] in "([{") - (code[i] in ")]}")
        if code[i] == "," and depth == 0:
            parts.append((last, i))
            last = i + 1
    parts.append((last, end))
    out, local = [], False
    for a, b in parts:
        text = code[a:b]
        if re.search(r"\blocalparam\b", text):
            local = True
        elif re.search(r"\bparameter\b", text):
            local = False
        d = re.search(r"([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*=(?!=)\s*(.*)", text, re.S)
        if local or not d:
            continue
        above = []
        for line in reversed(raw[:raw.rfind("\n", 0, a + d.start(1)) + 1].splitlines()):
            if not line.strip().startswith("//"):
                break
            above.insert(0, line.strip().lstrip("/").strip())
        if not above:
            eol = raw.find("\n", b)
            tail = re.search(r"//\s*(.*)", raw[b:eol if eol >= 0 else len(raw)])
            above = [tail.group(1)] if tail else []
        out.append((d.group(1), " ".join(d.group(2).split()), " ".join(x for x in above if re.search(r"\w", x))))
    return out


def rtl_top(root, files, top=None):
    """(top module, file, parameters, other roots) of the RTL, or None when the module is not there."""
    mods = {}
    for rel in files:
        if not rel.endswith(RTL_EXT) or NOT_RTL.search(rel) or not (Path(root) / rel).is_file():
            continue
        raw = read(Path(root) / rel)
        code = strip_comments(raw)
        for m in re.finditer(r"\bmodule\s+(?:automatic\s+)?(\w+)", code):
            end = code.find("endmodule", m.end())
            words = set(re.findall(r"\b[A-Za-z_]\w*\b", code[m.end():end if end >= 0 else len(code)]))
            mods[m.group(1)] = (rel, raw, code, words)
    if not mods or (top and top not in mods):
        return None
    used = {n: {k for k in v[3] if k in mods and k != n} for n, v in mods.items()}

    def reach(n):
        seen, todo = {n}, [n]
        while todo:
            new = used[todo.pop()] - seen
            seen |= new
            todo += new
        return len(seen)

    roots = sorted(set(mods) - set().union(*used.values()) or set(mods), key=lambda n: (-reach(n), n))
    name = top or roots[0]
    rel, raw, code, _ = mods[name]
    return name, rel, header_params(raw, code, name), [r for r in roots if r != name]


def facts(root, top=None):
    root = Path(root)
    files = repo_files(root)
    live = [p for p in files if not re.search(r"(^|/)(archive|\.[^/]+)/", p)]
    software = [p for p in live if re.search(r"\.(py|rs|c|cc|cpp|h|hpp|js|ts|go|java|cs)$", p) and not NOT_RTL.search(p)]

    def base(p):
        return p.rsplit("/", 1)[-1]

    def pick(test):
        return [p for p in live if test(p)]

    rtl = rtl_top(root, live, top)
    evidence = re.compile(r"coverage|regress|test_?plan|dv_spec|verification_spec|test_?(report|summary|result)|bug_report", re.I)
    install = re.compile(r"(requirements.*\.txt|pyproject\.toml|setup\.py|package\.json|Cargo\.toml|CMakeLists\.txt|Makefile|Dockerfile|install.*)", re.I)
    submodules = [p for p in files if (root / p).is_dir()]
    soc = len(submodules) >= 3 or any(re.search(r"(^|[_/])soc[_/.]", p, re.I) and p.endswith(RTL_EXT) for p in live)
    return {
        "type_guess": "soc" if soc else "ip" if rtl and any(re.match(r"(rtl|hdl|src)/", p) and p.endswith(RTL_EXT) for p in live)
        else "tool" if software or not rtl else "ip",
        "directories": top_folders(root, files),
        "submodules": submodules,
        "rtl_top": rtl[0] if rtl else None,
        "rtl_top_file": rtl[1] if rtl else None,
        "parameters": [list(p) for p in rtl[2]] if rtl else [],
        "other_rtl_roots": rtl[3] if rtl else [],
        "documents": pick(lambda p: p.lower().endswith(DOC_EXT) and base(p).lower() != "readme.md"
                          and not re.search(r"(^|/)(rtl|syn|tb|node_modules)/", p)),
        "figures": pick(lambda p: p.lower().endswith(IMG_EXT) and re.search(r"block|arch|top|diagram|overview", base(p), re.I)),
        "logo": pick(lambda p: p.lower().endswith(IMG_EXT) and "logo" in base(p).lower()),
        "verification_evidence": pick(lambda p: evidence.search(p) and re.search(r"\.(md|csv|json|html|log|txt|rpt|xlsx)$", p, re.I)),
        "install_files": pick(lambda p: install.fullmatch(base(p)) and p.count("/") <= 2),
        "examples": sorted({"/".join(p.split("/")[:2]) for p in live if re.match(r"examples?/", p, re.I)}),
        "license": pick(lambda p: re.match(r"(licen[sc]e|copying)", p, re.I) and "/" not in p),
        "tags": (git(root, "tag", "--sort=-creatordate") or "").split()[:5],
        "last_commit": (git(root, "log", "-1", "--format=%h %cs %s", "--", ".") or "").strip(),
    }


# ------------------------------------------------------------------- Markdown helpers

def template(kind):
    return read(TEMPLATES / ("vlsit_readme_%s.md.tpl" % ("tool" if kind == "software" else kind)))


def mask_code(text):
    """Blank fenced blocks and inline code, so that commands are not read as headings or links."""
    text = re.sub(r"(?ms)^(```|~~~).*?^\1[ \t]*$", lambda m: re.sub(r"[^\n]", " ", m.group()), text)
    return re.sub(r"`[^`\n]*`", lambda m: " " * len(m.group()), text)


def headings(text, level):
    """[(title, start of the body, end of the body)]; a body ends at the next heading of this level or above."""
    masked = mask_code(text)
    out = []
    for m in re.finditer(r"(?m)^%s (.+?)[ \t]*$" % ("#" * level), masked):
        nxt = re.search(r"(?m)^#{1,%d} " % level, masked[m.end():])
        out.append((text[m.start(1):m.end(1)].strip(), m.end(), m.end() + nxt.start() if nxt else len(text)))
    return out


def slug(title):
    """Anchor that GitHub gives to a heading."""
    title = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", title).strip().lower()
    return re.sub(r"[^\w\- ]", "", title).replace(" ", "-")


def links(text):
    """[(line, kind, label, target)] of Markdown and HTML links and images."""
    masked = mask_code(text)
    out = []

    def line(pos):
        return masked.count("\n", 0, pos) + 1

    for m in re.finditer(r"(!?)\[((?:[^\[\]]|\[[^\[\]]*\])*)\]\(\s*<?([^)\s>]+)>?[^)]*\)", masked):
        out.append((line(m.start()), "image" if m.group(1) else "link", text[m.start(2):m.end(2)], m.group(3)))
        for n in re.finditer(r"!\[([^\]]*)\]\(([^)\s]+)\)", m.group(2)):
            out.append((line(m.start()), "image", n.group(1), n.group(2)))
    for m in re.finditer(r"<(img|a)\b([^>]*)>", masked, re.I):
        target = re.search(r"\b(?:src|href)\s*=\s*[\"']([^\"']+)", m.group(2))
        alt = re.search(r"\balt\s*=\s*[\"']([^\"']*)", m.group(2))
        if target:
            image = m.group(1).lower() == "img"
            out.append((line(m.start()), "image" if image else "link", alt.group(1) if alt else "" if image else "a", target.group(1)))
    return sorted(out)


def exact_path(root, rel):
    """True when rel exists below root with exactly this spelling: GitHub and Linux are case-sensitive."""
    here = Path(root).resolve()
    for part in [p for p in rel.split("/") if p not in ("", ".")]:
        if part == "..":
            here = here.parent
            continue
        if not here.is_dir() or part not in os.listdir(str(here)):
            return False
        here = here / part
    return True


def value(text):
    """Comparable form of a parameter default: 32'd8, 32'h8 and 8 are equal."""
    text = re.sub(r"[\s`_]", "", text).lower()
    m = re.fullmatch(r"\d*'s?([bodh])([0-9a-f]+)", text)
    if m:
        try:
            return str(int(m.group(2), {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(1)]))
        except ValueError:
            return text
    return str(int(text)) if text.isdigit() else text


def cells(line):
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def fences(text):
    return re.findall(r"(?ms)^```[^\n]*\n(.*?)^```", text)


def tree_paths(block):
    """Paths of a directory tree drawn with branch characters."""
    stack, out = [], []
    for line in block.splitlines():
        m = re.match(r"^([\s│|]*)[├└+`][─-]+\s*(\S+)", line)
        if m:
            del stack[len(m.group(1)) // 4:]
            stack.append(m.group(2).rstrip("/"))
            out.append("/".join(stack))
    return out


# ------------------------------------------------------------------- checks

def check_sections(text, kind, titles, body):
    err = []
    want = [h[0] for h in headings(template(kind), 2)]
    err += ["R-003 section missing: '%s'" % t for t in want if t not in titles]
    err += ["R-003 section not in the %s list: '%s'" % (kind, t) for t in titles if t not in want]
    if not err and titles != want:
        err.append("R-003 sections are repeated or not in the order of the template")
    err += ["R-003 section '%s' is empty; write its content or '%s'" % (t, NOT_AVAILABLE) for t in titles if not body[t].strip()]
    if len(headings(text, 1)) != 1:
        err.append("R-003 the README needs exactly one level-1 title")
    subs = headings(text, 3)
    err += ["R-008 subsection missing: '%s'" % h[0] for h in headings(template(kind), 3) if h[0] not in [s[0] for s in subs]]
    err += ["R-003 subsection '%s' is empty" % t for t, s, e in subs if not text[s:e].strip()]
    listed = re.findall(r"(?m)^\s*(?:[-*]|\d+\.)\s*\[(.+?)\]\(#([^)]*)\)", body.get(want[0], ""))
    expected = [(t, slug(t)) for t in titles if t != want[0]]
    if [(t.strip(), unquote(a)) for t, a in listed] != expected:
        err.append("R-004 the contents list does not match the section titles and anchors; expected: "
                   + " ".join("[%s](#%s)" % e for e in expected))
    for t in titles:
        en, vi = body[t].count("**EN:**"), body[t].count("**VI:**")
        if en != vi:
            err.append("R-010 section '%s' has %d EN and %d VI paragraphs" % (t, en, vi))
        if t.startswith("1. ") and not en:
            err.append("R-010 the overview needs an **EN:** and a **VI:** paragraph")
    return err


def check_lines(text):
    err, warn = [], []
    for i, line in enumerate(text.splitlines(), 1):
        if re.search(r"\{\{.*?\}\}|\bTODO\b|\bTBD\b", line):
            err.append("R-005 line %d: placeholder left: %s" % (i, line.strip()[:70]))
        if re.search(r"file://|\b[A-Za-z]:[\\/]+Users\b|/(?:home|Users)/\w+", line):
            err.append("R-009 line %d: path of a personal computer: %s" % (i, line.strip()[:70]))
        if re.search(r"[\w.+-]+@[\w-]+\.\w{2,}", line) and "git@" not in line:
            warn.append("R-009 line %d: e-mail address; keep it only when its owner asked for it" % i)
    return err, warn


def check_links(text, root, files):
    err, warn, web = [], [], 0
    anchors = {slug(h[0]) for n in range(1, 7) for h in headings(text, n)}
    for line, what, label, target in links(text):
        if "{{" in target:
            continue
        if what == "image" and not label.strip():
            err.append("R-007 line %d: image without alternative text: %s" % (line, target))
        if re.match(r"[a-z][a-z0-9+.-]*:", target, re.I):
            web += 1
            continue
        if target.startswith("#"):
            if unquote(target[1:]) not in anchors:
                err.append("R-007 line %d: no heading for the anchor %s" % (line, target))
            continue
        rel = unquote(target.split("#")[0].split("?")[0])
        if rel.startswith("/") or "\\" in rel:
            err.append("R-007 line %d: write the path relative to the README with '/': %s" % (line, target))
        elif not exact_path(root, rel):
            err.append("R-007 line %d: %s not found (exact spelling): %s" % (line, what, target))
        else:
            clean = os.path.normpath(rel).replace("\\", "/")
            inside = clean != "." and not clean.startswith("..")
            if inside and not any(p == clean or p.startswith(clean + "/") or clean.startswith(p + "/") for p in files):
                warn.append("R-007 line %d: %s is ignored by git, so the link fails after a push" % (line, target))
    return err, warn, web


def check_results(text):
    """Pass counts and coverage percentages stand in a line with a link to their report."""
    err = []
    for t, s, e in headings(text, 3):
        for line in text[s:e].splitlines():
            if "Coverage" in t:
                number = re.search(r"\d\s*%", line)
            elif "Test suite" in t:
                number = line.startswith("|") and re.search(r"\|\s*\d+\s*\|", line)
            else:
                number = None
            if number and "](" not in line:
                err.append("R-008 result without a link to its report: %s" % line.strip()[:90])
    return err


def check_params(section, root, files, top):
    rtl = rtl_top(root, [p for p in files if not re.search(r"(^|/)archive/", p)], top)
    if rtl is None:
        if top:
            return ["R-006 module %s is not in the RTL" % top], []
        return [], ["R-006 no RTL module found below %s; the parameters were not compared" % root]
    err, warn = [], []
    rows = [cells(l) for l in section.splitlines() if l.strip().startswith("|")]
    col = next((i for i, c in enumerate(rows[0]) if c.lower().startswith("default")), None) if rows else None
    listed = {r[0].strip("` "): r for r in rows[2:] if r}
    real = {n: d for n, d, _ in rtl[2]}
    err += ["R-006 parameter %s of %s is not listed" % (n, rtl[0]) for n in sorted(set(real) - set(listed))]
    err += ["R-006 %s is not a parameter of %s" % (n, rtl[0]) for n in sorted(set(listed) - set(real))]
    for n in sorted(set(listed) & set(real)):
        shown = listed[n][col] if col is not None and col < len(listed[n]) else ""
        if value(shown) != value(real[n]):
            err.append("R-006 default of %s is '%s' in the README and '%s' in %s" % (n, shown.strip("` "), real[n], rtl[1]))
    if not top and rtl[3]:
        warn.append("R-006 top taken as %s; other RTL roots: %s. Pass --top to name it" % (rtl[0], ", ".join(rtl[3][:6])))
    return err, warn


def check_tree(title, section, root, files):
    paths = [p for b in fences(section) for p in tree_paths(b)]
    if not paths:
        return ["R-006 no directory tree in '%s'" % title]
    err = ["R-006 the tree names %s, which does not exist" % p for p in paths if p != "README.md" and "{{" not in p and not exact_path(root, p)]
    return err + ["R-006 folder %s/ is missing in the tree" % d for d in top_folders(root, files) if d not in paths]


def check_text(text, kind, root, top=None):
    """(errors, warnings, number of web links) of a README text."""
    files = repo_files(root)
    sections = headings(text, 2)
    titles = [h[0] for h in sections]
    body = {t: text[s:e] for t, s, e in sections}

    def find(word):
        return next((t for t in titles if word in t), None)

    err = check_sections(text, kind, titles, body)
    warn = []
    e, w = check_lines(text)
    err, warn = err + e, warn + w
    e, w, web = check_links(text, root, files)
    err, warn = err + e, warn + w
    err += check_results(text)
    if find("Parameters"):
        e, w = check_params(body[find("Parameters")], root, files, top)
        err, warn = err + e, warn + w
    tree = find("Directory structure") or find("Tool structure")
    if tree:
        err += check_tree(tree, body[tree], root, files)
    fig = find("Block diagram")
    if fig and NOT_AVAILABLE not in body[fig] and not any(x[1] == "image" for x in links(body[fig])):
        err.append("R-003 the block diagram section has no figure; add it or write '%s'" % NOT_AVAILABLE)
    if kind in ("tool", "software"):
        head = text[:mask_code(text).find("\n## ")]
        if "Logo: Not available" not in head and not any(x[1] == "image" and "logo" in (x[2] + x[3]).lower() for x in links(head)):
            err.append("R-003 no logo above the contents; add it or write 'Logo: %s'" % NOT_AVAILABLE)
        tags = (git(root, "tag", "--sort=-creatordate") or "").split()
        ver = find("Version and documents")
        if tags and ver and tags[0].lstrip("v") not in body[ver]:
            warn.append("R-006 the latest version tag %s is not named in '%s'" % (tags[0], ver))
    return err, warn, web


def dropped(old, new):
    """Headings, link targets and code blocks of the old README that the new one does not hold."""
    def norm(t):
        return re.sub(r"[\W_]+", " ", t).strip().lower()

    have = norm(new)
    out = ["heading: %s" % h[0] for n in range(2, 5) for h in headings(old, n) if norm(h[0]) not in have]
    kept = {x[3] for x in links(new)}
    out += ["%s: %s" % x for x in sorted({(k, t) for _, k, _, t in links(old) if t not in kept and not t.startswith("#")})]
    for b in fences(old):
        if b.strip() and not tree_paths(b) and norm(b) not in have:
            out.append("code block: %s" % b.strip().splitlines()[0][:80])
    return out


# ------------------------------------------------------------------- actions

def action_scan(a):
    f = facts(a.root, a.top)
    if a.json:
        print(json.dumps(f, ensure_ascii=False, indent=1))
        return 0
    for key, val in f.items():
        if not isinstance(val, list):
            print("%s: %s" % (key, val or "none"))
            continue
        print("%s (%d):" % (key, len(val)))
        for v in val[:LIMIT]:
            print("  " + (" | ".join(v) if isinstance(v, list) else v))
        if len(val) > LIMIT:
            print("  ... %d more (--json lists all)" % (len(val) - LIMIT))
    return 0


def action_new(a):
    out = Path(a.out)
    if out.exists() and not a.force:
        print("ERROR: %s already exists; write the draft to another file, or pass --force" % out)
        return 1
    f = facts(a.root, a.top)
    text = template(a.type).replace("{{name}}", a.name)
    titles = [h[0] for h in headings(text, 2)[1:]]
    params = NOT_AVAILABLE
    if f["parameters"]:
        rows = ["Top module / Module top: `%s`" % f["rtl_top"], "",
                "| Parameter / Tham số | Default / Mặc định | Valid values / Giá trị hợp lệ | Description / Mô tả |", "|---|---|---|---|"]
        for n, d, c in f["parameters"]:
            # The RTL coding rules put description, values and unit in three comment lines above the parameter.
            m = re.match(r"Parameter description:\s*(.*?)\s*Parameter values:\s*(.*?)\s*(?:Parameter unit:\s*(.*))?$", c, re.I)
            text_, valid = (m.group(1), m.group(2)) if m else (c, "")
            unit = (m.group(3) or "").strip(" .") if m else ""
            valid = re.sub(r";?\s*default is [^;.]*\.?$", "", valid).strip(" .;") + (" (%s)" % unit if unit and unit.lower() != "none" else "")
            row = [x.replace("|", "\\|") for x in (n, d, valid or "{{valid values}}", text_ or "{{description}}")]
            rows.append("| `%s` | `%s` | %s | %s |" % tuple(row))
        params = "\n".join(rows)
    elif f["rtl_top"]:
        params = "None / Không có: `%s` has no configurable parameter / không có tham số cấu hình." % f["rtl_top"]
    width = max([len(d) for d in f["directories"]] + [8]) + 3
    tree = ["├── %s# %s" % ((d + "/").ljust(width), " / ".join(DIRS.get(d.lower(), ("{{content}}", "{{nội dung}}")))) for d in f["directories"]]
    tree.append("└── README.md")
    docs = ["| Document / Tài liệu | Content / Nội dung |", "|---|---|"]
    docs += ["| [%s](%s) | {{content}} |" % (p.rsplit("/", 1)[-1], p.replace(" ", "%20")) for p in f["documents"][:LIMIT]]
    fill = {
        "contents": "\n".join("- [%s](#%s)" % (t, slug(t)) for t in titles),
        "parameters": params,
        "directory": "```text\n%s/\n%s\n```" % (Path(a.root).resolve().name, "\n".join(tree)),
        "documents": "\n".join(docs) if f["documents"] else NOT_AVAILABLE,
    }
    for key, val in fill.items():
        text = text.replace("{{%s}}" % key, val)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print("OK: wrote %s (%d sections, %d parameters, %d placeholders to fill)" % (out, len(titles), len(f["parameters"]), text.count("{{")))
    if len(f["documents"]) > LIMIT:
        print("NOTE: %d of %d documents listed; choose the ones a reader needs" % (LIMIT, len(f["documents"])))
    return 0


def action_check(a):
    path = Path(a.file)
    text = read(path)
    err, warn, web = check_text(text, a.type, Path(a.root) if a.root else path.resolve().parent, a.top)
    if a.old:
        gone = dropped(read(a.old), text)
        print("not carried over from %s: %d item(s) (rule R-011)" % (a.old, len(gone)))
        for g in gone:
            print("  " + g)
    for w in warn:
        print("WARN: " + w)
    for e in err:
        print("ERROR: " + e)
    print("web links not opened: %d" % web)
    print("RESULT: %s (%d error(s), %d warning(s))" % ("FAIL" if err else "PASS", len(err), len(warn)))
    return 1 if err else 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="vlsit_readme_update.py", description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="action", required=True)
    s = sub.add_parser("scan", help="list the facts a README needs (read-only)")
    s.add_argument("root")
    s.add_argument("--json", action="store_true")
    n = sub.add_parser("new", help="write a README skeleton filled from the repository")
    n.add_argument("--name", required=True)
    n.add_argument("--root", required=True)
    n.add_argument("--out", required=True)
    n.add_argument("--force", action="store_true", help="overwrite an existing output file")
    c = sub.add_parser("check", help="check a README")
    c.add_argument("file")
    c.add_argument("--root", help="folder the README will stand in (default: the folder of FILE)")
    c.add_argument("--old", help="previous README: list what the new one does not carry over")
    for q in (n, c):
        q.add_argument("--type", choices=("ip", "soc", "tool", "software"), required=True)
    for q in (s, n, c):
        q.add_argument("--top", help="top module of the RTL")
    a = p.parse_args(argv)
    for given in (getattr(a, "file", None), getattr(a, "old", None)):
        if given and not Path(given).is_file():
            print("ERROR: file not found: %s" % given)
            return 2
    if getattr(a, "root", None) and not Path(a.root).is_dir():
        print("ERROR: folder not found: %s" % a.root)
        return 2
    return {"scan": action_scan, "new": action_new, "check": action_check}[a.action](a)


if __name__ == "__main__":
    sys.exit(main())
