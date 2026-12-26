#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_model_check.py
# Function : check the independent model of every DUT link, the official model of every external device, and model/RTL differences
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check `model_register.json` against rules R-320 to R-325.

Usage  : vlsit_model_check.py check <model_register.json> [--root DIR] [--sign-off]
         vlsit_model_check.py review <model_register.json>
Actions: check   models, links, external devices and differences; --sign-off also fails on an open difference,
                 a missing device list, a device that was not searched and a device model file that is not present
         review  print the undecided differences as a Markdown decision list for the engineer
Paths in the register are relative to --root (default: current folder); ${NAME} is replaced from the environment.
Independence is checked by file, content, instance, package and include names. A model that
copies the algorithm of the RTL by hand passes this check; the review of R-263 must find it.
Exit   : 0 pass, 1 findings, 2 bad input.
Standard library only; all text is UTF-8.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

PEERS = ("model", "bfm", "vip", "device_model", "rtl", "none")
SPEC_STATES = ("clear", "ambiguous", "silent", "conflicting")
VERDICTS = ("rtl_wrong", "model_wrong", "undecided")
CHOICES = ("pending", "fix_rtl", "fix_model", "clarify_spec")
HDL = (".v", ".sv", ".vh", ".svh", ".vhd", ".vhdl")
SV_LIKE = (".v", ".sv", ".vh", ".svh")
OUTCOMES = ("official", "third_party", "not_usable", "none_found", "not_searched")
SOURCES = ("project", "manufacturer", "standards_body", "tool_vendor", "open_source")
REDISTRIBUTION = ("allowed", "not_allowed", "unknown")
FACTS = ("test", "seed", "first_difference", "rtl_behaviour", "model_behaviour", "spec_reference", "analysis")


def blank(value):
    text = str(value if value is not None else "").strip()
    return not text or text.startswith("<") or text.lower() in ("-", "none", "n/a", "todo", "tbd")


def strip_comments(text):
    return re.sub(r"//[^\n]*|/\*.*?\*/", " ", text, flags=re.S)


def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")


def rtl_files(root, entries, err):
    """RTL source files named by files, folders or filelists."""
    out = []
    for entry in entries:
        path = root / entry
        if path.is_dir():
            out += [p for p in sorted(path.rglob("*")) if p.suffix.lower() in HDL]
        elif path.is_file() and path.suffix.lower() in (".f", ".flist"):
            for line in strip_comments(read(path)).splitlines():
                name = line.strip()
                if not name or name[0] in "+-#":
                    continue
                hit = next((p for p in (path.parent / name, root / name) if p.is_file()), None)
                if hit:
                    out.append(hit)
                else:
                    err.append("R-321 filelist %s: file not found: %s" % (entry, name))
        elif path.is_file():
            out.append(path)
        else:
            err.append("R-321 rtl entry not found: %s" % entry)
    return sorted({p.resolve() for p in out})


def rtl_names(files):
    modules, packages = set(), set()
    for path in files:
        if path.suffix.lower() in SV_LIKE:
            text = strip_comments(read(path))
            modules |= set(re.findall(r"^\s*module\s+(?:automatic\s+|static\s+)?(\w+)", text, re.M))
            packages |= set(re.findall(r"^\s*package\s+(?:automatic\s+|static\s+)?(\w+)", text, re.M))
    return modules, packages


def dependencies(path, modules, packages, headers):
    """Names of the RTL that a model source uses."""
    text = strip_comments(read(path))
    used = []
    if path.suffix.lower() in SV_LIKE:
        for m in re.finditer(r"^\s*(\w+)\s*(?:#\s*\(|\w+\s*(?:\[[^\]]*\]\s*)?\()", text, re.M):
            if m.group(1) in modules:
                used.append("instance of RTL module " + m.group(1))
        used += ["RTL package " + p for p in packages if re.search(r"\b%s\s*::" % re.escape(p), text)]
    for name in re.findall(r"[`#]include\s+[\"<]([^\">]+)", text):
        if Path(name).name in headers:
            used.append("RTL header " + name)
    return sorted(set(used))


