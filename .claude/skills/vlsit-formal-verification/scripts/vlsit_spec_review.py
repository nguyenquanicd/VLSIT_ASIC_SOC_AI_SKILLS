#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_spec_review.py
# Function : scan a design specification for gaps that block accurate SVA, and build and check the review report
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Specification review for formal verification (rules R-035, R-036, R-037).

Actions:
  scan    heuristic scan of a Markdown specification; prints the candidates and writes them as JSON
  init    write a review report skeleton from a scan (one finding block per candidate, spec-specific parts left as holes)
  check   check a review report: every finding has all fields, a reason and a risk of real length, no hole is left
  status  count the findings by severity and resolution; exit 1 while a Blocker is unresolved

A scan finds candidates, not conclusions: the assistant reads the specification, deepens each finding with
the facts of this design and deletes a candidate that does not apply. Exit codes: 0 pass, 1 findings,
2 bad input. Standard library only (Python 3.8 or later).
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_formal_spec as SPEC  # noqa: E402

HOLE = "<<FILL"
SEVERITIES = ("Blocker", "Major", "Minor")
RESOLUTIONS = ("OPEN", "ANSWERED", "ASSUMPTION ACCEPTED", "WITHDRAWN")
OWNERS = ("spec", "rtl", "engineer")
FIELDS = ("Category", "Locator", "Finding", "Why it matters for the SVA", "Risk if the specification is not updated",
          "Information requested", "Owner", "Suggested specification text", "Interim handling", "Resolution")

