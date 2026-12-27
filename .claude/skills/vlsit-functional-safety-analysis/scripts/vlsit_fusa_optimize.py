#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_optimize.py
# Function : Find the mechanism sets that reach every gate with the least hardware, and the margin of a set
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Branch and bound over the mechanisms of a safety model, and the sensitivity of a verdict.

The result is a proposal. It obeys the gates of every goal and the relations that the model states (requires, excludes,
measures against dependent failures, must, forbid, latency). It cannot know a relation that is missing in the model.
"""
import re

import vlsit_fusa_model as m

EPS = 1e-9
CRITICAL = 0.10          # a coverage that may lose less than this fraction decides the verdict


def options(model):
    o = dict(model.get("optimize") or {})
    return {"must": list(o.get("must", [])), "forbid": list(o.get("forbid", [])), "margin": o.get("margin", 0.0),
            "min_block_spfm": o.get("min_block_spfm", 0.0), "max_latency_cycles": o.get("max_latency_cycles")}


def collector_blocks(model):
    """Blocks that fault_reaction.collector names, by ID, by instance name or by full name."""
    text = str(model.get("fault_reaction", {}).get("collector", ""))
    words = set(re.findall(r"[A-Za-z_]\w*", text))
    return [b for b in model["blocks"] if b["id"] in words or b["name"].split(".")[-1] in words
            or re.search(r"\b%s\b" % re.escape(b["name"].lower()), text.lower())]


def alarm_path(model):
    """Mechanisms whose block is the alarm collector of fault_reaction: without it no detected fault reaches the safe state."""
    return {b["sm"] for b in collector_blocks(model) if b.get("sm")}


class Problem(object):
    def __init__(self, model, must=(), asil=None, margin=None):
        self.model, self.ev, self.opt = model, m.Evaluator(model, asil), options(model)
        self.sms = self.ev.sms
        self.margin = self.opt["margin"] if margin is None else margin
        self.rated = [(g, lim) for g in self.ev.goals for lim in [self.ev.limits(g)] if lim]
        self.need = {i: set(s.get("requires", [])) for i, s in self.sms.items()}
        for d in model.get("dfa", []):                       # a redundancy is only allowed with its measures
            for i in d.get("applies_to", []):
                self.need[i] |= set(d.get("mechanisms", [])) - {i}
        self.never = {i: set(s.get("excludes", [])) for i, s in self.sms.items()}
        self.must = self.close(set(must) | set(self.opt["must"]) | (alarm_path(model) - set(self.opt["forbid"])))
        self.free = [i for i in self.sms if i not in self.must and i not in self.opt["forbid"] and i not in self.ev.slow]
        self.free.sort(key=lambda i: (-self.ev.cost[i], i))

    def close(self, ids):
        ids, todo = set(ids), list(ids)
        while todo:
            for i in self.need[todo.pop()] - ids:
                ids.add(i)
                todo.append(i)
        return ids

    def latency(self, ids):
        return sum((self.sms[i].get("cost") or {}).get("latency_cycles", 0) for i in ids)

    def allowed(self, ids):
        lim = self.opt["max_latency_cycles"]
        return (all(self.need[i] <= ids and not self.never[i] & ids for i in ids) and not ids & set(self.opt["forbid"])
                and (lim is None or self.latency(ids) <= lim))

    def slack(self, sums):
        """Smallest unused part of any allowance; below 0 a gate fails."""
        out = 1.0
        for g, (spfm, lfm, pmhf) in self.rated:
            x = self.ev.metrics(sums[g])
            out = min(out, 1 - (1 - min(x["spfm_p"], x["spfm_t"])) / (1 - spfm), 1 - (1 - x["lfm"]) / (1 - lfm),
                      1 - x["pmhf"] / pmhf if x["pmhf"] < pmhf else -EPS * 10)
        return out

    def ok(self, ids):
        if not self.allowed(ids) or ids & self.ev.slow:
            return False
        blocks = {} if self.opt["min_block_spfm"] else None
        if self.slack(self.ev.sums(self.ev.mask(ids), blocks=blocks)[0]) < self.margin - EPS:
            return False
        return blocks is None or all(1 - rf / lam >= self.opt["min_block_spfm"] for lam, rf in blocks.values() if lam)

    def bound(self, ids, more):
        """No superset of ids inside ids + more can have a larger slack than this."""
        both = self.ev.mask(ids | more)
        return self.slack(self.ev.sums(both, self.ev.mask(ids), both)[0])

    def key(self, ids):
        return round(self.ev.area(ids), 9), len(ids)


def search(model, must=(), asil=None, margin=None, nodes=20000):
    """Cheapest allowed set that passes: {"set", "result", "proven", "nodes"}; set is None when nothing was found."""
    p = Problem(model, must, asil, margin)
    best, count, stopped = [None], [0], [False]

    def offer(ids):
        if best[0] is None or p.key(ids) < p.key(best[0]):
            best[0] = set(ids)
    full = p.close(p.must | set(p.free))
    if p.ok(full):
        cur = set(full)
        for i in sorted(full - p.must, key=lambda i: (-p.ev.cost[i], i)):
            if p.ok(cur - {i}):
                cur.discard(i)
        offer(cur)

    def walk(ids, rest):
        if stopped[0]:
            return
        count[0] += 1
        if count[0] > nodes:
            stopped[0] = True
            return
        if best[0] is not None and p.key(ids) >= p.key(best[0]):
            return
        if p.ok(ids):                                        # every superset costs at least as much
            offer(ids)
            return
        if not rest:
            return
        if p.bound(ids, set(rest)) < p.margin - EPS:
            return
        walk(ids, rest[1:])
        walk(ids | {rest[0]}, rest[1:])
    walk(set(p.must), p.free)
    ids = best[0]
    order = [i for i in p.sms if ids and i in ids]
    return {"set": order if ids is not None else None, "result": p.ev.compute(order) if ids is not None else None,
            "proven": not stopped[0], "nodes": min(count[0], nodes), "latency": p.latency(ids or ())}


def widest(model, must=(), asil=None):
    """Set with the largest margin that was found, without the mechanisms that do not add to it."""
    p = Problem(model, must, asil, 0.0)
    cur = p.close(p.must | set(p.free))
    if not p.ok(cur):
        return None
    slack = lambda ids: p.slack(p.ev.sums(p.ev.mask(ids))[0])  # noqa: E731
    top = slack(cur)
    for i in sorted(cur - p.must, key=lambda i: (-p.ev.cost[i], i)):
        less = cur - {i}
        if p.ok(less) and slack(less) >= top - EPS:
            cur, top = less, slack(less)
    order = [i for i in p.sms if i in cur]
    return {"set": order, "result": p.ev.compute(order), "proven": False, "nodes": 0, "latency": p.latency(cur)}


def designs(model, must=(), asil=None, nodes=20000):
    """[(name, meaning, found)]: smallest area, balanced, largest margin."""
    base = options(model)["margin"]
    mid = max(base, 0.25)
    return [("Smallest area", "least added area that passes%s" % (" with %d %% margin" % round(base * 100) if base else ""),
             search(model, must, asil, base, nodes)),
            ("Balanced", "least added area that keeps %d %% of every allowance unused" % round(mid * 100),
             search(model, must, asil, mid, nodes)),
            ("Largest margin", "largest margin that was found", widest(model, must, asil) or {
                "set": None, "result": None, "proven": False, "nodes": 0, "latency": 0})]


def contributions(model, ids, asil=None):
    """What each mechanism of a set buys: [(id, residual FIT that returns without it, kilogates, [gates that fail without it])]."""
    p, ids = Problem(model, (), asil), list(ids)
    full, out = p.ev.compute(ids), []
    for i in ids:
        r = p.ev.compute([x for x in ids if x != i])
        gain = r["sums"]["permanent"]["rf"] + r["sums"]["transient"]["rf"] - (
            full["sums"]["permanent"]["rf"] + full["sums"]["transient"]["rf"])
        lost = [k for k, ok in r["gates"].items() if not ok and full["gates"][k]]
        why = ["%s needs it" % x for x in ids if x != i and i in p.need[x]]
        if i in alarm_path(model):
            why.append("alarm path")
        if i in p.opt["must"]:
            why.append("required by optimize.must")
        out.append((i, gain, p.ev.cost[i] / 1000.0, lost + why))
    return out


def removable(model, cfg, asil=None):
    """Mechanisms of a passing configuration that no gate, relation or requirement of the model needs."""
    if not m.compute_config(model, cfg, asil)["pass"]:
        return []
    return [i for i, _, _, why in contributions(model, cfg["mechanisms"], asil) if not why]


def margins(model, cfg, asil=None, steps=12):
    """[(mechanism, largest fraction of its coverage that may be lost while every gate still passes)], smallest first."""
    p = Problem(model, (), asil, 0.0)
    if not p.rated or not m.compute_config(model, cfg, asil)["pass"]:
        return []
    ids, rows = p.ev.mask(cfg["mechanisms"]), p.ev.rows
    out = []

    def passes(bit, keep):
        new = []
        for r in rows:
            rfs = r[2]
            if any(b == bit for _, b in rfs):
                rfs = sorted(((dc * keep if b == bit else dc, b) for dc, b in rfs), key=lambda x: -x[0])
            lats = r[3]
            if any(b == bit for _, b in lats):
                lats = sorted(((dc * keep if b == bit else dc, b) for dc, b in lats), key=lambda x: -x[0])
            new.append(r[:2] + (rfs, lats) + r[4:])
        p.ev.rows = new
        try:
            return p.slack(p.ev.sums(ids)[0]) >= 0
        finally:
            p.ev.rows = rows
    for i in cfg["mechanisms"]:
        bit = p.ev.bit[i]
        if passes(bit, 0.0):
            out.append((i, 1.0))
            continue
        lo, hi = 0.0, 1.0                                    # hi keeps passing
        for _ in range(steps):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if passes(bit, mid) else (mid, hi)
        out.append((i, 1 - hi))
    return sorted(out, key=lambda x: (x[1], x[0]))


def variants(model):
    """Models with one group of inputs changed: [(name, model)]."""
    groups = {}
    for r in model["fmeda"]:
        groups.setdefault((r["block"], r["type"]), []).append(r)
    even = [dict(r, share=1.0 / len(groups[(r["block"], r["type"])])) for r in model["fmeda"]]
    unsafe = [dict(r, f_safe=0.0, goal_view={g: dict(v, f_safe=0.0) for g, v in r.get("goal_view", {}).items()})
              for r in model["fmeda"]]
    double = {k: dict(v, value=v["value"] * 2) for k, v in model["fit_basis"].items()}
    return [("Equal shares for all failure modes of a block", dict(model, fmeda=even)),
            ("No safe faults", dict(model, fmeda=unsafe)),
            ("All base failure rates doubled", dict(model, fit_basis=double))]


def sensitivity(model, cfg, asil=None):
    """{"base", "variants": [(name, result)], "margins"}"""
    return {"base": m.compute_config(model, cfg, asil), "margins": margins(model, cfg, asil),
            "variants": [(n, m.compute_config(x, cfg, asil)) for n, x in variants(model)]}


def critical(model, cfg, asil=None):
    """Mechanisms whose coverage decides the verdict: they need evidence first."""
    return [(i, k) for i, k in margins(model, cfg, asil) if k < CRITICAL]
