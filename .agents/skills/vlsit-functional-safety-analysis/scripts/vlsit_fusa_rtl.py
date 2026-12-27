#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_rtl.py
# Function : Scan the complete RTL for a safety analysis, draft the safety model from it and verify a model against it
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""RTL input of the functional safety analysis. The RTL is only read.

Actions:
  scan    elaborate the RTL below a top module; write <top>_rtl_inventory.json (every instance with
          flops, memory, clocks, state machines, mechanism candidates and findings),
          <top>_rtl_inventory.md (the same for reading) and <top>_safety_draft.json (blocks and
          connections of the safety model, with empty FMEDA rows to complete)
  verify  compare a safety model with the inventory: every instance covered exactly once, sizes equal,
          RTL unchanged, mechanism evidence present, every candidate and finding answered

Exit codes: 0 success, 1 error in the arguments, the RTL or the model.

Standard library only; all text is UTF-8.

Examples:
  vlsit_fusa_rtl.py scan rtl/filelist.f --top m_ip_top --out work
  vlsit_fusa_rtl.py scan rtl --lib cells --top m_ip_top --param PARA_SAFE=1 --define SYNTHESIS --out work
  vlsit_fusa_rtl.py verify safety.json work/m_ip_top_rtl_inventory.json
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

import vlsit_fusa_model as m
import vlsit_fusa_rtl_parse as rp

# Words that hint at a safety mechanism. A hint is a question for the analyst, never a proof.
HINTS = [
    ("ecc", r"ecc|secded|hamming|syndrome|sbe|dbe|edac"),
    ("parity", r"parity|par|regpar|par_err|perr"),
    ("crc or signature", r"crc\d*|edc|checksum|csum|sig|signature|misr"),
    ("lockstep or duplicate", r"lockstep|dcls|shadow|dup|redundant|replica"),
    ("majority voter", r"tmr|voter|vote|triplicate"),
    ("comparator", r"mismatch|miscompare|cmp_err|compare"),
    ("timeout or watchdog", r"watchdog|wdog|wdt|timeout|tmo|heartbeat"),
    ("clock, reset or range monitor", r"clkmon|monitor|mon|chk|checker|sanity"),
    ("built-in self-test", r"bist|mbist|lbist"),
    ("error injection", r"inj|inject|injection|errinj|force_err|err_force|corrupt"),
    ("write protection or lock", r"wprot|lock|unlock"),
    ("alarm collection", r"alarm|alm|fault|safe|safety|saf"),
]
HINTS = [(k, re.compile(r"(?:^|_)(?:%s)(?=_|\d|$)" % v, re.I)) for k, v in HINTS]
TESTABLE = {"ecc", "parity", "crc or signature", "lockstep or duplicate", "majority voter", "timeout or watchdog",
            "clock, reset or range monitor"}
CODES = {"ecc", "parity", "crc or signature"}
ALARM = re.compile(r"(?:^|_)(?:err|error|alarm|alm|fault|mismatch|sbe|dbe|perr|fatal)(?=_|\d|$)", re.I)
STATE = re.compile(r"(?:^|_)(?:state|fsm|st)(?=_|$)", re.I)
RTL_SUFFIX = (".sv", ".v")
CONTROL = re.compile(r"(?:^|_)(?:[ap]?(?:aw|ar|w|r|b)?(?:valid|ready)|vld|rdy|req|ack|nack|gnt|grant|en|ena|enable|we|re|rd|wr|irq|"
                     r"intr|int|start|stop|done|busy|last|first|sel|full|empty|oe|cs|csn|clr|flush|abort|trig|pulse|psel|penable|"
                     r"pwrite|pslverr|state|fsm)(?=_|\d|$)", re.I)


class ScanError(Exception):
    pass


# ------------------------------------------------------------------ inputs
def read_filelist(path, seen):
    files, incs, libs, defs = [], [], [], {}
    path = Path(path)
    if path in seen:
        return files, incs, libs, defs
    seen.add(path)
    words = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        words += re.sub(r"(^|\s)(//|#).*", "", line).split()
    k = 0
    while k < len(words):
        w = words[k]
        k += 1
        if w in ("-f", "-F", "-v", "-y") and k < len(words):
            target = path.parent / words[k]
            k += 1
            if w in ("-f", "-F"):
                sub = read_filelist(target, seen)
                files, incs, libs = files + sub[0], incs + sub[1], libs + sub[2]
                defs.update(sub[3])
            else:
                libs.append(target)
        elif w.startswith("+incdir+"):
            incs += [path.parent / x for x in w[8:].split("+") if x]
        elif w.startswith("+define+"):
            defs.update(define(x) for x in w[8:].split("+") if x)
        elif not w.startswith(("-", "+")):
            files.append(path.parent / w)
    return files, incs, libs, defs


