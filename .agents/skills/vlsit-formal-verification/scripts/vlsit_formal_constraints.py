"""R-053 preflight for force and assumptions outside the formal DUT boundary."""

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path

from vlsit_sva_lint import balanced_end, clean_text, line_of, split_top


SV = {".sv", ".svh", ".v", ".vh"}
CONSTRAINT = re.compile(r"\b(?P<kind>assume|restrict)\b\s*(?:property\s*)?(?P<opening>\()?")
FORCE = re.compile(r"\bforce\b|\b(?:uvm_hdl_force|uvm_hdl_force_time|uvm_hdl_deposit)\s*\(")
DIRECTIVE = re.compile(r"(?im)(?:^|[;{\"'])\s*(?:force|deposit|assume|restrict|cutpoint|set_constant)\b")
NUMBER = re.compile(r"(?i)(?:\d[\d_]*)?'(?:s?[bodh][0-9a-fxz?_]+|[01xz]\b)|\b\d[\d_]*(?:\.\d[\d_]*)?\b")
REFERENCE = re.compile(r"(?<![\w$])(?:\$root\s*\.\s*)?[A-Za-z_]\w*(?:\s*\.\s*[A-Za-z_]\w*|::[A-Za-z_]\w*)*")
INCLUDE = re.compile(r'(?m)^[ \t]*`include[ \t]+"([^"\r\n]+)"')
WORDS = set("posedge negedge edge disable iff and or not intersect throughout within if else "
            "inside matches until until_with s_until s_until_with implies nexttime s_nexttime "
            "always s_always eventually s_eventually strong weak first_match int integer bit logic "
            "signed unsigned byte shortint longint".split())


def boundary(facts):
    if facts is None:
        return set(), set(), set()
    ports = facts["ports"]
    inputs = {p["name"] for p in ports if p["direction"].strip().lower() in ("input", "in")}
    outputs = {p["name"] for p in ports if p["direction"].strip().lower() in ("output", "out")}
    parameters = facts.get("parameters", {})
    constants = set(parameters) if isinstance(parameters, dict) else {p["name"] for p in parameters}
    return inputs, outputs, constants


def top_ports(text, top):
    if not top:
        return None
    clean = clean_text(text)
    module = re.search(r"\bmodule\s+" + re.escape(top) + r"\b\s*", clean)
    if not module:
        return None
    header = clean[module.end():]
    parameters = re.match(r"#\s*\(", header)
    if parameters:
        param_end = balanced_end(header, parameters.end() - 1)
        if param_end < 0:
            return {}
        header = header[param_end + 1:].lstrip()
    if not header.startswith("("):
        return {}
    end = balanced_end(header, 0)
    ports = {}
    direction = None
    for entry in split_top(header[1:end], ",") if end >= 0 else []:
        declaration = split_top(entry, "=")[0].strip()
        port_kind = re.match(r"(input|output|inout|ref)\b", declaration)
        if port_kind:
            direction = port_kind.group()
        name = re.search(r"([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*$", declaration)
        if name:
            ports[name.group(1)] = direction
    return ports


def constraint_findings(text, top, facts, ports=None):
    clean = clean_text(text)
    inputs, outputs, constants = boundary(facts)
    if ports is not None:
        inputs = {name for name in inputs if name in ports and ports[name] in ("input", None)}
        outputs = {name for name in outputs if name in ports and ports[name] in ("output", None)}
    module_tokens = iter(re.finditer(r"\bmodule\s+([A-Za-z_]\w*)|\bendmodule\b", clean))
    next_module = next(module_tokens, None)
    scope = None
    for match in FORCE.finditer(clean):
        yield line_of(clean, match.start()), "force or backdoor override"
    for match in CONSTRAINT.finditer(clean):
        line = line_of(clean, match.start())
        while next_module is not None and next_module.start() < match.start():
            scope = next_module.group(1)
            next_module = next(module_tokens, None)
        opening = match.start("opening")
        closing = balanced_end(clean, opening) if opening >= 0 else -1
        if match["kind"] == "restrict" or closing < 0:
            yield line, "restrict or unresolved assume syntax"
            continue
        body = NUMBER.sub(" ", clean[opening + 1:closing])
        normalized = body.replace("|=>", "|->")
        antecedent = split_top(normalized, "|->")
        implication = len(antecedent[0]) if len(antecedent) == 2 else -1
        allowed_root = "$root." + top + "." if top else ""
        unresolved = set()
        for reference in REFERENCE.finditer(body):
            name = re.sub(r"\s+", "", reference.group())
            if name in WORDS:
                continue
            if allowed_root and name.startswith(allowed_root):
                name = name[len(allowed_root):]
            elif not top or scope != top or "." in name or name.startswith("$root"):
                unresolved.add(name)
                continue
            if name in inputs or name in constants:
                continue
            if name in outputs and reference.start() < implication:
                continue
            unresolved.add(name)
        if unresolved:
            yield line, "assumption uses non-input or unresolved reference(s): " + ", ".join(sorted(unresolved))


