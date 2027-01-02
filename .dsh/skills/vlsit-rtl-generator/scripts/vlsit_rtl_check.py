#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_rtl_check.py
# Function : check SystemVerilog RTL against the mechanical rules of VLSIT_RTL_Design_Rule.md v2
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check design RTL files against the VLSIT RTL rules (v2) that a script can decide.

Actions:
  check <path>...   check .sv files (a folder is searched recursively); print findings by rule ID
                    --top M          the top module of the IP: it holds connections only (HIE-02, repeat for several).
                    --ip-name NAME   compare the top against m_<ip> using the specification's ip_name.
                                     Without it, a module that no other checked file instantiates and that has a
                                     child in the checked files is taken as the top; with several, the largest tree is the
                                     top and the others are reported as WARN.
                    --existing-rtl   compatibility flag for existing RTL; HIE-02 remains an error
  coverage          list which rule IDs this script checks, which need lint, which stay manual

Findings are ERROR (a MUST / MUST NOT rule is broken), WARN (a heuristic or a SHOULD rule) or
INFO (a review item). The report ends with one line per rule ID that was checked, so the final
report to the designer can cite rules by ID.

The script reads text only; it is not a parser. It removes comments and strings, then applies
patterns line by line, so it can miss problems that lint or a person must find (see `coverage`).

Exit codes: 0 no ERROR, 1 at least one ERROR, 2 bad input (message last).

Standard library only. Text files are read as UTF-8.

Examples:
  vlsit_rtl_check.py check Output/my_ip
  vlsit_rtl_check.py check m_alu.sv m_top.sv --report Output/rule_report.md
  vlsit_rtl_check.py check Output/my_ip --top m_my_ip --ip-name my_ip
  vlsit_rtl_check.py coverage
"""
import argparse
import re
import sys
from collections import OrderedDict
from pathlib import Path

ABBREV = {  # NAM-08 table: full word -> abbreviation
    "address": "addr", "next": "nxt", "counter": "cnt", "enable": "en", "clock": "clk", "request": "req",
    "response": "resp", "select": "sel", "status": "sts", "transmit": "tx", "receive": "rx", "pointer": "ptr",
    "length": "len", "error": "err", "divider": "div", "arbiter": "arb", "priority": "prio", "decoder": "dec",
    "encoder": "enc", "maximum": "max", "minimum": "min", "number": "num", "interrupt": "int",
    "configuration": "config", "configure": "config", "reset": "rst", "acknowledge": "ack", "command": "cmd",
    "control": "ctrl", "write": "wr", "read": "rd", "buffer": "buf", "index": "idx", "source": "src",
    "destination": "dst", "frequency": "freq", "threshold": "thr", "grant": "gnt", "multiplexer": "mux",
    "parity": "par",
}
PROTOCOL_PREFIX = re.compile(r"^(i|o|io)_(apb|axi|axil)_")
SYSTEM_OK = {"bits", "clog2", "unsigned", "countones", "onehot", "onehot0", "size", "high", "low", "left", "right"}
KEYWORDS = set("""module endmodule input output inout wire logic reg parameter localparam assign always_ff always_comb
always_latch always begin end if else case casez casex endcase default for generate endgenerate genvar int integer
posedge negedge typedef enum function endfunction automatic return unique priority""".split())

# rule ID -> how it is covered: "script", "lint" or "manual", with a short meaning (used by `coverage`)
COVERAGE = OrderedDict([
    ("SCP-01", ("script", "no testbench/verification constructs (also P14, P19)")),
    ("NAM-TBL", ("script", "naming table of section 2: module, ports, reg_/w_, PARA_/LPARA_, types, enums, u_, gen_, p_com_/p_ff_")),
    ("NAM-07", ("script", "every defined name is at most 30 characters")),
    ("NAM-08", ("script", "full words from the abbreviation table (warning, heuristic)")),
    ("NAM-01", ("manual", "zero-based indices of replicated names")),
    ("NAM-05", ("manual", "active-low non-reset signals end in _n")),
    ("TYP-02", ("script", "input wire / output logic / inout wire")),
    ("TYP-01", ("script", "no signed or two-state hardware types (P21, P22)")),
    ("TYP-03", ("lint", "undeclared identifiers (P5); no `default_nettype directive (R-038, P36)")),
    ("PAR-01", ("script", "parameter logic [31:0] PARA_*, localparam logic [31:0] LPARA_* in the parameter port list")),
    ("PAR-02", ("script", "three comment lines above every parameter")),
    ("PAR-03", ("script", "magic numbers (P10) as warnings")),
    ("ENM-01", ("script", "logic-based enum with explicit values, *_type_def")),
    ("ENM-03", ("script", "FSM case has a default (recovery state)")),
    ("ENM-04", ("script", "FSM state signal names")),
    ("ENM-05", ("script", "FSM state members ENUM_ST_*")),
    ("COM-01", ("manual", "one process owns each output")),
    ("COM-02", ("script", "every signal assigned in an always_comb has an unconditional default (heuristic, see COM-07)")),
    ("COM-07", ("script", "no inferred latch: a signal assigned only inside if / case of an always_comb is an error; lint LATCH is an error")),
    ("COM-03", ("script", "every case has default; no casex")),
    ("COM-04", ("script", "'x only in the default of a full casez")),
    ("R-019", ("script", "no if / else-if chain with three or more conditions: use case or casez")),
    ("COM-05", ("lint", "no combinational loops (P23)")),
    ("COM-06", ("script", "functions are automatic and read only their arguments, locals and parameters (P34); P9 side effects stay manual")),
    ("COM-12", ("script", "literal vector/array bounds checked, dynamic and parameterized access requires evidence (P35)")),
    ("P34", ("script", "no function reading a module signal by name, no task")),
    ("P35", ("script", "out-of-range index or full slice, see COM-12")),
    ("P38", ("script", "no bit-select or part-select directly on a function call result")),
    ("P36", ("script", "no `default_nettype directive; same check as R-038")),
    ("R-102", ("script", "RTL reads the same in simulation, synthesis and equivalence checking: P34 and COM-12 by script; an equivalence-tool read log is reviewed by hand")),
    ("ARI-01", ("lint", "explicit operand sizes (width warnings)")),
    ("ARI-04", ("script", "for loop index is an int declared in the for header")),
    ("ARI-06", ("script", "no case or wildcard equality in synthesizable RTL")),
    ("ARI-05", ("script", "no remainder operator in synthesizable RTL")),
    ("SEQ-01", ("script", "always_ff, nonblocking, one clock per process")),
    ("SEQ-02", ("manual", "next-state in always_comb, registered in always_ff")),
    ("SEQ-04", ("manual", "control and valid state are reset")),
    ("RST-01", ("manual", "one reset style per process")),
    ("RST-02", ("manual", "reset synchronizers in dedicated modules")),
    ("CLK-01", ("manual", "CDC structures (P28)")),
    ("HIE-01", ("script", "one module per file, file name equals module name")),
    ("HIE-02", ("script", "the IP top is named m_<ip> and holds connections only (R-109)")),
    ("HIE-03", ("script", "named connections only (P13)")),
    ("HIE-05", ("script", "genvar declared in the generate-for header")),
    ("FIL-01", ("script", "file header fields")),
    ("FIL-02", ("script", "ANSI module declaration")),
    ("FIL-03", ("script", "no tab characters (P29)")),
    ("SEC-8.1", ("script", "timescale 1ns/1ps is present")),
    ("CMT-01", ("script", "a comment before every process and instance (warning)")),
    ("CMT-05", ("script", "comment lines of at most 100 characters")),
    ("P1", ("script", "no delay controls")), ("P2", ("script", "no initial")), ("P3", ("script", "no casex")),
    ("P4", ("script", "no defparam")), ("P6", ("script", "no plain always")), ("P7", ("script", "no always_latch; no latch inferred by an always_comb (see COM-07)")),
    ("P11", ("script", "no package, import, interface")), ("P12", ("script", "no `define / `undef")),
    ("P13", ("script", "no positional or .* connections")), ("P14", ("script", "no testbench system tasks")),
    ("P17", ("script", "inout only in pad/IO modules (warning)")), ("P18", ("script", "commented-out code (warning)")),
    ("P19", ("script", "no SVA in RTL")), ("P20", ("script", "no reg / wire / integer declarations")),
    ("P21", ("script", "no bit, byte, shortint, int, longint outside for headers")),
    ("P22", ("script", "no signed")), ("P24", ("script", "no 'z outside pad modules")),
    ("P25", ("script", "no synthesis pragmas")), ("P26", ("script", "no hierarchical references, force, fork ...")),
    ("P27", ("script", "no real, string, event, class, queues")),
    ("P5", ("lint", "implicit nets")), ("P8", ("lint", "multiple drivers")), ("P9", ("manual", "function side effects")),
    ("P15", ("manual", "clock gating by logic")), ("P16", ("manual", "both-edge state")),
    ("P23", ("lint", "combinational loops")), ("P28", ("manual", "logic around synchronizers")),
    ("PRT-01", ("manual", "protocol port names")), ("SCP-02", ("manual", "synthesis environment record")),
    ("CHK-11", ("manual", "tapeout checklist of section 11")),
    ("NAM-09", ("script", "cell and macro instances are named u_dont_touch_<function>")),
    ("NAM-10", ("manual", "group prefixes of integration boundary ports")),
    ("FIL-05", ("script", "port list aligned in columns: direction, type, width, name")),
    ("FIL-06", ("script", "ports declared in functional groups with a comment per group")),
    ("FIL-04", ("script", "if / else branch statements on their own line, no alignment after the condition")),
    ("R-027", ("script", "only exception: simulation branch of VLSIT_SYNTHESIS, reported as WARN")),
    ("R-032", ("script", "cell model module name uses VLSIT_CELL_<FUNCTION>")),
    ("R-103", ("script", "version register ports i_<prefix>_version_ver_major/minor are connected on every CSR instance and driven by an m_vlsit_tie output; the version question to the designer is manual")),
    ("R-068", ("manual", "cell-model ports use permitted library pin names; the checker reports that ordinary naming checks are skipped")),
    ("R-069", ("script", "cell-model header identifies synthesizable RTL and use of the real synthesis-library cell")),
    ("R-040", ("manual", "generated CSR files are stored in csr and included in the full RTL rule check and lint")),
    ("R-077", ("script", "output of an APB-CSR-Generator older than 2.0 is not rule-checked; reported as WARN")),
    ("R-035", ("script", "one-bit declarations do not use a one-bit numeric range such as [0:0]")),
    ("R-071", ("script", "single-bit selections do not use a redundant [i:i] range")),
    ("R-072", ("script", "no unused internal signal, localparam or type")),
    ("R-038", ("script", "no `default_nettype directive in design RTL; undeclared identifiers are found by lint (TYP-03, P5)")),
    ("R-036", ("script", "the always_ff that assigns an FSM current state holds that register only")), ("ENM-06", ("script", "FSM current-state register in its own always_ff (rule file): same check as R-036")),
    ("TYP-06", ("script", "no redundant declaration (rule file): same checks as R-035, R-071 and R-072")), ("P30", ("script", "one-bit ranges and unused internal declarations (rule file): same checks as R-035, R-071 and R-072")),
    ("TYP-07", ("script", "detects literal ascending ranges and common [0:N] declarations on declaration lines; other symbolic or multiline dimensions need review (P31)")),
    ("COM-09", ("script", "logical operators in value-producing expressions; reported under this canonical ID (P32)")),
    ("COM-10", ("script", "logical operators are restricted to conditions; covered by the COM-09 scan (P32)")),
    ("COM-11", ("script", "selection nesting depth is at most four in processes and functions (P33)")),
    ("COM-13", ("script", "a signal of a process is assigned by one top-level selection statement only, not by several independent statements (P37, skill rule R-107)")),
])


class Findings:
    def __init__(self):
        self.items = []
        self.checked = set()

    def add(self, level, rule, path, line, message):
        self.items.append((level, rule, path, line, message))

    def mark(self, *rules):
        self.checked.update(rules)


# ----------------------------------------------------------------- text helpers

def strip_code(text):
    """Return (code, comments): code has comments and string contents blanked (same length, same lines)."""
    out = []
    comments = {}
    i, n, line = 0, len(text), 1
    while i < n:
        c = text[i]
        two = text[i:i + 2]
        if two == "//":
            j = text.find("\n", i)
            j = n if j < 0 else j
            comments.setdefault(line, []).append(text[i:j])
            out.append(" " * (j - i))
            i = j
        elif two == "/*":
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            chunk = text[i:j]
            for k, part in enumerate(chunk.split("\n")):
                comments.setdefault(line + k, []).append(part)
            out.append(re.sub(r"[^\n]", " ", chunk))
            line += chunk.count("\n")
            i = j
        elif c == '"':
            j = i + 1
            while j < n and text[j] != '"' and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            out.append('"' + " " * max(0, j - i - 1) + ('"' if j < n and text[j] == '"' else ""))
            i = j + 1
        else:
            out.append(c)
            if c == "\n":
                line += 1
            i += 1
    return "".join(out), comments


def line_of(code, index):
    return code.count("\n", 0, index) + 1


def match_paren(code, start):
    """Index of the ')' that closes the '(' at start, or -1."""
    depth = 0
    for i in range(start, len(code)):
        if code[i] == "(":
            depth += 1
        elif code[i] == ")":
            depth -= 1
            if depth == 0:
                return i
    return -1


def split_top(text, sep=","):
    parts, depth, cur = [], 0, []
    for ch in text:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == sep and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return parts


def stmt_end(code, i):
    """Index just after the statement that starts at or after i: a begin/end block, an if chain, a
    case, a for loop or a simple statement ending in ';'."""
    n = len(code)
    while i < n and code[i].isspace():
        i += 1
    if code.startswith("begin", i) and not code[i + 5:i + 6].isalnum():
        depth = 0
        for m in re.finditer(r"\b(begin|end)\b", code[i:]):
            depth += 1 if m.group(1) == "begin" else -1
            if depth == 0:
                return i + m.end()
        return n
    m = re.match(r"(?:unique0?\s+|priority\s+)?if\b", code[i:])
    if m:
        return if_chain(code, i + m.end())[0]
    if re.match(r"(?:unique0?\s+|priority\s+)?case[zx]?\b", code[i:]):
        depth = 0
        for t in re.finditer(r"\b(case[zx]?|endcase)\b", code[i:]):
            depth += 1 if t.group(1) != "endcase" else -1
            if depth == 0:
                return i + t.end()
        return n
    if re.match(r"for\b", code[i:]):
        p = code.find("(", i)
        q = match_paren(code, p) if p >= 0 else -1
        return stmt_end(code, q + 1) if q >= 0 else n
    j = code.find(";", i)
    return n if j < 0 else j + 1


def if_chain(code, pos):
    """pos is just after an 'if' keyword. Return (end index, [condition texts]) of the whole
    if / else if / else chain."""
    conds = []
    while True:
        p = code.find("(", pos)
        q = match_paren(code, p) if p >= 0 else -1
        if q < 0:
            return len(code), conds
        conds.append(code[p + 1:q])
        end = stmt_end(code, q + 1)
        m = re.match(r"\s*else\b", code[end:])
        if not m:
            return end, conds
        k = end + m.end()
        m2 = re.match(r"\s*(?:unique0?\s+|priority\s+)?if\b", code[k:])
        if m2:
            pos = k + m2.end()
            continue
        return stmt_end(code, k), conds


def comb_blocks(code):
    """Yield (start index, body start, body end) of every always_comb statement."""
    for m in re.finditer(r"\balways_comb\b", code):
        yield m.start(), m.end(), stmt_end(code, m.end())


ASSIGN_LHS = re.compile(r"([A-Za-z_]\w*)((?:\s*\[[^\]]*\])*)\s*=(?!=)")


def assigned_names(text, skip):
    names = set()
    for m in ASSIGN_LHS.finditer(text):
        before = text[max(0, m.start() - 1):m.start()]
        if before in ("<", ">", "!", "=", ".", "'"):
            continue
        if m.group(1) not in skip:
            names.add(m.group(1))
    return names


def check_comb_defaults(code, name, f):
    """COM-07: every signal assigned in an always_comb is assigned unconditionally at the top level of
    the process (a default). A signal assigned only inside if / case would hold its value on the other
    paths, which infers a latch."""
    f.mark("COM-07", "COM-02", "P7")
    for start, i, end in comb_blocks(code):
        body = code[i:end]
        skip = set(re.findall(r"\bfor\s*\(\s*int\s+(\w+)", body))
        text = body.strip()
        if text.startswith("begin"):
            text = re.sub(r"^begin\s*(:\s*\w+)?", "", text, count=1)
            text = re.sub(r"\bend\s*$", "", text)
        top, nested = set(), set()
        pos, n = 0, len(text)
        while pos < n:
            while pos < n and text[pos].isspace():
                pos += 1
            if pos >= n:
                break
            stop = stmt_end(text, pos)
            stmt = text[pos:stop]
            if re.match(r"(?:unique0?\s+|priority\s+)?(?:if|case[zx]?|for)\b|begin\b", stmt):
                nested |= assigned_names(stmt, skip)
            else:
                top |= assigned_names(stmt, skip)
            pos = max(stop, pos + 1)
        for sig in sorted(nested - top):
            f.add("ERROR", "COM-07", name, line_of(code, start),
                  "'%s' is assigned only inside if / case of an always_comb: assign a default at the top of the "
                  "process or a latch is inferred (COM-07, COM-02, P7)" % sig)


RESET_COND = re.compile(r"\s*(?:!|~)\s*i_rst_n\w*\s*$|\s*i_rst_n\w*\s*==\s*1'b0\s*$")

NB_ASSIGN = re.compile(r"^\s*([A-Za-z_]\w*)\s*(?:\[[^;]*?\])*\s*<=(.*?);\s*$", re.S)
PARAM_TOKEN = re.compile(r"\b(?:L?PARA_\w+)\b")
ONE_CONST = re.compile(r"^\s*(?:1'b1|1'h1|'1|1)\s*$")
ZERO_CONST = re.compile(r"^\s*(?:1'b0|1'h0|'0|0|\d+'[bdh]0+)\s*$")


def ff_walk(text, conds, out):
    """Collect (register, right-hand side, [enclosing conditions]) of every non-blocking assignment
    in a sequential statement list. Conditions of if / else branches are kept as text."""
    pos, n = 0, len(text)
    while pos < n:
        while pos < n and text[pos].isspace():
            pos += 1
        if pos >= n:
            break
        stop = stmt_end(text, pos)
        stmt = text[pos:stop]
        m_if = re.match(r"(?:unique0?\s+|priority\s+)?if\b", stmt)
        if m_if:
            k = m_if.end()
            prev = []
            while True:
                p = stmt.find("(", k)
                q = match_paren(stmt, p) if p >= 0 else -1
                if q < 0:
                    break
                cond = stmt[p + 1:q]
                e = stmt_end(stmt, q + 1)
                ff_walk(stmt[q + 1:e], conds + prev + [cond], out)
                prev = prev + ["!(" + cond + ")"]
                m_else = re.match(r"\s*else\b", stmt[e:])
                if not m_else:
                    break
                k2 = e + m_else.end()
                m_eif = re.match(r"\s*(?:unique0?\s+|priority\s+)?if\b", stmt[k2:])
                if m_eif:
                    k = k2 + m_eif.end()
                    continue
                ff_walk(stmt[k2:stmt_end(stmt, k2)], conds + prev, out)
                break
        elif re.match(r"(?:unique0?\s+|priority\s+)?case[zx]?\b", stmt):
            p = stmt.find("(")
            q = match_paren(stmt, p) if p >= 0 else -1
            k = q + 1 if q >= 0 else len(stmt)
            while k < len(stmt):
                while k < len(stmt) and stmt[k].isspace():
                    k += 1
                if stmt.startswith("endcase", k) or k >= len(stmt):
                    break
                depth, c = 0, k
                while c < len(stmt):
                    ch = stmt[c]
                    if ch in "([{":
                        depth += 1
                    elif ch in ")]}":
                        depth -= 1
                    elif ch == ":" and depth == 0 and stmt[c + 1:c + 2] != ":" and stmt[c - 1:c] != ":":
                        break
                    c += 1
                if c >= len(stmt):
                    break
                e = stmt_end(stmt, c + 1)
                ff_walk(stmt[c + 1:e], conds + ["case"], out)
                k = max(e, c + 1)
        elif re.match(r"begin\b", stmt):
            inner = re.sub(r"^begin\s*(:\s*\w+)?", "", stmt, count=1)
            inner = re.sub(r"\bend\s*$", "", inner)
            ff_walk(inner, conds, out)
        elif re.match(r"for\b", stmt):
            p = stmt.find("(")
            q = match_paren(stmt, p) if p >= 0 else -1
            if q >= 0:
                ff_walk(stmt[q + 1:], conds + ["for"], out)
        else:
            m = NB_ASSIGN.match(stmt)
            if m:
                out.append((m.group(1), m.group(2), conds))
        pos = max(stop, pos + 1)


def param_only(text):
    """True when an expression holds parameters and literals only (an elaboration-time constant)."""
    t = PARAM_TOKEN.sub(" ", text)
    t = re.sub(r"\d+'[sS]?[bodhBODH][0-9a-fA-F_xXzZ?]+|'[01xXzZ]|\b\d+\b|\$clog2|\$bits|\b(?:int|unsigned|logic)\b", " ", t)
    return PARAM_TOKEN.search(text) is not None and re.search(r"[A-Za-z_]", t) is None


def split_and(text):
    parts, depth, cur, i = [], 0, [], 0
    while i < len(text):
        ch = text[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if depth == 0 and text.startswith("&&", i):
            parts.append("".join(cur)); cur = []; i += 2; continue
        cur.append(ch); i += 1
    parts.append("".join(cur))
    return parts


def strip_parens(t):
    t = t.strip()
    while t.startswith("(") and match_paren(t, 0) == len(t) - 1:
        t = t[1:-1].strip()
    return t


def param_guards(cond):
    """Elaboration-time constant parts of a branch condition (normalized text), for example
    'PARA_X==32'd1' from '(PARA_X == 32'd1) && i_cmd', or '!(PARA_X==32'd1)' for its else branch."""
    neg = cond.startswith("!(") and match_paren(cond, 1) == len(cond) - 1
    inner = strip_parens(cond[2:-1]) if neg else cond
    if neg:
        return ["!(" + re.sub(r"\s+", "", strip_parens(inner)) + ")"] if param_only(inner) else []
    return [re.sub(r"\s+", "", strip_parens(p)) for p in split_and(inner) if param_only(p)]