# category -> (default severity, why it matters, risk if not updated, request)
CATEGORIES = {
    "Reset values": ("Blocker",
        "A reset property compares the outputs and registers with their value after reset; without the value there is nothing to compare, and the properties that use $past across reset have no defined starting point.",
        "The property is written against a guessed value: a design that resets to a different value either fails a correct design (false failure) or the check is dropped and a wrong reset value is never found (proof gap).",
        "State the reset value of every output and register, whether the reset is synchronous or asynchronous, its polarity, the minimum number of cycles it is held, and which outputs are defined during reset."),
    "Output without a rule": ("Major",
        "An output that no requirement describes has no expected behavior, so no assertion can be written for it, and a cover or an assumption cannot use it either.",
        "The output is never checked: an incorrect output passes every proof (the result says PROVEN while the output is unverified), and the user reads a complete result as a complete verification.",
        "Add a requirement for each such output: its value in every state, its timing relative to the inputs, and its value during reset and error conditions."),
    "Input without a constraint": ("Minor",
        "An input that the specification names but never constrains is treated by the formal tool as completely free, including illegal values and illegal sequences.",
        "Free inputs produce counterexamples that the real environment cannot create (false failures), or the user adds ad hoc assumptions that hide real bugs.",
        "State the legal values and the legal sequences of the input, or state that every value is legal."),
    "Relative timing without a bound": ("Major",
        "A property needs an exact cycle count or a finite range (##N, ##[m:n]) after the trigger; words such as 'after', 'response' or 'latency' without a number cannot be written as a finite sequence.",
        "The property is written with a guessed delay: a correct design with a different latency fails it, or a wide guessed range passes a design that is too slow (the latency requirement is not checked).",
        "Give the latency as an exact number of cycles or as a minimum and maximum, for each condition that changes it (back-pressure, wait states, first transfer)."),
    "Unbounded wording": ("Major",
        "Words such as 'eventually', 'never hangs' or 'fair' describe liveness; the released profile of the tool checks only finite sequences, and a liveness check needs a separate development profile and fairness assumptions.",
        "The requirement is either dropped from the proof without notice (a proof gap) or rewritten as a bounded property that the user mistakes for the liveness claim.",
        "State a maximum number of cycles (a bound the design guarantees), or say that the liveness is out of scope, or ask for the opt-in liveness profile with the fairness conditions."),
    "Ambiguous wording": ("Minor",
        "Modal and vague words ('may', 'should', 'typically', 'approximately', 'TBD', 'etc.') leave the behavior open; a property must say exactly what is required.",
        "Two engineers read the sentence differently: the property follows one reading, the design the other, and the failure is blamed on the wrong side, or the vague sentence is not formalized and its behavior is never checked.",
        "Replace the vague word by a rule that can be tested, or mark the behavior as optional with the condition that enables it."),
    "Parameter range": ("Major",
        "The formal configuration fixes parameter values, and a property depends on their relations (width, depth, count); without the legal range and the interactions the user cannot choose a configuration that is both provable and representative.",
        "The proof covers one arbitrary configuration, so an edge of the range (minimum, maximum, a non power of two) is never checked, while the report reads as a result for the whole parameter space.",
        "State for each parameter its default, minimum, maximum, legal values, the interactions with other parameters, and which configuration(s) must be proven."),
    "Standard claim": ("Blocker",
        "A claim of compliance without a revision, a role and the list of supported optional features does not tell which rules of the standard the design must obey.",
        "The compliance properties are written against the wrong revision or the wrong role: a violation of the real rule is missed, or the design fails a rule it was never meant to follow.",
        "State the standard name and revision, the role of the design (requester, completer, host, device), the optional features that are supported and not supported, and every deliberate deviation."),
    "Vague limitation": ("Major",
        "A limitation removes behavior from the verification, so it must say exactly which behavior it removes.",
        "A broad reading of a vague limitation excludes behavior the designer wanted checked (a proof gap), and a narrow reading checks behavior the design does not implement (a false failure).",
        "State precisely which features, values or sequences are not supported, and what the design does when it receives them (ignore, error response, undefined)."),
    "Error handling": ("Major",
        "Error conditions need the detection condition, the response, the timing and the interaction with simultaneous events; otherwise the error path cannot be asserted.",
        "The error behavior is not verified, or a property assumes a response that the design never promised; error paths are where late bugs live.",
        "For each error: the condition, the visible response (signal, code), the latency, whether the error is sticky and how it is cleared, and the priority when errors and normal traffic coincide."),
    "Asynchronous behavior": ("Major",
        "The released profile of the tool models a synchronous reset and one positive-edge clock; an asynchronous reset or a second clock domain is outside it.",
        "The properties silently assume synchronous behavior: asynchronous reset assertion, reset release and clock domain crossings are not verified while the report suggests they were.",
        "State the reset and clock architecture, and for each crossing the intended synchronizer or handshake; the plan will cut the design into single-clock groups or record the part that stays unverified."),
}

PATTERNS = [
    ("Ambiguous wording", re.compile(r"\b(may|might|should|normally|typically|usually|generally|approximately|about|etc\.?|and so on|as needed|if possible|TBD|TBC|TODO|as appropriate|suitable|reasonable|sufficient|several|some|various|quickly|fast|slow)\b", re.I)),
    ("Unbounded wording", re.compile(r"\b(eventually|never hangs?|always responds?|starvation|starve|fair(?:ly|ness)?|as soon as|shortly|soon)\b", re.I)),
    ("Asynchronous behavior", re.compile(r"\b(asynchronous(?:ly)? (?:reset|assert)|async(?:hronous)? reset|clock domain crossing|CDC|two clocks|multiple clocks|asynchronous clocks?|negedge)\b", re.I)),
    ("Error handling", re.compile(r"\b(error|fault|illegal|invalid|timeout|time-out)\b", re.I)),
    ("Vague limitation", re.compile(r"\b(limited support|partial(?:ly)? support\w*|basic support|subset of|some features?|not fully)\b", re.I)),
]
TIMING = re.compile(r"\b(after|response|latency|delay|within|before|following)\b", re.I)
HAS_NUMBER = re.compile(r"\b\d+\s*(?:cycles?|clocks?)|\b(?:one|two|three|four|next|same)\s+(?:cycle|clock)|##\s*\d|\b[Nn]\s*cycles?")
REVISION = re.compile(r"\b(?:IHI\s*\d+\w*|Rev(?:ision)?\.?\s*[\w.]+|v(?:ersion)?\s*\d[\w.]*|\d{4}\b|\b[A-Z]\.[a-z]\b|\d+\.\d+)", re.I)