def define(text):
    name, _, value = text.partition("=")
    return name, (None, value)


def collect(paths):
    """RTL files of folders, files and filelists."""
    files, incs, libs, defs = [], [], [], {}
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(x for x in p.rglob("*") if x.suffix.lower() in RTL_SUFFIX and x.is_file())
            incs += sorted({x.parent for x in p.rglob("*") if x.suffix.lower() in (".svh", ".vh")} | {p})
        elif p.suffix.lower() in (".f", ".flist", ".lst"):
            if not p.is_file():
                raise ScanError("file not found: %s" % p)
            got = read_filelist(p, set())
            files, incs, libs = files + got[0], incs + got[1], libs + got[2]
            defs.update(got[3])
        elif p.is_file():
            files.append(p)
            incs.append(p.parent)
        else:
            raise ScanError("not found: %s" % p)
    out, seen = [], set()
    for f in files:
        f = Path(f).resolve()
        if not f.is_file():
            raise ScanError("RTL file not found: %s" % f)
        if f not in seen:
            seen.add(f)
            out.append(f)
    return out, incs, libs, defs


def read_sizes(path):
    """CSV with the columns instance, gates, flops, mem_bits: sizes of whole instances from synthesis."""
    out = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for n, row in enumerate(csv.DictReader(f), 2):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            try:
                out[row["instance"]] = {k: float(row[k] or 0) for k in ("gates", "flops", "mem_bits")}
            except (KeyError, ValueError):
                raise ScanError("%s:%d needs instance, gates, flops and mem_bits" % (path, n))
    return out


# ------------------------------------------------------------------ analysis of the instance tree
def subtree(node):
    yield node
    for c in node.children:
        for n in subtree(c):
            yield n


def total(node):
    s = {"gates": 0.0, "flops": 0, "mem_bits": 0}
    for n in subtree(node):
        s["gates"] += n.gates
        s["flops"] += n.flops
        s["mem_bits"] += n.mem_bits
    return s


class Nets:
    """Directed net graph over (path, signal): connections of instance ports."""

    def __init__(self, design):
        self.fwd, self.back, self.nodes = {}, {}, {n.path: n for n in design.nodes}
        for n in design.nodes:
            for port, toks, scope in n.conns:
                if not toks or n.blackbox:
                    continue
                direction = n.ports.get(port)
                for name in design.reads(toks, scope):
                    up, down = (n.parent.path, name), (n.path, port)
                    a, b = (down, up) if direction == "output" else (up, down)
                    self.fwd.setdefault(a, set()).add(b)
                    self.back.setdefault(b, set()).add(a)

    def reach(self, start, table):
        seen, todo = {start}, [start]
        while todo:
            for x in table.get(todo.pop(), ()):
                if x not in seen:
                    seen.add(x)
                    todo.append(x)
        return seen

    def source(self, path, name):
        """Name of the net at its origin: a top port, or path.signal of the logic that drives it."""
        roots = [x for x in self.reach((path, name), self.back) if not self.back.get(x)]
        return " / ".join(sorted("%s.%s" % r for r in roots)[:3])


def loc(pos):
    return "%s:%d" % (pos[0].name, pos[1])


def fsm_of(design, node):
    """State registers: enum typed flops, or flops whose name says state."""
    out = []
    for name, bits in sorted(node.regs.items()):
        sig = node.signals[name]
        typ = design.base_type(sig["typ"], sig["scope"])
        members = [x[0] for x in typ.get("members", [])]
        if not members and not (STATE.search(name) and 1 < bits <= 16 and not sig["array"]):
            continue
        short = name.split(".")[-1]
        related = [c for c in node.cases if short in c[1] or set(c[3]) & set(members)]
        out.append({"register": name, "bits": bits, "states": len(members) or None,
                    "unused_codes": (1 << bits) - len(members) if members and bits < 31 else None,
                    "case_default": any(c[2] for c in related) if related else None,
                    "where": loc(related[0][4]) if related else loc(node.where)})
    return out


def candidates(design, nodes):
    """Mechanism hints, grouped by module and kind."""
    paths, out = {}, []
    for n in nodes:
        paths.setdefault(n.module, []).append(n.path)
    above = {}
    for n in nodes:
        above[n.path] = above[n.parent.path] + [n.parent.module] if n.parent else []
    for mod in sorted(paths):
        if mod not in design.modules:
            continue
        for kind, rx in HINTS:
            # An instance name counts only when no module above it already carries the same hint in its name.
            strong = bool(rx.search(mod)) or any(rx.search(p.split(".")[-1]) and not any(
                rx.search(x) for x in above[p]) for p in paths[mod])
            words = [(w, p) for w, p in design.words[mod].items() if rx.search(w) and w != mod]
            if strong or len(words) >= 2:
                first = design.modules[mod]
                ev = [loc((first["file"], first["line"]))] if strong else []
                out.append({"module": mod, "kind": kind, "strength": "name" if strong else "signals",
                            "instances": paths[mod][:8], "evidence": ev + [loc(p) + " " + w for w, p in words[:6]]})
    out.sort(key=lambda c: (c["strength"] != "name", c["module"], c["kind"]))
    for k, c in enumerate(out, 1):
        c["id"] = "SC-%03d" % k
    return out