def check_models(reg, root, err):
    if not reg.get("rtl"):
        err.append("R-321 rtl is empty; name the RTL folders, files or filelists so that independence can be checked")
    files = rtl_files(root, reg.get("rtl", []), err)
    modules, packages = rtl_names(files)
    hashes = {hashlib.sha256(p.read_bytes()).hexdigest(): p.name for p in files}
    headers = {p.name for p in files}
    models = {}
    for x in reg.get("models", []):
        i = x.get("id", "?")
        if i in models:
            err.append("R-320 duplicate model id %s" % i)
        models[i] = x
        if x.get("origin") != "self-written":
            err.append("R-320 %s.origin must be self-written; a purchased VIP or another design does not replace the model" % i)
        for key in ("name", "language", "qualification"):
            if blank(x.get(key)):
                err.append("R-320 %s.%s is empty" % (i, key))
        for key in ("derived_from", "requirements", "sources"):
            if not x.get(key) or any(blank(v) for v in x[key]):
                err.append("R-320 %s.%s is empty" % (i, key))
        for name in x.get("sources", []):
            path = root / name
            if not path.is_file():
                err.append("R-321 %s: source not found: %s" % (i, name))
                continue
            if path.resolve() in files:
                err.append("R-321 %s: %s belongs to the RTL" % (i, name))
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest in hashes:
                err.append("R-321 %s: %s is a copy of the RTL file %s" % (i, name, hashes[digest]))
            for used in dependencies(path, modules, packages, headers):
                err.append("R-321 %s: %s uses the design: %s" % (i, name, used))
    if not models:
        err.append("R-320 the environment has no self-written verification model")
    return models


def check_links(reg, models, err):
    links = reg.get("links", [])
    if not links:
        err.append("R-320 links is empty; list every interface and end-to-end function of the DUT")
    seen = set()
    for x in links:
        i = x.get("id", "?")
        if x.get("peer_kind") not in PEERS:
            err.append("R-320 %s.peer_kind must be one of %s" % (i, "/".join(PEERS)))
        for key in ("function", "dut", "peer", "compared", "sampled_at"):
            if blank(x.get(key)) and not (key == "peer" and x.get("peer_kind") == "none"):
                err.append("R-320 %s.%s is empty" % (i, key))
        named = x.get("models", [])
        if not named:
            err.append("R-320 %s: %s" % (i, "two designs only talk to each other; add an independent model that judges the link"
                                         if x.get("peer_kind") == "rtl" else "no independent model judges this link"))
        for name in named:
            seen.add(name)
            if name not in models:
                err.append("R-320 %s names unknown model %s" % (i, name))
    for i in models:
        if i not in seen and links:
            err.append("R-320 %s judges no link" % i)


def check_device_model(i, dev, links, models, root, sign_off, err, warn):
    mod = dev.get("model") or {}
    for key in ("source", "version", "license", "approved_by", "approved_on"):
        if blank(mod.get(key)):
            err.append("R-325 %s.model.%s is empty" % (i, key))
    if mod.get("redistribution") not in REDISTRIBUTION:
        err.append("R-325 %s.model.redistribution must be one of %s" % (i, "/".join(REDISTRIBUTION)))
    if str(mod.get("modified", "")).strip().lower() != "no":
        err.append("R-324 %s: the device model must stay unmodified; put changes in a wrapper" % i)
    if blank(mod.get("configuration")):
        err.append("R-324 %s.model.configuration is empty" % i)
    timing = str(mod.get("timing_checks", "")).strip()
    if not re.match(r"on\b|off\s*:\s*\S", timing, re.I):
        err.append('R-324 %s.model.timing_checks must be "on" or "off: reason"' % i)
    used = [n for n in dev.get("links", []) if links.get(n, {}).get("peer_kind") == "device_model"]
    if not used:
        err.append("R-324 %s: no link uses the device model as its peer (peer_kind device_model)" % i)
    own = {(root / os.path.expandvars(n)).resolve() for x in models.values() for n in x.get("sources", [])}
    if not mod.get("files"):
        err.append("R-324 %s.model.files is empty" % i)
    for item in mod.get("files", []):
        name, want = str(item.get("path", "")), str(item.get("sha256", "")).strip().lower()
        if blank(name) or not re.fullmatch(r"[0-9a-f]{64}", want):
            err.append("R-324 %s.model.files needs path and sha256 of the received file" % i)
            continue
        path = root / os.path.expandvars(name)
        if path.resolve() in own:
            err.append("R-320 %s: %s is also listed as a self-written model; the judging model is a separate one" % (i, name))
        if not path.is_file():
            (err if sign_off else warn).append("R-324 %s: device model file not present: %s" % (i, name))
        elif hashlib.sha256(path.read_bytes()).hexdigest() != want:
            err.append("R-324 %s: %s differs from the received file (sha256)" % (i, name))