def complementary(guards):
    """True when one load is guarded by a constant condition and another load by its negation, so
    that every build has a load (for example '== 1' in one branch and '!= 1' in another)."""
    flat = {g for gs in guards for g in gs}
    for g in flat:
        if "!(" + g + ")" in flat or g.replace("!=", "==") in flat and "!=" in g or \
           g.replace("==", "!=") in flat and "==" in g:
            return True
    return False


def check_ff_load(code, name, f):
    """R-100: every register that a sequential process resets must have a load path outside the reset
    branch that exists in every parameter configuration. A register whose only loads are guarded by a
    PARA_/LPARA_ condition keeps its reset value in the builds where the condition is false: Design
    Compiler infers a latch (ELAB-395 / ELAB-978 'always_ff contains a latch') and yosys turns it into
    an undriven constant without a message. A register that is only ever set to 1 outside reset is a
    set-only register: as a pulse it sticks at 1 after the first event."""
    f.mark("R-100")
    for m in re.finditer(r"\balways_ff\b", code):
        at = re.match(r"\s*@\s*\(", code[m.end():])
        if not at:
            continue
        q = match_paren(code, m.end() + at.end() - 1)
        if q < 0:
            continue
        body = code[q + 1:stmt_end(code, q + 1)].strip()
        if body.startswith("begin"):
            body = re.sub(r"^begin\s*(:\s*\w+)?", "", body, count=1)
            body = re.sub(r"\bend\s*$", "", body)
        mi = re.match(r"\s*if\s*\(", body)
        if not mi:
            continue
        p = mi.end() - 1
        qq = match_paren(body, p)
        if qq < 0 or not RESET_COND.match(body[p + 1:qq]):
            continue
        r_end = stmt_end(body, qq + 1)
        reset_out, act_out = [], []
        ff_walk(body[qq + 1:r_end], [], reset_out)
        m_else = re.match(r"\s*else\b", body[r_end:])
        if m_else:
            ff_walk(body[r_end + m_else.end():], [], act_out)
        reset_regs = {r for r, _, _ in reset_out}
        loads = {}
        for reg, rhs, conds in act_out:
            loads.setdefault(reg, []).append((rhs, conds))
        line = line_of(code, m.start())
        for reg in sorted(reset_regs):
            lst = loads.get(reg, [])
            if not lst:
                f.add("ERROR", "R-100", name, line,
                      "'%s' is assigned only in the reset branch: a register without a load path is a latch for "
                      "Design Compiler (ELAB-395); load it in every clock or remove it (R-100)" % reg)
                continue
            guards = [[g for c in conds for g in param_guards(c)] for _, conds in lst]
            if all(guards) and not complementary(guards):
                params = sorted({t for gs in guards for g in gs for t in PARAM_TOKEN.findall(g)})
                f.add("ERROR", "R-100", name, line,
                      "'%s' is loaded only under a parameter condition (%s): in the build where it is false the "
                      "register keeps its reset value and is inferred as a latch (DC ELAB-395); add a load that "
                      "exists in every build (a per-clock default or the reset value when the feature is off) or "
                      "move the register into the generate branch of the feature (R-100)" % (reg, ", ".join(params)))
                continue
            if all(ONE_CONST.match(rhs) for rhs, _ in lst):
                f.add("WARN", "R-100", name, line,
                      "'%s' is set to 1 outside reset but never cleared: a set-only register. A pulse needs a "
                      "per-clock default of 0 before the conditional set; a sticky flag needs the clear condition "
                      "of the specification; only a flag that the specification clears by reset alone may stay, "
                      "with that clause named in the report (R-100, R-013)" % reg)