def findings(design, nodes, nets, cands, fsms):
    out = []

    def add(kind, path, where, text):
        out.append({"id": "RF-%03d" % (len(out) + 1), "kind": kind, "instance": path, "where": where, "text": text})
    coded = {i for c in cands if c["kind"] in CODES for i in c["instances"]}
    for n in nodes:
        chain = [n.path.rsplit(".", k)[0] for k in range(n.path.count(".") + 1)]
        for name, depth, bits in n.memories:
            if not coded & set(chain[:3]) and not any(c.path in coded for c in n.children):
                add("memory without code", n.path, loc(n.where), "%s (%d words, %d bits) shows no ECC, parity or CRC "
                    "nearby" % (name, depth, bits))
        if n.latches:
            add("latch", n.path, loc(n.where), "%d latch bits; scan and logic self-test coverage needs a decision" % n.latches)
    for n in nodes:
        for f in fsms.get(n.path, []):
            if f["unused_codes"] and f["case_default"] is False:
                add("state machine without default", n.path, f["where"], "%s has %d unused codes and no case default; an "
                    "upset can lock it" % (f["register"], f["unused_codes"]))
    seen = set()
    for n in nodes:
        given = {p: t for p, t, _ in n.conns}
        for port, direction in n.ports.items():
            if direction == "output" and ALARM.search(port) and n.parent and not given.get(port):
                if (n.parent.module, n.path.split(".")[-1], port) not in seen:
                    seen.add((n.parent.module, n.path.split(".")[-1], port))
                    add("alarm not connected", n.path, loc(n.where), "output %s is left open" % port)
    paired = set()
    for c in cands:
        if c["kind"] != "lockstep or duplicate" or c["strength"] != "name":
            continue
        for path in c["instances"][:2]:
            top = nets.nodes[path]
            inner = [x for x in subtree(top) if x is not top and x.edges]
            for x in inner:
                if x.parent.path in paired:            # a copy inside a copy is the same pair
                    paired.add(x.path)
                    continue
                twins = [y for y in nodes if y.module == x.module and y not in inner and y.edges]
                if not twins or total(x)["gates"] < 200:
                    continue
                paired.add(x.path)
                a = tuple(nets.source(x.path, s) if s else "-" for s in x.edges[0])
                b = tuple(nets.source(twins[0].path, s) if s else "-" for s in twins[0].edges[0])
                same = [w for w, p, q in zip(("clock", "reset"), a, b) if p == q and p != "-"]
                add("redundant pair", x.path, loc(x.where), "copy of %s; %s" % (twins[0].path, (
                    "both use the same " + " and ".join(same) + " (%s)" % ", ".join(sorted(set(a) & set(b)))) if same else
                    "clock and reset have different sources"))
    inject = dict(HINTS)["error injection"]
    for mod in sorted({c["module"] for c in cands if c["strength"] == "name" and c["kind"] in TESTABLE}):
        if any(inject.search(w) for w in design.words[mod]):
            continue
        kinds = sorted({c["kind"] for c in cands if c["module"] == mod and c["strength"] == "name" and c["kind"] in TESTABLE})
        first = next(c for c in cands if c["module"] == mod)
        add("no error injection", first["instances"][0], loc((design.modules[mod]["file"], design.modules[mod]["line"])),
            "%s (%s) shows no error injection control; check whether software can test it in silicon" % (mod, ", ".join(kinds)))
    for name, where in sorted(design.blackboxes.items()):
        add("module not found", where[0], "-", "%s (%d instances) is not in the RTL that was given; its state is not "
            "counted" % (name, len(where)))
    return out


