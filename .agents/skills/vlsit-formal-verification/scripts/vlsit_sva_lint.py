#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_sva_lint.py
# Function : check SystemVerilog Assertions against the keyword profile of a formal tool
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Lint SVA files against a tool profile (allowed, opt-in, forbidden and unlisted keywords).

Actions:
  check          lint SVA files; every assert/assume/cover property, named property and
                 sequence declaration is checked (rules R-017 to R-020, R-023, R-025, R-026, R-040)
  list           print the groups of a profile (allowed, opt-in, forbidden)
  profile-check  validate the structure and the regular expressions of a profile file

Findings: FORBIDDEN, OPT-IN, UNLISTED, LABEL, CLOCK, ASSUME-OUTPUT, COVER-SHAPE are errors;
SMALL, INPUT-ONLY, DUPLICATE and REVIEW are warnings. Exit codes: 0 pass, 1 findings, 2 bad input.
Standard library only (Python 3.8 or later). A static check only: it does not prove that the
tool accepts the text; use the parse check of vlsit_formal_run.py for that.
"""
import argparse
import json
import re
import sys
from pathlib import Path

KINDS = {"assert": "as_", "assume": "am_", "cover": "c_"}
# words that are never signal names when counting the terms of a property
KEYWORDS = {
    "assert", "assume", "cover", "property", "posedge", "negedge", "disable", "iff", "and", "or", "not",
    "if", "else", "begin", "end", "bit", "logic", "int", "signed", "unsigned", "root", "endproperty",
}
STATEMENT = re.compile(r"(?:(?P<label>[A-Za-z_]\w*)\s*:\s*)?\b(?P<kind>assert|assume|cover)\s+property\s*\(")
DECL = re.compile(r"\b(?P<what>property|sequence)\s+(?P<name>[A-Za-z_]\w*)\s*(?:\([^)]*\))?\s*;")
CLOCK = re.compile(r"@\s*\(\s*(posedge|negedge)\s+([A-Za-z_$][\w.$]*)\s*\)")
EVENT_MASK = "Q3A-FREE-EVENT-MASK-SYNTHESIS-DEVELOPMENT"
SYSFUNC = re.compile(r"\$[A-Za-z_]\w*")
IDENT = re.compile(r"(?<![\w$'.])[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*)*")
OPERATORS = ("|->", "|=>")


def blank(match):
    return re.sub(r"[^\n]", " ", match.group(0))


def clean_text(text):
    """Remove comments and string literals, keeping every newline so that line numbers stay valid."""
    text = re.sub(r"/\*.*?\*/", blank, text, flags=re.S)
    text = re.sub(r"//[^\n]*", blank, text)
    return re.sub(r'"(?:\\.|[^"\\])*"', blank, text)


def mask_implications(body):
    for operator in OPERATORS:
        body = body.replace(operator, "\x01" * len(operator))
    return body


def balanced_end(text, open_index):
    """Index of the parenthesis that closes the one at open_index, or -1."""
    depth = 0
    for index in range(open_index, len(text)):
        char = text[index]
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index
    return -1


def line_of(text, index):
    return text.count("\n", 0, index) + 1


def statements(clean):
    """Yield dicts for each concurrent assertion, named property and sequence declaration."""
    found = []
    for match in STATEMENT.finditer(clean):
        open_index = clean.index("(", match.end() - 1)
        close_index = balanced_end(clean, open_index)
        if close_index < 0:
            found.append({"label": match.group("label"), "kind": match.group("kind"), "line": line_of(clean, match.start()),
                          "body": clean[open_index + 1:], "unterminated": True})
            continue
        end = clean.find(";", close_index)
        tail = clean[close_index + 1:end] if end >= 0 else ""
        found.append({"label": match.group("label"), "kind": match.group("kind"), "line": line_of(clean, match.start()),
                      "body": clean[open_index + 1:close_index], "tail": tail, "unterminated": False,
                      "start": match.start()})
    for match in DECL.finditer(clean):
        what = match.group("what")
        end_word = "endproperty" if what == "property" else "endsequence"
        end = clean.find(end_word, match.end())
        body = clean[match.start():end + len(end_word)] if end >= 0 else clean[match.start():]
        found.append({"label": match.group("name"), "kind": "declaration:" + what, "line": line_of(clean, match.start()),
                      "body": body, "unterminated": end < 0, "start": match.start()})
    return found


def load_profile(path):
    try:
        profile = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise SystemExit("ERROR cannot read the profile %s: %s" % (path, error))
    for group in ("forbidden", "opt_in", "review"):
        for rule in profile.get(group, []):
            try:
                rule["_re"] = re.compile(rule["regex"])
            except (re.error, KeyError) as error:
                raise SystemExit("ERROR profile %s rule %s has a bad regex: %s" % (path, rule.get("id", "?"), error))
    for row in profile.get("rtl_constructs", []):
        if "regex" in row:
            try:
                re.compile(row["regex"])
            except re.error as error:
                raise SystemExit("ERROR profile %s construct %s has a bad regex: %s" % (path, row.get("id", "?"), error))
    return profile


ROOT_PATH = re.compile(r"\$root\s*\.\s*[A-Za-z_]\w*\s*\.")


def signals_of(body):
    names = set()
    for match in IDENT.finditer(mask_implications(ROOT_PATH.sub(" ", body))):
        word = re.sub(r"\s+", "", match.group(0))
        last = word.split(".")[-1]
        if last in KEYWORDS or last.startswith(("PARA_", "LP_")) or last.isupper():
            continue
        names.add(last)
    return names


def check_action(tail, add):
    """F-14: the only action block a profile accepts is the diagnostic else $error(literals or $time) of O-18."""
    if not tail:
        return
    if not tail.startswith("else"):
        add("ERROR", "FORBIDDEN", "F-14 a pass action block is rejected by every profile")
        return
    found = re.match(r"else\s+(?:begin\s+)?\$error\b\s*(\()?", tail)
    if not found or not found.group(1):
        return
    open_index = found.end() - 1
    close_index = balanced_end(tail, open_index)
    arguments = tail[open_index + 1:close_index if close_index >= 0 else len(tail)]
    if re.search(r"[A-Za-z_]", re.sub(r"\$time\b|'[sS]?[bBhHdDoO][0-9a-fA-F_]+", " ", arguments)):
        add("ERROR", "FORBIDDEN", "F-14 the arguments of else $error are literals or $time; a signal argument is rejected")


def cover_body(body):
    """The property expression of a cover without its clock and disable iff."""
    text = CLOCK.sub(" ", body)
    match = re.search(r"\bdisable\s+iff\s*\(", text)
    if match:
        close = balanced_end(text, match.end() - 1)
        text = text[:match.start()] + " " + text[close + 1 if close >= 0 else len(text):]
    return text.strip()


def split_top(text, operator):
    """Split at an operator that is outside every parenthesis, bracket and brace."""
    parts, depth, last, index = [], 0, 0, 0
    while index < len(text):
        char = text[index]
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif depth == 0 and text.startswith(operator, index):
            parts.append(text[last:index])
            index += len(operator)
            last = index
            continue
        index += 1
    parts.append(text[last:])
    return parts


def has_negated_alternative(text):
    """True for !a || b anywhere in the expression, also inside parentheses."""
    text = text.strip()
    while text.startswith("(") and balanced_end(text, 0) == len(text) - 1:
        text = text[1:-1].strip()
    parts = split_top(text, "||")
    if len(parts) > 1 and any(part.strip().startswith("!") for part in parts):
        return True
    index = 0
    while index < len(text):
        if text[index] == "(":
            close = balanced_end(text, index)
            if close < 0:
                break
            if has_negated_alternative(text[index + 1:close]):
                return True
            index = close
        index += 1
    return False


def check_cover(body, names, outputs, inputs, add):
    """R-040: a cover is a conjunction or sequence of events, and some cover reads the design."""
    expression = cover_body(body)
    if any(operator in expression for operator in OPERATORS):
        add("ERROR", "COVER-SHAPE", "a cover has no implication; write the events as a conjunction or a sequence (R-040)")
    elif has_negated_alternative(expression):
        add("ERROR", "COVER-SHAPE", "a negated alternative (!a || b) is reached when a is false and shows nothing (R-040)")
    if names and (names <= inputs if inputs else all(name.startswith("i_") for name in names)):
        add("WARN", "INPUT-ONLY", "the cover reads inputs only; give the behavior a cover of an output or a model (R-040)")


def lint_statement(item, profile, allowed_profiles, min_terms, outputs, findings, inputs=frozenset()):
    label = item["label"] or "(no label)"
    where = (item["file"], item["line"], label)

    def add(severity, code, message):
        findings.append((severity, code, where, message))

    kind = item["kind"]
    body = item["body"]
    if item.get("unterminated"):
        add("ERROR", "LABEL", "the statement has no closing parenthesis or semicolon")
    masked = mask_implications(body)
    scanned = masked + ")" + item.get("tail", "")
    if kind in KINDS:
        if not item["label"]:
            add("ERROR", "LABEL", "a property needs a label with the prefix %s (R-026)" % KINDS[kind])
        elif not item["label"].startswith(KINDS[kind]):
            add("ERROR", "LABEL", "the label of an %s property starts with %s (R-026)" % (kind, KINDS[kind]))
    for rule in profile.get("forbidden", []):
        if rule.get("scope") == "file":
            continue
        if rule["_re"].search(scanned):
            add("ERROR", "FORBIDDEN", "%s %s: %s" % (rule["id"], rule["keyword"], rule["reason"]))
    for rule in profile.get("opt_in", []):
        if rule.get("scope") == "file":
            continue
        accepted_by = rule.get("profiles") or [rule["profile"]]
        text = scanned if rule.get("scope") == "statement" else masked
        if rule["_re"].search(text) and not set(accepted_by) & set(allowed_profiles):
            add("ERROR", "OPT-IN", "%s %s needs the profile %s (build flag %s) and the user's confirmation (R-019)" %
                (rule["id"], rule["keyword"], rule["profile"], rule["build_flag"] + (", " + rule["min_build"] if rule.get("min_build") else "")))
    if kind in KINDS:
        check_action(item.get("tail", "").strip(), add)
    known = set(profile.get("allowed_system_functions", [])) | set(profile.get("opt_in_system_functions", {}))
    for name in sorted(set(SYSFUNC.findall(masked)) - known):
        add("ERROR", "UNLISTED", "the system function %s is in no group of the profile (R-020)" % name)
    for rule in profile.get("review", []):
        if rule["_re"].search(masked):
            add("WARN", "REVIEW", "%s %s: %s" % (rule["id"], rule["keyword"], rule["reason"]))
    clocks = []
    for match in CLOCK.finditer(body):
        clock = match.group(1) + " " + match.group(2).split(".")[-1]
        if clock not in clocks:
            clocks.append(clock)
    item["clocks"] = clocks
    named_reference = re.fullmatch(r"\s*[A-Za-z_]\w*\s*", body) is not None
    if kind in KINDS and not named_reference:
        if not clocks:
            add("ERROR", "CLOCK", "no @(posedge <clock>) event; every property has one explicit clock (R-025)")
        elif len(clocks) > 1:
            add("ERROR", "CLOCK", "more than one clock %s; one clock per property (R-025)" % ", ".join(clocks))
    if re.search(r"\$bits\s*\(", masked) and "$root" in body:
        add("ERROR", "FORBIDDEN", "$bits of a signal, also in a $bits(signal)'(expr) cast (O-17), needs module scope; write the "
            "property inside a module, not in a standalone $root property file (tool-verified)")
    if re.search(r"\bdisable\s+iff\b", masked) and "$root" in body:
        add("ERROR", "FORBIDDEN", "O-12 disable iff is accepted only for a property inside a module, not in a standalone $root "
            "property file (tool-verified); move the property into a bound checker module or write the reset as conditions (R-022)")
    names = signals_of(body)
    item["signals"] = sorted(names)
    if kind == "cover" and not named_reference:
        check_cover(body, names, outputs, inputs, add)
    if kind == "assert" and not named_reference and min_terms and len(names) < min_terms:
        add("WARN", "SMALL", "only %d signal term(s); integrate the whole behavior into one property (R-023)" % len(names))
    if kind == "assume":
        # an assumption may read a design output in the antecedent but must not constrain one in the consequent
        masked_body = mask_implications(ROOT_PATH.sub(" ", body))
        cut = masked_body.find(chr(1))
        consequent = masked_body[cut:] if cut >= 0 else masked_body
        constrained = set()
        for match in IDENT.finditer(consequent):
            last = re.sub(r"\s+", "", match.group(0)).split(".")[-1]
            constrained.add(last)
        bad = sorted(name for name in constrained if name in outputs or (not outputs and name.startswith("o_")))
        if bad:
            add("ERROR", "ASSUME-OUTPUT", "the assumption constrains the design output(s) %s; an assumption may only read an output in its antecedent (R-014)" % ", ".join(bad))


def lint_files(paths, profile, allowed_profiles, min_terms, outputs, inputs=frozenset()):
    findings = []
    items = []
    clock_names = {}
    for path in paths:
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            raise SystemExit("ERROR cannot read %s: %s" % (path, error))
        clean = clean_text(text)
        # rules about declarations and module text, which no single property statement shows
        for rule in profile.get("forbidden", []):
            if rule.get("scope") == "file":
                for match in rule["_re"].finditer(clean):
                    findings.append(("ERROR", "FORBIDDEN", (str(path), line_of(clean, match.start()), "(file)"),
                                     "%s %s: %s" % (rule["id"], rule["keyword"], rule["reason"])))
        for rule in profile.get("opt_in", []):
            if rule.get("scope") == "file" and not set(rule["profiles"]) & set(allowed_profiles):
                for match in rule["_re"].finditer(clean):
                    findings.append(("ERROR", "OPT-IN", (str(path), line_of(clean, match.start()), "(file)"),
                                     "%s %s needs the profile %s (R-019)" % (rule["id"], rule["keyword"], rule["profile"])))
        for item in statements(clean):
            item["file"] = str(path)
            lint_statement(item, profile, allowed_profiles, min_terms, outputs, findings, inputs)
            items.append(item)
            for clock in item.get("clocks", []):
                clock_names.setdefault(clock, (str(path), item["line"]))
    edges = {name.split()[0] for name in clock_names}
    if len(edges) > 1:
        first = sorted(clock_names.items(), key=lambda pair: pair[1])
        findings.append(("ERROR", "CLOCK", (first[0][1][0], first[0][1][1], "(files)"),
                         "the files mix rising and falling clock edges (%s); a mixture of edges is not allowed (R-025)" %
                         ", ".join(name for name, _ in first)))
    elif len(clock_names) > 1 and EVENT_MASK not in allowed_profiles:
        first = sorted(clock_names.items(), key=lambda pair: pair[1])
        findings.append(("ERROR", "CLOCK", (first[1][1][0], first[1][1][1], "(files)"),
                         "the files use %d different clocks (%s); several clocks need the Event Mask profile (O-11, R-019, R-025)" %
                         (len(clock_names), ", ".join(name for name, _ in first))))
    seen = {}
    for item in items:
        label = item["label"]
        if label and item["kind"] in KINDS:
            if label in seen:
                findings.append(("ERROR", "LABEL", (item["file"], item["line"], label),
                                 "duplicate label, first used at %s:%d (R-026)" % seen[label]))
            else:
                seen[label] = (item["file"], item["line"])
    meanings = {}
    for item in items:
        if item["kind"] not in KINDS or item.get("unterminated"):
            continue
        key = (item["kind"], re.sub(r"\s+", "", item["body"]))
        if key in meanings:
            findings.append(("WARN", "DUPLICATE", (item["file"], item["line"], item["label"] or "(no label)"),
                             "the same property text as %s; check one behavior once and cite it from both requirements" % meanings[key]))
        else:
            meanings[key] = item["label"] or "line %d" % item["line"]
    return findings, items


def action_check(args):
    profile = load_profile(args.profile)
    outputs = set()
    inputs = set()
    if args.ports:
        try:
            ports = json.loads(Path(args.ports).read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            print("ERROR cannot read the ports file: %s" % error)
            return 2
        listed = ports.get("ports", ports)
        outputs = {p["name"] for p in listed if str(p.get("direction", "")).lower().startswith("o")}
        inputs = {p["name"] for p in listed if str(p.get("direction", "")).lower().startswith("i")
                  and not str(p.get("direction", "")).lower().startswith("ino")}
    findings, items = lint_files(args.files, profile, set(args.allow_profile), args.min_terms, outputs, inputs)
    errors = [f for f in findings if f[0] == "ERROR"]
    warnings = [f for f in findings if f[0] == "WARN"]
    for severity, code, (name, line, label), message in findings:
        print("%s:%d %s %s %s %s" % (name, line, label, severity, code, message))
    if args.emit:
        data = [{"label": i["label"], "kind": i["kind"], "file": i["file"], "line": i["line"],
                 "clocks": i.get("clocks", []), "signals": i.get("signals", [])} for i in items]
        Path(args.emit).write_text(json.dumps(data, indent=1), encoding="utf-8")
        print("WROTE %s" % args.emit)
    count = sum(1 for i in items if i["kind"] in KINDS)
    print("PROPERTIES: %d (declarations: %d)" % (count, len(items) - count))
    print("RESULT: %s (%d error(s), %d warning(s); profile %s, allowed opt-in %s)" % (
        "FAIL" if errors else "PASS", len(errors), len(warnings), profile.get("tool", "?"),
        ", ".join(sorted(args.allow_profile)) or "none"))
    if not count:
        print("note: no concurrent assertion was found in the input")
    return 1 if errors else 0


def action_list(args):
    profile = load_profile(args.profile)
    print("tool: %s; baseline profile: %s; user confirmed: %s" % (profile["tool"], profile["baseline_profile"], profile.get("user_confirmed")))
    print("verified: %s" % json.dumps(profile.get("verified_against", {}))[:300])
    print("\nALLOWED")
    for rule in profile["allowed"]:
        print("  %s %s - %s" % (rule["id"], rule["keyword"], rule["meaning"]))
    print("\nOPT-IN (profile, build flag)")
    for rule in profile["opt_in"]:
        print("  %s %s - %s, %s" % (rule["id"], rule["keyword"], rule["profile"], rule["build_flag"]))
    print("\nFORBIDDEN")
    for rule in profile["forbidden"]:
        print("  %s %s - %s" % (rule["id"], rule["keyword"], rule["reason"]))
    print("\nEverything else is UNLISTED and forbidden until promoted (R-020).")
    if profile.get("rtl_constructs"):
        print("\nDESIGN (RTL) CONSTRUCTS and the profiles that accept them")
        for row in profile["rtl_constructs"]:
            print("  %s %s - %s" % (row["id"], row["construct"], ", ".join(row["support"]) or "NONE"))
    return 0


def action_profile_check(args):
    profile = load_profile(args.profile)
    problems = []
    for key in ("tool", "baseline_profile", "allowed", "forbidden", "opt_in", "user_confirmed", "verified_against"):
        if key not in profile:
            problems.append("missing key %s" % key)
    ids = [r["id"] for g in ("allowed", "forbidden", "opt_in", "review") for r in profile.get(g, [])]
    problems += ["duplicate rule id %s" % i for i in sorted({i for i in ids if ids.count(i) > 1})]
    for rule in profile.get("opt_in", []):
        for key in ("profile", "build_flag", "source"):
            if not rule.get(key):
                problems.append("opt-in rule %s has no %s" % (rule["id"], key))
    for rule in profile.get("forbidden", []):
        if not rule.get("source"):
            problems.append("forbidden rule %s has no source" % rule["id"])
    constructs = profile.get("rtl_constructs", [])
    numbers = [row.get("id") for row in constructs]
    problems += ["duplicate construct id %s" % i for i in sorted({i for i in numbers if numbers.count(i) > 1})]
    for row in constructs:
        if not row.get("construct") or not ("regex" in row or "detector" in row):
            problems.append("construct %s needs a name and a regex or a detector" % row.get("id", "?"))
        if set(row.get("support", [None])) - set(profile.get("rtl_profiles", [])):
            problems.append("construct %s names a profile that is not in rtl_profiles" % row.get("id", "?"))
    if profile.get("user_confirmed") in (None, "", "pending"):
        print("note: the profile is not yet confirmed by the user (R-021 applies to a profile of another tool)")
    for problem in problems:
        print("ERROR %s" % problem)
    print("RESULT: %s (%d rule(s))" % ("FAIL" if problems else "PASS", len(ids)))
    return 1 if problems else 0


def main():
    parser = argparse.ArgumentParser(description="Lint SVA against a formal-tool keyword profile.")
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("check", help="lint SVA files")
    check.add_argument("files", nargs="+", help="SystemVerilog files with the assertions")
    check.add_argument("--profile", required=True, help="tool profile JSON")
    check.add_argument("--allow-profile", action="append", default=[], help="opt-in profile the user confirmed (repeatable)")
    check.add_argument("--min-terms", type=int, default=4, help="warn when an assertion refers to fewer signals (0 = off)")
    check.add_argument("--ports", help="JSON with the ports and their directions (from vlsit_formal_spec.py extract)")
    check.add_argument("--emit", help="write the list of properties as JSON for the inventory check")
    show = sub.add_parser("list", help="print the groups of a profile")
    show.add_argument("--profile", required=True)
    pcheck = sub.add_parser("profile-check", help="validate a profile file")
    pcheck.add_argument("--profile", required=True)
    args = parser.parse_args()
    return {"check": action_check, "list": action_list, "profile-check": action_profile_check}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