def check_devices(reg, models, root, sign_off, err, warn):
    late = err if sign_off else warn
    devices = reg.get("devices") or []
    links = {x.get("id"): x for x in reg.get("links", [])}
    if not devices:
        if blank(reg.get("no_external_device")):
            late.append("R-323 list the external devices of the DUT in devices, or give the reason in no_external_device")
    elif not blank(reg.get("no_external_device")):
        err.append("R-323 no_external_device is filled although devices are listed")
    seen, named = set(), set()
    for dev in devices:
        i = dev.get("id", "?")
        if i in seen:
            err.append("R-323 duplicate device id %s" % i)
        seen.add(i)
        for key in ("function", "manufacturer", "part_number"):
            if blank(dev.get(key)):
                err.append("R-323 %s.%s is empty" % (i, key))
        if not dev.get("links"):
            err.append("R-323 %s.links is empty; name the links whose peer is this device" % i)
        for name in dev.get("links", []):
            named.add(name)
            if name not in links:
                err.append("R-323 %s names unknown link %s" % (i, name))
        outcome = dev.get("outcome")
        if outcome not in OUTCOMES:
            err.append("R-323 %s.outcome must be one of %s" % (i, "/".join(OUTCOMES)))
            continue
        if outcome == "not_searched":
            late.append("R-323 %s: the official model of %s was not searched" % (i, dev.get("part_number")))
            continue
        search = dev.get("search") or []
        for s in search:
            if s.get("source_kind") not in SOURCES or any(blank(s.get(k)) for k in ("source", "date", "result")):
                err.append("R-323 %s.search needs source_kind (%s), source, date and result" % (i, "/".join(SOURCES)))
        kinds = {s.get("source_kind") for s in search}
        if not kinds:
            err.append("R-323 %s.search is empty" % i)
        elif outcome != "official" and "manufacturer" not in kinds:
            err.append("R-323 %s: no search at the manufacturer is recorded" % i)
        if outcome != "official":
            for key in ("reason", "replacement"):
                if blank(dev.get(key)):
                    err.append("R-324 %s is %s and %s is empty" % (i, outcome, key))
        if outcome in ("official", "third_party"):
            check_device_model(i, dev, links, models, root, sign_off, err, warn)
    for i, x in links.items():
        if x.get("peer_kind") == "device_model" and i not in named:
            err.append("R-323 %s has a device model as its peer but no device names it" % i)