def scan(args):
    files, incs, libs, defs = collect(args.rtl)
    lib_files, lib_incs, more, lib_defs = collect(list(args.lib) + [str(x) for x in libs])
    defs.update(lib_defs)
    defs.update({"SYNTHESIS": (None, "")})
    defs.update(define(d) for d in args.define)
    incs = [Path(i) for i in args.incdir] + incs + lib_incs
    if not files:
        raise ScanError("no RTL file (%s) in the input" % ", ".join(RTL_SUFFIX))
    d = rp.Design(files + [f for f in lib_files if f not in files], defs, incs, args.mem_threshold)
    own_files = set(files)
    tops = [t for t in d.tops() if d.modules[t]["file"] in own_files]
    top = args.top or (tops[0] if len(tops) == 1 else None)
    if not top:
        raise ScanError("give --top; candidates: %s" % ", ".join(tops))
    if top not in d.modules:
        raise ScanError("top module not found: %s" % top)
    params = {}
    for p in args.param:
        name, _, value = p.partition("=")
        if name not in [x[0] for x in d.modules[top]["params"]]:
            raise ScanError("%s has no parameter %s" % (top, name))
        params[name] = rp.Expr([t for t in rp.TOKEN.findall(value)], lambda x: (_ for _ in ()).throw(rp.Unknown(x))).value()
    d.elaborate(top, params)
    nodes, nets = d.nodes, Nets(d)
    fsms = {n.path: f for n in nodes for f in [fsm_of(d, n)] if f}
    cands = candidates(d, nodes)
    found = findings(d, nodes, nets, cands, fsms)
    sizes = read_sizes(args.sizes) if args.sizes else {}
    for path in sizes:
        if path not in nets.nodes:
            raise ScanError("%s: instance not in the design: %s" % (args.sizes, path))
    used = {n.module for n in nodes}
    inv = {"schema": "vlsit-fusa-rtl/1", "top": top, "parameters": nets.nodes[top].params,
           "defines": {k: v[1] for k, v in sorted(defs.items())},
           "conditional_macros": {k: v for k, v in sorted(d.switches.items())},
           "files": [{"path": str(f), "name": f.name, "lines": f.read_text(encoding="utf-8", errors="replace").count("\n") + 1,
                      "sha256": hashlib.sha256(f.read_bytes()).hexdigest()} for f in d.files],
           "unused_modules": sorted(k for k, v in d.modules.items() if k not in used and v["file"] in own_files),
           "size_source": args.sizes or "text estimate", "sizes": sizes, "issues": sorted(set(d.issues)),
           "totals": total(d.root), "candidates": cands, "findings": found,
           "ports": [{"name": k, "direction": v, "bits": d.root.signals[k]["bits"]} for k, v in d.root.ports.items()],
           "instances": [{
               "path": n.path, "module": n.module, "where": loc(n.where), "blackbox": n.blackbox,
               "gates": round(n.gates), "flops": n.flops, "latches": n.latches, "mem_bits": n.mem_bits,
               "clocks": sorted({nets.source(n.path, e[0]) for e in n.edges if e[0]}),
               "resets": sorted({nets.source(n.path, e[1]) for e in n.edges if e[1]}),
               "memories": [{"name": a, "words": b, "bits": c} for a, b, c in n.memories],
               "fsm": fsms.get(n.path, []),
               "largest_registers": [{"name": k, "bits": v} for k, v in sorted(n.regs.items(), key=lambda x: -x[1])[:5]]}
               for n in nodes]}
    return d, nets, inv


# ------------------------------------------------------------------ draft of the safety model
def size_of(inv, path, whole):
    s = inv["sizes"].get(path)
    return dict(s) if s and whole else None


def cone_shares(d, nets, owner, bid):
    """Share of the state and of the logic of a block behind its data, control and alarm outputs.

    Return {"permanent": {kind: share}, "transient": {...}, "outputs": {kind: [names]}}; kind "none" reaches no output.
    Logic that several kinds use is divided equally between them.
    """
    paths = {p for p, b in owner.items() if b == bid}
    root = d.root.path
    ends, weight = {}, {}
    for p in paths:
        n = nets.nodes[p]
        for s in set(n.weight) | set(n.regs):
            weight[(p, s)] = (n.weight.get(s, 0.0) + 6.0 * n.regs.get(s, 0), n.regs.get(s, 0))
        for s, sig in n.signals.items():
            leaves = any(owner.get(q[0]) != bid for q in nets.fwd.get((p, s), ())) or p == root and n.ports.get(s) == "output"
            if leaves and (s in n.writes or n.ports.get(s) == "output"):
                base = s.split(".")[-1]
                kind = "alarm" if ALARM.search(base) else "control" if CONTROL.search(base) or sig["bits"] == 1 else "data"
                ends.setdefault(kind, []).append((p, s))
    seen = {}
    for kind, starts in sorted(ends.items()):
        done, todo = set(starts), list(starts)
        while todo:
            p, s = todo.pop()
            near = [(p, x) for x in nets.nodes[p].sources.get(s, ())] + [q for q in nets.back.get((p, s), ()) if q[0] in paths]
            for q in near:
                if q not in done:
                    done.add(q)
                    todo.append(q)
        for q in done:
            seen.setdefault(q, []).append(kind)
    out = {"outputs": {k: sorted({s.split(".")[-1] for _, s in v}) for k, v in ends.items()}}
    for k, typ in enumerate(("permanent", "transient")):
        total_w = sum(w[k] for w in weight.values())
        part = {}
        for q, w in sorted(weight.items()):
            for kind in seen.get(q, ["none"]):
                part[kind] = part.get(kind, 0.0) + w[k] / len(seen.get(q, ["none"]))
        out[typ] = {kind: v / total_w for kind, v in part.items() if total_w and v / total_w >= 0.0005}
    return out


