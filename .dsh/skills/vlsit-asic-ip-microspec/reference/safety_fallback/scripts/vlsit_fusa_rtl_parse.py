#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_rtl_parse.py
# Function : Preprocess, parse and elaborate SystemVerilog RTL into an instance tree with state, memory and nets
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""RTL front end of vlsit_fusa_rtl.py. The RTL is only read.

It covers the synthesizable subset used in design files: conditional compilation, parameters,
packages, typedefs, generate if/for/case, instances, assigns and always blocks. It is not a
compiler: everything it cannot resolve is added to `Design.issues` instead of being guessed silently.
"""
import re
from pathlib import Path

TOKEN = re.compile(
    r'"(?:\\.|[^"\\])*"'
    r"|\d*\s*'[sS]?[bodhBODH]\s*[0-9a-fA-FxXzZ_?]+|'[01xXzZ](?![\w(])"
    r"|\d[\d_]*(?:\.\d+)?"
    r"|[A-Za-z_$][\w$]*|\\\S+"
    r"|<<<=|>>>=|<<<|>>>|===|!==|==\?|!=\?|<<|>>|<=|>=|==|!=|&&|\|\||\*\*|\+\+|--|\+:|-:|->|::"
    r"|[-+*/%&|^]=|~&|~\||~\^|\^~|\S")
IDENT = re.compile(r"[A-Za-z_][\w$]*\Z")
NET_TYPES = {"wire", "logic", "reg", "bit", "tri", "tri0", "tri1", "wand", "wor", "var", "uwire"}
ATOM = {"int": 32, "integer": 32, "byte": 8, "shortint": 16, "longint": 64, "time": 64, "real": 64}
SKIP_BLOCK = {"function": "endfunction", "task": "endtask", "property": "endproperty", "sequence": "endsequence",
              "covergroup": "endgroup", "specify": "endspecify", "clocking": "endclocking", "class": "endclass"}
KEYWORDS = NET_TYPES | set(ATOM) | set(SKIP_BLOCK) | set(
    "begin end if else case casez casex endcase default for while repeat forever foreach unique unique0 priority "
    "assign always always_ff always_comb always_latch initial final posedge negedge or and not signed unsigned "
    "input output inout parameter localparam genvar generate endgenerate typedef enum struct union packed return "
    "break continue automatic static inside void import export module endmodule disable const type".split())


class Unknown(Exception):
    """A constant expression that this front end cannot evaluate."""


# ------------------------------------------------------------------ source text
def strip_comments(text):
    def blank(m):
        t = m.group()
        return t if t.startswith('"') else re.sub(r"[^\n]", " ", t)
    # The last alternative removes attributes: (* ... *), but not the event control @(*).
    return re.sub(r'"(?:\\.|[^"\\\n])*"|//[^\n]*|/\*.*?(?:\*/|\Z)|\(\*(?!\s*\)).*?\*\)', blank, text, flags=re.S)


class Preprocessor:
    def __init__(self, defines, incdirs, issues):
        self.defines, self.incdirs, self.issues, self.files = dict(defines), list(incdirs), issues, []
        self.switches = {}

    def run(self, path, depth=0):
        """Return [(token, file, line)] of one file and the files it includes."""
        path = Path(path)
        if path not in self.files:
            self.files.append(path)
        text = strip_comments(path.read_text(encoding="utf-8", errors="replace"))
        out, stack, lines, n = [], [], text.split("\n"), 0
        while n < len(lines):
            line, at = lines[n], n + 1
            n += 1
            d = re.match(r"\s*`(\w+)\s*(.*)", line)
            word, rest = (d.group(1), d.group(2).strip()) if d else (None, "")
            live = all(s[0] for s in stack)
            if word in ("ifdef", "ifndef"):
                name = (rest.split() or [""])[0]
                hit = name in self.defines
                self.switches[name] = hit
                hit = hit if word == "ifdef" else not hit
                stack.append([hit, hit])
                continue
            if word == "elsif" and stack:
                hit = not stack[-1][1] and (rest.split() or [""])[0] in self.defines
                stack[-1] = [hit, stack[-1][1] or hit]
                continue
            if word == "else" and stack:
                stack[-1] = [not stack[-1][1], True]
                continue
            if word == "endif" and stack:
                stack.pop()
                continue
            if word == "define":
                while line.rstrip().endswith("\\") and n < len(lines):
                    line = line.rstrip()[:-1] + " " + lines[n]
                    n += 1
                m = re.match(r"\s*`define\s+(\w+)(\([^)]*\))?\s*(.*)", line, re.S)
                if live and m:
                    self.defines[m.group(1)] = (m.group(2), m.group(3).strip())
                continue
            if not live:
                continue
            if word == "undef":
                self.defines.pop(rest, None)
                continue
            if word == "include":
                name = rest.strip('"<> ')
                hit = next((p for p in [path.parent / name] + [Path(i) / name for i in self.incdirs] if p.is_file()), None)
                if hit is None or depth > 20:
                    self.issues.append("%s:%d include file not found: %s" % (path.name, at, name))
                else:
                    out += self.run(hit, depth + 1)
                continue
            if word in ("timescale", "default_nettype", "resetall", "celldefine", "endcelldefine", "pragma", "line"):
                continue
            out += [(t, path, at) for t in TOKEN.findall(self.expand(line, path, at))]
        return out

    def expand(self, line, path, at, depth=0):
        def sub(m):
            entry = self.defines.get(m.group(1))
            if entry is None:
                self.issues.append("%s:%d undefined macro `%s" % (path.name, at, m.group(1)))
                return " "
            if isinstance(entry, tuple) and entry[0]:
                self.issues.append("%s:%d macro with arguments not expanded: `%s" % (path.name, at, m.group(1)))
                return " "
            return " %s " % (entry[1] if isinstance(entry, tuple) else entry)
        if "`" not in line or depth > 10:
            return line
        return self.expand(re.sub(r"`(\w+)", sub, line), path, at, depth + 1)


# ------------------------------------------------------------------ constant expressions
def literal(tok):
    m = re.match(r"(\d*)\s*'[sS]?([bodhBODH])\s*([0-9a-fA-FxXzZ_?]+)\Z", tok)
    if m:
        digits = m.group(3).replace("_", "")
        if re.search(r"[xXzZ?]", digits) and m.group(2).lower() != "h":
            raise Unknown(tok)
        try:
            return int(digits, {"b": 2, "o": 8, "d": 10, "h": 16}[m.group(2).lower()])
        except ValueError:
            raise Unknown(tok)
    if re.match(r"'[01]\Z", tok):
        return int(tok[1])
    if re.match(r"[\d_]+\Z", tok):
        return int(tok.replace("_", ""))
    if tok.startswith('"'):
        return tok
    raise Unknown(tok)


PREC = {"||": 1, "&&": 2, "|": 3, "^": 4, "&": 5, "==": 6, "!=": 6, "===": 6, "!==": 6, "<": 7, "<=": 7, ">": 7,
        ">=": 7, "<<": 8, ">>": 8, "<<<": 8, ">>>": 8, "+": 9, "-": 9, "*": 10, "/": 10, "%": 10, "**": 11}


def apply_op(op, a, b):
    if op in ("==", "==="):
        return int(a == b)
    if op in ("!=", "!=="):
        return int(a != b)
    if isinstance(a, str) or isinstance(b, str):
        raise Unknown(op)
    if op in ("/", "%") and b == 0 or op in ("<<", "<<<", "**") and not 0 <= b < 4096:
        raise Unknown(op)
    return {"||": lambda: int(bool(a) or bool(b)), "&&": lambda: int(bool(a) and bool(b)), "|": lambda: a | b,
            "^": lambda: a ^ b, "&": lambda: a & b, "<": lambda: int(a < b), "<=": lambda: int(a <= b),
            ">": lambda: int(a > b), ">=": lambda: int(a >= b), "<<": lambda: a << b, "<<<": lambda: a << b,
            ">>": lambda: a >> b, ">>>": lambda: a >> b, "+": lambda: a + b, "-": lambda: a - b, "*": lambda: a * b,
            "/": lambda: a // b, "%": lambda: a % b, "**": lambda: a ** b}[op]()


class Expr:
    """Evaluate a token list as a constant; raise Unknown when a part is not constant."""

    def __init__(self, toks, look, width=None):
        self.t, self.i, self.look, self.width = toks, 0, look, width

    def value(self):
        v = self.ternary()
        if self.i != len(self.t):
            raise Unknown(" ".join(self.t))
        return v

    def peek(self):
        return self.t[self.i] if self.i < len(self.t) else None

    def take(self, want=None):
        tok = self.peek()
        if tok is None or (want and tok != want):
            raise Unknown(" ".join(self.t))
        self.i += 1
        return tok

    def ternary(self):
        c = self.binary(1)
        if self.peek() != "?":
            return c
        self.take()
        a = self.ternary()
        self.take(":")
        b = self.ternary()
        return a if c else b

    def binary(self, level):
        a = self.unary()
        while PREC.get(self.peek(), 0) >= level:
            op = self.take()
            a = apply_op(op, a, self.binary(PREC[op] + 1))
        return a

    def unary(self):
        tok = self.peek()
        if tok in ("-", "+", "!", "~"):
            self.take()
            v = self.unary()
            if isinstance(v, str):
                raise Unknown(tok)
            return {"-": -v, "+": v, "!": int(not v), "~": ~v}[tok]
        if tok in ("|", "^") and self.i + 1 < len(self.t):
            self.take()                               # reduction; "&" needs the operand width and stays unknown
            v = self.unary()
            if not isinstance(v, int) or v < 0:
                raise Unknown(tok)
            return int(v != 0) if tok == "|" else bin(v).count("1") & 1
        return self.postfix(self.primary())

    def primary(self):
        tok = self.take()
        if tok == "(":
            v = self.ternary()
            self.take(")")
        elif tok == "$clog2":
            self.take("(")
            v = self.ternary()
            self.take(")")
            v = 0 if v <= 1 else (v - 1).bit_length()
        elif tok == "$bits" and self.width:
            self.take("(")
            v = self.width(self.group(")"))
        elif tok in ("$unsigned", "$signed", "int", "signed", "unsigned", "logic", "bit", "integer"):
            if self.peek() == "'":
                self.take()
            self.take("(")
            v = self.ternary()
            self.take(")")
        elif tok == "{":
            v = self.concat(self.group("}"))[0]
        elif tok == "'" and self.peek() == "{":
            self.take()
            body = self.group("}")
            v = [Expr(body[a:b], self.look, self.width).value() for a, b in split_top(body)]
        elif IDENT.match(tok):
            if self.peek() == "::":
                self.take()
                tok = tok + "::" + self.take()
            if self.peek() == "'":         # cast by a type or a width parameter
                return self.cast()
            v = self.look(tok)
        else:
            v = literal(tok)
        return self.cast(v) if self.peek() == "'" else v

    def concat(self, toks):
        """Return (value, width) of the inside of { }."""
        parts = split_top(toks)
        if len(parts) == 1 and "{" in toks and toks[0] != "{" and toks[-1] == "}":
            k = toks.index("{")
            n = Expr(toks[:k], self.look, self.width).value()
            v, w = self.concat(toks[k + 1:-1])
            if not 0 < n * w < 65536:
                raise Unknown("replication")
            return sum(v << w * j for j in range(n)), n * w
        value = total = 0
        for a, b in parts:
            seg = toks[a:b]
            w = self.width_of(seg)
            v = self.concat(seg[1:-1])[0] if seg[0] == "{" and close_of(seg, 0) == len(seg) - 1 else Expr(
                seg, self.look, self.width).value()
            if not isinstance(v, int):
                raise Unknown("concatenation")
            value, total = value << w | v & (1 << w) - 1, total + w
        return value, total

    def width_of(self, seg):
        while seg[0] == "(" and close_of(seg, 0) == len(seg) - 1:
            seg = seg[1:-1]
        if seg[0] == "{" and close_of(seg, 0) == len(seg) - 1:
            return self.concat(seg[1:-1])[1]
        m = re.match(r"(\d+)\s*'", seg[0]) if len(seg) == 1 else None
        if m:
            return int(m.group(1))
        depth = 0
        for k, tok in enumerate(seg):
            if depth == 0 and (tok in ("==", "!=", "===", "!==", "<", ">", "<=", ">=", "&&", "||") or tok == "!" and k == 0):
                return 1
            depth += (tok in ("(", "[", "{")) - (tok in (")", "]", "}"))
        if len(seg) == 1 and self.width:
            return self.width(seg)
        if len(seg) >= 4 and seg[1] == "[" and close_of(seg, 1) == len(seg) - 1:
            inner = seg[2:-1]
            for op in (":", "+:"):
                if op in inner:
                    a, b = (Expr(x, self.look, self.width).value() for x in (inner[:inner.index(op)], inner[inner.index(op) + 1:]))
                    return b if op == "+:" else a - b + 1
            return 1
        if len(seg) > 3 and seg[1] == "'" and seg[2] == "(" and close_of(seg, 2) == len(seg) - 1:
            return Expr(seg[:1], self.look, self.width).value()
        if seg[0] in ("|", "&", "^", "~|", "~&", "~^") and len(seg) > 1:
            return 1
        if seg[0] in ("~", "-"):
            return self.width_of(seg[1:])
        for op in ("|", "&", "^", "+", "-", "?"):       # context width of the operands
            parts = split_top(seg, op)
            if len(parts) > 1:
                if op == "?":
                    a, b = parts[1][0], parts[-1][1]
                    parts = [(a + c, a + d) for c, d in split_top(seg[a:b], ":")]
                return max(self.width_of(seg[a:b]) for a, b in parts)
        raise Unknown("width in a concatenation")

    def cast(self, _width=None):
        self.take("'")
        self.take("(")
        v = self.ternary()
        self.take(")")
        return v

    def group(self, close):
        depth, start = 1, self.i
        while depth:
            tok = self.take()
            depth += (tok in "([{") - (tok in ")]}")
        return self.t[start:self.i - 1]

    def postfix(self, v):
        while self.peek() == "[":
            self.take()
            a = self.ternary()
            op = self.peek()
            if op == "]":
                if isinstance(v, list) and not 0 <= a < len(v):
                    raise Unknown("index")
                v = v >> a & 1 if isinstance(v, int) else v[a]
            elif op in (":", "+:"):
                self.take()
                b = self.ternary()
                lo, w = (b, a - b + 1) if op == ":" else (a, b)
                if not isinstance(v, int) or lo < 0 or w <= 0:
                    raise Unknown("select")
                v = v >> lo & (1 << w) - 1
            else:
                raise Unknown("select")
            self.take("]")
        return v


# ------------------------------------------------------------------ parser
def close_of(t, i):
    """Index of the bracket that closes the one at i."""
    depth = 0
    for k in range(i, len(t)):
        depth += (t[k] in ("(", "[", "{")) - (t[k] in (")", "]", "}"))
        if depth == 0:
            return k
    return len(t) - 1


def split_top(t, sep=","):
    out, depth, start = [], 0, 0
    for k, tok in enumerate(t):
        depth += (tok in ("(", "[", "{")) - (tok in (")", "]", "}"))
        if tok == sep and depth == 0:
            out.append((start, k))
            start = k + 1
    out.append((start, len(t)))
    return [(a, b) for a, b in out if b > a]


class Parser:
    """Parse one token stream into modules and packages. t holds texts, pos holds (file, line)."""

    def __init__(self, tokens, issues):
        self.t = [x[0] for x in tokens]
        self.pos = [(x[1], x[2]) for x in tokens]
        self.issues, self.modules, self.packages = issues, {}, {}
        i = 0
        while i < len(self.t):
            tok = self.t[i]
            if tok in ("module", "macromodule"):
                i = self.module(i)
            elif tok == "package":
                end = self.find(i, "endpackage")
                k = self.find(i, ";") + 1
                self.packages[self.t[k - 2]] = self.items(k, end)
                i = end + 1
            elif tok in ("interface", "program", "class"):
                self.note(i, "%s is not analysed: %s" % (tok, self.t[i + 1]))
                i = self.find(i, "end" + tok) + 1
            elif tok in ("typedef", "localparam", "parameter"):
                end = self.semi(i)
                self.packages.setdefault("$unit", []).extend(self.items(i, end + 1))
                i = end + 1
            else:
                i += 1

    def note(self, i, text):
        f, n = self.pos[min(i, len(self.pos) - 1)]
        self.issues.append("%s:%d %s" % (f.name, n, text))

    def find(self, i, word):
        while i < len(self.t) and self.t[i] != word:
            i += 1
        return i

    def semi(self, i):
        depth = 0
        while i < len(self.t):
            tok = self.t[i]
            depth += (tok in ("(", "[", "{")) - (tok in (")", "]", "}"))
            if tok == ";" and depth <= 0:
                return i
            i += 1
        return i

    def module(self, i):
        end = self.find(i, "endmodule")
        k = i + 1
        while self.t[k] in ("automatic", "static"):
            k += 1
        name, start = self.t[k], self.pos[i]
        k += 1
        while self.t[k] == "import":
            k = self.semi(k) + 1
        params, ports = [], []
        if self.t[k] == "#":
            c = close_of(self.t, k + 1)
            local = False
            for a, b in split_top(self.t[k + 2:c]):
                seg = self.t[k + 2 + a:k + 2 + b]
                local = True if seg[0] == "localparam" else (False if seg[0] == "parameter" else local)
                p = self.param(seg)
                if p:
                    params.append((p[0], p[1], local, p[2]))
            k = c + 1
        if self.t[k] == "(":
            c = close_of(self.t, k)
            direction, typ = None, None
            for a, b in split_top(self.t[k + 1:c]):
                seg = self.t[k + 1 + a:k + 1 + b]
                if seg[0] in ("input", "output", "inout"):
                    direction, seg, typ = seg[0], seg[1:], None
                got = self.declaration(seg, 0, len(seg), typ)
                if got:
                    typ = got[0]
                    ports.append((direction, typ, got[1][0][0], got[1][0][1]))
            k = c + 1
        k = self.semi(k) + 1
        self.modules[name] = {"name": name, "file": start[0], "line": start[1], "params": params, "ports": ports,
                              "items": self.items(k, end), "words": (i, end)}
        return end + 1

    @staticmethod
    def param(seg):
        if "=" not in seg:
            return None
        e = seg.index("=")
        left = seg[:e]
        while left and left[-1] == "]":
            depth = 0
            while left:
                tok = left.pop()
                depth += (tok == "]") - (tok == "[")
                if not depth:
                    break
        return (left[-1], seg[e + 1:], left[:-1]) if left else None

    def typeinfo(self, t, i, end):
        """Parse a data type at i. Return (type, next index)."""
        typ = {"base": "logic", "dims": []}
        while i < end and t[i] in NET_TYPES | {"signed", "unsigned", "const", "static", "automatic"}:
            i += 1
        if i < end and t[i] in ATOM:
            typ["base"] = t[i]
            i += 1
        elif i < end and t[i] == "enum":
            i += 1
            base, i = self.typeinfo(t, i, end) if t[i] != "{" else ({"base": "int", "dims": []}, i)
            c = close_of(t, i)
            typ = {"base": "enum", "dims": [], "of": base,
                   "members": [t[i + 1 + a:i + 1 + b] for a, b in split_top(t[i + 1:c])]}
            i = c + 1
        elif i < end and t[i] in ("struct", "union"):
            kind = t[i]
            while t[i] != "{":
                i += 1
            c, k, fields = close_of(t, i), i + 1, []
            while k < c:
                e = k
                while t[e] != ";":
                    e = close_of(t, e) + 1 if t[e] in "([{" else e + 1
                got = self.declaration(t, k, e)
                if got:
                    fields += [(n, got[0], d) for n, d, _ in got[1]]
                k = e + 1
            typ = {"base": kind, "dims": [], "fields": fields}
            i = c + 1
        elif i + 1 < end and IDENT.match(t[i]) and t[i] not in KEYWORDS and (
                IDENT.match(t[i + 1]) or t[i + 1] == "::" or t[i + 1] == "["):
            # a type name is followed by a name, a scope or packed dimensions and then a name
            k = i + 1
            name = t[i]
            if t[k] == "::":
                name, k = name + "::" + t[k + 1], k + 2
            m = k
            while m < end and t[m] == "[":
                m = close_of(t, m) + 1
            if m < end and IDENT.match(t[m]):
                typ["base"], i = name, k
        while i < end and t[i] in ("signed", "unsigned"):
            i += 1
        while i < end and t[i] == "[":
            c = close_of(t, i)
            typ["dims"].append(t[i + 1:c])
            i = c + 1
        return typ, i

    def declaration(self, t, i, end, typ=None):
        """Return (type, [(name, unpacked dims, init)]) or None."""
        if typ is None or end - i > 1 and t[i + 1] not in ("[", "="):
            typ, i = self.typeinfo(t, i, end)
        out = []
        for a, b in split_top(t[i:end]):
            seg = t[i + a:i + b]
            if not IDENT.match(seg[0]):
                return None
            dims, k = [], 1
            while k < len(seg) and seg[k] == "[":
                c = close_of(seg, k)
                dims.append(seg[k + 1:c])
                k = c + 1
            out.append((seg[0], dims, seg[k + 1:] if k < len(seg) and seg[k] == "=" else None))
        return (typ, out) if out else None

    # -------------------------------------------------------------- module items
    def items(self, i, end):
        out = []
        while i < end:
            i = self.item(i, end, out)
        return out

    def block(self, i, end):
        """Generate block at i: begin..end or one item. Return (items, label, next)."""
        if self.t[i] != "begin":
            out = []
            return out, None, self.item(i, end, out)
        i, label, out = i + 1, None, []
        if self.t[i] == ":":
            label, i = self.t[i + 1], i + 2
        while i < end and self.t[i] != "end":
            i = self.item(i, end, out)
        i += 1
        if i < end and self.t[i] == ":":
            i += 2
        return out, label, i

    def item(self, i, end, out):
        t, tok, line = self.t, self.t[i], self.pos[i]
        if tok in (";", "generate", "endgenerate"):
            return i + 1
        if tok in SKIP_BLOCK:
            return self.find(i, SKIP_BLOCK[tok]) + 1
        if tok.startswith("$"):
            return self.semi(i) + 1
        if tok in ("initial", "final"):
            return self.statement(i + 1, None)
        if tok in ("parameter", "localparam"):
            e = self.semi(i)
            for a, b in split_top(t[i + 1:e]):
                p = self.param(t[i + 1 + a:i + 1 + b])
                if p:
                    out.append(("param", p[0], p[1], p[2]))
            return e + 1
        if tok == "typedef":
            e = self.semi(i)
            typ, k = self.typeinfo(t, i + 1, e)
            if k < e:
                out.append(("typedef", t[k], typ))
            return e + 1
        if tok == "begin":
            sub, _, k = self.block(i, end)
            out.extend(sub)
            return k
        if tok == "if":
            c = close_of(t, i + 1)
            a, la, k = self.block(c + 1, end)
            b, lb = [], None
            if k < end and t[k] == "else":
                b, lb, k = self.block(k + 1, end)
            out.append(("if", t[i + 2:c], a, la, b, lb, line))
            return k
        if tok == "for":
            c = close_of(t, i + 1)
            body, label, k = self.block(c + 1, end)
            parts = [t[i + 2 + a:i + 2 + b] for a, b in split_top(t[i + 2:c], ";")]
            if len(parts) == 3:
                out.append(("for", parts, body, label, line))
            return k
        if tok in ("case", "casez", "casex"):
            c = close_of(t, i + 1)
            k, arms = c + 1, []
            while k < end and t[k] != "endcase":
                e = k
                while t[e] != ":":
                    e = close_of(t, e) + 1 if t[e] in "([{" else e + 1
                body, label, n = self.block(e + 1, end)
                arms.append((t[k:e], body, label))
                k = n
            out.append(("case", t[i + 2:c], arms, line))
            return k + 1
        if tok == "assign":
            e = self.semi(i)
            for a, b in split_top(t[i + 1:e]):
                seg = t[i + 1 + a:i + 1 + b]
                if "=" in seg:
                    q = seg.index("=")
                    out.append(("assign", seg[:q], seg[q + 1:], line))
            return e + 1
        if tok in ("always", "always_ff", "always_comb", "always_latch"):
            k, sens = i + 1, []
            if t[k] == "@":
                k += 1
                if t[k] == "(":
                    c = close_of(t, k)
                    sens, k = t[k + 1:c], c + 1
                else:
                    k += 1
            acts = []
            k = self.statement(k, acts)
            edge = tok == "always_ff" or "posedge" in sens or "negedge" in sens
            out.append(("always", "ff" if edge else ("latch" if tok == "always_latch" else "comb"), sens, acts, line))
            return k
        if tok in NET_TYPES or tok in ATOM or tok in ("genvar", "enum", "struct", "union", "input", "output", "inout",
                                                      "const", "signed"):
            e = self.semi(i)
            direction = tok if tok in ("input", "output", "inout") else None
            got = None if tok == "genvar" else self.declaration(t, i + bool(direction), e)
            for name, dims, init in got[1] if got else []:
                out.append(("decl", got[0], name, dims, direction))
                if init and tok in NET_TYPES and tok not in ("logic", "reg", "bit", "var"):
                    out.append(("assign", [name], init, line))
            return e + 1
        if IDENT.match(tok) and i + 1 < end:
            if tok in ("assert", "assume", "cover", "restrict") or t[i + 1] == ":" and t[i + 2] in (
                    "assert", "assume", "cover", "restrict"):
                return self.statement(i if t[i + 1] != ":" else i + 2, None)
            k, over = i + 1, []
            if t[k] == "#":
                if t[k + 1] != "(":
                    return self.semi(i) + 1
                c = close_of(t, k + 1)
                over, k = self.pairs(k + 2, c), c + 1
            if IDENT.match(t[k]):
                name, m = t[k], k + 1
                array = None
                if t[m] == "[":
                    c = close_of(t, m)
                    array, m = t[m + 1:c], c + 1
                if t[m] == "(" and tok not in KEYWORDS:
                    e = self.semi(m)
                    if e > close_of(t, m) + 1:
                        self.note(i, "only the first of several instances in one statement is analysed: %s" % tok)
                    out.append(("inst", tok, over, name, self.pairs(m + 1, close_of(t, m)), array, line))
                    return e + 1
            e = self.semi(i)
            got = self.declaration(t, i, e) if tok not in KEYWORDS else None
            if got and got[0]["base"] != "logic":
                for name, dims, _ in got[1]:
                    out.append(("decl", got[0], name, dims, None))
            elif tok not in ("import", "export", "timeunit", "timeprecision", "default", "bind"):
                self.note(i, "statement not analysed: %s" % " ".join(t[i:min(e, i + 6)]))
            return e + 1
        if tok not in ("(", ")", "end", ":"):
            self.note(i, "token not expected at module level: %s" % tok)
        return i + 1

    def pairs(self, a, b):
        """Connection list: [(name or None, tokens or None when written as .name)]."""
        out = []
        for x, y in split_top(self.t[a:b]):
            seg = self.t[a + x:a + y]
            if seg[0] == "." and len(seg) > 1:
                if seg[1] == "*":
                    out.append(("*", None))
                elif len(seg) == 2:
                    out.append((seg[1], [seg[1]]))
                else:
                    out.append((seg[1], seg[3:close_of(seg, 2)]))
            else:
                out.append((None, seg))
        return out

    # -------------------------------------------------------------- procedural statements
    def statement(self, i, acts, inloop=False):
        """Skip one statement; append ('set', lhs, op, rhs, line, inloop), ('cond', tokens) or ('case', ...) to acts."""
        t = self.t
        tok = t[i] if i < len(t) else ";"
        if tok == ";":
            return i + 1
        if tok == "begin":
            i += 1
            if t[i] == ":":
                i += 2
            while i < len(t) and t[i] != "end":
                i = self.statement(i, acts, inloop)
            i += 1
            return i + 2 if i < len(t) and t[i] == ":" else i
        if tok in ("unique", "unique0", "priority", "forever"):
            return self.statement(i + 1, acts, inloop)
        if tok in ("@", "#"):
            i += 1
            return self.statement(close_of(t, i) + 1 if t[i] == "(" else i + 1, acts, inloop)
        if tok == "if":
            c = close_of(t, i + 1)
            if acts is not None:
                acts.append(("cond", t[i + 2:c]))
            i = self.statement(c + 1, acts, inloop)
            return self.statement(i + 1, acts, inloop) if i < len(t) and t[i] == "else" else i
        if tok in ("for", "while", "repeat", "foreach"):
            return self.statement(close_of(t, i + 1) + 1, acts, True)
        if tok in ("case", "casez", "casex"):
            line, c = self.pos[i], close_of(t, i + 1)
            subject, i, default, labels = t[i + 2:c], c + 1, False, []
            if t[i] in ("inside", "matches"):
                i += 1
            if acts is not None:
                acts.append(("cond", subject))
            while i < len(t) and t[i] != "endcase":
                if t[i] == "default":
                    default = True
                    i += 2 if t[i + 1] == ":" else 1
                else:
                    e = i
                    while t[e] != ":":
                        e = close_of(t, e) + 1 if t[e] in "([{" else e + 1
                    labels += t[i:e]
                    i = e + 1
                i = self.statement(i, acts, inloop)
            if acts is not None:
                acts.append(("case", subject, default, labels, line))
            return i + 1
        e = self.semi(i)
        if acts is not None:
            depth = 0
            for k in range(i, e):
                depth += (t[k] in ("(", "[", "{")) - (t[k] in (")", "]", "}"))
                if depth == 0 and (t[k] in ("=", "<=") or re.match(r"[-+*/%&|^]=\Z", t[k])):
                    acts.append(("set", t[i:k], t[k], t[k + 1:e], self.pos[i], inloop))
                    break
        return e + 1


# ------------------------------------------------------------------ elaboration
class Scope:
    def __init__(self, node, prefix="", parent=None):
        self.node, self.prefix, self.parent = node, prefix, parent
        self.consts, self.types, self.names, self.widths = {}, {}, {}, {}

    def find(self, table, name):
        s = self
        while s:
            d = getattr(s, table)
            if name in d:
                return d[name]
            s = s.parent
        return None


class Node:
    """One instance: its module, own signals, own state and the actions of its own logic."""

    def __init__(self, path, module, parent, line):
        self.path, self.module, self.parent, self.where = path, module, parent, line
        self.children, self.signals, self.ports, self.params = [], {}, {}, {}
        self.actions, self.conns, self.cases = [], [], []
        self.flops = self.latches = self.mem_bits = 0
        self.gates = 0.0
        self.memories, self.regs, self.edges, self.muxes = [], {}, [], set()
        self.blackbox, self.reads, self.writes = False, set(), set()
        self.sources, self.weight = {}, {}        # signal -> signals it depends on; signal -> gates that make it


class Design:
    def __init__(self, files, defines=None, incdirs=(), mem_threshold=2048):
        self.issues, self.modules, self.packages, self.blackboxes = [], {}, {}, {}
        self.mem_threshold, self.nodes, self.words = mem_threshold, [], {}
        pre = Preprocessor(defines or {}, incdirs, self.issues)
        for f in files:
            tokens = pre.run(f)
            p = Parser(tokens, self.issues)
            for name, mod in p.modules.items():
                if name in self.modules:
                    self.issues.append("module %s is defined twice: %s and %s" % (
                        name, self.modules[name]["file"].name, mod["file"].name))
                    continue
                self.modules[name] = mod
                a, b = mod.pop("words")
                seen = self.words[name] = {}
                for tok, pos in zip(p.t[a:b], p.pos[a:b]):
                    if IDENT.match(tok) and tok not in KEYWORDS:
                        seen.setdefault(tok, pos)
            self.packages.update(p.packages)
        self.files, self.switches = pre.files, pre.switches
        self.globals = Scope(None)
        for name, items in self.packages.items():
            s = Scope(None, parent=self.globals)
            self.constants(items, s, "package " + name)
            for table in ("consts", "types", "widths"):
                for k, v in getattr(s, table).items():
                    getattr(self.globals, table)[k] = v
                    getattr(self.globals, table)[name + "::" + k] = v

    # -------------------------------------------------------------- constants and widths
    def const(self, toks, scope):
        def look(name):
            v = scope.find("consts", name)
            if v is None:
                raise Unknown(name)
            return v

        def width(group):
            if len(group) == 1:
                sig = scope.find("names", group[0])
                if sig:
                    return scope.node.signals[sig]["bits"]
                if scope.find("widths", group[0]):
                    return scope.find("widths", group[0])
                if scope.find("types", group[0]) is not None:
                    return self.type_width({"base": group[0], "dims": []}, scope)
            raise Unknown("$bits")
        return Expr(list(toks), look, width).value()

    def range_size(self, toks, scope):
        """Return (size, low index) of one dimension."""
        parts = split_top(toks, ":")
        if len(parts) == 2:
            a, b = (self.const(toks[x:y], scope) for x, y in parts)
            return abs(a - b) + 1, min(a, b)
        return self.const(toks, scope), 0

    def type_width(self, typ, scope):
        w = 1
        for d in typ["dims"]:
            w *= self.range_size(d, scope)[0]
        base = typ["base"]
        if base in ATOM:
            return w * ATOM[base]
        if base == "enum":
            return w * self.type_width(typ["of"], scope)
        if base in ("struct", "union"):
            sizes = [self.field_width(f, scope) for f in typ["fields"]]
            return w * (sum(sizes) if base == "struct" else max(sizes))
        if base != "logic":
            inner = scope.find("types", base)
            if inner is None:
                raise Unknown("type " + base)
            return w * self.type_width(inner, scope)
        return w

    def field_width(self, field, scope):
        w = self.type_width(field[1], scope)
        for d in field[2]:
            w *= self.range_size(d, scope)[0]
        return w

    def base_type(self, typ, scope):
        seen = 0
        while typ and typ["base"] not in ATOM and typ["base"] not in ("logic", "enum", "struct", "union") and seen < 20:
            typ, seen = scope.find("types", typ["base"]), seen + 1
        return typ or {"base": "logic", "dims": []}

    def constants(self, items, scope, where):
        """Parameters, typedefs and enum members, in source order."""
        for it in items:
            if it[0] == "param":
                dims, k = [], 0
                while k < len(it[3]):
                    if it[3][k] == "[":
                        dims.append(it[3][k + 1:close_of(it[3], k)])
                        k = close_of(it[3], k)
                    k += 1
                try:
                    if dims:
                        scope.widths[it[1]] = self.range_size(dims[-1], scope)[0]
                    elif {"bit", "logic"} & set(it[3]):
                        scope.widths[it[1]] = 1
                    elif set(ATOM) & set(it[3]):
                        scope.widths[it[1]] = ATOM[next(x for x in it[3] if x in ATOM)]
                except Unknown:
                    pass
            if it[0] == "param" and it[1] not in scope.consts:
                try:
                    scope.consts[it[1]] = self.const(it[2], scope)
                except Unknown as exc:
                    self.issues.append("%s: parameter %s not evaluated (%s)" % (where, it[1], exc))
            elif it[0] == "typedef":
                scope.types[it[1]] = it[2]
                self.members(it[2], scope)
            elif it[0] == "decl":
                self.members(it[1], scope)

    def members(self, typ, scope):
        if typ["base"] != "enum":
            return
        v = -1
        for m in typ["members"]:
            try:
                v = self.const(m[2:], scope) if len(m) > 2 and m[1] == "=" else v + 1
            except Unknown:
                v += 1
            scope.consts.setdefault(m[0], v)

    # -------------------------------------------------------------- instance tree
    def tops(self):
        used = set()

        def walk(items):
            for it in items:
                if it[0] == "inst":
                    used.add(it[1])
                elif it[0] == "if":
                    walk(it[2])
                    walk(it[4])
                elif it[0] == "for":
                    walk(it[2])
                elif it[0] == "case":
                    for arm in it[2]:
                        walk(arm[1])
        for mod in self.modules.values():
            walk(mod["items"])
        return [m for m in self.modules if m not in used]

    def elaborate(self, top, params=None):
        self.root = self.instance(top, top, params or {}, None, (self.modules[top]["file"], self.modules[top]["line"]), 0)
        return self.root

    def instance(self, path, modname, over, parent, where, depth):
        node = Node(path, modname, parent, where)
        self.nodes.append(node)
        mod = self.modules.get(modname)
        if mod is None:
            self.blackboxes.setdefault(modname, []).append(path)
            node.blackbox = True
            return node
        if depth > 60:
            raise Unknown("instance tree deeper than 60 levels at " + path)
        scope = Scope(node, parent=self.globals)
        public = [p for p in mod["params"] if not p[2]]
        for k, v in over.items():
            name = public[k][0] if isinstance(k, int) and k < len(public) else k
            if v is not None:
                scope.consts[name] = v
        self.constants([("param", p[0], p[1], p[3]) for p in mod["params"]], scope, path)
        node.params = {p[0]: scope.consts.get(p[0]) for p in mod["params"]}
        # Port types may use typedefs of the module body only in old style headers; body constants come first there.
        self.constants([i for i in mod["items"] if i[0] in ("param", "typedef")], scope, path)
        for direction, typ, name, dims in mod["ports"]:
            self.declare(node, scope, typ, name, dims, direction or "input")
        self.body(node, scope, mod["items"], depth)
        self.state(node)
        return node

    def declare(self, node, scope, typ, name, dims, direction=None):
        key = scope.prefix + name
        old = node.signals.get(key)
        sizes = []
        sig = {"name": key, "bits": 1, "elem": 1, "dims": sizes, "array": len(dims), "typ": typ, "scope": scope}
        try:
            for d in dims:
                sizes.append(self.range_size(d, scope))
            base = self.base_type(typ, scope)
            for d in typ["dims"]:
                sizes.append(self.range_size(d, scope))
            sig["elem"] = self.type_width(dict(typ, dims=[]), scope)
            sig["kind"] = base["base"]
            sig["bits"] = sig["elem"]
            for n, _ in sizes:
                sig["bits"] *= n
        except Unknown as exc:
            self.issues.append("%s: width of %s not resolved (%s); counted as 1 bit" % (node.path, name, exc))
            sizes[:] = []
        if old and old["bits"] > sig["bits"]:
            sig = old
        node.signals[key] = sig
        scope.names[name] = key
        if direction:
            node.ports[key] = direction

    def body(self, node, scope, items, depth):
        self.constants(items, scope, node.path)
        for it in items:
            if it[0] == "decl":
                self.declare(node, scope, it[1], it[2], it[3], it[4])
        for it in items:
            kind = it[0]
            if kind == "assign":
                node.actions.append(("comb", scope, [("set", it[1], "=", it[2], it[3], False)], [], it[3]))
            elif kind == "always":
                node.actions.append((it[1], scope, it[3], it[2], it[4]))
            elif kind == "if":
                try:
                    hit = self.const(it[1], scope)
                except Unknown as exc:
                    self.issues.append("%s: generate condition not evaluated (%s); the first branch is used" % (node.path, exc))
                    hit = 1
                body, label = (it[2], it[3]) if hit else (it[4], it[5])
                self.body(node, Scope(node, scope.prefix + (label + "." if label else ""), scope), body, depth)
            elif kind == "case":
                self.generate_case(node, scope, it, depth)
            elif kind == "for":
                self.generate_for(node, scope, it, depth)
            elif kind == "inst":
                self.child(node, scope, it, depth)

    def generate_case(self, node, scope, it, depth):
        default = None
        for labels, body, label in it[2]:
            if labels == ["default"]:
                default = (body, label)
                continue
            try:
                hit = any(self.const(labels[a:b], scope) == self.const(it[1], scope) for a, b in split_top(labels))
            except Unknown as exc:
                self.issues.append("%s: generate case not evaluated (%s)" % (node.path, exc))
                hit = False
            if hit:
                default = (body, label)
                break
        if default:
            self.body(node, Scope(node, scope.prefix + (default[1] + "." if default[1] else ""), scope), default[0], depth)

    def generate_for(self, node, scope, it, depth):
        init, cond, step = it[1]
        try:
            var = [x for x in init[:init.index("=")] if x not in KEYWORDS][-1]
            v = self.const(init[init.index("=") + 1:], scope)
            for n in range(65537):
                s = Scope(node, "%s%s[%d]." % (scope.prefix, it[3] or "gen", v), scope)
                s.consts[var] = v
                if not self.const(cond, s):
                    return
                self.body(node, s, it[2], depth)
                if "++" in step or "--" in step:
                    v += 1 if "++" in step else -1
                elif "=" in step:
                    v = self.const(step[step.index("=") + 1:], s)
                else:
                    v = apply_op(step[1][0], v, self.const(step[2:], s))
            raise Unknown("more than 65536 iterations")
        except (Unknown, IndexError, ValueError) as exc:
            self.issues.append("%s: generate loop at line %d not unrolled (%s)" % (node.path, it[4][1], exc))

    def child(self, node, scope, it, depth):
        _, modname, over, name, conns, array, line = it
        count, low = 1, 0
        values = {}
        for k, (p, toks) in enumerate(over):
            try:
                values[p if p else k] = self.const(toks, scope) if toks else None
            except Unknown as exc:
                self.issues.append("%s.%s: parameter %s not evaluated (%s); default used" % (node.path, name, p or k, exc))
        try:
            if array:
                count, low = self.range_size(array, scope)
        except Unknown as exc:
            self.issues.append("%s.%s: instance array size not evaluated (%s)" % (node.path, name, exc))
        for n in range(count):
            path = "%s.%s%s%s" % (node.path, scope.prefix, name, "[%d]" % (low + n) if array else "")
            c = self.instance(path, modname, values, node, line, depth + 1)
            node.children.append(c)
            order = list(c.ports)
            for k, (port, toks) in enumerate(conns):
                if port == "*":
                    done = {p for p, _ in conns}
                    for p in order:
                        if p not in done:
                            c.conns.append((p, [p], scope))
                else:
                    c.conns.append((port if port else (order[k] if k < len(order) else "port%d" % k), toks, scope))

    # -------------------------------------------------------------- state, memory and size of the own logic
    def lvalues(self, toks):
        if toks and toks[0] == "{":
            return [x for a, b in split_top(toks[1:close_of(toks, 0)]) for x in self.lvalues(toks[1 + a:1 + b])]
        toks = [x for x in toks if x not in KEYWORDS]
        return [toks] if toks and IDENT.match(toks[0]) else []

    def target(self, toks, scope):
        """Return (signal, cell key, bits that can change, index is variable, bits written at once) or None."""
        sig = scope.node.signals.get(scope.find("names", toks[0]) or "")
        if sig is None:
            return None
        k, dim, bits, cell, variable, once = 1, 0, sig["bits"], [], False, sig["bits"]
        while k < len(toks):
            if toks[k] == "[":
                c = close_of(toks, k)
                idx = toks[k + 1:c]
                size = sig["dims"][dim][0] if dim < len(sig["dims"]) else max(1, bits)
                part = next((x for x in ("+:", "-:", ":") if x in idx), None)
                try:
                    if part == ":":
                        n = self.range_size(idx, scope)[0]
                    elif part:
                        n = self.const(idx[idx.index(part) + 1:], scope)
                    else:
                        n = 1
                except Unknown:
                    n = size
                once = max(1, once * n // size) if size else once
                try:
                    cell.append(self.const(idx[:idx.index(part)] if part else idx, scope))
                    bits = bits * n // size if size else bits
                except (Unknown, TypeError):
                    cell.append("*")
                    variable = True
                dim, k = dim + 1, c + 1
            elif toks[k] == "." and k + 1 < len(toks):
                typ = self.base_type(sig["typ"], sig["scope"])
                field = next((f for f in typ.get("fields", []) if f[0] == toks[k + 1]), None)
                if field:
                    try:
                        part = self.field_width(field, sig["scope"])
                        bits, once = (max(1, x * part // max(1, sig["elem"])) for x in (bits, once))
                    except Unknown:
                        pass
                cell.append(toks[k + 1])
                k += 2
            else:
                k += 1
        return sig, tuple(cell), max(1, bits), variable, max(1, once)

    def reads(self, toks, scope):
        out = set()
        for k, tok in enumerate(toks):
            if IDENT.match(tok) and tok not in KEYWORDS and not (k and toks[k - 1] == "."):
                key = scope.find("names", tok)
                if key:
                    out.add(key)
        return out

    def state(self, node):
        """Fill flops, memories, edges, gate estimate, reads and writes of the node's own logic."""
        cells, arrays = {}, {}
        node.reads, node.writes = set(), set()
        for kind, scope, acts, sens, line in node.actions:
            edge = [sens[i + 1] for i, x in enumerate(sens[:-1]) if x in ("posedge", "negedge")]
            used = {x for a in acts for part in a[1:4] if isinstance(part, list) for x in part}
            if edge:
                clocks = [x for x in edge if x not in used] or edge[:1]
                resets = [x for x in edge if x not in clocks]
                pair = (scope.find("names", clocks[0]), scope.find("names", resets[0]) if resets else None)
                if pair not in node.edges:
                    node.edges.append(pair)
            hits = {}
            begin, when, made = node.gates, set(), {}
            for a in acts:
                if a[0] == "cond":
                    node.reads |= self.reads(a[1], scope)
                    when |= self.reads(a[1], scope)
                    node.gates += self.logic(a[1], 1, scope)
                    continue
                if a[0] == "case":
                    when |= self.reads(a[1], scope)
                    node.cases.append((scope, a[1], a[2], a[3], a[4]))
                    continue
                _, lhs, op, rhs, _, _ = a
                node.reads |= self.reads(rhs, scope)
                constant = not self.reads(rhs, scope)
                for lv in self.lvalues(lhs):
                    got = self.target(lv, scope)
                    if got is None:
                        continue
                    sig, cell, bits, variable, once = got
                    node.writes.add(sig["name"])
                    before = node.gates
                    node.sources.setdefault(sig["name"], set()).update(self.reads(rhs, scope) | self.reads(lv[1:], scope))
                    node.gates += self.logic(rhs, once, scope)
                    if hits.get(sig["name"]) and not constant:
                        node.gates += 2.0 * once
                    made[sig["name"]] = made.get(sig["name"], 0.0) + node.gates - before
                    hits[sig["name"]] = True
                    if kind == "comb" or kind == "ff" and op != "<=":
                        continue
                    cells.setdefault(sig["name"], {})[cell] = bits
                    if kind == "latch":
                        node.latches += bits
                    info = arrays.setdefault(sig["name"], [False, False])
                    info[0] |= variable and sig["array"] > 0
                    info[1] |= constant
            # Conditions belong to every signal of the block: coarse, but never too small a cone.
            rest = node.gates - begin - sum(made.values())
            for name, g in made.items():
                node.sources[name] |= when
                node.weight[name] = node.weight.get(name, 0.0) + g + rest / len(made)
        for name, parts in cells.items():
            sig = node.signals[name]
            whole = any(not c or set(c) == {"*"} for c in parts)
            bits = sig["bits"] if whole else min(sig["bits"], sum(parts.values()))
            if arrays[name][0] and not arrays[name][1] and sig["bits"] >= self.mem_threshold:
                node.mem_bits += sig["bits"]
                node.memories.append((name, sig["dims"][0][0], sig["bits"]))
            else:
                node.flops += bits
                node.regs[name] = bits
        comb = node.gates
        if comb > 5000 and comb > 25.0 * (node.flops + sum(node.signals[w]["bits"] for w in node.writes)):
            self.issues.append("%s: the gate estimate (%d) is not plausible; supply a synthesis size" % (node.path, comb))
        node.gates += 6.0 * node.flops

    def known(self, toks, scope):
        """Value of a constant expression, or None."""
        try:
            x = self.const(toks, scope)
            return x if isinstance(x, int) else None
        except (Unknown, IndexError, TypeError):
            return None

    def logic(self, toks, width, scope):
        """Coarse gate equivalents of one expression; the constants are documented in vlsit_rtl_analysis.md."""
        g, full, depth, skip = 0.0, width, 0, 0
        if not self.reads(toks, scope):       # constants cost nothing
            return g
        for k, tok in enumerate(toks):
            depth += (tok == "[") - (tok == "]")
            if k < skip:                          # inside a constant index
                continue
            width = min(8, full) if depth else full       # arithmetic inside an index has the width of an address
            if tok in ("^", "&", "|", "~^", "~&", "~|") and (k == 0 or not re.match(r"[\w)\]}$']", toks[k - 1][-1])):
                a = next((x for x in range(k + 1, len(toks)) if scope.find("names", toks[x])), None)
                if a is not None:                     # reduction over the bits of the first operand
                    b = a + 1
                    while b < len(toks) and toks[b] == "[":
                        b = close_of(toks, b) + 1
                    g += 1.2 * self.target(toks[a:b], scope)[4]
            elif tok in ("+", "-") and k and toks[k - 1] not in ("(", "[", ",", ":", "?"):
                g += 5.0 * width
            elif tok == "*":
                known = [x for x in (self.known(toks[k - 1:k], scope), self.known(toks[k + 1:k + 2], scope)) if x is not None]
                if not known:
                    g += 6.0 * width * width / 4.0
                elif known[0] & (known[0] - 1):   # a constant that is not a power of two: about two adders
                    g += 10.0 * width
            elif tok == "?":
                g += 2.0 * width
            elif tok in ("&", "|", "~&", "~|"):
                g += 1.2 * width
            elif tok in ("^", "~^", "^~"):
                g += 2.5 * width
            elif tok in ("==", "!=", "<", ">", ">=", "===", "!=="):
                g += 12.0
            elif tok in ("&&", "||", "!"):
                g += 1.0
            elif tok == "[" and k and IDENT.match(toks[k - 1]):
                idx = toks[k + 1:close_of(toks, k)]
                part = next((x for x in ("+:", "-:") if x in idx), None)
                if self.known(idx[:idx.index(part)] if part else idx, scope) is not None:
                    skip = close_of(toks, k)
                else:
                    if ":" not in idx:
                        sig = scope.node.signals.get(scope.find("names", toks[k - 1]) or "")
                        use = (sig["name"], tuple(toks[k + 1:close_of(toks, k)])) if sig else None
                        if sig and use not in scope.node.muxes and sig["bits"] < self.mem_threshold * 8:
                            scope.node.muxes.add(use)      # the same selection is built once
                            g += 1.5 * sig["bits"]
        return g