def check_if_chains(code, name, f):
    """R-019: inside a process or a function, an if / else-if chain has at most two conditions.
    A leading reset test of a sequential process is not counted."""
    f.mark("R-019")
    ranges = []
    for m in re.finditer(r"\balways(?:_comb|_ff|_latch)?\b", code):
        i = m.end()
        if code[i:].lstrip().startswith("@"):
            p = code.find("(", i)
            q = match_paren(code, p) if p >= 0 else -1
            i = q + 1 if q >= 0 else i
        ranges.append((m.start(), stmt_end(code, i)))
    for m in re.finditer(r"\bfunction\b.*?\bendfunction\b", code, re.S):
        ranges.append((m.start(), m.end()))
    for m in re.finditer(r"\bif\b", code):
        start = m.start()
        if not any(a <= start < b for a, b in ranges):
            continue
        if re.search(r"\belse\s*(?:unique0?\s+|priority\s+)?$", code[max(0, start - 40):start]):
            continue  # an else-if continues a chain that was counted from its first if
        end, conds = if_chain(code, m.end())
        count = len(conds)
        if conds and RESET_COND.match(conds[0]):
            count -= 1
        if count >= 3:
            f.add("ERROR", "R-019", name, line_of(code, start),
                  "if / else-if chain with %d conditions: write it as case or casez (R-019)" % count)


ONE_BIT_RANGE = re.compile(r"\[\s*(\d+)\s*:\s*(\d+)\s*\]")
ONE_BIT_VARIABLE_RANGE = re.compile(r"\[\s*([A-Za-z_]\w*)\s*:\s*\1\s*\]")
DECL_SIGNAL = re.compile(r"(?m)^[ \t]*(?:logic|wire|[A-Za-z_]\w*_type_def)\b[ \t]*(?:\[[^\]\n]*\][ \t]*)?"
                         r"([A-Za-z_]\w*(?:[ \t]*\[[^\]\n]*\])*(?:[ \t]*,[ \t]*[A-Za-z_]\w*(?:[ \t]*\[[^\]\n]*\])*)*)[ \t]*;")
DECL_LPARA = re.compile(r"\blocalparam\b[^=;]*?\b(LPARA_\w+)\s*=")
DECL_TYPEDEF = re.compile(r"\}\s*([A-Za-z_]\w*_type_def)\s*;")


def check_redundant(code, name, f):
    """Check R-035 one-bit declarations, R-071 single-bit selects and R-072 unused internal declarations."""
    f.mark("R-035", "R-071", "R-072", "TYP-06", "P30")
    for m in ONE_BIT_RANGE.finditer(code):
        if m.group(1) == m.group(2):
            f.add("ERROR", "R-035", name, line_of(code, m.start()),
                  "one-bit declaration range [%s:%s]: declare a one-bit signal without a range (R-035)"
                  % (m.group(1), m.group(2)))
    for m in ONE_BIT_VARIABLE_RANGE.finditer(code):
        f.add("ERROR", "R-071", name, line_of(code, m.start()),
              "single-bit selection [%s:%s] uses a redundant range; select [%s] instead (R-071)"
              % (m.group(1), m.group(1), m.group(1)))
    declared = []
    for m in DECL_SIGNAL.finditer(code):
        for part in m.group(1).split(","):
            ident = re.match(r"\s*([A-Za-z_]\w*)", part)
            if ident:
                declared.append((ident.group(1), m.start()))
    for m in DECL_LPARA.finditer(code):
        declared.append((m.group(1), m.start()))
    for m in DECL_TYPEDEF.finditer(code):
        declared.append((m.group(1), m.start()))
    for ident, pos in declared:
        if len(re.findall(r"\b%s\b" % re.escape(ident), code)) == 1:
            f.add("ERROR", "R-072", name, line_of(code, pos),
                  "'%s' is declared but nothing uses it: remove the declaration (R-072)" % ident)


FSM_CURRENT = re.compile(r"^reg_fsm_\w+_current_state$")


def ff_assigned_names(body):
    """Names on the left of the nonblocking assignments of an always_ff body (a '<=' inside parentheses is a
    comparison of an expression, not an assignment)."""
    names = set()
    depth = 0
    for i, ch in enumerate(body):
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == "<" and body[i:i + 2] == "<=" and depth == 0:
            m = re.search(r"([A-Za-z_]\w*)(?:\s*\[[^\]]*\])*\s*$", body[:i])
            if m:
                names.add(m.group(1))
    return names


def check_fsm_ff(code, name, f):
    """R-036: the always_ff that assigns the current-state register of an FSM holds that register only: no other
    signal is assigned in the same always_ff."""
    f.mark("R-036", "ENM-06")
    for m in re.finditer(r"\balways_ff\b", code):
        i = m.end()
        if code[i:].lstrip().startswith("@"):
            p = code.find("(", i)
            q = match_paren(code, p) if p >= 0 else -1
            i = q + 1 if q >= 0 else i
        body = code[i:stmt_end(code, i)]
        names = ff_assigned_names(body)
        states = sorted(n for n in names if FSM_CURRENT.match(n))
        others = sorted(n for n in names if not FSM_CURRENT.match(n))
        if states and others:
            f.add("ERROR", "R-036", name, line_of(code, m.start()),
                  "always_ff assigns the FSM current state '%s' together with %s: give the current-state register its own "
                  "always_ff (R-036, ENM-06)" % (states[0], ", ".join("'%s'" % n for n in others[:3])))
        elif len(states) > 1:
            f.add("ERROR", "R-036", name, line_of(code, m.start()),
                  "one always_ff assigns the current state of two FSMs (%s): one always_ff per FSM (R-036, ENM-06)"
                  % ", ".join(states))


DECL_HEAD = re.compile(
    r"^\s*(?:(?:input|output|inout|parameter|localparam|typedef|function|task)\b|"
    r"(?:logic|wire|reg|bit|byte|shortint|int|integer|genvar)\b|[A-Za-z_]\w*_type_def\b)")
DIMENSION = re.compile(r"\[\s*([^:\]\n]+?)\s*:\s*([^\]\n]+?)\s*\]")


def check_dimensions(code, name, f):
    """TYP-07: flag statically recognizable ascending dimensions in declarations."""
    f.mark("TYP-07", "P31")
    for m in DIMENSION.finditer(code):
        left, right = (part.strip() for part in m.groups())
        line_start = code.rfind("\n", 0, m.start()) + 1
        line_end = code.find("\n", m.end())
        line = code[line_start:len(code) if line_end < 0 else line_end]
        if not DECL_HEAD.match(line):
            continue
        ascending = False
        left_num = re.fullmatch(r"\d+", left)
        right_num = re.fullmatch(r"\d+", right)
        if left_num and right_num:
            ascending = int(left) < int(right)
        elif left == "0" and right != "0":
            ascending = True  # Common zero-based symbolic form, e.g. [0:PARA_DEPTH-1].
        if ascending:
            f.add("ERROR", "TYP-07", name, line_of(code, m.start()),
                  "ascending dimension [%s:%s]: write dimensions MSB:LSB (TYP-07, P31)" % (left, right))


LOGICAL = re.compile(r"&&|\|\||!(?!=)")


def ternary_start(code, q):
    """Index where the condition that ends at the '?' at q starts."""
    i, depth = q - 1, 0
    while i >= 0:
        ch = code[i]
        if ch in ")]}":
            depth += 1
        elif ch in "([{":
            if depth == 0:
                return i + 1
            depth -= 1
        elif depth == 0:
            if ch in ";,:" or ch == "?":
                return i + 1
            if ch == "=" and code[i - 1:i] not in ("=", "!", "<", ">") and code[i + 1:i + 2] != "=":
                return i + 1
        i -= 1
    return 0


def condition_spans(code):
    """Spans where a logical operator is allowed: if / for / while conditions and the condition of ?:."""
    spans = []
    for m in re.finditer(r"\b(if|for|while)\b", code):
        p = code.find("(", m.end())
        if p < 0 or code[m.end():p].strip():
            continue
        q = match_paren(code, p)
        if q > p:
            spans.append((p, q + 1))
    for m in re.finditer(r"\?", code):
        j = m.start() - 1
        while j >= 0 and (code[j].isalnum() or code[j] in "_'?xzXZ"):
            j -= 1
        if "'" in code[j + 1:m.start()]:
            continue  # wildcard of a based literal, not a ternary
        spans.append((ternary_start(code, m.start()), m.start()))
    return spans


def check_logical_ops(code, name, f):
    """COM-09 / COM-10: a value expression uses the bitwise operators; &&, || and ! only appear in a condition."""
    f.mark("COM-09", "COM-10", "P32")
    spans = condition_spans(code)
    for m in LOGICAL.finditer(code):
        if any(a <= m.start() < b for a, b in spans):
            continue
        op = m.group(0)
        fix = "&" if op == "&&" else "|" if op == "||" else "~"
        f.add("ERROR", "COM-09", name, line_of(code, m.start()),
              "logical '%s' in a value expression: use the bitwise '%s'; &&, || and ! belong in if / for / while / "
              "ternary conditions only (COM-09, COM-10, P32)" % (op, fix))


SELECT_RE = re.compile(r"\b(if|case|casez|casex)\b")
IF_RE = re.compile(r"(?:unique0?\s+|priority\s+)?if\b")
CASE_RE = re.compile(r"(?:unique0?\s+|priority\s+)?case[zx]?\b")
LOOP_RE = re.compile(r"(?:for|while)\b")


def begin_span(code, i):
    """(inside start, inside end, index after the closing end) of the begin block at i."""
    depth = 0
    for m in re.finditer(r"\b(begin|end)\b", code[i:]):
        depth += 1 if m.group(1) == "begin" else -1
        if depth == 0:
            return i + 5, i + m.start(), i + m.end()
    return i + 5, len(code), len(code)


def record(depth, pos, found):
    if depth > found[0]:
        found[0], found[1] = depth, pos


def walk_if(code, pos, level, found):
    """Walk an if / else-if chain whose own level is level. Return the index after the chain."""
    while True:
        p = code.find("(", pos)
        q = match_paren(code, p) if p >= 0 else -1
        if q < 0:
            return len(code)
        body_end = walk_statement(code, q + 1, level, found)
        m = re.match(r"\s*else\b", code[body_end:])
        if not m:
            return body_end
        k = body_end + m.end()
        m2 = re.match(r"\s*(?:unique0?\s+|priority\s+)?if\b", code[k:])
        if m2:
            pos = k + m2.end()
            continue
        return walk_statement(code, k, level, found)


def walk_statement(code, i, depth, found):
    """Walk the statement at i, record the deepest selection level relative to depth, return its end."""
    while i < len(code) and code[i].isspace():
        i += 1
    if i >= len(code):
        return i
    if re.match(r"begin\b", code[i:]):
        inner_start, inner_end, after = begin_span(code, i)
        scan_selections(code, inner_start, inner_end, depth, found)
        return after
    m = IF_RE.match(code[i:])
    if m:
        record(depth + 1, i, found)
        return walk_if(code, i + m.end(), depth + 1, found)
    m = CASE_RE.match(code[i:])
    if m:
        level = depth + 1
        record(level, i, found)
        end = stmt_end(code, i)
        p = code.find("(", i)
        q = match_paren(code, p) if p >= 0 else -1
        body_end = code.rfind("endcase", i, end)
        if q >= 0 and body_end > q:
            scan_selections(code, q + 1, body_end, level, found)
        return end
    m = LOOP_RE.match(code[i:])
    if m:
        p = code.find("(", i)
        q = match_paren(code, p) if p >= 0 else -1
        if q < 0:
            return stmt_end(code, i)
        return walk_statement(code, q + 1, depth, found)
    return stmt_end(code, i)


def scan_selections(code, start, end, depth, found):
    """Find every if / case at this level in code[start:end] and walk it."""
    pos = start
    while pos < end:
        m = SELECT_RE.search(code, pos, end)
        if not m:
            return
        nxt = walk_statement(code, m.start(), depth, found)
        pos = max(nxt, m.start() + 1)


def scan_process(code, start, end, found):
    """Scan a process body. The reset test that opens a sequential process is not counted (COM-08, COM-11)."""
    i = start
    while i < end and code[i].isspace():
        i += 1
    scan_end = end
    if re.match(r"begin\b", code[i:]):
        inner_start, inner_end, _ = begin_span(code, i)
        i, scan_end = inner_start, inner_end
        while i < scan_end and code[i].isspace():
            i += 1
        m_label = re.match(r":\s*\w+", code[i:])
        if m_label:
            i += m_label.end()
            while i < scan_end and code[i].isspace():
                i += 1
    m = IF_RE.match(code[i:])
    if m:
        p = code.find("(", i)
        q = match_paren(code, p) if p >= 0 else -1
        if q > 0 and RESET_COND.match(code[p + 1:q]):
            pos = walk_if(code, i + m.end(), 0, found)
            scan_selections(code, pos, scan_end, 0, found)
            return
    scan_selections(code, i, scan_end, 0, found)


def check_nesting(code, name, f):
    """COM-11: at most four nested case / if levels in one always_comb, always_ff or function."""
    f.mark("COM-11", "P33")
    spans = []
    for m in re.finditer(r"\balways(?:_comb|_ff|_latch)?\b", code):
        i = m.end()
        if code[i:].lstrip().startswith("@"):
            p = code.find("(", i)
            q = match_paren(code, p) if p >= 0 else -1
            i = q + 1 if q >= 0 else i
        spans.append(("process", i, stmt_end(code, i)))
    for m in re.finditer(r"\bfunction\b.*?\bendfunction\b", code, re.S):
        spans.append(("function", m.start(), m.end()))
    for kind, start, end in spans:
        found = [0, start]
        if kind == "process":
            scan_process(code, start, end, found)
        else:
            scan_selections(code, start, end, 0, found)
        if found[0] > 4:
            f.add("ERROR", "COM-11", name, line_of(code, found[1]),
                  "selection nesting depth %d: keep case / if nesting at four levels or less and restructure with a "
                  "case, a helper function or a submodule (COM-11, P33)" % found[0])