def audit(paths, top=None, facts=None, command=None):
    """Collect stable locations tied to the exact source bytes."""
    pending = sorted({Path(p).resolve() for p in paths})
    search = {path.parent for path in pending}
    sources = []
    visited = set()
    for path in pending:
        if path in visited:
            continue
        visited.add(path)
        data, suffix = path.read_bytes(), path.suffix.lower()
        sources.append((str(path), data, suffix))
        if suffix in SV:
            text = data.decode("utf-8-sig")
            clean = clean_text(text)
            for match in INCLUDE.finditer(text):
                if not clean[match.start():match.start(1)].lstrip().startswith("`include"):
                    continue
                local = (path.parent / match.group(1)).resolve()
                matches = [local] if local.is_file() else sorted({(root / match.group(1)).resolve() for root in search
                                                                  if (root / match.group(1)).is_file()})
                if len(matches) != 1:
                    raise ValueError(f"R-053 cannot resolve include {match.group(1)!r} in {path}; supply its source")
                pending.append(matches[0])
    if command:
        sources.append(("<command-template>", command.encode("utf-8"), ".cmd"))
    ports = next((parsed for _, data, suffix in sources if suffix in SV
                  for parsed in [top_ports(data.decode("utf-8-sig"), top)] if parsed is not None), None)
    findings = []
    for name, data, suffix in sources:
        text = data.decode("utf-8-sig")
        if suffix in SV:
            locations = constraint_findings(text, top, facts, ports)
        else:
            text = re.sub(r"(?m)^\s*(?:#|//)[^\n]*", lambda m: re.sub(r"[^\n]", " ", m.group()), text)
            locations = ((line_of(text, m.start()), "tool-side override or assumption") for m in DIRECTIVE.finditer(text))
        for line, reason in locations:
            findings.append({"file": name, "line": line, "sha256": hashlib.sha256(data).hexdigest(), "reason": reason})
    return findings


def read_facts(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig")) if path else None


def authorize(findings, approval_path=None):
    """Return the diagnostic approval or refuse before the tool can run."""
    if not approval_path:
        if findings:
            detail = "; ".join(f"{item['file']}:{item['line']} {item['reason']}" for item in findings)
            raise ValueError("R-053 requires prior user approval: " + detail)
        return None
    try:
        record = json.loads(Path(approval_path).read_text(encoding="utf-8-sig"))
        if record["decision"] != "approved":
            raise ValueError("the user decision is not approved")
        for field in ("approved_by", "evidence", "reason", "alternatives", "impact", "scope"):
            if not record[field].strip():
                raise ValueError("missing " + field)
        approved = datetime.datetime.fromisoformat(record["approved_at"].replace("Z", "+00:00"))
        if approved.utcoffset() is None or approved >= datetime.datetime.now(datetime.timezone.utc):
            raise ValueError("approval needs a timezone and must precede execution")
        sites = {(item["file"], item["line"], item["sha256"]) for item in record["sites"]}
        for item in findings:
            if (item["file"], item["line"], item["sha256"]) not in sites:
                raise ValueError(f"unapproved or changed site {item['file']}:{item['line']}")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        raise ValueError("R-053 invalid diagnostic approval: " + str(error)) from error
    return record


def diagnostic(data):
    return (data.get("signoff_eligible") is False or "constraint_exception" in data
            or any(row.get("status") == "DIAGNOSTIC" for row in data.get("results", [])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--top", help="formal elaboration top or wrapper name")
    parser.add_argument("--facts", help="reviewed specification ports and parameters")
    parser.add_argument("--command-template")
    args = parser.parse_args()
    try:
        findings = audit(args.files, args.top, read_facts(args.facts), args.command_template)
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("R-053 invalid checker input: " + str(error), file=sys.stderr)
        return 2
    print(json.dumps(findings, indent=2))
    return int(bool(findings))


if __name__ == "__main__":
    sys.exit(main())