def check_differences(reg, models, sign_off, err, warn):
    seen = set()
    for x in reg.get("discrepancies", []):
        i = x.get("id", "?")
        if i in seen:
            err.append("R-322 duplicate difference id %s" % i)
        seen.add(i)
        for key in FACTS:
            if blank(x.get(key)):
                err.append("R-322 %s.%s is empty" % (i, key))
        if x.get("model") not in models:
            err.append("R-322 %s names unknown model %s" % (i, x.get("model")))
        state, verdict = x.get("spec_status"), x.get("verdict")
        if state not in SPEC_STATES:
            err.append("R-322 %s.spec_status must be one of %s" % (i, "/".join(SPEC_STATES)))
        if verdict not in VERDICTS:
            err.append("R-322 %s.verdict must be one of %s" % (i, "/".join(VERDICTS)))
        elif verdict != "undecided" and state in SPEC_STATES and state != "clear":
            err.append("R-322 %s: the specification is %s, so the verdict is undecided and the user decides" % (i, state))
        dec = x.get("decision") or {}
        choice = dec.get("choice", "pending")
        if choice not in CHOICES:
            err.append("R-322 %s.decision.choice must be one of %s" % (i, "/".join(CHOICES)))
        if verdict == "undecided":
            for key in ("argument_for_rtl", "argument_for_model", "recommendation"):
                if blank(x.get(key)):
                    err.append("R-322 %s is undecided and %s is empty" % (i, key))
            options = {o.get("choice"): o for o in x.get("options", [])}
            for want in ("fix_rtl", "fix_model"):
                if any(blank(options.get(want, {}).get(k)) for k in ("change", "impact")):
                    err.append("R-322 %s needs the option %s with change and impact" % (i, want))
        elif choice != "pending" and verdict in VERDICTS and choice != {"rtl_wrong": "fix_rtl", "model_wrong": "fix_model"}[verdict]:
            err.append("R-322 %s: decision %s contradicts the verdict %s" % (i, choice, verdict))
        if choice != "pending" and any(blank(dec.get(k)) for k in ("by", "date", "reason")):
            err.append("R-322 %s: a decision needs by, date and reason of the engineer" % i)
        if (verdict == "rtl_wrong" or choice in ("fix_rtl", "clarify_spec")) and not re.match(r"BUG-\d+", str(x.get("bug", ""))):
            err.append("R-322 %s needs the BUG-NNN of the unified bug report" % i)
        closed = not blank(x.get("closure"))
        if closed and choice == "pending":
            err.append("R-322 %s is closed without a decision" % i)
        if not closed:
            (err if sign_off else warn).append("R-322 %s is open (%s)" % (i, "waiting for the engineer" if choice == "pending"
                                                                       else "decided %s, no closure evidence" % choice))


def review(reg):
    out = []
    for x in reg.get("discrepancies", []):
        if (x.get("decision") or {}).get("choice", "pending") != "pending":
            continue
        out += ["### %s: %s" % (x.get("id"), x.get("first_difference")), "",
                "| Item | Content |", "|---|---|"]
        rows = [("Test, seed", "%s, %s" % (x.get("test"), x.get("seed"))), ("RTL", x.get("rtl_behaviour")),
                ("Model %s" % x.get("model"), x.get("model_behaviour")),
                ("Specification", "%s (%s)" % (x.get("spec_reference"), x.get("spec_status"))), ("Analysis", x.get("analysis")),
                ("For the RTL", x.get("argument_for_rtl", "-")), ("For the model", x.get("argument_for_model", "-"))]
        rows += [("Option " + str(o.get("choice")), "%s Impact: %s" % (o.get("change"), o.get("impact"))) for o in x.get("options", [])]
        rows += [("Verdict, recommendation", "%s; %s" % (x.get("verdict"), x.get("recommendation", "-"))),
                 ("Decision", "`fix_rtl`, `fix_model` or `clarify_spec`; engineer, date, reason:")]
        out += ["| %s | %s |" % (a, str(b).replace("|", "\\|").replace("\n", " ")) for a, b in rows] + [""]
    return "\n".join(out) if out else "No difference waits for a decision.\n"


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=("check", "review"))
    ap.add_argument("register", help="model_register.json")
    ap.add_argument("--root", default=".", help="folder that the paths of the register start from")
    ap.add_argument("--sign-off", action="store_true", help="fail while a difference is open")
    args = ap.parse_args(argv)
    try:
        reg = json.loads(Path(args.register).read_text(encoding="utf-8-sig"))
        if not isinstance(reg, dict):
            raise ValueError("the register is not a JSON object")
    except (OSError, ValueError) as exc:
        print("ERROR: %s" % exc)
        return 2
    if args.action == "review":
        print(review(reg))
        return 0
    err, warn = [], []
    models = check_models(reg, Path(args.root), err)
    check_links(reg, models, err)
    check_devices(reg, models, Path(args.root), args.sign_off, err, warn)
    check_differences(reg, models, args.sign_off, err, warn)
    for line in err:
        print("ERROR " + line)
    for line in warn:
        print("WARN " + line)
    print("RESULT: %s (%d model(s), %d link(s), %d device(s), %d difference(s), %d error(s), %d warning(s))" % (
        "FAIL" if err else "PASS", len(models), len(reg.get("links", [])), len(reg.get("devices") or []), len(reg.get("discrepancies", [])), len(err), len(warn)))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