SEL_LHS = re.compile(r"(?:^|[;)]|\bbegin\b|\belse\b|(?<![?:\]]):(?![:\d]))\s*([A-Za-z_]\w*)(?:\s*\[(?:[^\[\]]|\[[^\[\]]*\])*\])*\s*(?:<=|=)(?!=)")


def lhs_names(code, start, end):
    """Names assigned by the statements in code[start:end] (left-hand sides of = and <=)."""
    return {m.group(1) for m in SEL_LHS.finditer(code, start, end)
            if m.group(1) not in ("if", "else", "case", "casez", "casex", "begin", "end", "for", "default", "assign")}


def top_statements(code, start, end):
    """(start, end) of each top-level statement in code[start:end]."""
    out, i = [], start
    while i < end:
        while i < end and code[i].isspace():
            i += 1
        if i >= end:
            break
        j = walk_statement(code, i, 0, [0, i])
        if j <= i:
            break
        out.append((i, min(j, end)))
        i = j
    return out


def process_statements(code, start, end):
    """Top-level statements of a process body, with the reset branch that opens a sequential process left out."""
    i = start
    while i < end and code[i].isspace():
        i += 1
    s, e = i, end
    if re.match(r"begin\b", code[i:]):
        s, e, _ = begin_span(code, i)
        m_label = re.match(r"\s*:\s*\w+", code[s:e])
        if m_label:
            s += m_label.end()
    stmts = top_statements(code, s, e)
    if stmts:
        a, b = stmts[0]
        m = IF_RE.match(code[a:])
        p = code.find("(", a)
        q = match_paren(code, p) if p >= 0 else -1
        if m and q > 0 and RESET_COND.match(code[p + 1:q]):
            body_end = walk_statement(code, q + 1, 0, [0, q])
            m_else = re.match(r"\s*else\b", code[body_end:b])
            rest = stmts[1:]
            if m_else:
                k = body_end + m_else.end()
                while k < b and code[k].isspace():
                    k += 1
                if re.match(r"begin\b", code[k:]):
                    s2, e2, _ = begin_span(code, k)
                    rest = top_statements(code, s2, e2) + rest
                else:
                    rest = [(k, b)] + rest
            stmts = rest
    return stmts


def check_single_selection(code, name, f):
    """COM-13 (P37): in one process, each signal is assigned by one top-level selection statement only.
    In an always_comb a plain top-level assignment is the default (COM-02) and is not counted."""
    f.mark("COM-13", "P37")
    for m in re.finditer(r"\b(always_comb|always_ff)\b", code):
        kind, i = m.group(1), m.end()
        if code[i:].lstrip().startswith("@"):
            p = code.find("(", i)
            q = match_paren(code, p) if p >= 0 else -1
            i = q + 1 if q >= 0 else i
        end = stmt_end(code, i)
        seen = {}
        for a, b in process_statements(code, i, end):
            selection = bool(SELECT_RE.match(code[a:]) or IF_RE.match(code[a:]) or CASE_RE.match(code[a:]) or LOOP_RE.match(code[a:])
                             or re.match(r"begin\b", code[a:]))
            if kind == "always_comb" and not selection:
                continue
            for n in lhs_names(code, a, b):
                if n in seen:
                    f.add("ERROR", "COM-13", name, line_of(code, a),
                          "`%s` is assigned by two independent statements of one %s (first at line %d): merge them into one "
                          "if / else-if chain or one case / casez with the priority written explicitly (COM-13, P37)"
                          % (n, kind, line_of(code, seen[n])))
                    seen[n] = a
                else:
                    seen[n] = a

# ------------------------------------------------------------------ one file

SIM_MACRO = "VLSIT_SYNTHESIS"
SIM_REASON = ("simulation-only branch of `%s` is excluded from the RTL rules (spec DEC-021 and REQ-RTL-002, rule R-027): "
              "it is never synthesized, so the design rules were NOT checked in these lines; it is covered by simulation only" % SIM_MACRO)
CELL_PREFIX = "VLSIT_CELL_"
CELL_REASON = ("module `%s` is a cell model (rule R-068): library pin names are exempt from ordinary naming checks and need manual confirmation; "
               "a real design uses the cell of the synthesis library")
DIRECTIVE = re.compile(r"^\s*`(ifdef|ifndef|elsif|else|endif)\b[ \t]*(\w*)")


def mask_sim_branches(raw, f, name):
    """Blank the lines of the only accepted exception (R-027): the simulation-only branch selected by the macro
    VLSIT_SYNTHESIS, that is the body of `ifndef VLSIT_SYNTHESIS (up to `else or `endif) or the `else body of
    `ifdef VLSIT_SYNTHESIS. Every other macro condition is left to the normal checks. Returns (masked text, regions)."""
    lines = raw.split("\n")
    stack = []            # frames: [macro, kind, branch (0 first, 1 after else), is_target]
    regions = []          # (first line, last line) of masked bodies
    masked = [False] * len(lines)
    open_start = None
    for number, text in enumerate(lines, 1):
        m = DIRECTIVE.match(text)
        if not m:
            if open_start is not None:
                masked[number - 1] = True
            continue
        word, macro = m.group(1), m.group(2)
        if word in ("ifdef", "ifndef"):
            stack.append([macro, word, 0, macro == SIM_MACRO])
        elif word == "elsif":
            if stack and stack[-1][3]:
                f.add("ERROR", "R-027", name, number, "`elsif is not allowed in a `%s condition; use one `else" % SIM_MACRO)
        elif word == "else":
            if stack:
                if stack[-1][2] == 1 and stack[-1][3]:
                    f.add("ERROR", "R-027", name, number, "second `else in a `%s condition" % SIM_MACRO)
                stack[-1][2] = 1
        else:
            if not stack:
                f.add("ERROR", "R-027", name, number, "`endif without a matching `ifdef/`ifndef")
            else:
                stack.pop()
        in_sim = any(fr[3] and ((fr[1] == "ifndef" and fr[2] == 0) or (fr[1] == "ifdef" and fr[2] == 1)) for fr in stack)
        if in_sim and open_start is None:
            open_start = number + 1
        elif not in_sim and open_start is not None:
            if number - 1 >= open_start:
                regions.append((open_start, number - 1))
            open_start = None
    if stack:
        f.add("ERROR", "R-027", name, len(lines), "unbalanced `ifdef/`ifndef: %d condition(s) not closed by `endif" % len(stack))
    out = [("" if masked[i] else lines[i]) for i in range(len(lines))]
    return "\n".join(out), regions


PORT_LINE = re.compile(r"^(\s*)(input|output|inout)(\s+)(wire|logic)(\s+)((?:\[[^\]]*\])+)?(\s*)([A-Za-z_]\w*)\s*(,?)\s*$")


def check_port_layout(raw, code, name, f):
    """FIL-05: the ports of the module are aligned in four columns (direction, type, width, name), as tight
    as the longest entry of each column allows. FIL-06: ports are declared in functional groups, each group
    starts with a comment line and groups are separated by one blank line."""
    lines = code.split("\n")
    rawl = raw.split("\n")
    start = None
    for i, l in enumerate(lines):
        if re.match(r"^\)\s*\(\s*$", l) or re.match(r"^module\s+\w+\s*\(\s*$", l):
            start = i
            break
    if start is None:
        return
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^\);", lines[i])), None)
    if end is None:
        return
    ports = []
    for i in range(start + 1, end):
        if not lines[i].strip():
            continue
        m = PORT_LINE.match(lines[i])
        if not m:
            f.add("ERROR", "FIL-05", name, i + 1, "port line not in the form 'direction type [width] name' (FIL-05)")
            return
        ports.append((i, m.group(2), m.group(4), m.group(6) or "", m.group(8), m.group(9)))
    if not ports:
        return
    ld = max(len(x[1]) for x in ports)
    lt = max(len(x[2]) for x in ports)
    lw = max(len(x[3]) for x in ports)
    for i, d, t, w, n, comma in ports:
        expected = "  " + d.ljust(ld) + " " + t.ljust(lt) + " " + ((w.ljust(lw) + " ") if lw else "") + n + comma
        actual = lines[i].rstrip()
        if actual != expected:
            f.add("ERROR", "FIL-05", name, i + 1, "port '%s' is not aligned: keyword, type, width and name start in the same columns for every port, "
                  "each column as narrow as its longest entry (FIL-05)" % n)
            break
    first = next((k for k in range(start + 1, end) if rawl[k].strip()), None)
    if first is not None and not rawl[first].strip().startswith("//"):
        f.add("ERROR", "FIL-06", name, first + 1, "the port list starts without a group comment line; declare the ports in functional groups, each with a comment (FIL-06)")
    for k in range(start + 2, end):
        if not rawl[k - 1].strip() and rawl[k].strip() and not rawl[k].strip().startswith("//"):
            f.add("ERROR", "FIL-06", name, k + 1, "a group of ports starts without a comment line (FIL-06)")
            break
    for k in range(start + 2, end):
        if rawl[k].strip().startswith("//") and rawl[k - 1].strip() and not rawl[k - 1].strip().startswith("//"):
            f.add("ERROR", "FIL-06", name, k + 1, "separate the port groups with one blank line (FIL-06)")
            break


GENERATED_MARK = "APB-CSR-Generator"
GENERATED_REASON = ("generated CSR file of an APB-CSR-Generator older than 2.0 (rule R-077): its style does not follow the RTL rule file, so the rule "
                    "style check is skipped; generate it again with version 2.0 or later instead of editing it, the lint of rule R-014 still applies")


def is_generated(path):
    head = Path(path).read_text(encoding="utf-8-sig")[:1500]
    return re.search(r"Project:\s*" + GENERATED_MARK, head) is not None and "Design Rule v2" not in head


MODULE_SIG = re.compile(r"\b(?:i|o|w|reg)_\w+")


def function_spans(code):
    """Yield (start, header_end, end) of every function: header up to its first ';', body up to endfunction."""
    for m in re.finditer(r"\bfunction\b", code):
        end = code.find("endfunction", m.end())
        if end < 0:
            continue
        depth, i = 0, m.end()
        while i < end:
            ch = code[i]
            if ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
            elif ch == ";" and depth == 0:
                break
            i += 1
        yield m.start(), i, end


def check_function_purity(code, name, f):
    """COM-06 / P34: a function reads only its arguments, its locals and parameters; no task in design RTL."""
    f.mark("P34")
    for m in re.finditer(r"\btask\b", code):
        f.add("ERROR", "P34", name, line_of(code, m.start()), "task in design RTL: use an automatic function or always_comb logic (COM-06, P34)")
    for start, hdr_end, end in function_spans(code):
        header = code[start:hdr_end]
        body = code[hdr_end:end]
        fname = re.search(r"(\w+)\s*(?:\(|$)", header.strip())
        fname = fname.group(1) if fname else "?"
        known = set(re.findall(r"\b\w+\b", re.sub(r"\[[^\]]*\]", " ", header)))
        known.add(fname)
        for d in re.finditer(r"\b(?:logic|int(?:\s+unsigned)?)\b([^;]*);", re.sub(r"\[[^\]]*\]", " ", body)):
            for part in split_top(d.group(1)):
                ident = re.match(r"\s*([A-Za-z_]\w*)", part)
                if ident:
                    known.add(ident.group(1))
        for d in re.finditer(r"\bfor\s*\(\s*int(?:\s+unsigned)?\s+(\w+)", body):
            known.add(d.group(1))
        seen = set()
        for u in MODULE_SIG.finditer(body):
            sig = u.group(0)
            if sig in known or sig in seen:
                continue
            seen.add(sig)
            f.add("ERROR", "P34", name, line_of(code, hdr_end + u.start()),
                  "function '%s' reads module signal '%s' by name: pass it as an input argument (COM-06, P34, R-102)" % (fname, sig))


def index_number(text):
    """Read a literal integer index without evaluating source expressions."""
    value = text.strip().replace("_", "")
    if re.fullmatch(r"[+-]?\d+", value):
        return int(value)
    match = re.fullmatch(r"([+-]?)(\d+)'([sS]?)([bBoOdDhH])([0-9a-fA-F]+)", value)
    if not match:
        return None
    sign, width, signed, base, digits = match.groups()
    try:
        bits = int(width)
        number = int(digits, {"b": 2, "o": 8, "d": 10, "h": 16}[base.lower()])
    except ValueError:
        return None
    if not 1 <= bits <= 4096:
        return None
    number &= (1 << bits) - 1
    if signed and number & (1 << (bits - 1)):
        number -= 1 << bits
    return -number if sign == "-" else number


def dimension_bounds(text, unpacked):
    items = text.split(":")
    values = [index_number(item) for item in items]
    if any(value is None for value in values):
        return None
    if len(values) == 2:
        return min(values), max(values)
    if unpacked and len(values) == 1 and values[0] > 0:
        return 0, values[0] - 1
    return None