def draft_rows(b, cone):
    """[(type, mode class, text, share, basis)] of a block, and the reasons for classes without a row."""
    rows, missing = [], {}
    if b["mem_bits"]:                                    # shares depend on the failure rates, which the scan does not know
        for typ, modes in (
                ("permanent", (("cell", "wrong value of one or two cells"), ("address", "address decoder: wrong, no or several rows"),
                               ("control", "write enable or timing of the memory"), ("output", "output register or multiplexer"))),
                ("transient", (("cell", "one or two cells flip in a word"), ("cell_multi", "more than two cells flip in a word")))):
            rows += [(typ, k, text, None, "") for k, text in modes]
        return rows, missing
    for typ in ("permanent", "transient"):
        part = cone.get(typ, {})
        if typ == "transient" and not b["flops"]:
            continue
        if not part:
            rows += [(typ, k, text, 0.25, "uniform") for k, text in (
                ("value", "wrong value"), ("omission", "action missing"), ("commission", "unintended action"),
                ("timing", "action too early or too late"))]
            continue
        got = []
        names = {k: ", ".join(v[:3]) + (" and %d more" % (len(v) - 3) if len(v) > 3 else "") for k, v in cone["outputs"].items()}
        if part.get("data"):
            got.append(("value", "wrong value on %s" % names["data"], part["data"]))
        if part.get("control"):
            for k, text in (("omission", "action missing on %s"), ("commission", "unintended action on %s"),
                            ("timing", "action too early or too late on %s")):
                got.append((k, text % names["control"], part["control"] / 3))
        if part.get("alarm"):
            got.append(("omission", "alarm not raised on %s" % names["alarm"], part["alarm"]))
        if part.get("none"):
            got.append(("value", "state or logic without a path to an output of the block", part["none"]))
        shares = [round(x[2], 4) for x in got]
        big = shares.index(max(shares))
        shares[big] = round(shares[big] + 1 - sum(shares), 4)
        rows += [(typ, k, text, s, "cone") for (k, text, _), s in zip(got, shares)]
        for k in ("value", "omission", "commission", "timing"):
            if k not in [x[0] for x in got]:
                missing[k] = "TODO: the scan found no output for this class"
    return rows, missing