def scan(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    facts = SPEC.extract(path)
    candidates = []

    def add(category, line, excerpt, extra=""):
        severity, why, risk, request = CATEGORIES[category]
        candidates.append({"category": category, "severity": severity, "line": line, "excerpt": excerpt.strip()[:200],
                           "extra": extra, "why": why, "risk": risk, "request": request})

    in_code = False
    body_lines = []
    for number, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code or line.strip().startswith("|") or line.lstrip().startswith("#"):
            continue
        body_lines.append((number, line))
    prose = "\n".join(l for _n, l in body_lines)
    port_names = [p["name"] for p in facts["ports"]]
    for port in facts["ports"]:
        outputs = port["direction"].lower().startswith("o")
        mentions = len(re.findall(r"\b%s\b" % re.escape(port["name"]), prose))
        if outputs and not mentions:
            add("Output without a rule", port["line"], "%s: %s" % (port["name"], port["meaning"]), port["name"])
        if not outputs and not mentions and port["signal_type"].lower() not in ("clock", "reset") and not re.match(r"i_(clk|rst)", port["name"]):
            add("Input without a constraint", port["line"], "%s: %s" % (port["name"], port["meaning"]), port["name"])
    if facts["resets"] and not re.search(r"reset value|value after reset|after reset|reset state|idle value|reset to", prose, re.I):
        add("Reset values", 0, "No sentence gives a value or a state after reset (resets: %s)" % ", ".join(facts["resets"]), ", ".join(facts["resets"]))
    for number, line in body_lines:
        for category, pattern in PATTERNS:
            match = pattern.search(line)
            if match and (category != "Error handling" or not re.search(r"response|status|code|sticky|clear|priority|flag|signal|o_", line, re.I)):
                add(category, number, line, match.group(0))
        if TIMING.search(line) and not HAS_NUMBER.search(line) and re.search(r"\b(REQ|shall|must|is asserted|asserts|drives)\b", line, re.I):
            add("Relative timing without a bound", number, line)
    for name, info in facts["parameters"].items():
        around = [l for n, l in body_lines if re.search(r"\b%s\b" % re.escape(name), l)] + \
                 [l for l in lines if l.strip().startswith("|") and re.search(r"\b%s\b" % re.escape(name), l)]
        if not any(re.search(r"range|legal|valid|minimum|maximum|min\b|max\b|default|from \d|to \d|between", l, re.I) for l in around):
            add("Parameter range", info["line"], "%s has no range, default or legal value" % name, name)
    for label, entry in facts["standards"].items():
        if entry["claim"]:
            near = " ".join(l for n, l in enumerate(lines, 1) if any(abs(n - m["line"]) <= 1 for m in entry["mentions"]))
            if not REVISION.search(near) or not re.search(r"\b(master|slave|manager|subordinate|requester|completer|host|device|initiator|target|source|sink)\b", near, re.I):
                add("Standard claim", entry["mentions"][0]["line"], "%s: %s" % (label, near[:160]), label)
    for limit in facts["limitations"]:
        if re.search(r"\b(limited|partial|basic|some|subset)\b", limit["text"], re.I):
            add("Vague limitation", limit["line"], limit["text"])
    unique = {}
    for c in candidates:
        unique.setdefault((c["category"], c["line"], c["extra"]), c)
    result = sorted(unique.values(), key=lambda c: (SEVERITIES.index(c["severity"]), c["category"], c["line"]))
    return result, facts


def action_scan(args):
    path = Path(args.spec)
    if not path.is_file():
        print("ERROR specification not found: %s" % path)
        return 2
    found, facts = scan(path)
    if args.json:
        Path(args.json).write_text(json.dumps(found, indent=1), encoding="utf-8")
        print("WROTE %s" % args.json)
    counts = {}
    for c in found:
        counts[(c["severity"], c["category"])] = counts.get((c["severity"], c["category"]), 0) + 1
    for (severity, category), n in sorted(counts.items(), key=lambda kv: (SEVERITIES.index(kv[0][0]), kv[0][1])):
        print("%-8s %-34s %d candidate(s)" % (severity, category, n))
    print("CANDIDATES: %d (a scan finds candidates only; read the specification and deepen or drop each one, R-035)" % len(found))
    print("PORTS: %d, REQUIREMENTS: %d, STANDARDS: %d" % (len(facts["ports"]), len(facts["requirements"]), len(facts["standards"])))
    return 0


def action_init(args):
    out = Path(args.out)
    if out.exists() and not args.force:
        print("ERROR %s exists; pass --force to replace it (R-002)" % out)
        return 2
    found = json.loads(Path(args.scan).read_text(encoding="utf-8"))
    lines = ["# Specification review for formal verification: %s" % args.title, "",
             "Specification: `%s`. Review date: %s. Findings are numbered SR-nnn; every finding states why it matters for the SVA and the risk of leaving the specification as it is (R-036)." % (args.spec_name, args.date), "",
             "## Summary", "", "<<FILL the overall judgement: how ready the specification is for formal verification, the blockers in one sentence each, what the user must do next>>", "",
             "## Findings", ""]
    for number, c in enumerate(found, 1):
        ident = "SR-%03d" % number
        lines += ["### %s [%s] %s" % (ident, c["severity"], c["category"] + (": " + c["extra"] if c["extra"] and c["category"] not in ("Ambiguous wording",) else "")), "",
                  "- Category: %s" % c["category"],
                  "- Locator: line %s of the specification%s" % (c["line"] or "n/a", " (section <<FILL the section or table>>)"),
                  "- Finding: \"%s\" <<FILL say exactly what is missing, ambiguous or contradictory in this design>>" % c["excerpt"],
                  "- Why it matters for the SVA: %s <<FILL name the property or the group of properties that this blocks or distorts>>" % c["why"],
                  "- Risk if the specification is not updated: %s <<FILL the concrete wrong result for this design>>" % c["risk"],
                  "- Information requested: %s <<FILL the exact question for the designer>>" % c["request"],
                  "- Owner: spec",
                  "- Suggested specification text: <<FILL a sentence or a table row that would close the finding>>",
                  "- Interim handling: <<FILL what the plan assumes if the user does not answer, and where the assumption is recorded>>",
                  "- Resolution: OPEN", ""]
    out.write_text("\n".join(lines), encoding="utf-8")
    print("WROTE %s (%d finding(s) with holes to fill)" % (out, len(found)))
    return 0


BLOCK = re.compile(r"(?m)^### (SR-\d{3}) \[(\w+)\] (.+)$")


def parse(text):
    blocks = []
    matches = list(BLOCK.finditer(text))
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        body = text[match.end():end]
        fields = {}
        for name in FIELDS:
            found = re.search(r"(?m)^- %s: (.*?)(?=\n- [A-Z][^\n:]*: |\n### |\Z)" % re.escape(name), body, re.S)
            fields[name] = found.group(1).strip() if found else None
        blocks.append({"id": match.group(1), "severity": match.group(2), "title": match.group(3), "fields": fields})
    return blocks


def action_check(args):
    text = Path(args.report).read_text(encoding="utf-8")
    blocks = parse(text)
    errors = []
    if not blocks:
        errors.append("no finding block '### SR-nnn [Severity] title' found")
    seen = set()
    for block in blocks:
        ident = block["id"]
        if ident in seen:
            errors.append("%s is duplicated" % ident)
        seen.add(ident)
        if block["severity"] not in SEVERITIES:
            errors.append("%s severity %r is not one of %s" % (ident, block["severity"], ", ".join(SEVERITIES)))
        for name in FIELDS:
            value = block["fields"][name]
            if value is None:
                errors.append("%s lacks the field '%s'" % (ident, name))
            elif HOLE in value:
                errors.append("%s field '%s' still has a hole" % (ident, name))
        for name, minimum in (("Why it matters for the SVA", 60), ("Risk if the specification is not updated", 60), ("Information requested", 30)):
            value = block["fields"].get(name)
            if value and HOLE not in value and len(value) < minimum:
                errors.append("%s field '%s' is too short to be a reason (%d characters, minimum %d, R-036)" % (ident, name, len(value), minimum))
        owner = (block["fields"].get("Owner") or "").split("(")[0].strip().lower()
        if block["fields"].get("Owner") and owner not in OWNERS:
            errors.append("%s owner %r is not one of %s (R-036)" % (ident, owner, ", ".join(OWNERS)))
        resolution = (block["fields"].get("Resolution") or "").split("(")[0].strip().upper()
        if block["fields"].get("Resolution") and resolution not in RESOLUTIONS:
            errors.append("%s resolution %r is not one of %s" % (ident, resolution, ", ".join(RESOLUTIONS)))
    if HOLE in re.sub(r"(?m)^### .*$", "", text.split("## Findings")[0]):
        errors.append("the summary still has a hole")
    for error in errors:
        print("ERROR %s" % error)
    print("FINDINGS: %d" % len(blocks))
    print("RESULT: %s (%d error(s))" % ("FAIL" if errors else "PASS", len(errors)))
    return 1 if errors else 0


def action_status(args):
    blocks = parse(Path(args.report).read_text(encoding="utf-8"))
    table = {}
    unresolved = []
    for block in blocks:
        resolution = (block["fields"].get("Resolution") or "OPEN").split("(")[0].strip().upper()
        table[(block["severity"], resolution)] = table.get((block["severity"], resolution), 0) + 1
        if block["severity"] == "Blocker" and resolution in ("OPEN",):
            unresolved.append(block["id"])
    for (severity, resolution), n in sorted(table.items(), key=lambda kv: (SEVERITIES.index(kv[0][0]) if kv[0][0] in SEVERITIES else 9, kv[0][1])):
        print("%-8s %-20s %d" % (severity, resolution, n))
    if unresolved:
        print("BLOCKERS OPEN: %s (no property may rest on them until the user answers or accepts the interim assumption, R-037)" % ", ".join(unresolved))
    print("RESULT: %s" % ("OPEN BLOCKERS" if unresolved else "NO OPEN BLOCKER"))
    return 1 if unresolved else 0


def main():
    parser = argparse.ArgumentParser(description="Review a design specification for formal verification.")
    sub = parser.add_subparsers(dest="action", required=True)
    sc = sub.add_parser("scan", help="scan a specification for review candidates")
    sc.add_argument("spec")
    sc.add_argument("--json", help="write the candidates as JSON")
    ini = sub.add_parser("init", help="write a review report skeleton from a scan")
    ini.add_argument("--scan", required=True, help="JSON written by scan --json")
    ini.add_argument("--out", required=True)
    ini.add_argument("--title", default="design")
    ini.add_argument("--spec-name", default="specification")
    ini.add_argument("--date", default="YYYY-MM-DD")
    ini.add_argument("--force", action="store_true")
    ck = sub.add_parser("check", help="check a review report")
    ck.add_argument("report")
    st = sub.add_parser("status", help="count findings by severity and resolution")
    st.add_argument("report")
    args = parser.parse_args()
    return {"scan": action_scan, "init": action_init, "check": action_check, "status": action_status}[args.action](args)


if __name__ == "__main__":
    sys.exit(main())