def selected_bounds(text):
    """Return literal endpoints and, for an indexed slice, its width."""
    indexed = re.fullmatch(r"(.*?)([+-]):(.*)", text)
    if indexed:
        base, width = index_number(indexed[1]), index_number(indexed[3])
        if base is None or width is None or width < 1:
            return None, width
        end = base + (width - 1) * (1 if indexed[2] == "+" else -1)
        return (min(base, end), max(base, end)), width
    values = [index_number(item) for item in text.split(":")]
    if len(values) <= 2 and all(value is not None for value in values):
        return (min(values), max(values)), None
    return None, None


def check_index_range(code, name, f):
    """Check explicit declaration dimensions and flag dynamic ranges that need evidence."""
    f.mark("COM-12", "P35")
    dimension = r"\[\s*([^\[\]]+)\s*\]"
    dimensions = r"(?:\s*\[[^\[\]]+\])*"
    declarations = {}
    spans = []
    decl = re.compile(r"\b(?:logic|wire|reg|bit)\b\s*(?:packed\s+)?(?:(signed|unsigned)\s+)?"
                      r"(" + dimensions + r")\s*([A-Za-z_]\w*)(" + dimensions + r")")
    for match in decl.finditer(code):
        signed, packed, signal, unpacked = match.groups()
        ranges = tuple(dimension_bounds(d, True) for d in re.findall(dimension, unpacked))
        ranges += tuple(dimension_bounds(d, False) for d in re.findall(dimension, packed))
        info = (ranges, signed == "signed")
        # Do not guess when a simple name has different declarations in different scopes.
        declarations[signal] = info if declarations.get(signal, info) == info else None
        spans.append((match.start(), match.end()))
    masked = list(code)
    for start, end in spans:
        masked[start:end] = [ch if ch == "\n" else " " for ch in code[start:end]]
    selects = "".join(masked)
    for match in re.finditer(r"\b([A-Za-z_]\w*)\s*((?:\s*\[[^\[\]]+\])+)", selects):
        signal = match[1]
        declared = declarations.get(signal)
        if not declared:
            continue
        for dim, (expr, limits) in enumerate(zip(re.findall(dimension, match[2]), declared[0]), 1):
            if limits is None:
                continue
            lower, upper = limits
            bounds, width = selected_bounds(expr)
            if (width is not None and not 1 <= width <= upper - lower + 1) or (
                    bounds is not None and (bounds[0] < lower or bounds[1] > upper)):
                f.add("ERROR", "COM-12", name, line_of(code, match.start()),
                      "out-of-range select %s[%s] on dimension %d [%d:%d] (P35)" %
                      (signal, expr.strip(), dim, lower, upper))
                continue
            if bounds is not None:
                continue
            idx = expr.strip()
            if not re.fullmatch(r"[A-Za-z_]\w*", idx):
                f.add("WARN", "COM-12", name, line_of(code, match.start()),
                      "prove endpoints of computed select %s[%s] on dimension %d [%d:%d] (P35)" %
                      (signal, idx, dim, lower, upper))
                continue
            info = declarations.get(idx)
            if not info or len(info[0]) > 1 or (info[0] and info[0][0] is None):
                continue
            bits = 1 if not info[0] else info[0][0][1] - info[0][0][0] + 1
            signed = info[1]
            low = -(1 << (bits - 1)) if signed and bits <= 64 else 0
            high = (1 << (bits - 1 if signed else bits)) - 1 if bits <= 64 else None
            if high is not None and lower <= low and high <= upper:
                continue
            pre = code[max(0, match.start() - 120):match.start()]
            guard = re.search(r"\b" + re.escape(idx) + r"\s*<\s*(\d+)\s*\)\s*\?\s*$", pre)
            if guard and not info[1] and lower == 0 and int(guard[1]) <= upper + 1:
                continue
            f.add("WARN", "COM-12", name, line_of(code, match.start()),
                  "prove or guard dynamic select %s[%s] on dimension %d [%d:%d] (P35)" %
                  (signal, idx, dim, lower, upper))


# R-103: module name -> version register inputs it declares, collected from every file of the run
VERSION_PORTS = {}
VERSION_PORT_RE = re.compile(r"\binput\b[^;,)]*?\b(i_\w+_version_ver_(?:major|minor))\b")


def collect_version_ports(files):
    """Pre-pass: the CSR module (often a generated file that check_file skips) declares the version inputs."""
    VERSION_PORTS.clear()
    for path in files:
        try:
            code, _ = strip_code(Path(path).read_text(encoding="utf-8-sig"))
        except (UnicodeDecodeError, OSError):
            continue
        for m in re.finditer(r"\bmodule\s+([A-Za-z_]\w*)(.*?)\bendmodule\b", code, re.S):
            header = m.group(2).split(";", 1)[0]          # ANSI port list, also "input logic [15:0] a, b"
            ports = set(re.findall(r"\b(i_\w+_version_ver_(?:major|minor))\b", header))
            ports |= set(VERSION_PORT_RE.findall(m.group(2)))  # non-ANSI input declarations in the body
            if ports:
                VERSION_PORTS[m.group(1)] = ports


def check_function_result_select(code, name, f):
    """Detect selects on call syntax in the comment-stripped RTL."""
    f.mark("P38")
    select_after_call = re.compile(r"\s*\[")
    if not re.search(r"\)\s*\[", code):
        return

    # Macro definitions and invocations require preprocessing to classify.
    defines = r"(?m)^[ \t]*`define\b(?:[^\n]*\\\n)*[^\n]*"
    code = re.sub(defines, lambda m: re.sub(r"[^\n]", " ", m.group()), code)
    identifier = r"(?:\\\S+|[A-Za-z_$][\w$]*)"
    tokens = re.compile(r"`[A-Za-z_][\w$]*|" + identifier + r"|\S")
    non_calls = KEYWORDS | {"assert", "assume", "cover", "expect", "restrict", "while",
                            "repeat", "foreach", "wait", "iff", "with", "type",
                            "inside", "dist", "property", "sequence", "strong", "weak"}
    parens = []
    previous = ""
    previous_start = 0
    for match in tokens.finditer(code):
        token = match.group()
        if token == "(":
            is_call = previous not in non_calls and re.fullmatch(identifier, previous)
            parens.append(previous_start if is_call else None)
        elif token == ")" and parens:
            call_start = parens.pop()
            if call_start is not None and select_after_call.match(code, match.end()):
                f.add("ERROR", "P38", name, line_of(code, call_start),
                      "bit-select or part-select on a function call result is outside IEEE 1800-2017. "
                      "Select from a variable of the return type, or use an intentional low-bit width cast.")
        previous = token
        previous_start = match.start()