def draft(d, nets, inv, merge_below, depth):
    """Blocks and connections in the schema of vlsit_model_schema.md, with FMEDA rows to complete."""
    blocks, owner, ids = [], {}, {}

    def small(n):
        t = total(n)
        return t["gates"] < merge_below and t["mem_bits"] == 0

    def name_of(n):
        text = re.sub(r"^gen_|\.gen_", lambda x: x.group()[:1] if x.group()[0] == "." else "", n.path[len(n.parent.path) + 1:]
                      ) if n.parent else n.path
        return text[-33:]

    def add(name, parent, n, rtl, size, function):
        bid = "B%03d" % (len(blocks) + 1)
        b = {"id": bid, "name": name[:33], "function": function, "parent": parent, "rtl": rtl, "module": n.module}
        if size is not None:
            measured = inv["size_source"] != "text estimate" and size.pop("measured", False)
            b.update({"gates": int(round(size["gates"])), "flops": int(size["flops"]), "mem_bits": int(size["mem_bits"]),
                      "size_basis": inv["size_source"] if measured else "RTL scan, text estimate",
                      "size_confidence": "measured" if measured else "assumed"})
        blocks.append(b)
        return bid

    def visit(n, parent, level):
        kept = [c for c in n.children if not c.blackbox and not small(c)] if level < depth else []
        if n.path in inv["sizes"] and not any(p.startswith(n.path + ".") for p in inv["sizes"]):
            kept = []                                    # one measured size for the whole instance
        if not kept:
            size = size_of(inv, n.path, True)
            size = dict(size, measured=True) if size else total(n)
            ids[n.path] = add(name_of(n), parent, n, [n.path + "/**"], size, "TODO: function from the RTL")
            for x in subtree(n):
                owner[x.path] = ids[n.path]
            return
        ids[n.path] = add(name_of(n), parent, n, [], None, "TODO: function from the RTL")
        merged = [c for c in n.children if c not in kept]
        s = {"gates": n.gates, "flops": n.flops, "mem_bits": n.mem_bits}
        rtl = [n.path]
        for c in merged:
            t = total(c)
            for k in s:
                s[k] += t[k]
            if t["gates"] or t["flops"] or not c.blackbox:
                rtl.append(c.path + "/**")
        if s["gates"] >= 1 or s["mem_bits"]:
            own = add("own logic of " + name_of(n)[-19:], ids[n.path], n, rtl, s, "TODO: function of the logic written "
                      "directly in %s, with its %d small instances" % (n.module, len(merged)))
        else:
            own = ids[n.path]
        for x in [n] + [y for c in merged for y in subtree(c)]:
            owner[x.path] = own
        for c in kept:
            visit(c, ids[n.path], level + 1)

    visit(d.root, None, 0)
    env = {"id": "ENV", "name": "environment", "function": "TODO: neighbours of the design", "parent": None, "kind": "external"}
    timing = {k for n in d.nodes for e in n.edges for s in e if s for k in nets.reach((n.path, s), nets.back)}
    links = {}
    for n in d.nodes:
        starts = [(n.path, w) for w in n.writes]
        if n is d.root:
            starts += [(n.path, p) for p, v in n.ports.items() if v == "input"]
        for s in starts:
            if s in timing:
                continue
            src = "ENV" if n is d.root and n.ports.get(s[1]) == "input" else owner[n.path]
            for path, name in nets.reach(s, nets.fwd):
                x = nets.nodes[path]
                if name in x.reads and owner[path] != src:
                    links.setdefault((src, owner[path]), {})[s[1].split(".")[-1]] = n.signals[s[1]]["bits"]
                if x is d.root and x.ports.get(name) == "output" and src != "ENV":
                    links.setdefault((src, "ENV"), {})[name] = x.signals[name]["bits"]
    size = {k: sum(v.values()) for k, v in links.items()}
    widest = {max((k for k in size if k[end] == i), key=lambda k: size[k]) for end in (0, 1) for i in {k[end] for k in size}}
    conns = []
    for (a, b), names in sorted(links.items()):
        names = sorted(names, key=lambda x: (ALARM.search(x) is None, x))
        more = " +%d" % (len(names) - 1) if len(names) > 1 else ""
        kind = "alarm" if all(ALARM.search(x) for x in names) else "data"
        conns.append({"from": a, "to": b, "label": names[0][:28 - len(more)] + more, "kind": kind})
        if len(links) > 40 and (a, b) not in widest:
            conns[-1]["draw"] = False                    # kept for the analysis, left out of the diagram
    parents = {b["parent"] for b in blocks}
    rows = []
    for b in blocks:
        if b["id"] in parents:
            continue
        found, missing = draft_rows(b, cone_shares(d, nets, owner, b["id"]))
        if missing:
            b["modes_excluded"] = missing
        for typ, kind, text, share, basis in found:
            rows.append({"id": "FM-%03d" % (len(rows) + 1), "block": b["id"], "subpart": "", "type": typ, "mode_class": kind,
                         "mode": "TODO: " + text, "local_effect": "", "goal_effect": "", "goals": [], "violation": "",
                         "share": share, "share_basis": basis, "f_safe": None, "f_safe_basis": "", "f_safe_method": "",
                         "sm_rf": [], "sm_latent": []})
    return {"meta": {"schema": "vlsit-fusa/2", "ip": d.root.module, "version": "0.1", "date": "", "asil": "", "source_spec": "", "selected_config": "",
                     "source_rtl": {"top": inv["top"], "inventory": inv["top"] + "_rtl_inventory.json",
                                    "parameters": {k: v for k, v in inv["parameters"].items() if isinstance(v, int)},
                                    "files": len(inv["files"])}},
            "blocks": [env] + blocks, "connections": conns, "fmeda": rows, "mechanisms": [], "recommendations": [],
            "rtl_candidates": {c["id"]: "" for c in inv["candidates"]},
            "rtl_findings": {f["id"]: "" for f in inv["findings"]}}


