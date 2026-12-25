#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_safety_link.py
# Function : Find the functional safety skill, or the bundled copy of its method, and link its result into the HDS
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Connect the hardware design specification (HDS) with the functional safety analysis.

Actions:
  find [--project DIR]     print which safety analysis to use: the skill vlsit-functional-safety-analysis when it is
                           installed, otherwise the bundled copy in reference/safety_fallback
  link HDS MODEL           insert or update the subsection "Functional safety analysis" of section 18 from the
                           safety model and its generated files, and print the requirement rows that are missing
  check HDS                check that link: exit 1 when the HDS asks for an ASIL and the analysis is missing, stale,
                           inconsistent or not traced (vlsit_spec_tool.py check runs the same test)
  sync [--check]           for maintainers: refresh the bundled copy from the installed skill, or only compare

Exit codes: 0 success, 1 findings or error.

Standard library only; all text is UTF-8. link changes only the marked block of the HDS.

Examples:
  vlsit_safety_link.py find
  vlsit_safety_link.py link VLSIT_X_HDS/VLSIT_X_HDS.md VLSIT_X_HDS/safety/safety.json
"""
import argparse
import hashlib
import importlib.util
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = "vlsit-functional-safety-analysis"
BUNDLE = ROOT / "reference" / "safety_fallback"
WORKFLOW = "vlsit_safety_workflow.md"
MAIN = "vlsit_functional_safety_analysis.py"
START = re.compile(r"<!-- VLSIT_SAFETY_START model=(\S+) sha256=(\w+) -->")
END = "<!-- VLSIT_SAFETY_END -->"
ASIL = re.compile(r"\bASIL[ -]?([A-D])\b")
REQ = re.compile(r"\bREQ-[A-Z]+-\d{3}\b")
HSR = re.compile(r"\bHSR-\w+\b")
OUTPUTS = (("Safety specification", "*_safety_spec.md"), ("FMEDA workbook", "*_fmeda.xlsx"),
           ("Protection diagrams", "*_safety.drawio"))


class LinkError(Exception):
    pass


# ------------------------------------------------------------------ which analysis
def installed(project=None):
    """Folder of the installed safety skill, or None."""
    here = Path(project or ".").resolve()
    roots = [ROOT.parent] + [p / a / "skills" for p in [here] + list(here.parents) + [Path.home()]
                             for a in (".claude", ".agents", ".dsh")]
    for r in roots:
        d = r / SKILL
        if (d / "SKILL.md").is_file() and (d / "scripts" / MAIN).is_file():
            return d
    return None


def analysis(project=None):
    d = installed(project)
    return (d, d / "SKILL.md", "skill") if d else (BUNDLE, BUNDLE / WORKFLOW, "bundled copy")


def model_module(folder):
    path = Path(folder) / "scripts" / "vlsit_fusa_model.py"
    spec = importlib.util.spec_from_file_location("vlsit_fusa_model_linked", str(path))
    mod = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = old
    return mod


def bundle_files(source):
    """{relative name: bytes} of the bundled copy. The workflow must not be named SKILL.md: it would be a second skill."""
    out = {}
    for p in sorted(source.rglob("*")):
        rel = p.relative_to(source).as_posix()
        if p.is_file() and "__pycache__" not in rel and not rel.startswith("tests/") and rel != "README.md":
            data = p.read_bytes().replace(b"\r\n", b"\n")
            if rel == "SKILL.md":
                text = re.sub(r"\A---\n.*?\n---\n+", "", data.decode("utf-8"), flags=re.S)
                text = "\n".join(x for x in text.split("\n") if "`tests/" not in x)
                rel, data = WORKFLOW, text.encode("utf-8")
            else:
                data = data.replace(b"SKILL.md", WORKFLOW.encode())
            out[rel] = data
    return out


def sync(check, project=None):
    source = installed(project)
    if not source:
        raise LinkError("the skill %s is not installed; nothing to compare" % SKILL)
    want = bundle_files(source)
    have = {p.relative_to(BUNDLE).as_posix(): p for p in BUNDLE.rglob("*") if p.is_file() and "__pycache__" not in str(p)}
    diff = sorted(k for k in want if k not in have or have[k].read_bytes().replace(b"\r\n", b"\n") != want[k])
    extra = sorted(set(have) - set(want))
    if not check:
        for k in diff:
            (BUNDLE / k).parent.mkdir(parents=True, exist_ok=True)
            (BUNDLE / k).write_bytes(want[k])
            print("COPIED: " + k)
        diff = []
    for k in diff:
        print("DIFFERS: " + k)
    for k in extra:
        print("EXTRA: %s (remove it by hand)" % k)
    print("SYNC: %s" % ("FAIL" if diff or extra else "PASS"))
    return 1 if diff or extra else 0


# ------------------------------------------------------------------ the HDS
def section(text, number):
    """(start, end) character positions of '## <number>.' outside code blocks, or None."""
    pos, start, code = 0, None, False
    for line in text.splitlines(True):
        if line.startswith(("```", "~~~")):
            code = not code
        k = None if code else re.match(r"## (\d+)\. ", line)
        if k and start is not None:
            return start, pos
        if k and int(k.group(1)) == number:
            start = pos
        pos += len(line)
    return (start, pos) if start is not None else None


def body(text, number):
    s = section(text, number)
    return text[s[0]:s[1]] if s else ""


def block_of(text):
    s = START.search(text)
    if not s:
        return None
    e = text.find(END, s.end())
    if e < 0:
        raise LinkError("the safety block has no end marker")
    return s.start(), e + len(END), s


def target_asil(text):
    """ASIL that section 18 of the HDS asks for, outside the generated block, or None."""
    b = block_of(text)
    if b:
        text = text[:b[0]] + text[b[1]:]
    for line in body(text, 18).splitlines():
        k = ASIL.search(line)
        if k and "Not required" not in line:
            return k.group(1)
    return None


def traced(text):
    """{HSR ID: [REQ IDs]} from the rows of section 3."""
    out = {}
    for line in body(text, 3).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and REQ.fullmatch(cells[0]):
            for h in set(HSR.findall(line)):
                out.setdefault(h, []).append(cells[0])
    return out


def clean(v):
    return re.sub(r"\s*\n\s*", " ", str(v)).replace("|", "\\|").replace("<", "&lt;")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(clean(c) for c in r) + " |" for r in rows]) + "\n"


def pct(x):
    return "%.2f %%" % (100 * x)


def outputs(model_path):
    out = []
    for name, pattern in OUTPUTS:
        hit = sorted(model_path.parent.glob(pattern))
        if len(hit) != 1:
            raise LinkError("expected one %s beside %s, found %d; run the action all of %s first" % (
                pattern, model_path.name, len(hit), MAIN))
        if hit[0].stat().st_mtime < model_path.stat().st_mtime:
            raise LinkError("%s is older than %s; generate the outputs again" % (hit[0].name, model_path.name))
        out.append((name, hit[0]))
    return out


def link(hds, model_path, project=None):
    hds, model_path = Path(hds), Path(model_path)
    text = hds.read_text(encoding="utf-8")
    where = section(text, 18)
    if not where:
        raise LinkError("the HDS has no section 18")
    folder, _, kind = analysis(project)
    m = model_module(folder)
    try:
        model = m.load(model_path)
    except m.ModelError as exc:
        raise LinkError(str(exc))
    err, _ = m.check(model)
    if err:
        raise LinkError("the safety model has %d error(s), first: %s" % (len(err), err[0]))
    want = target_asil(text)
    if want != model["meta"]["asil"]:
        raise LinkError("section 18 of the HDS asks for ASIL %s, the safety model for ASIL %s" % (want, model["meta"]["asil"]))
    files = [("Safety model", model_path)] + outputs(model_path)

    def rel(p):
        return Path(os.path.relpath(p.resolve(), hds.resolve().parent)).as_posix()
    cfg = m.selected(model)
    level = m.evidence_level(model)
    active = set(cfg["mechanisms"])
    hsrs = [r for r in model["requirements"] if r["level"] == "HSR" and (
        not r.get("mechanisms") or active & set(r["mechanisms"]))]
    req = traced(text)
    old = block_of(text)
    if old:
        number = re.search(r"### 18\.(\d+) ", text[old[0]:old[1]])
        number = int(number.group(1)) if number else 1
    else:
        number = 1 + max([int(x) for x in re.findall(r"^### 18\.(\d+)", body(text, 18), re.M)] or [0])
    o = ["<!-- VLSIT_SAFETY_START model=%s sha256=%s -->" % (rel(model_path), hashlib.sha256(model_path.read_bytes()).hexdigest()),
         "### 18.%d Functional safety analysis\n" % number,
         "Generated by `vlsit_safety_link.py` from the safety model; change the model, not this subsection. Target **ASIL %s**, "
         "selected configuration **%s %s**, evidence level **%s**.\n" % (model["meta"]["asil"], cfg["id"], clean(cfg["name"]), level)]
    if level == "ESTIMATE":
        o.append("The values are estimates from assumed sizes, failure rates or coverages. They support the choice of the "
                 "architecture and are not evidence for a sign-off.\n")
    results = [(c, m.compute_config(model, c)) for c in model["configs"]]
    o.append(table(["Configuration", "SPFM permanent", "SPFM transient", "LFM", "PMHF (FIT)", "Area", "Result", "Failed gates"], [
        [c["id"] + " " + c["name"] + (" (selected)" if c is cfg or c["id"] == cfg["id"] else ""), pct(r["spfm_p"]),
         pct(r["spfm_t"]), pct(r["lfm"]), "%.4f" % r["pmhf"], pct(r["area"]),
         ("PASS" if r["pass"] else "FAIL") + (" (estimate)" if level == "ESTIMATE" else ""),
         ", ".join(k for k, ok in r["gates"].items() if not ok) or "none"] for c, r in results]))
    o.append("SPFM is the single-point fault metric, LFM the latent fault metric, PMHF the probabilistic metric for random "
             "hardware failures.\n")
    o.append(table(["Safety goal", "Text", "Safe state", "FTTI (ms)"], [
        [g["id"], g["text"], g["safe_state"], g["ftti_ms"]] for g in model["safety_goals"]]))
    blocks = {b["id"]: b["name"] for b in model["blocks"]}

    def by_software(s):
        x = s.get("injection", {})
        if s.get("location") == "integration":
            return "by the integrator (%s)" % s["aou"]
        return "%s (%s)" % (x["control"], x["status"]) if x.get("control") else x.get("status", "-").replace("_", " ")
    rows = []
    for s in model["mechanisms"]:
        if s["id"] not in active:
            continue
        guards = sorted({blocks[f["block"]] for f in model["fmeda"] if any(x.get("sm") == s["id"] for x in f.get("sm_rf", []))})
        mine = [r["id"] for r in hsrs if s["id"] in r.get("mechanisms", [])]
        rows.append([s["id"], s["name"], ", ".join(guards) or "latent faults only",
                     ", ".join(b["name"] for b in model["blocks"] if b.get("sm") == s["id"]) or "no block of its own", s["alarm"],
                     by_software(s), ", ".join(mine) or "-", ", ".join(sorted({q for h in mine for q in req.get(h, [])})) or (
                         "assumption of use " + s["aou"] if s.get("location") == "integration" else "not traced")])
    o.append(table(["Mechanism", "Name", "Protects", "Hardware", "Alarm", "Error injection by software", "Hardware safety requirement",
                    "HDS requirement"], rows))
    ext = [s for s in model["mechanisms"] if s["id"] in active and s.get("location") == "integration"]
    if ext:
        own = m.compute_config(model, m.element_only(model, cfg))
        o.append("**Implemented at integration, outside this IP, and credited in the result above:** %s. The credit is valid only when "
                 "the integrator fulfils the named assumption of use. Without it the IP alone has the result %s, score %.1f.\n" % (
                     ", ".join("%s %s (%s)" % (s["id"], clean(s["name"]), s["aou"]) for s in ext),
                     "PASS" if own["pass"] else "FAIL", own["score"]))
    if hsrs:
        o.append(table(["Hardware safety requirement", "Text", "HDS requirement"], [
            [r["id"], r["text"], ", ".join(req.get(r["id"], [])) or "not traced"] for r in hsrs]))
    if model["assumptions"]:
        o.append("Assumptions of use for the integrator:\n")
        o.append(table(["ID", "Assumption"], [[a["id"], a["text"]] for a in model["assumptions"]]))
    recs = [r for r in model.get("recommendations", []) if r.get("status", "proposed") in ("proposed", "accepted")]
    if recs:
        o.append("Open recommendations:\n")
        o.append(table(["ID", "Priority", "Finding", "Change", "Status"], [
            [r["id"], r["priority"], r["finding"], r["change"], r.get("status", "proposed")] for r in recs]))
    o.append("Details: " + ", ".join("[%s](%s)" % (n, rel(p)) for n, p in files) + ".\n" + END)
    new = "\n".join(o)
    if old:
        text = text[:old[0]] + new + text[old[1]:]
    else:
        text = text[:where[1]].rstrip("\n") + "\n\n" + new + "\n\n" + text[where[1]:]
    hds.write_text(text, encoding="utf-8")
    print("LINKED: section 18.%d of %s from %s (%s)" % (number, hds, model_path, kind))
    missing = [r for r in hsrs if r["id"] not in req]
    if missing:
        n = max([int(x) for x in re.findall(r"\bREQ-SAFE-(\d{3})\b", text)] or [0])
        print("ADD to section 3 (complete them), then run link again:")
        for k, r in enumerate(missing, n + 1):
            print("| REQ-SAFE-%03d | %s | %s, section 18.%d | %s | %s |" % (
                k, clean(r["text"]), r["id"], number, cfg["id"], clean(r.get("verification", "fault injection"))))
        print("ADD to section 19: one row for each new requirement, with its test or property")
    return 0


def findings(text, base=None):
    """Errors in the link between the HDS and its safety analysis."""
    err = []
    try:
        b = block_of(text)
    except LinkError as exc:
        return ["section 18: %s" % exc]
    want = target_asil(text)
    if not b:
        if want:
            err.append("section 18 asks for ASIL %s but has no functional safety analysis; run vlsit_safety_link.py link "
                       "(R-087)" % want)
        return err
    block = text[b[0]:b[1]]
    s18 = section(text, 18)
    if not s18 or not s18[0] <= b[0] < s18[1]:
        err.append("the safety block is outside section 18")
    have = ASIL.search(block)
    if not want:
        err.append("section 18 has a safety analysis but its topic row does not state the ASIL")
    elif not have or have.group(1) != want:
        err.append("section 18 asks for ASIL %s, its safety analysis is for ASIL %s" % (want, have.group(1) if have else "?"))
    if base is not None:
        model = Path(base) / b[2].group(1)
        if not model.is_file():
            err.append("section 18: safety model not found: %s" % b[2].group(1))
        elif hashlib.sha256(model.read_bytes()).hexdigest() != b[2].group(2):
            err.append("section 18: the safety model changed after the link; generate its outputs and run vlsit_safety_link.py "
                       "link again")
        for name, target in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", block.rsplit("Details: ", 1)[-1]):
            if not (Path(base) / target).is_file():
                err.append("section 18: linked file not found: %s (%s)" % (target, name))
    req = traced(text)
    for h in sorted(set(HSR.findall(block)) - set(req)):
        err.append("%s of the safety analysis has no requirement in section 3 (R-088)" % h)
    picked = next((x for x in block.splitlines() if x.startswith("|") and "(selected)" in x), "")
    if "| FAIL" in picked and not re.search(r"safety|ASIL|SPFM|LFM|PMHF", body(text, 20), re.I):
        err.append("the selected safety configuration fails its target but section 20 has no open item for it (R-088)")
    return err


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    for name, text in (("find", "which safety analysis to use"), ("link", "write the subsection of section 18"),
                       ("check", "check the link"), ("sync", "refresh the bundled copy")):
        p = sub.add_parser(name, help=text)
        p.add_argument("--project", help="folder from which the skill is searched upwards (default: current folder)")
        if name in ("link", "check"):
            p.add_argument("hds")
        if name == "link":
            p.add_argument("model")
        if name == "sync":
            p.add_argument("--check", action="store_true", help="compare only")
    a = ap.parse_args()
    try:
        if a.action == "find":
            folder, workflow, kind = analysis(a.project)
            print("SAFETY: %s" % kind)
            print("workflow: %s" % workflow)
            print("scripts: %s" % (folder / "scripts"))
            return 0
        if a.action == "sync":
            return sync(a.check, a.project)
        if a.action == "link":
            return link(a.hds, a.model, a.project)
        err = findings(Path(a.hds).read_text(encoding="utf-8"), Path(a.hds).resolve().parent)
        for e in err:
            print("ERROR: " + e)
        print("SAFETY LINK: %s (%d errors)" % ("FAIL" if err else "PASS", len(err)))
        return 1 if err else 0
    except (LinkError, OSError, ValueError, KeyError) as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