def check_file(path, f):
    raw = Path(path).read_text(encoding="utf-8-sig")
    name = Path(path).name
    generated = is_generated(path)
    raw, sim_regions = mask_sim_branches(raw, f, name)
    f.mark("R-027")
    for first, last in sim_regions:
        f.add("WARN", "R-027", name, first, "lines %d-%d: %s" % (first, last, SIM_REASON))
    code, comments = strip_code(raw)
    raw_lines = raw.split("\n")
    # Operators inside SystemVerilog escaped identifiers belong to the name.
    arithmetic_code = re.sub(r"\\[^\s]+", lambda m: " " * len(m.group()), code)
    f.mark("ARI-06")
    for m in re.finditer(r"===|!==|==\?|!=\?", arithmetic_code):
        f.add("ERROR", "ARI-06", name, line_of(code, m.start()),
              "case or wildcard comparison %s in synthesizable RTL" % m.group())
    check_index_range(code, name, f)
    if generated:
        f.mark("R-077", "P7")
        f.add("WARN", "R-077", name, 1, GENERATED_REASON)
        for match in re.finditer(r"\balways_latch\b", code):
            f.add("ERROR", "P7", name, line_of(code, match.start()), "always_latch / latch")
        return
    check_function_result_select(code, name, f)
    f.mark("ARI-05")
    for m in re.finditer(r"%=?", arithmetic_code):
        f.add("ERROR", "ARI-05", name, line_of(code, m.start()),
              "remainder operator in synthesizable RTL; use a bounded equivalent implementation")


    # --- FIL-03 / P29 tabs
    f.mark("FIL-03", "P29", "FIL-04")
    # --- FIL-04: the statement of an if / else branch goes on its own line, not after the condition
    for m in re.finditer(r"\bif\s*\(", code):
        close = match_paren(code, m.end() - 1)
        if close < 0:
            continue
        eol = code.find("\n", close)
        rest = code[close + 1:(len(code) if eol < 0 else eol)].strip()
        if rest and not rest.startswith("begin"):
            f.add("ERROR", "FIL-04", name, line_of(code, m.start()), "statement on the line of the if condition; put the branch statement on its own line, indented two more spaces (FIL-04)")
    for m in re.finditer(r"(?<!`)\belse\b(?!\s*if\b)", code):
        eol = code.find("\n", m.end())
        rest = code[m.end():(len(code) if eol < 0 else eol)].strip()
        if rest and not rest.startswith("begin"):
            f.add("ERROR", "FIL-04", name, line_of(code, m.start()), "statement on the line of else; put the branch statement on its own line, indented two more spaces (FIL-04)")
    check_port_layout(raw, code, name, f)
    f.mark("FIL-05", "FIL-06")
    tabs = [i + 1 for i, l in enumerate(raw_lines) if "\t" in l]
    if tabs:
        f.add("ERROR", "P29", name, tabs[0], "tab character in %d line(s) (first at line %d); use spaces only (FIL-03)" % (len(tabs), tabs[0]))

    # --- CMT-05 comment line length
    f.mark("CMT-05")
    for number, parts in comments.items():
        if number <= len(raw_lines) and len(raw_lines[number - 1].rstrip("\r")) > 100:
            f.add("ERROR", "CMT-05", name, number, "line with a comment is %d characters; the limit is 100" % len(raw_lines[number - 1].rstrip("\r")))
            break

    # --- FIL-01 header
    f.mark("FIL-01", "SEC-8.1")
    header = raw.lstrip()[:1500]
    if not header.startswith("/*") and not header.startswith("//"):
        f.add("ERROR", "FIL-01", name, 1, "the file must start with the header comment (Project, Author, AI Flow, AI Flow Page, Date, Description)")
    else:
        block = header.split("*/")[0] if header.startswith("/*") else "\n".join(l for l in header.split("\n") if l.startswith("//"))
        for field in ("Project", "Author", "AI Flow", "AI Flow Page", "Date", "Description"):
            if not re.search(r"(?m)^[\s*/]*%s\s*:\s*\S" % re.escape(field), block):
                f.add("ERROR", "FIL-01", name, 1, "header field '%s:' is missing or empty" % field)
        if re.search(r"(?m)^[\s*/]*Author\s*:", block) and not re.search(r"(?m)^[\s*/]*Author\s*:\s*.+\(user\)", block):
            f.add("ERROR", "FIL-01", name, 1, "header field Author must read '<USER_NAME> (user)'")
        if re.search(r"<[A-Z_]+>", block):
            f.add("ERROR", "FIL-01", name, 1, "header still contains a placeholder such as <PROJECT_NAME>")
    if not re.search(r"`timescale\s+1ns\s*/\s*1ps", code):
        f.add("ERROR", "SEC-8.1", name, 1, "`timescale 1ns/1ps is missing (section 8.1)")

    # --- modules
    modules = [(m.group(1), m.start()) for m in re.finditer(r"(?m)^\s*module\s+(\w+)", code)]
    f.mark("HIE-01", "FIL-02")
    if len(modules) != 1:
        f.add("ERROR", "HIE-01", name, 1, "the file holds %d modules; one module per file is required" % len(modules))
    if not modules:
        return
    mod_name, mod_pos = modules[0]
    is_cell = mod_name.startswith(CELL_PREFIX)
    f.mark("R-032")
    if is_cell:
        f.mark("R-068", "R-069")
        f.add("WARN", "R-068", name, line_of(code, mod_pos), CELL_REASON % mod_name)
        if not re.match(r"^VLSIT_CELL_[A-Z][A-Z0-9_]*$", mod_name):
            f.add("ERROR", "R-032", name, line_of(code, mod_pos), "cell module name must be VLSIT_CELL_<FUNCTION> in uppercase")
        if not re.search(r"(?i)synthesizable", raw.split("*/")[0]) or not re.search(r"(?i)synthesis library", raw.split("*/")[0]):
            f.add("ERROR", "R-069", name, 1, "cell header must say that the model is synthesizable and that the cell of the synthesis library is used in a real design")
    if Path(path).stem != mod_name:
        f.add("ERROR", "HIE-01", name, line_of(code, mod_pos), "file name '%s' must equal the module name '%s'" % (name, mod_name))

    # module header: #(parameters) (ports);
    p = code.find("(", mod_pos)
    after_name = code[mod_pos:p] if p >= 0 else ""
    params_text, ports_text, header_end = "", "", mod_pos
    if p >= 0:
        if re.search(r"#\s*$", after_name.rstrip() + " ") or after_name.strip().endswith("#"):
            q = match_paren(code, p)
            params_text = code[p + 1:q]
            p2 = code.find("(", q)
            q2 = match_paren(code, p2) if p2 >= 0 else -1
            ports_text = code[p2 + 1:q2] if q2 > 0 else ""
            header_end = q2
        else:
            q = match_paren(code, p)
            ports_text = code[p + 1:q]
            header_end = q
    header_line = line_of(code, mod_pos)
    if ports_text.strip() and not re.search(r"\b(input|output|inout)\b", ports_text):
        f.add("ERROR", "FIL-02", name, header_line, "non-ANSI module declaration; declare the direction and type in the port list")
    body = code[header_end:]
    body_offset = header_end

    defined = []   # (kind, name, line) for NAM-07
    defined.append(("module", mod_name, header_line))

    # --- ports
    f.mark("NAM-TBL", "TYP-02", "NAM-07")
    direction = None
    for item in split_top(ports_text):
        if not item.strip():
            continue
        m = re.match(r"^\s*(input|output|inout)?\s*(wire|logic|reg|var)?\s*((?:\[[^\]]*\]\s*)*)([A-Za-z_]\w*)\s*(\[[^\]]*\])*\s*$", item.replace("\n", " "))
        if not m:
            m2 = re.match(r"^\s*(input|output|inout)?\s*(\w+)?\s*(?:\[[^\]]*\]\s*)*([A-Za-z_]\w*)", item.replace("\n", " "))
            if not m2:
                continue
            kw, typ, pname = m2.group(1), m2.group(2), m2.group(3)
        else:
            kw, typ, pname = m.group(1), m.group(2), m.group(4)
        direction = kw or direction
        ln = line_of(code, code.find(pname, mod_pos))
        defined.append(("port", pname, ln))
        if direction == "input":
            if typ != "wire":
                f.add("ERROR", "TYP-02", name, ln, "input port '%s' must be declared 'input wire' (found '%s')" % (pname, typ or "no type"))
            if is_cell:
                pass
            elif not pname.startswith("i_"):
                f.add("ERROR", "NAM-TBL", name, ln, "input port '%s' must start with i_" % pname)
            elif re.search(r"(^|_)clk(_|$)", pname) and not pname.startswith(("i_clk_", "i_dft_")):
                f.add("ERROR", "NAM-TBL", name, ln, "clock input '%s' must be named i_clk_<domain>" % pname)
            # A reset input starts with i_rst or carries rst_n / rstn; a status input that reports a
            # reset state (for example i_sts_hart_in_rst, NAM-10) is not a reset.
            elif re.search(r"^i_rst(_|$)|(^|_)rstn?_n(_|$)|(^|_)rstn(_|$)", pname) and not pname.startswith(("i_rst_n_", "i_dft_")):
                f.add("ERROR", "NAM-TBL", name, ln, "reset input '%s' must be named i_rst_n_<domain>" % pname)
        elif direction == "output":
            if typ != "logic":
                f.add("ERROR", "TYP-02", name, ln, "output port '%s' must be declared 'output logic' (found '%s')" % (pname, typ or "no type"))
            if not is_cell and not pname.startswith("o_"):
                f.add("ERROR", "NAM-TBL", name, ln, "output port '%s' must start with o_" % pname)
        elif direction == "inout":
            if typ != "wire":
                f.add("ERROR", "TYP-02", name, ln, "inout port '%s' must be declared 'inout wire'" % pname)
            if not is_cell and not pname.startswith("io_"):
                f.add("ERROR", "NAM-TBL", name, ln, "inout port '%s' must start with io_" % pname)

    # --- parameters (PAR-01, PAR-02)
    f.mark("PAR-01", "PAR-02")
    for m in re.finditer(r"\b(parameter|localparam)\b([^,;=)]*?)\b([A-Za-z_]\w*)\s*=", code):
        kind, between, pname = m.group(1), m.group(2), m.group(3)
        if pname in ("logic",):
            continue
        ln = line_of(code, m.start())
        defined.append((kind, pname, ln))
        decl_ok = re.search(r"\blogic\s*\[\s*31\s*:\s*0\s*\]", between) is not None
        if kind == "parameter":
            if not decl_ok:
                f.add("ERROR", "PAR-01", name, ln, "parameter '%s' must be declared 'parameter logic [31:0] PARA_<NAME>'" % pname)
            if not is_cell and not re.match(r"^PARA_[A-Z0-9_]+$", pname):
                f.add("ERROR", "NAM-TBL", name, ln, "parameter '%s' must be PARA_<UPPERCASE>" % pname)
            above = []
            k = ln - 1
            while k >= 1 and raw_lines[k - 1].strip().startswith("//"):
                above.append(raw_lines[k - 1].strip())
                k -= 1
            above.reverse()
            labels = [re.match(r"//\s*Parameter\s+(Description|values|unit)\s*:\s*\S", a) for a in above]
            order = [lab.group(1) for lab in labels if lab]
            if order != ["Description", "values", "unit"]:
                f.add("ERROR", "PAR-02", name, ln, "'%s' needs the three comment lines 'Parameter Description:', 'Parameter values:', 'Parameter unit:' immediately above it, in that order" % pname)
        else:
            if not decl_ok:
                f.add("ERROR", "PAR-01", name, ln, "localparam '%s' must be declared 'localparam logic [31:0] LPARA_<NAME>'" % pname)
            if not re.match(r"^LPARA_[A-Z0-9_]+$", pname):
                f.add("ERROR", "NAM-TBL", name, ln, "localparam '%s' must be LPARA_<UPPERCASE>" % pname)
            if m.start() > body_offset:
                f.add("ERROR", "PAR-01", name, ln, "localparam '%s' must be in the parameter port list, directly after the parameters" % pname)

    # --- enums and types
    f.mark("ENM-01", "ENM-04", "ENM-05")
    fsm_enum = False
    for m in re.finditer(r"typedef\s+enum\b(.*?)\{(.*?)\}\s*(\w+)\s*;", code, re.S):
        base, members, tname = m.group(1), m.group(2), m.group(3)
        ln = line_of(code, m.start())
        defined.append(("type", tname, ln))
        if not re.match(r"^\s*logic\b", base):
            f.add("ERROR", "ENM-01", name, ln, "enum '%s' must be logic-based (typedef enum logic [N:0])" % tname)
        if not tname.endswith("_type_def"):
            f.add("ERROR", "NAM-TBL", name, ln, "type '%s' must be named <name>_type_def" % tname)
        for mem in split_top(members):
            mem = mem.strip()
            if not mem:
                continue
            mm = re.match(r"^(\w+)\s*(=.*)?$", mem, re.S)
            if not mm:
                continue
            defined.append(("enum member", mm.group(1), ln))
            if not mm.group(2):
                f.add("ERROR", "ENM-01", name, ln, "enum member '%s' needs an explicit value" % mm.group(1))
            if not re.match(r"^ENUM_[A-Z0-9_]+$", mm.group(1)):
                f.add("ERROR", "NAM-TBL", name, ln, "enum member '%s' must be ENUM_<FUNCTION>_<VALUE> in uppercase" % mm.group(1))
            if mm.group(1).startswith("ENUM_ST_"):
                fsm_enum = True
    names_in_file = set(re.findall(r"\b\w+\b", code))
    has_state_signal = any(re.search(r"_current_state$|_nxt_state$", n) for n in names_in_file)
    if fsm_enum or has_state_signal:
        cur = [n for n in names_in_file if re.match(r"^reg_fsm_\w+_current_state$", n)]
        nxt = [n for n in names_in_file if re.match(r"^w_fsm_\w+_nxt_state$", n)]
        if not cur or not nxt:
            f.add("ERROR", "ENM-04", name, 1, "an FSM needs reg_fsm_<function>_current_state and w_fsm_<function>_nxt_state")
        for n in cur + nxt:
            func = re.match(r"^(?:reg|w)_fsm_(\w+?)_(?:current|nxt)_state$", n).group(1)
            if len(func) > 8:
                f.add("ERROR", "ENM-04", name, 1, "FSM function part '%s' of '%s' is longer than 8 characters" % (func, n))
        if has_state_signal and not fsm_enum:
            f.add("ERROR", "ENM-05", name, 1, "FSM states must be enum members named ENUM_ST_<NAME>")

    # --- declarations of internal signals
    f.mark("P20", "P21", "P22")
    for m in re.finditer(r"(?m)^\s*(?!input|output|inout|parameter|localparam|typedef|function|return)(logic|wire|reg|integer)\b([^;=]*)(?:=[^;]*)?;", body):
        kw, rest = m.group(1), m.group(2)
        ln = line_of(code, body_offset + m.start())
        if kw in ("wire", "reg", "integer"):
            f.add("ERROR", "P20", name, ln, "'%s' declaration for an ordinary signal; use logic (TYP-04)" % kw)
        names = re.sub(r"\[[^\]]*\]", " ", rest)
        for sig in re.findall(r"[A-Za-z_]\w*", names):
            if sig != "logic":
                defined.append(("signal", sig, ln))
    for m in re.finditer(r"(?m)^\s*(?!typedef)(\w+_type_def)\s+([^;]+);", body):
        ln = line_of(code, body_offset + m.start())
        for sig in re.findall(r"[A-Za-z_]\w*", re.sub(r"\[[^\]]*\]", " ", m.group(2))):
            defined.append(("signal", sig, ln))
    for m in re.finditer(r"\b(bit|byte|shortint|longint)\b", code):
        f.add("ERROR", "P21", name, line_of(code, m.start()), "two-state type '%s' is not allowed" % m.group(1))
    for m in re.finditer(r"\bint\b", code):
        if not re.search(r"for\s*\(\s*$", code[max(0, m.start() - 12):m.start()]):
            f.add("ERROR", "P21", name, line_of(code, m.start()), "'int' is allowed only as the index in a for header")
    for m in re.finditer(r"\bgenvar\b", code):
        if not re.search(r"for\s*\(\s*$", code[max(0, m.start() - 12):m.start()]):
            f.add("ERROR", "P21", name, line_of(code, m.start()), "'genvar' must be declared in the generate-for header (HIE-05)")
    f.mark("HIE-05", "ARI-04")
    for m in re.finditer(r"\bfor\s*\(\s*(\w+)", code):
        if m.group(1) not in ("int", "genvar"):
            f.add("ERROR", "ARI-04", name, line_of(code, m.start()), "for loop index must be an int (or genvar) declared in the for header")
    for m in re.finditer(r"\bsigned\b|\$signed|\d+'s[dhbo]", code):
        f.add("ERROR", "P22", name, line_of(code, m.start()), "signed declaration, cast or literal '%s'" % m.group(0))

    # --- processes: always_*, labels, assignment targets
    f.mark("P6", "P7", "SEQ-01", "COM-06")
    for m in re.finditer(r"\balways(?!_ff\b|_comb\b|_latch\b)\b", code):
        f.add("ERROR", "P6", name, line_of(code, m.start()), "plain 'always'; use always_comb or always_ff")
    for m in re.finditer(r"\balways_latch\b", code):
        if is_cell:
            continue
        f.add("ERROR", "P7", name, line_of(code, m.start()), "always_latch / latch")
    for kind in ("always_ff", "always_comb"):
        for m in re.finditer(r"\b%s\b" % kind, code):
            ln = line_of(code, m.start())
            seg = code[m.end(): m.end() + 400]
            lab = re.search(r"begin\s*:\s*(\w+)", seg.split(";")[0] if kind == "always_comb" else seg[:seg.find("begin") + 60 if "begin" in seg else 80])
            if lab:
                defined.append(("process label", lab.group(1), ln))
                want = "p_ff_" if kind == "always_ff" else "p_com_"
                if not lab.group(1).startswith(want):
                    f.add("ERROR", "NAM-TBL", name, ln, "process label '%s' must start with %s" % (lab.group(1), want))
            else:
                f.add("WARN", "NAM-TBL", name, ln, "%s without a 'begin : p_%s_<function>' label" % (kind, "ff" if kind == "always_ff" else "com"))
    # assignment targets
    for m in re.finditer(r"\balways_ff\b(.*?)(?=\balways_(?:ff|comb|latch)\b|\bassign\b|\bendmodule\b|(?m:^\s*(?:m_\w+)\s+u_))", body, re.S):
        block = m.group(1)
        ln0 = line_of(code, body_offset + m.start())
        sens = re.search(r"@\s*\(([^)]*)\)", block)
        if sens:
            edges = re.findall(r"(posedge|negedge)\s+(\w+)", sens.group(1))
            clocks = [s for e, s in edges if e == "posedge"]
            if len(set(clocks)) > 1:
                f.add("ERROR", "SEQ-01", name, ln0, "always_ff has more than one clock (%s)" % ", ".join(sorted(set(clocks))))
            for s in clocks:
                if not is_cell and not s.startswith(("i_clk_", "i_dft_")) and not s.startswith("w_"):
                    f.add("WARN", "SEQ-01", name, ln0, "always_ff clock '%s' is not named i_clk_<domain>" % s)
        else:
            f.add("ERROR", "SEQ-01", name, ln0, "always_ff has no event control")
        stripped = re.sub(r"for\s*\([^)]*\)", " ", block)
        for a in re.finditer(r"(?<![<>=!])\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*=(?!=)", stripped):
            if a.group(1) not in KEYWORDS and not stripped[:a.start()].rstrip().endswith("<"):
                f.add("ERROR", "SEQ-01", name, line_of(code, body_offset + m.start() + a.start()), "blocking assignment to '%s' in always_ff; use <=" % a.group(1))
                break
        for a in re.finditer(r"\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*<=", block):
            if not a.group(1).startswith("reg_"):
                f.add("ERROR", "NAM-TBL", name, line_of(code, body_offset + m.start() + a.start()), "sequential state '%s' must be named reg_<name>" % a.group(1))
    for m in re.finditer(r"\balways_comb\b(.*?)(?=\balways_(?:ff|comb|latch)\b|\bassign\b|\bendmodule\b)", body, re.S):
        block = re.sub(r"for\s*\([^)]*\)", " ", m.group(1))
        for a in re.finditer(r"(?<![<>=!])\b([A-Za-z_]\w*)\s*(?:\[[^\]]*\]\s*)*=(?!=)", block):
            n = a.group(1)
            if n in KEYWORDS or n.startswith("idx"):
                continue
            if not is_cell and not n.startswith(("w_", "o_")):
                f.add("ERROR", "NAM-TBL", name, line_of(code, body_offset + m.start() + a.start()), "combinational signal '%s' must be named w_<name> (or be an o_ port)" % n)
                break
    for m in re.finditer(r"\bassign\s+(\w+)", code):
        defined.append(("net", m.group(1), line_of(code, m.start())))
        if not is_cell and not m.group(1).startswith(("w_", "o_")):
            f.add("ERROR", "NAM-TBL", name, line_of(code, m.start()), "assigned signal '%s' must be named w_<name> (or be an o_ port)" % m.group(1))

    # --- functions
    for m in re.finditer(r"\bfunction\b(?!\s+automatic)", code):
        if not re.match(r"\s*automatic", code[m.end():m.end() + 20]):
            f.add("ERROR", "COM-06", name, line_of(code, m.start()), "function must be 'automatic' (COM-06)")
    check_function_purity(code, name, f)

    # --- case statements
    f.mark("COM-03", "COM-04", "ENM-03", "P3")
    stack = []
    for t in re.finditer(r"\b(casex|casez|case|endcase|default)\b", code):
        word = t.group(1)
        if word in ("case", "casez", "casex"):
            if word == "casex":
                f.add("ERROR", "P3", name, line_of(code, t.start()), "casex is not allowed")
            stack.append({"kind": word, "line": line_of(code, t.start()), "default": False, "pos": t.start()})
        elif word == "default" and stack and re.match(r"\s*:", code[t.end():t.end() + 5]):
            stack[-1]["default"] = True
            stack[-1]["dpos"] = t.end()
        elif word == "endcase" and stack:
            c = stack.pop()
            if not c["default"]:
                f.add("ERROR", "COM-03", name, c["line"], "%s without a default branch" % c["kind"])
            elif c["kind"] == "casez":
                tail = code[c["dpos"]:t.start()]
                if re.search(r"'[xX]", tail):
                    f.add("INFO", "COM-04", name, c["line"], "casez default assigns 'x: confirm the comment above the process states that every legal encoding is covered and the spec allows don't-care")
            elif re.search(r"'[xX]", code[c.get("dpos", t.start()):t.start()]):
                f.add("ERROR", "COM-04", name, c["line"], "plain case default must assign a defined value, not 'x")
    for m in re.finditer(r"'[xX]\b", code):
        pass

    # --- if / else-if chains (R-019)
    check_if_chains(code, name, f)
    check_comb_defaults(code, name, f)
    check_ff_load(code, name, f)
    check_redundant(code, name, f)
    check_fsm_ff(code, name, f)
    check_dimensions(code, name, f)
    check_logical_ops(code, name, f)
    check_nesting(code, name, f)
    check_single_selection(code, name, f)
    f.mark("R-038", "P36")
    for m in re.finditer(r"`default_nettype\b", code):
        f.add("ERROR", "R-038", name, line_of(code, m.start()),
              "`default_nettype directive in design RTL: remove it; lint reports undeclared identifiers (R-038, TYP-03)")

    # --- prohibited constructs
    simple = [
        ("P1", r"#\s*\d|#\s*\(\s*\d", "delay control (#) in RTL"),
        ("P2", r"\binitial\b", "initial block"),
        ("P4", r"\bdefparam\b", "defparam"),
        ("P11", r"(?m)^\s*(package|import|interface|modport)\b", "package / import / interface in design RTL"),
        ("P12", r"`(define|undef)\b", "`define / `undef in RTL"),
        ("P13", r"\(\s*\.\*\s*\)|,\s*\.\*", ".* wildcard connection"),
        ("P19", r"\b(assert|assume|cover|property|sequence|expect|restrict)\b", "SVA construct in the RTL source set"),
        ("P24", r"\b\d*'[bB][zZ]\b|'[zZ]\b", "'z (tri-state) assignment"),
        ("P26", r"\b(force|release|fork|join|join_any|join_none|wait|disable)\b", "non-synthesizable statement"),
        ("P27", r"\b(real|shortreal|realtime|string|event|class|chandle)\b|\[\s*\$\s*\]", "non-synthesizable data type"),
    ]
    for rule, pattern, text in simple:
        f.mark(rule)
        for m in re.finditer(pattern, code):
            if rule == "P24" and re.search(r"(pad|_io)", mod_name):
                continue
            f.add("ERROR", rule, name, line_of(code, m.start()), text)
    f.mark("P14", "SCP-01")
    for m in re.finditer(r"\$(\w+)", code):
        if m.group(1) not in SYSTEM_OK:
            f.add("ERROR", "P14", name, line_of(code, m.start()), "system task $%s is for verification sources only" % m.group(1))
    f.mark("P26")
    for m in re.finditer(r"(?<![.\w])([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b", code):
        if m.group(1) in ("endmodule", "end") or re.match(r"^\d", m.group(1)):
            continue
        f.add("ERROR", "P26", name, line_of(code, m.start()), "hierarchical reference '%s.%s'" % (m.group(1), m.group(2)))
    f.mark("P17")
    if "inout" in code and not re.search(r"(pad|_io)", mod_name):
        f.add("WARN", "P17", name, header_line, "inout port outside a pad/IO wrapper module")

    # --- instances: named connections and naming
    f.mark("HIE-03", "NAM-09")
    instances = 0
    for m in re.finditer(r"(?m)^\s*(\w+)\s*(#\s*\()?", body):
        pass
    for m in re.finditer(r"(?m)^[ \t]*([A-Za-z_]\w*)[ \t]*(#\s*\([^;]*?\))?\s*([A-Za-z_]\w*)\s*(?:\[[^\]]*\])?\s*\(", body):
        mod, inst = m.group(1), m.group(3)
        if mod in KEYWORDS or mod in ("if", "for", "while", "case", "casez", "always_ff", "always_comb", "assign", "function", "typedef", "else", "begin"):
            continue
        if not (mod.startswith("m_") or re.match(r"^[a-z]\w*$", mod) and inst.startswith("u_") or re.match(r"^[A-Z]", mod)):
            continue
        open_idx = body.find("(", m.end() - 1)
        close_idx = match_paren(body, open_idx)
        conn = body[open_idx + 1:close_idx]
        ln = line_of(code, body_offset + m.start())
        instances += 1
        defined.append(("instance", inst, ln))
        if not mod.startswith("m_"):
            # NAM-09: the instance of a library cell or macro (a module that is not an m_ module)
            if not re.fullmatch(r"u_dont_touch_[a-z0-9_]+", inst):
                f.add("ERROR", "NAM-09", name, ln, "instance '%s' of cell '%s' must be named u_dont_touch_<function>" % (inst, mod))
        elif not inst.startswith("u_"):
            f.add("ERROR", "NAM-TBL", name, ln, "instance '%s' must be named u_<function>" % inst)
        if conn.strip() and not re.search(r"\.\s*\w+\s*\(", conn):
            f.add("ERROR", "P13", name, ln, "positional connections on instance '%s'; connect by name (HIE-03)" % inst)
        if mod in VERSION_PORTS and not re.search(r"\.\s*\*", conn):
            f.mark("R-103")
            named = set(re.findall(r"\.\s*(\w+)\s*\(", conn))
            for port in sorted(VERSION_PORTS[mod] - named):
                f.add("ERROR", "R-103", name, ln, "instance '%s' of '%s' does not connect version port '%s'; drive it "
                      "from the o_tie output of an m_vlsit_tie instance" % (inst, mod, port))
    # --- R-103: the fields of the version register are driven by tie cells through m_vlsit_tie
    ver_conns = list(re.finditer(r"\.\s*(i_\w+_version_ver_(?:major|minor))\s*\(([^()]*(?:\([^()]*\)[^()]*)*)\)", body))
    if ver_conns:
        f.mark("R-103")
        tie_nets = set(re.findall(r"\bm_vlsit_tie\b[^;]*?\.\s*o_tie\s*\(\s*([A-Za-z_]\w*)", body))
        for vm in ver_conns:
            base = re.match(r"\s*([A-Za-z_]\w*)", vm.group(2))
            if not base or base.group(1) not in tie_nets:
                f.add("ERROR", "R-103", name, line_of(code, body_offset + vm.start()),
                      "version port '%s' is connected to '%s'; drive it from the o_tie output of an m_vlsit_tie "
                      "instance (one tie cell per bit)" % (vm.group(1), vm.group(2).strip()))
    for m in re.finditer(r"\bbegin\s*:\s*(gen_\w+|\w+)", code):
        lab = m.group(1)
        if not lab.startswith(("gen_", "p_com_", "p_ff_")):
            if re.search(r"\bfor\s*\(\s*genvar[^)]*\)\s*begin\s*:\s*%s\b" % re.escape(lab), code):
                f.add("ERROR", "NAM-TBL", name, line_of(code, m.start()), "generate block '%s' must be named gen_<function>" % lab)
        else:
            defined.append(("label", lab, line_of(code, m.start())))

    # --- NAM-07 / NAM-08
    for kind, ident, ln in defined:
        if len(ident) > 30:
            f.add("ERROR", "NAM-07", name, ln, "%s '%s' is %d characters; the limit is 30" % (kind, ident, len(ident)))
    f.mark("NAM-08")
    seen = set()
    for kind, ident, ln in defined:
        if kind in ("module",) or PROTOCOL_PREFIX.match(ident) or ident in seen:
            continue
        seen.add(ident)
        words = [w for w in re.split(r"_+", ident.lower()) if w]
        for w in words:
            if w in ABBREV:
                f.add("WARN", "NAM-08", name, ln, "%s '%s' spells out '%s'; NAM-08 writes '%s'" % (kind, ident, w, ABBREV[w]))
                break

    # --- magic numbers (heuristic)
    f.mark("PAR-03")
    count = 0
    for i, line in enumerate(code.split("\n"), start=1):
        if re.search(r"\b(parameter|localparam|typedef|input|output)\b|\bENUM_\w*|^\s*\[|\bfor\b|^\s*\}", line):
            continue
        if re.match(r"^\s*(module|endmodule|`timescale)", line):
            continue
        for m in re.finditer(r"(?<![\w'])(\d+)'[dD](\d+)|(?<![\w'\[:])(?<![\w])([2-9]|\d{2,})\b(?!\s*:)(?!')", line):
            val = int(m.group(2) or m.group(3) or 0)
            if val >= 2 and "[" not in line[max(0, m.start() - 3):m.start()]:
                f.add("WARN", "PAR-03", name, i, "literal %s may be a magic number (P10); name it with a parameter, localparam or enum member" % m.group(0))
                count += 1
                break
        if count >= 8:
            break

    # --- comment hygiene
    f.mark("CMT-01", "P18", "P25")
    lines = raw_lines
    for pat in (r"always_(?:ff|comb)\b", r"assign\b"):
        last_assign = -2
        for i, line in enumerate(code.split("\n"), start=1):
            if re.match(r"^\s*%s" % pat, line):
                if pat == "assign\\b" and i - last_assign <= 1:
                    last_assign = i
                    continue
                last_assign = i
                j = i - 2
                while j >= 0 and not lines[j].strip():
                    j -= 1
                prev = lines[j].strip() if j >= 0 else ""
                if not (prev.startswith("//") or prev.endswith("*/")):
                    f.add("WARN", "CMT-01", name, i, "no functional comment before this %s" % ("process" if pat.startswith("always") else "assign group"))
    for number, parts in comments.items():
        text = " ".join(parts)
        if re.search(r"synopsys|synthesis\s+(translate_off|translate_on|off|on)|full_case|parallel_case|pragma", text, re.I):
            f.add("ERROR", "P25", name, number, "synthesis pragma in a comment")
        stripped = re.sub(r"^[\s/*]+", "", text)
        if re.search(r"(<=|\bassign\b).*;\s*$", stripped) or re.match(r"^(if|always_ff|always_comb)\b.*[;(]\s*$", stripped):
            f.add("WARN", "P18", name, number, "comment looks like commented-out RTL code")