# ------------------------------------------------------------------ report for reading
def report(inv, model):
    def table(head, rows):
        def cell(v):
            return str(v).replace("|", "\\|").replace("\n", " ")
        return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                         + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]) + "\n"
    t = inv["totals"]
    o = ["# RTL inventory for the safety analysis: %s\n" % inv["top"],
         "Generated by `vlsit_fusa_rtl.py scan`. Mechanism candidates come from names and are questions, not proof; "
         "read the RTL before a coverage is claimed.\n",
         table(["Item", "Value"], [
             ["Files", len(inv["files"])], ["Instances", len(inv["instances"])], ["Flops", t["flops"]],
             ["Memory bits", t["mem_bits"]], ["Gates (NAND2 equivalents)", int(t["gates"])], ["Size source", inv["size_source"]],
             ["Modules not used below the top", ", ".join(inv["unused_modules"]) or "-"],
             ["Conditional macros defined", ", ".join(k for k, v in inv["conditional_macros"].items() if v) or "-"],
             ["Conditional macros not defined", ", ".join(k for k, v in inv["conditional_macros"].items() if not v) or "-"]])]
    o.append("## Not resolved\n")
    o.append("\n".join("- " + i for i in inv["issues"]) + "\n" if inv["issues"] else "Nothing.\n")
    o.append("## Findings to answer\n")
    o.append(table(["ID", "Kind", "Instance", "Where", "Finding"], [
        [f["id"], f["kind"], f["instance"], f["where"], f["text"]] for f in inv["findings"]]))
    o.append("## Mechanism candidates to confirm or reject\n")
    o.append(table(["ID", "Kind", "Module", "Hint from", "Instances", "Evidence"], [
        [c["id"], c["kind"], c["module"], c["strength"], ", ".join(c["instances"][:3]), "; ".join(c["evidence"][:4])]
        for c in inv["candidates"]]))
    o.append("## Blocks of the draft model\n")
    o.append(table(["Block", "Name", "Parent", "Module", "Gates", "Flops", "Memory bits"], [
        [b["id"], b["name"], b["parent"] or "-", b.get("module", "-"), b.get("gates", "-"), b.get("flops", "-"),
         b.get("mem_bits", "-")] for b in model["blocks"] if b.get("kind") != "external"]))
    o.append("## State machines\n")
    o.append(table(["Instance", "Register", "Bits", "States", "Unused codes", "Case default", "Where"], [
        [i["path"], f["register"], f["bits"], f["states"] or "?", "?" if f["unused_codes"] is None else f["unused_codes"],
         {True: "yes", False: "no", None: "?"}[f["case_default"]], f["where"]] for i in inv["instances"] for f in i["fsm"]]))
    o.append("## Instances with state\n")
    o.append(table(["Instance", "Module", "Where", "Flops", "Memory bits", "Clocks", "Resets"], [
        [i["path"], i["module"], i["where"], i["flops"], i["mem_bits"], ", ".join(i["clocks"]), ", ".join(i["resets"])]
        for i in inv["instances"] if i["flops"] or i["mem_bits"]]))
    return "\n".join(o)


# ------------------------------------------------------------------ verification of a model
def expand(entry, paths):
    if entry.endswith("/**"):
        base = entry[:-3]
        return [p for p in paths if p == base or p.startswith(base + ".")]
    return [entry] if entry in paths else []