# ------------------------------------------------------------------- HIE-02: the top holds connections only

GATES = r"and|or|not|nand|nor|xor|xnor|buf|bufif[01]|notif[01]|(?:r?tran)(?:if[01])?|r?[np]mos|r?cmos|pullup|pulldown"
NUMBER = re.compile(r"(?<![\w'])\d*\s*'\s*[sS]?[bodhBODH]\s*[0-9a-fA-FxXzZ_?]+|'[01xXzZ](?!\w)|\b\d[\d_]*\b")


def blank(text, start, end):
    return text[:start] + re.sub(r"[^\n]", " ", text[start:end]) + text[end:]


def match_bracket(text, start, pair):
    depth = 0
    for i in range(start, len(text)):
        depth += (text[i] == pair[0]) - (text[i] == pair[1])
        if depth == 0:
            return i
    return len(text) - 1


def constant_expr(text, consts):
    """True when an expression uses only numbers, parameters, enum members and genvars: it is fixed at elaboration."""
    if set(re.findall(r"\$([A-Za-z_]\w*)", text)) - (SYSTEM_OK | {"signed"}):
        return False
    names = re.findall(r"(?<![\w$'])[A-Za-z_]\w*", NUMBER.sub(" ", re.sub(r"\$(?:bits|size)\s*\([^()]*\)|\$\w+", " ", text)))
    return all(n in consts or re.match(r"(L?PARA|ENUM)_", n) for n in names)


def connection_problem(expr, consts):
    """Why an expression is more than a connection (rename, slice, concatenation, replication, constant), or None."""
    if constant_expr(expr, consts):
        return None
    text = expr
    while True:                                                      # sizes of casts and indexes, innermost first
        m = re.search(r"\[([^\[\]]*)\]", text)
        if not m:
            break
        if not constant_expr(m.group(1), consts):
            return "selection by the run-time index '%s'" % " ".join(m.group(1).split())
        text = text[:m.start()] + " " + text[m.end():]
    text = re.sub(r"\$bits\s*\([^()]*\)|\$unsigned\b", " ", text)
    text = re.sub(r"(?:\b\w+|\))?\s*'\s*\(", " (", NUMBER.sub(lambda m: m.group() if text[m.end():].lstrip().startswith("'") else " 0 ", text))
    for m in re.finditer(r"\{([^{}]*)(?=\{)", text):                    # the count of a replication
        if m.group(1).strip() and "," not in m.group(1) and constant_expr(m.group(1), consts):
            text = blank(text, m.start(1), m.end(1))
    m = re.search(r"\$[A-Za-z_]\w*|\b[A-Za-z_]\w*(?=\s*\()", text)
    if m:
        return "function call '%s'" % m.group()
    m = re.search(r"===?|!==?|<<<?|>>>?|<=|>=|&&|\|\||~[&|^]|[~!&|^+\-*/%<>?]", text)
    return "operator '%s'" % m.group() if m else None


def module_body(path):
    """(module name, code, position after the port list, end) of an RTL file, or None; simulation branches are masked."""
    raw, _ = mask_sim_branches(Path(path).read_text(encoding="utf-8-sig"), Findings(), Path(path).name)
    code, _ = strip_code(raw)
    m = re.search(r"\bmodule\s+(?:automatic\s+)?(\w+)", code)
    if not m:
        return None
    pos = m.end()
    while pos < len(code) and code[pos] != ";":                      # skip the parameter and port lists
        pos = match_paren(code, pos) + 1 if code[pos] == "(" else pos + 1
        if pos == 0:
            return None
    end = code.find("endmodule", pos)
    return m.group(1), code, pos + 1, len(code) if end < 0 else end


def top_logic(code, start, end):
    """[(position, text)] of everything in a module body that is not a declaration, a connection or an instance."""
    body = re.sub(r"[^\n]", " ", code[:start]) + code[start:end]
    consts = set(re.findall(r"\bgenvar\s+(\w+)", body)) | set(re.findall(r"\blocalparam\b[^;=]*?(\w+)\s*=", code)) | set(
        re.findall(r"\bparameter\b[^;=,)]*?(\w+)\s*=", code))
    out = []
    for m in list(re.finditer(r"\b(function|task)\b.*?\bend\1\b", body, re.S)):
        out.append((m.start(), "a %s" % m.group(1)))
        body = blank(body, m.start(), m.end())
    for m in list(re.finditer(r"\b(always_ff|always_comb|always_latch|always|initial)\b", body)):
        out.append((m.start(), "a process (%s)" % m.group(1)))
        stop = re.compile(r"\s*(?:@\s*(?:\*|\([^)]*\)))?\s*").match(body, m.end()).end()
        body = blank(body, m.start(), stmt_end(body, stop))
    # Parameter overrides and type declarations are fixed at elaboration.
    for m in list(re.finditer(r"#\s*\(", body)):
        body = blank(body, m.start(), match_paren(body, m.end() - 1) + 1)
    for m in list(re.finditer(r"\b(?:localparam|parameter|typedef)\b[^;]*;", body)):
        body = blank(body, m.start(), m.start() + (match_bracket(body, body.find("{", m.start()), "{}") - m.start() + 1
                                                 if "{" in m.group() and m.group().startswith("typedef") else len(m.group())))
    for m in re.finditer(r"\b(%s)\b\s*(?:\w+\s*)?\(" % GATES, body):
        out.append((m.start(1), "a gate primitive (%s)" % m.group(1)))
    for m in re.finditer(r"\bassign\b([^;]*);", body):
        for assignment in split_top(m.group(1)):
            lhs, *rhs = split_top(assignment, sep="=")
            sides = lhs, "=".join(rhs)
            why = next((issue for issue in (connection_problem(side, consts) for side in sides) if issue), None)
            if why:
                out.append((m.start(), "an assign with %s" % why))
                break
    for m in re.finditer(r"\b(wire|logic|reg|tri)\b([^;]*);", body):
        for part in split_top(m.group(2)):
            if "=" not in part:
                continue
            # A net declaration assignment is wiring; a variable initializer sets state.
            why = ("a variable initializer" if m.group(1) in ("logic", "reg")
                   else connection_problem(part.split("=", 1)[1], consts))
            if why:
                out.append((m.start(), "a declaration with %s" % why))
                break
    for m in re.finditer(r"\.\s*(\w+)\s*\(", body):
        why = connection_problem(body[m.end():max(m.end(), match_paren(body, m.end() - 1))], consts)
        if why:
            out.append((m.start(), "port connection .%s with %s" % (m.group(1), why)))
    return sorted(out)


def top_module_name(ip_name):
    key = re.sub(r"[\s-]+", "_", ip_name.strip().lower())
    if key.startswith("m_"):
        key = key[2:]
    if re.fullmatch(r"[a-z0-9]+(?:_[a-z0-9]+)*", key):
        return "m_" + key
    return None


def check_top(files, f, tops, ip_names=()):
    """HIE-02 (R-109): the IP top holds its interface, parameters, declarations, connections and instances only."""
    mods = {}
    for path in files:
        if not is_generated(path):
            got = module_body(path)
            if got:
                mods[got[0]] = (path,) + got[1:]
    used = {name: {k for k in re.findall(r"\b[A-Za-z_]\w*\b", v[1][v[2]:v[3]]) if k in mods and k != name} for name, v in mods.items()}
    if tops:
        chosen = [t for t in tops if t in mods]
        for t in sorted(set(tops) - set(chosen)):
            f.add("INFO", "HIE-02", t, 0, "top module not in the checked files yet; check it when it is written")
    else:
        children = set().union(*used.values()) if used else set()
        def reach(n):
            seen, todo = {n}, [n]
            while todo:
                new = used[todo.pop()] - seen
                seen |= new
                todo += new
            return len(seen)
        # Check each inferred root; --top selects specific integration roots when the file set includes other wrappers.
        chosen = sorted((n for n in mods if n not in children and used[n]), key=lambda n: (-reach(n), n))
        if not chosen and mods and not ip_names:
            f.add("INFO", "HIE-02", "-", 0, "no top recognised (no module instantiates another checked one); pass --top to check that "
                  "the top holds connections only")
    if ip_names:
        expected = [top_module_name(name) for name in ip_names]
        if not all(expected):
            f.add("ERROR", "HIE-02", "-", 0, "--ip-name must give a valid IP name from the specification")
        elif tops and len(tops) != len(expected):
            f.add("ERROR", "HIE-02", "-", 0, "give one --ip-name per --top, in the same order")
        else:
            if not tops and not chosen:
                chosen = [name for name in expected if name in mods]
            actual = tops or chosen
            if len(actual) != len(expected) or (not tops and len(expected) != 1):
                f.add("ERROR", "HIE-02", "-", 0,
                      "cannot identify the IP top for %s; use --top with --ip-name" % ", ".join(expected))
            else:
                for name, want in zip(actual, expected):
                    if name != want:
                        path = Path(mods[name][0]).name if name in mods else name
                        f.add("ERROR", "HIE-02", path, 0, "IP top '%s' must be named '%s'" % (name, want))
                    elif name not in mods:
                        f.add("ERROR", "HIE-02", name, 0, "required IP top '%s' is missing from the checked RTL" % name)
    for name in chosen:
        path, code, start, end = mods[name]
        f.mark("HIE-02")
        seen = set()
        for pos, text in top_logic(code, start, end):
            line = line_of(code, pos)
            if line in seen:
                continue
            seen.add(line)
            f.add("ERROR", "HIE-02", Path(path).name, line, "top '%s' contains %s; the top holds connections and "
                  "instances only, move pure RTL logic into a child module%s" % (name, text, "" if tops else " (top recognised from the "
                                                                          "instances; pass --top when it is another module)"))


# ------------------------------------------------------------------- actions

def gather(paths):
    files = []
    for p in paths:
        path = Path(p)
        if path.is_dir():
            files.extend(sorted(x for x in path.rglob("*") if x.suffix in (".sv", ".svh", ".v") and "tb" not in x.parts))
        elif path.is_file():
            files.append(path)
        else:
            raise FileNotFoundError(p)
    return files


def action_check(args):
    try:
        files = gather(args.paths)
    except FileNotFoundError as error:
        print("ERROR: path not found: %s" % error)
        return 2
    if not files:
        print("ERROR: no .sv file found in the given paths")
        return 2
    f = Findings()
    collect_version_ports(files)
    for path in files:
        try:
            check_file(path, f)
        except UnicodeDecodeError:
            print("ERROR: %s is not valid UTF-8" % path)
            return 2
    check_top(files, f, args.top, args.ip_name)
    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    items = sorted(f.items, key=lambda x: (order[x[0]], x[1], x[2], x[3]))
    errors = [i for i in items if i[0] == "ERROR"]
    warns = [i for i in items if i[0] == "WARN"]
    infos = [i for i in items if i[0] == "INFO"]
    print("rtl_check: %d file(s) | %d ERROR, %d WARN, %d INFO" % (len(files), len(errors), len(warns), len(infos)))
    shown = 0
    for level, rule, name, line, message in items:
        if shown >= args.limit:
            print("... %d more (raise --limit or use --report FILE)" % (len(items) - shown))
            break
        print("%s %s %s:%s %s" % (level, rule, name, line, message))
        shown += 1
    failed = sorted({i[1] for i in errors})
    warned = sorted({i[1] for i in warns} - set(failed))
    clean = sorted(r for r in f.checked if r not in failed and r not in warned)
    print("RULES FAILED : %s" % (", ".join(failed) or "none"))
    print("RULES WARNED : %s" % (", ".join(warned) or "none"))
    print("RULES CLEAN  : %s" % (", ".join(clean) or "none"))
    print("NOT CHECKED BY THIS SCRIPT (lint or manual): see `coverage`.")
    if args.report:
        lines = ["# RTL rule check", "", "Files: " + ", ".join(p.name for p in files), "",
                 "| Level | Rule | File:line | Finding |", "|---|---|---|---|"]
        for level, rule, name, line, message in items:
            lines.append("| %s | %s | %s:%s | %s |" % (level, rule, name, line, message.replace("|", "/")))
        lines += ["", "Rules failed: " + (", ".join(failed) or "none"), "Rules warned: " + (", ".join(warned) or "none"),
                  "Rules clean: " + (", ".join(clean) or "none"), ""]
        Path(args.report).write_text("\n".join(lines), encoding="utf-8")
        print("wrote %s" % args.report)
    print("RESULT: %s" % ("FAIL" if errors else "PASS"))
    return 1 if errors else 0


def action_coverage(_args):
    groups = OrderedDict([("script", []), ("lint", []), ("manual", [])])
    for rule, (how, text) in COVERAGE.items():
        groups[how].append((rule, text))
    for how, label in (("script", "checked by this script"), ("lint", "checked by lint (vlsit_lint_rtl.py)"), ("manual", "checked by reading the RTL")):
        print("== %s (%d)" % (label, len(groups[how])))
        for rule, text in groups[how]:
            print("  %-8s %s" % (rule, text))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="vlsit_rtl_check.py", description="Check RTL against the VLSIT RTL rules (v2).")
    sub = parser.add_subparsers(dest="action", required=True)
    c = sub.add_parser("check", help="check .sv files")
    c.add_argument("paths", nargs="+")
    c.add_argument("--top", action="append", default=[], help="top module of the IP, which holds connections only (HIE-02)")
    c.add_argument("--ip-name", action="append", default=[], help="specification ip_name for checking m_<ip> (pair with --top for multiple IPs)")
    c.add_argument("--existing-rtl", action="store_true", help="compatibility flag for existing RTL; HIE-02 remains an error")
    c.add_argument("--report", help="also write the findings to this Markdown file")
    c.add_argument("--limit", type=int, default=60, help="findings printed (default 60)")
    sub.add_parser("coverage", help="show which rules are checked how")
    args = parser.parse_args(argv)
    return action_check(args) if args.action == "check" else action_coverage(args)


if __name__ == "__main__":
    sys.exit(main())