def verify(model, inv, check_files=True):
    """Return (errors, warnings) of the comparison of a safety model with an RTL inventory."""
    err, warn = [], []
    inst = {i["path"]: i for i in inv["instances"]}
    if model.get("meta", {}).get("source_rtl", {}).get("top") != inv["top"]:
        err.append("meta.source_rtl.top is not %s" % inv["top"])
    seen = {}
    for b in m.leaves(model):
        if b.get("planned"):
            if b.get("rtl"):
                err.append("%s is planned but names RTL" % b["id"])
            continue
        if not b.get("rtl"):
            err.append("%s has no rtl; name its instances, or set planned for hardware that does not exist yet" % b["id"])
            continue
        s = {"flops": 0, "mem_bits": 0, "gates": 0}
        for e in b["rtl"]:
            hit = expand(e, inst)
            if not hit:
                err.append("%s: rtl entry is not in the inventory: %s" % (b["id"], e))
            for p in hit:
                if p in seen:
                    err.append("%s is counted in %s and %s" % (p, seen[p], b["id"]))
                seen[p] = b["id"]
                for k in s:
                    s[k] += inst[p][k]
        if b.get("size_confidence") not in ("measured", "supplier"):
            for k, what in (("flops", "flops"), ("mem_bits", "memory bits")):
                if abs(b.get(k, 0) - s[k]) > 0.01 * max(s[k], 100):
                    err.append("%s: %d %s in the model, %d in the RTL" % (b["id"], b.get(k, 0), what, s[k]))
            if abs(b.get("gates", 0) - s["gates"]) > 0.2 * max(s["gates"], 100):
                warn.append("%s: %d gates in the model, %d estimated from the RTL" % (b["id"], b.get("gates", 0), s["gates"]))
    for p, i in inst.items():
        if p not in seen and (i["flops"] or i["mem_bits"] or i["gates"]):
            err.append("RTL not covered by a block: %s (%s, %d flops, %d memory bits)" % (p, i["module"], i["flops"], i["mem_bits"]))
    lines = {}
    for f in inv["files"]:
        lines[f["name"]] = max(f["lines"], lines.get(f["name"], 0))
        if check_files:
            p = Path(f["path"])
            if not p.is_file():
                warn.append("RTL file not found any more: %s" % f["path"])
            elif hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
                err.append("RTL changed after the scan: %s; scan again" % f["name"])
    for s in model["mechanisms"]:
        if s.get("rtl_status") not in ("implemented", "partial", "absent", "external"):
            err.append("%s.rtl_status must be implemented, partial, absent or external" % s["id"])
        elif s["rtl_status"] not in ("absent", "external"):
            if not s.get("rtl_evidence"):
                err.append("%s is %s without rtl_evidence" % (s["id"], s["rtl_status"]))
            for e in s.get("rtl_evidence", []) + (s.get("injection") or {}).get("evidence", []):
                k = re.match(r"([\w.-]+):(\d+)", e)
                if not k or k.group(1) not in lines or not 1 <= int(k.group(2)) <= lines[k.group(1)]:
                    err.append("%s: evidence is not file:line of the scanned RTL: %s" % (s["id"], e))
    known = {x["id"] for sec in ("mechanisms", "recommendations", "dfa", "open_issues", "assumptions") for x in model.get(sec, [])}
    for sec, items in (("rtl_candidates", inv["candidates"]), ("rtl_findings", inv["findings"])):
        given = model.get(sec, {})
        for x in items:
            a = str(given.get(x["id"], "")).strip()
            if not a:
                err.append("%s %s is not answered: %s in %s" % (sec, x["id"], x["kind"], x.get("module") or x["instance"]))
            elif re.match(r"(SM|REC|DFI|OI|AOU)-\w+\Z", a) and a not in known:
                err.append("%s %s refers to unknown %s" % (sec, x["id"], a))
        for i in sorted(set(given) - {x["id"] for x in items}):
            err.append("%s %s is not in the inventory; scan and model do not match" % (sec, i))
    if inv["issues"]:
        warn.append("the scan left %d unresolved item(s); read them in the inventory" % len(inv["issues"]))
    if any(i["blackbox"] for i in inv["instances"]):
        warn.append("modules without RTL: %s" % ", ".join(sorted({i["module"] for i in inv["instances"] if i["blackbox"]})))
    return err, warn


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action", required=True)
    s = sub.add_parser("scan", help="write the inventory and the draft model")
    s.add_argument("rtl", nargs="+", help="RTL folders, files or filelists (.f)")
    s.add_argument("--top", help="top module (needed when several are possible)")
    s.add_argument("--out", required=True, help="output folder")
    s.add_argument("--lib", action="append", default=[], help="folder, file or filelist of shared cells and libraries")
    s.add_argument("--incdir", action="append", default=[], help="include folder")
    s.add_argument("--define", action="append", default=[], help="NAME or NAME=VALUE; SYNTHESIS is always defined")
    s.add_argument("--param", action="append", default=[], help="NAME=VALUE of a top parameter")
    s.add_argument("--sizes", help="CSV with instance,gates,flops,mem_bits from synthesis")
    s.add_argument("--mem-threshold", type=int, default=2048, help="arrays from this size in bits count as memory (2048)")
    s.add_argument("--merge-below", type=int, default=300, help="smaller instances join the own logic of the parent (300 gates)")
    s.add_argument("--depth", type=int, default=99, help="deepest level that becomes a block of its own")
    s.add_argument("--force", action="store_true", help="overwrite existing output files")
    v = sub.add_parser("verify", help="compare a safety model with an inventory")
    v.add_argument("model")
    v.add_argument("inventory")
    a = ap.parse_args()
    try:
        if a.action == "verify":
            err, warn = verify(m.load(a.model), m.load(a.inventory))
            for e in err[:60]:
                print("ERROR: " + e)
            for w in warn[:20]:
                print("WARN: " + w)
            print("VERIFY: %s (%d errors, %d warnings)" % ("FAIL" if err else "PASS", len(err), len(warn)))
            return 1 if err else 0
        d, nets, inv = scan(a)
        model = draft(d, nets, inv, a.merge_below, a.depth)
        out = Path(a.out)
        texts = {inv["top"] + "_rtl_inventory.json": json.dumps(inv, indent=1, ensure_ascii=False) + "\n",
                 inv["top"] + "_rtl_inventory.md": report(inv, model),
                 inv["top"] + "_safety_draft.json": json.dumps(model, indent=1, ensure_ascii=False) + "\n"}
        old = [str(out / n) for n in texts if (out / n).exists()]
        if old and not a.force:
            raise ScanError("output exists, pass --force to overwrite: " + ", ".join(old))
        out.mkdir(parents=True, exist_ok=True)
        for n, text in texts.items():
            (out / n).write_text(text, encoding="utf-8")
            print("WROTE: %s" % (out / n))
        t = inv["totals"]
        print("SCAN: top %s, %d files, %d instances, %d flops, %d memory bits, %d gates (%s)" % (
            inv["top"], len(inv["files"]), len(inv["instances"]), t["flops"], t["mem_bits"], t["gates"], inv["size_source"]))
        print("DRAFT: %d blocks, %d connections; TO ANSWER: %d mechanism candidates, %d findings; UNRESOLVED: %d" % (
            len(model["blocks"]) - 1, len(model["connections"]), len(inv["candidates"]), len(inv["findings"]), len(inv["issues"])))
        return 0
    except (ScanError, m.ModelError, rp.Unknown, OSError) as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
