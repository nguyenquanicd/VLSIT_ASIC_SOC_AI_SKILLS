#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_model.py
# Function : Load, check and compute the functional safety model (failure rates, SPFM, LFM, PMHF, gates, score)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Safety model shared by the workbook, diagram and report writers.

All failure rates are in FIT (failures per 1e9 hours). Formulas are documented in
reference/vlsit_fmeda_method.md.
"""
import importlib
import json
import re
import sys
from pathlib import Path

# ISO 26262-5:2018 target values: SPFM, LFM, PMHF in FIT. ASIL A has none.
TARGETS = {
    "A": None,
    "B": (0.90, 0.60, 100.0),
    "C": (0.97, 0.80, 100.0),
    "D": (0.99, 0.90, 10.0),
}
WEIGHTS = {"SPFM": 30, "LFM": 20, "PMHF": 30, "FTTI": 10, "Area": 10}
FAULT_TYPES = ("permanent", "transient")
FIT_KEYS = ("logic_permanent_per_mgate", "memory_permanent_per_mbit",
            "flop_transient_per_mflop", "memory_transient_per_mbit")
CONFIDENCE = ("measured", "supplier", "literature", "assumed")
SET_KEY = "logic_transient_per_mgate"        # optional: single event transients in combinational logic
RUNS = ("continuous", "periodic", "startup", "on_demand")
MBIT = 1048576.0
INJECTION = ("implemented", "planned", "partial", "absent", "not_applicable")
INJECTION_FIELDS = ("control", "stimulus", "expected", "restore", "guard", "hardware")
CLOCK_RESET_MONITOR = re.compile(r"\b(?:clock|clk|reset|rst)\b.*\b(?:monitor\w*|supervis\w*)|\b(?:monitor\w*|supervis\w*)\b.*\b(?:clock|clk|reset|rst)\b", re.I)


class ModelError(Exception):
    pass


def load(path):
    p = Path(path)
    if not p.is_file():
        raise ModelError("model file not found: %s" % p)
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise ModelError("invalid JSON in %s: %s" % (p, exc))


def index(model, key):
    return {x.get("id"): x for x in model.get(key, [])}


def children(model, parent):
    return [b for b in model["blocks"] if b.get("parent") == parent]


def leaves(model):
    parents = {b.get("parent") for b in model["blocks"]}
    return [b for b in model["blocks"] if b["id"] not in parents and b.get("kind") != "external"]


def lineage(blocks, bid):
    """[top ancestor, ..., bid]"""
    out = []
    while bid is not None and bid not in out:
        out.insert(0, bid)
        bid = blocks[bid].get("parent")
    return out


def related(blocks, a, b):
    return a in lineage(blocks, b) or b in lineage(blocks, a)


def block_fit(model, b):
    f = {k: model["fit_basis"][k]["value"] for k in FIT_KEYS}
    gates, flops, bits = b.get("gates", 0), b.get("flops", 0), b.get("mem_bits", 0)
    return {
        "permanent": gates / 1e6 * f[FIT_KEYS[0]] + bits / MBIT * f[FIT_KEYS[1]],
        "transient": flops / 1e6 * f[FIT_KEYS[2]] + bits / MBIT * f[FIT_KEYS[3]]
        + gates / 1e6 * model["fit_basis"].get(SET_KEY, {}).get("value", 0.0),
    }


def entry_dc(sm, e, which, ftype):
    """Coverage of one mechanism for one failure mode row, by fault type."""
    if which == "latent":
        return e.get("dc", sm.get("dc_latent", 0.0))
    if ftype == "transient":
        runs = sm.get("runs")
        if runs == "startup" or runs in ("periodic", "on_demand") and not e.get("transient_argument"):
            return 0.0                                   # the fault is gone, or has done its harm, before the test runs
        return e.get("dc", sm.get("dc_rf_transient", sm.get("dc_rf", 0.0)))
    return e.get("dc", sm.get("dc_rf", 0.0))


def coverage(model, row, cfg, which):
    """Highest coverage among the active mechanisms; coverages are never multiplied."""
    sms = index(model, "mechanisms")
    best = row.get("f_perceived", 0.0) if which == "latent" else 0.0
    for e in row.get("sm_" + which, []):
        if e["sm"] in cfg["mechanisms"]:
            best = max(best, entry_dc(sms[e["sm"]], e, which, row["type"]))
    return best


def exists(block, cfg):
    return block.get("sm") is None or block["sm"] in cfg["mechanisms"]


def compute_row(model, row, cfg):
    b = index(model, "blocks")[row["block"]]
    lam = block_fit(model, b)[row["type"]] * row["share"] if exists(b, cfg) else 0.0
    ns = lam * (1 - row["f_safe"])
    dc = coverage(model, row, cfg, "rf")
    dcl = coverage(model, row, cfg, "latent")
    rf = ns * (1 - dc) if row["violation"] == "single" else 0.0
    latent = (ns - rf) * (1 - dcl) if row["type"] == "permanent" else 0.0
    return {"lambda": lam, "ns": ns, "dc": dc, "rf": rf, "dcl": dcl, "latent": latent}


def sm_ftti(model, sm_id):
    """Smallest FTTI among the goals of the rows this mechanism protects."""
    goals = index(model, "safety_goals")
    v = [goals[g]["ftti_ms"] for r in model["fmeda"] for e in r.get("sm_rf", [])
         if e["sm"] == sm_id for g in r["goals"]]
    return min(v) if v else None


def attainment(value, target):
    """1.0 when the uncovered fraction is within the allowance, falling as it exceeds it."""
    miss = 1 - value
    return 1.0 if miss <= 1 - target else (1 - target) / miss


def goal_view(row, gid):
    """(safe fraction, violation) of a row for one goal; a row that does not name the goal is safe for it."""
    if gid not in row["goals"]:
        return 1.0, "single"
    v = row.get("goal_view", {}).get(gid, {})
    return v.get("f_safe", row["f_safe"]), v.get("violation", row["violation"])


def goal_asil(model, goal, asil=None):
    return asil or goal.get("asil") or model["meta"]["asil"]


class Evaluator(object):
    """Metrics of one model for many mechanism sets.

    A goal counts every failure mode of the hardware elements (leaf blocks) that can violate it: modes that do not name the
    goal are safe faults of that element. `focus` leaves these out; it shows a weak goal inside a large element.
    """

    def __init__(self, model, asil=None):
        self.model, self.asil = model, asil
        self.sms, blocks = index(model, "mechanisms"), index(model, "blocks")
        self.bit = {i: 1 << k for k, i in enumerate(self.sms)}
        self.goals = index(model, "safety_goals")
        fit = {b["id"]: block_fit(model, b) for b in leaves(model)}
        owns = {g: {r["block"] for r in model["fmeda"] if g in r["goals"]} for g in self.goals}
        self.rows = []
        for r in model["fmeda"]:
            t, b = r["type"], blocks[r["block"]]
            cov = {}
            for w in ("rf", "latent"):
                got = [(entry_dc(self.sms[e["sm"]], e, w, t), self.bit[e["sm"]]) for e in r.get("sm_" + w, [])]
                cov[w] = sorted((x for x in got if x[0] > 0), key=lambda x: -x[0])
            views = [("", 1 - r["f_safe"], r["violation"] == "single", True)]
            for g in self.goals:
                if r["block"] in owns[g]:
                    fs, vio = goal_view(r, g)
                    views.append((g, 1 - fs, vio == "single", g in r["goals"]))
            self.rows.append((fit[r["block"]][t] * r["share"], self.bit.get(b.get("sm"), 0), cov["rf"], cov["latent"],
                              r.get("f_perceived", 0.0), t == "permanent", views, r["id"], r["block"]))
        self.hours, gpb = model["budget"]["lifetime_h"], model["budget"].get("gates_per_mem_bit", 0.0)
        size = lambda b: b.get("gates", 0) + b.get("mem_bits", 0) * gpb  # noqa: E731
        self.base = sum(size(b) for b in leaves(model) if not b.get("sm"))
        self.cost = {i: sum(size(b) for b in leaves(model) if b.get("sm") == i) + (s.get("cost") or {}).get("gates", 0)
                     for i, s in self.sms.items()}       # a mechanism without a block states its size in cost
        limits = {}
        for r in model["fmeda"]:
            for e in r.get("sm_rf", []):
                for g in r["goals"]:
                    limits[e["sm"]] = min(limits.get(e["sm"], 1e30), self.goals[g]["ftti_ms"])
        self.timed = limits
        self.slow = {i for i, lim in limits.items() if self.sms[i]["fdti_ms"] + self.sms[i]["frti_ms"] > lim}

    def mask(self, ids):
        out = 0
        for i in ids:
            out |= self.bit[i]
        return out

    def sums(self, cov_mask, hw_mask=None, lam_mask=None, blocks=None):
        """{goal or "": [permanent, transient] of [lambda, rf, latent, not safe, focus lambda]}; masks can differ for bounds."""
        hw_mask = cov_mask if hw_mask is None else hw_mask
        lam_mask = hw_mask if lam_mask is None else lam_mask
        out = {g: ([0.0] * 5, [0.0] * 5) for g in [""] + list(self.goals)}
        worst = (0.0, None)
        for lam, own, rfs, lats, perceived, perm, views, rid, bid in self.rows:
            if own and not own & lam_mask:
                continue
            miss = 1.0
            for dc, bit in rfs:
                if bit & cov_mask:
                    miss = 1 - dc
                    break
            hidden = 1 - perceived
            for dc, bit in lats:
                if bit & cov_mask:
                    hidden = min(hidden, 1 - dc)
                    break
            real = not own or own & hw_mask
            for g, danger, single, named in views:
                s = out[g][0 if perm else 1]
                s[0] += lam
                if named:
                    s[4] += lam
                if not real:
                    continue
                ns = lam * danger
                rf = ns * miss if single else 0.0
                s[1] += rf
                s[3] += ns
                if perm:
                    s[2] += (ns - rf) * hidden
                if g == "" and rf > worst[0]:
                    worst = (rf, rid)
                if blocks is not None and g == "":
                    x = blocks.setdefault((bid, "permanent" if perm else "transient"), [0.0, 0.0])
                    x[0] += lam
                    x[1] += rf
        return out, worst

    def metrics(self, s):
        p, t = s
        rest = p[0] - p[1]
        dual = p[2] * (p[3] + t[3]) * self.hours * 1e-9     # upper bound: every latent fault pairs with every dangerous one
        return {"spfm_p": 1 - p[1] / p[0] if p[0] else 1.0, "spfm_t": 1 - t[1] / t[0] if t[0] else 1.0,
                "lfm": 1 - p[2] / rest if rest > 0 else 1.0, "dual": dual, "pmhf": p[1] + t[1] + dual,
                "focus": min(1 - x[1] / x[4] if x[4] else 1.0 for x in s)}

    def limits(self, gid):
        target = TARGETS[goal_asil(self.model, self.goals[gid], self.asil)]
        return target and (target[0], target[1], target[2] * self.model["budget"]["pmhf_share"])

    def area(self, ids):
        return sum(self.cost[i] for i in ids) / self.base if self.base else 0.0

    def compute(self, ids):
        model, ids = self.model, set(ids)
        blocks = {}
        sums, worst = self.sums(self.mask(ids), blocks=blocks)
        pooled = self.metrics(sums[""])
        res = {"goals": {}, "pooled": pooled, "worst": worst, "blocks": {}, "sums": {
            t: dict(zip(("lambda", "rf", "latent", "ns"), sums[""][k])) for k, t in enumerate(FAULT_TYPES)}}
        for k, (lam, rf) in blocks.items():
            res["blocks"][k] = {"lambda": lam, "rf": rf, "spfm": 1 - rf / lam if lam else 1.0}
        late = sorted(self.slow & ids)
        res["late"], res["timed"] = late, len(set(self.timed) & ids)
        for g in self.goals:
            x, lim = self.metrics(sums[g]), self.limits(g)
            x["limits"], x["gates"], x["parts"] = lim, {}, {"SPFM": 1.0, "LFM": 1.0, "PMHF": 1.0}
            if lim:
                x["gates"] = {"SPFM permanent": x["spfm_p"] >= lim[0], "SPFM transient": x["spfm_t"] >= lim[0],
                              "LFM": x["lfm"] >= lim[1], "PMHF": x["pmhf"] < lim[2]}
                x["parts"] = {"SPFM": attainment(min(x["spfm_p"], x["spfm_t"]), lim[0]), "LFM": attainment(x["lfm"], lim[1]),
                              "PMHF": min(1.0, lim[2] / x["pmhf"]) if x["pmhf"] else 1.0}
                x["margin"] = min(1 - (1 - min(x["spfm_p"], x["spfm_t"])) / (1 - lim[0]), 1 - (1 - x["lfm"]) / (1 - lim[1]),
                                  1 - x["pmhf"] / lim[2])
            res["goals"][g] = x
        rated = {g: x for g, x in res["goals"].items() if x["limits"]}
        show = list(rated.values()) or list(res["goals"].values()) or [pooled]
        for k, pick in (("spfm_p", min), ("spfm_t", min), ("lfm", min), ("pmhf", max), ("dual", max)):
            res[k] = pick(x[k] for x in show)                # the weakest goal decides
        res["spfm"] = min(res["spfm_p"], res["spfm_t"])
        res["weakest_goal"] = min(rated, key=lambda g: rated[g]["margin"]) if rated else None
        res["margin"] = min([x["margin"] for x in rated.values()] or [1.0])
        top = TARGETS[self.asil or model["meta"]["asil"]]
        res["limits"] = top and {"spfm": top[0], "lfm": top[1], "pmhf": top[2] * model["budget"]["pmhf_share"]}
        res["area"], area_lim = self.area(ids), model["budget"]["area_overhead_limit"]
        res["area_ok"] = res["area"] <= area_lim
        gates = {k: all(x["gates"][k] for x in rated.values()) for k in ("SPFM permanent", "SPFM transient", "LFM", "PMHF")} \
            if rated else {}
        parts = {k: min([x["parts"][k] for x in rated.values()] or [1.0]) for k in ("SPFM", "LFM", "PMHF")}
        gates["FTTI"] = not late
        parts["FTTI"] = 1 - len(late) / float(res["timed"]) if res["timed"] else 0.0
        parts["Area"] = 1.0 if res["area_ok"] else area_lim / res["area"]
        res["gates"], res["parts"] = gates, parts
        res["score"] = sum(WEIGHTS[k] * parts[k] for k in WEIGHTS)
        res["pass"] = all(gates.values())
        return res


def compute_config(model, cfg, asil=None):
    """Metrics, gates and score. The top level values are those of the weakest goal; `goals` holds each goal, `pooled` the total."""
    return dict(Evaluator(model, asil).compute(cfg["mechanisms"]), id=cfg["id"], name=cfg["name"])


def sibling(name):
    """Import a module of this folder, also when this file was loaded by path from another skill."""
    here = str(Path(__file__).resolve().parent)
    if here not in sys.path:
        sys.path.insert(0, here)
    return importlib.import_module(name)


def evidence_level(model):
    """ESTIMATE unless every FIT basis value and every coverage has supplier or measured evidence."""
    items = list(model["fit_basis"].values()) + model["mechanisms"]
    weak = [i for i in items if i.get("confidence") not in ("measured", "supplier")]
    weak_size = [b for b in leaves(model) if b.get("size_confidence", "assumed") not in ("measured", "supplier")]
    return "ESTIMATE" if weak or weak_size else "EVIDENCED"


def selected(model, cfg_id=None):
    cfg_id = cfg_id or model["meta"]["selected_config"]
    cfgs = index(model, "configs")
    if cfg_id not in cfgs:
        raise ModelError("configuration not found: %s" % cfg_id)
    return cfgs[cfg_id]


def as_built(model):
    """The configuration that describes the RTL as it is, or None."""
    return next((c for c in model["configs"] if c.get("as_built")), None)


def integration(model, cfg=None):
    """IDs of the mechanisms that the integrator implements outside the analysed element, optionally only those of cfg."""
    return [s["id"] for s in model["mechanisms"] if s.get("location") == "integration" and (
        cfg is None or s["id"] in cfg["mechanisms"])]


def element_only(model, cfg):
    """cfg without the mechanisms that are implemented at integration."""
    out = set(integration(model))
    return dict(cfg, mechanisms=[s for s in cfg["mechanisms"] if s not in out])


def with_mechanisms(cfg, add):
    return {"id": "+".join([cfg["id"]] + list(add)), "name": cfg["name"],
            "mechanisms": list(cfg["mechanisms"]) + [s for s in add if s not in cfg["mechanisms"]]}


def suggest(model, base, asil=None):
    """Effect of each further mechanism alone, and the cheapest found path to a passing configuration.

    Return (base result, [(mechanism, result alone)], [(mechanism, result of the path so far)]).
    """
    ev = Evaluator(model, asil)

    def run(ids):
        c = with_mechanisms(base, [i for i in ids if i not in base["mechanisms"]])
        return dict(ev.compute(c["mechanisms"]), id=c["id"], name=c["name"])
    start = run([])
    rest = [s["id"] for s in model["mechanisms"] if s["id"] not in base["mechanisms"]]
    alone = sorted(((s, run([s])) for s in rest), key=lambda x: (x[1]["pmhf"], -x[1]["score"]))
    if start["pass"]:
        return start, alone, []
    found = sibling("vlsit_fusa_optimize").search(model, must=base["mechanisms"], asil=asil)
    todo = [i for i in rest if not found["set"] or i in found["set"]]
    path, cur, chosen = [], start, []
    while todo and (found["set"] or not cur["pass"]):      # a set that was found is shown to its end, with the alarm path
        best, s = min(((run(chosen + [s]), s) for s in todo),
                      key=lambda x: (-sum(x[0]["gates"].values()), x[0]["pooled"]["pmhf"], x[0]["area"], x[1]))
        if not found["set"] and best["pooled"]["pmhf"] >= cur["pooled"]["pmhf"]:
            break
        chosen.append(s)
        todo.remove(s)
        path.append((s, best))
        cur = best
    return start, alone, path


def compare(old, new):
    """Changes between two models: [(section, id, change)]."""
    out = []
    for sec in ("assumptions", "malfunctions", "safety_goals", "requirements", "blocks", "mechanisms", "routes", "fmeda",
                "configs", "dfa", "recommendations", "open_issues", "fault_injection", "systematic", "ffi"):
        a, b = index(old, sec), index(new, sec)
        out += [(sec, i, "removed") for i in a if i not in b] + [(sec, i, "added") for i in b if i not in a]
        for i in a:
            if i in b and a[i] != b[i]:
                keys = sorted(k for k in set(a[i]) | set(b[i]) if a[i].get(k) != b[i].get(k))
                out.append((sec, i, "changed: " + ", ".join(keys)))
    for sec in ("meta", "budget", "fit_basis", "base_rate", "optimize"):
        for k in sorted(set(old.get(sec, {})) | set(new.get(sec, {}))):
            if old.get(sec, {}).get(k) != new.get(sec, {}).get(k):
                out.append((sec, k, "changed"))
    return out


def active_spans(route, cfg):
    return [s for s in route.get("spans", []) if s["sm"] in cfg["mechanisms"]]


def route_hops(route, cfg):
    """For each hop i -> i+1 of the route, the list of mechanisms that protect it (empty = gap)."""
    path = route["path"]
    out = []
    for i in range(len(path) - 1):
        out.append([s["sm"] for s in active_spans(route, cfg)
                    if path.index(s["from"]) <= i and path.index(s["to"]) >= i + 1])
    return out


# ------------------------------------------------------------------ checks
REQUIRED = ("meta", "budget", "fit_basis", "assumptions", "malfunctions", "safety_goals", "requirements",
            "blocks", "connections", "mechanisms", "routes", "fmeda", "configs", "dfa", "fault_reaction")


def check_recommendations(model, blocks, sms, cfgs):
    """An RTL model has an as-built configuration, and each missing mechanism has a recommendation."""
    err = []
    recs = model.get("recommendations", [])
    for x in recs:
        for k in ("id", "finding", "change", "verification"):
            if not x.get(k):
                err.append("%s.%s is empty" % (x.get("id", "recommendation"), k))
        if x.get("priority") not in ("must", "should", "could"):
            err.append("%s.priority must be must, should or could" % x.get("id"))
        if x.get("status", "proposed") not in ("proposed", "accepted", "rejected", "done"):
            err.append("%s.status must be proposed, accepted, rejected or done" % x.get("id"))
        for i in x.get("mechanisms", []):
            if i not in sms:
                err.append("%s refers to unknown mechanism %s" % (x.get("id"), i))
        for i in x.get("blocks", []):
            if i not in blocks:
                err.append("%s refers to unknown block %s" % (x.get("id"), i))
    if not model["meta"].get("source_rtl"):
        return err
    built = [c for c in cfgs.values() if c.get("as_built")]
    if len(built) != 1:
        return err + ["an RTL analysis needs exactly one configuration with as_built true (%d found)" % len(built)]
    for i in built[0]["mechanisms"]:
        if sms[i].get("rtl_status") == "absent":
            err.append("%s is as built but %s is absent in the RTL" % (built[0]["id"], i))
    asked = {i for x in recs for i in x.get("mechanisms", [])}
    for i, s in sms.items():
        if s.get("rtl_status") in ("absent", "partial") and i not in asked:
            err.append("%s is %s in the RTL but no recommendation names it" % (i, s["rtl_status"]))
    return err


def check_injection(model, sms):
    """R-026, R-027: software can test each mechanism in silicon by a guarded error injection."""
    err, warn = [], []
    hsr = {i for r in model["requirements"] if r.get("level") == "HSR" for i in r.get("injection_for", [])}
    recs = {i for x in model.get("recommendations", []) for i in x.get("injection_for", [])}
    for owner, ids in (("a requirement", hsr), ("a recommendation", recs)):
        err += ["injection_for of %s names unknown mechanism %s" % (owner, i) for i in sorted(ids - set(sms))]
    for i, s in sms.items():
        if s.get("location") == "integration":
            continue                                     # tested by the integrator; stated in the Assumption of Use
        inj = s.get("injection") or {}
        state = inj.get("status")
        if state not in INJECTION:
            err.append("%s.injection.status must be one of %s; decide how software tests it in silicon" % (i, "/".join(INJECTION)))
            continue
        if state == "not_applicable":
            if not inj.get("reason"):
                err.append("%s.injection is not applicable without a reason" % i)
            continue
        if state in ("partial", "absent") and i not in recs:
            err.append("%s has %s error injection but no recommendation has it in injection_for" % (i, state))
        if state == "absent":
            continue
        err += ["%s.injection.%s is empty" % (i, k) for k in INJECTION_FIELDS if not inj.get(k)]
        if inj.get("scope") not in ("detector", "alarm"):
            err.append("%s.injection.scope must be detector or alarm" % i)
        elif inj["scope"] == "alarm" and state != "partial":
            err.append("%s.injection only forces the alarm, so the detector stays untested; its status is partial" % i)
        if i not in hsr:
            err.append("%s has an error injection that no HSR requires (injection_for)" % i)
        if model["meta"].get("source_rtl"):
            if state == "planned" and s.get("rtl_status") in ("implemented", "partial"):
                err.append("%s exists in the RTL, so its error injection is implemented, partial or absent, not planned" % i)
            if state in ("implemented", "partial") and not inj.get("evidence"):
                err.append("%s.injection is %s without evidence (file:line)" % (i, state))
    return err, warn


def monitor_without_location(s):
    """A clock or reset monitor that is not in the RTL and does not say where it is implemented."""
    return s.get("location", "element") == "element" and not s.get("location_reason") and s.get("rtl_status") not in (
        "implemented", "partial") and bool(CLOCK_RESET_MONITOR.search("%s %s" % (s.get("name", ""), s.get("type", ""))))


def check_location(model, blocks, sms):
    """R-028: a mechanism outside the element is credited only with its Assumption of Use."""
    err, warn = [], []
    aou = index(model, "assumptions")
    for i, s in sms.items():
        loc = s.get("location", "element")
        if loc not in ("element", "integration"):
            err.append("%s.location must be element or integration" % i)
        elif loc == "integration":
            if s.get("aou") not in aou:
                err.append("%s is implemented at integration; aou must name its Assumption of Use" % i)
            if any(b.get("sm") == i for b in blocks.values()):
                err.append("%s is implemented at integration but a block of the element implements it" % i)
            if model["meta"].get("source_rtl") and s.get("rtl_status") != "external":
                err.append("%s is implemented at integration; its rtl_status is external" % i)
        else:
            if s.get("rtl_status") == "external":
                err.append("%s.rtl_status external needs location integration" % i)
            if monitor_without_location(s):
                err.append("%s is a clock or reset monitor: set location to integration with its aou, or give location_reason "
                           "when it is really part of the element" % i)
    if not err:
        for c in model["configs"]:
            ext = integration(model, c)
            if ext and compute_config(model, c)["pass"] and not compute_config(model, element_only(model, c))["pass"]:
                warn.append("%s passes only with %s, implemented at integration; the element alone fails" % (c["id"], ", ".join(ext)))
    return err, warn


def fields_of_views(model):
    err = []
    for r in model["fmeda"]:
        for g, v in r.get("goal_view", {}).items():
            if g not in r.get("goals", []):
                err.append("%s.goal_view names %s, which is not one of its goals" % (r["id"], g))
            if "f_safe" in v and not isinstance(v["f_safe"], (int, float)):
                err.append("%s.goal_view.%s.f_safe is not a number" % (r["id"], g))
            elif not 0 <= v.get("f_safe", 0) <= 1 or v.get("violation", "single") not in ("single", "multiple"):
                err.append("%s.goal_view.%s: f_safe or violation out of range" % (r["id"], g))
            elif v.get("f_safe", 0) > 0 and not v.get("f_safe_basis"):
                err.append("%s.goal_view.%s claims safe faults without f_safe_basis" % (r["id"], g))
        if not 0 <= r.get("f_perceived", 0) <= 1 or r.get("f_perceived") and not r.get("f_perceived_basis"):
            err.append("%s: f_perceived needs a value in 0..1 and f_perceived_basis" % r["id"])
    for g in model["safety_goals"]:
        if g.get("asil") and g["asil"] not in TARGETS:
            err.append("%s.asil must be A, B, C or D" % g["id"])
    for s in model["mechanisms"]:
        if s.get("runs") and s["runs"] not in RUNS:
            err.append("%s.runs must be one of %s" % (s["id"], "/".join(RUNS)))
    if SET_KEY in model["fit_basis"]:
        e = model["fit_basis"][SET_KEY]
        if not isinstance(e.get("value"), (int, float)) or not e.get("source") or e.get("confidence") not in CONFIDENCE:
            err.append("fit_basis.%s needs value, source and confidence" % SET_KEY)
    return err


def check(model):
    """Return (errors, warnings)."""
    err, warn = [], []
    for k in REQUIRED:
        if k not in model:
            err.append("missing section: %s" % k)
    if err:
        return err, warn
    meta = model["meta"]
    for k in ("ip", "version", "date", "asil", "source_spec", "selected_config"):
        if not meta.get(k):
            err.append("meta.%s is empty" % k)
    if meta.get("asil") not in TARGETS:
        err.append("meta.asil must be A, B, C or D")
    for k in ("pmhf_share", "lifetime_h", "area_overhead_limit"):
        if not model["budget"].get(k):
            err.append("budget.%s is missing" % k)
    if not 0 < model["budget"].get("pmhf_share", 0) <= 1:
        err.append("budget.pmhf_share must be in (0, 1]")
    for k in FIT_KEYS:
        e = model["fit_basis"].get(k, {})
        if "value" not in e or not e.get("source") or e.get("confidence") not in CONFIDENCE:
            err.append("fit_basis.%s needs value, source and confidence (%s)" % (k, "/".join(CONFIDENCE)))

    seen = {}
    for sec in ("assumptions", "malfunctions", "safety_goals", "requirements", "blocks", "mechanisms",
                "routes", "fmeda", "configs", "dfa", "recommendations", "open_issues", "fault_injection", "systematic",
                "ffi"):
        for x in model.get(sec, []):
            i = x.get("id")
            if not i:
                err.append("%s: entry without id" % sec)
            elif i in seen:
                err.append("duplicate id %s in %s and %s" % (i, seen[i], sec))
            seen[i] = sec
    if err:
        return err, warn

    for b in model["blocks"]:
        for k in ("gates", "flops", "mem_bits"):
            if not isinstance(b.get(k, 0), (int, float)):
                err.append("%s.%s is not a number" % (b["id"], k))
    for f in model["fmeda"]:
        for k in ("share", "f_safe"):
            if not isinstance(f.get(k), (int, float)):
                err.append("%s.%s is not filled in" % (f["id"], k))
    for e in fields_of_views(model):
        err.append(e)
    todo = sum(json.dumps(model[sec], ensure_ascii=False).count("TODO") for sec in REQUIRED)
    if todo:
        err.append("%d TODO text(s) of the draft are left" % todo)
    if err:
        return err, warn
    blocks, sms = index(model, "blocks"), index(model, "mechanisms")
    goals, reqs = index(model, "safety_goals"), index(model, "requirements")
    malf, cfgs = index(model, "malfunctions"), index(model, "configs")
    if meta["selected_config"] not in cfgs:
        err.append("meta.selected_config %s is not in configs" % meta["selected_config"])

    def ref(owner, ids, table, what):
        for i in ids:
            if i not in table:
                err.append("%s refers to unknown %s %s" % (owner, what, i))

    for b in blocks.values():
        if b.get("parent") is not None:
            ref(b["id"], [b["parent"]], blocks, "block")
        if b.get("sm"):
            ref(b["id"], [b["sm"]], sms, "mechanism")
    for b in blocks.values():
        cur, hops = b, 0
        while cur.get("parent") in blocks and hops <= len(blocks):
            cur, hops = blocks[cur["parent"]], hops + 1
        if hops > len(blocks):
            err.append("%s: parent loop" % b["id"])
    for g in goals.values():
        ref(g["id"], g.get("malfunctions", []), malf, "malfunction")
        if not g.get("malfunctions"):
            err.append("%s traces to no malfunction" % g["id"])
        if not g.get("safe_state") or not g.get("ftti_ms"):
            err.append("%s needs safe_state and ftti_ms" % g["id"])
        if g.get("status") not in ("assumed", "given"):
            err.append("%s status must be assumed or given" % g["id"])
    order = {"FSR": "SG", "TSR": "FSR", "HSR": "TSR"}
    for r in reqs.values():
        lvl = r.get("level")
        if lvl not in order:
            err.append("%s level must be FSR, TSR or HSR" % r["id"])
            continue
        table = goals if lvl == "FSR" else {k: v for k, v in reqs.items() if v.get("level") == order[lvl]}
        if not r.get("parents"):
            err.append("%s has no parent %s" % (r["id"], order[lvl]))
        ref(r["id"], r.get("parents", []), table, order[lvl])
        if lvl == "HSR":
            if not r.get("mechanisms") and not r.get("blocks"):
                err.append("%s is allocated to no mechanism or block" % r["id"])
            ref(r["id"], r.get("mechanisms", []), sms, "mechanism")
            ref(r["id"], r.get("blocks", []), blocks, "block")
            if not r.get("verification"):
                err.append("%s has no verification method" % r["id"])
    for lvl, pool in (("FSR", goals), ("TSR", {k for k, v in reqs.items() if v.get("level") == "FSR"}),
                      ("HSR", {k for k, v in reqs.items() if v.get("level") == "TSR"})):
        used = {p for r in reqs.values() if r.get("level") == lvl for p in r.get("parents", [])}
        for i in pool:
            if i not in used:
                err.append("%s is refined by no %s" % (i, lvl))
    alloc = {s for r in reqs.values() for s in r.get("mechanisms", [])}
    for s in sms.values():
        if s["id"] not in alloc and s.get("location") != "integration" and not monitor_without_location(s):
            err.append("%s is required by no HSR" % s["id"])
        for k in ("name", "type", "principle", "alarm", "dc_basis"):
            if not s.get(k):
                err.append("%s.%s is empty" % (s["id"], k))
        if s.get("confidence") not in CONFIDENCE:
            err.append("%s.confidence must be one of %s" % (s["id"], "/".join(CONFIDENCE)))
        if "fdti_ms" not in s or "frti_ms" not in s:
            err.append("%s needs fdti_ms and frti_ms" % s["id"])
        for k in ("dc_rf", "dc_latent"):
            if not 0 <= s.get(k, 0) <= 1:
                err.append("%s.%s must be 0..1" % (s["id"], k))
        if not s.get("effects"):
            warn.append("%s has no own hardware block or explanation (effects)" % s["id"])
    for c in cfgs.values():
        ref(c["id"], c["mechanisms"], sms, "mechanism")
    for c in model["connections"]:
        ref("connection %s->%s" % (c.get("from"), c.get("to")), [c.get("from"), c.get("to")], blocks, "block")
        if len(c.get("label", "")) > 28:
            err.append("connection label longer than 28 characters: %s" % c["label"])

    leaf = {b["id"]: b for b in leaves(model)}
    shares = {}
    for r in model["fmeda"]:
        ref(r["id"], [r["block"]], leaf, "leaf block")
        ref(r["id"], r.get("goals", []), goals, "safety goal")
        if not r.get("goals"):
            err.append("%s names no safety goal" % r["id"])
        if r.get("type") not in FAULT_TYPES or r.get("violation") not in ("single", "multiple"):
            err.append("%s: type must be permanent/transient and violation single/multiple" % r["id"])
        for k in ("mode", "local_effect", "goal_effect"):
            if not r.get(k):
                err.append("%s.%s is empty" % (r["id"], k))
        if not 0 <= r.get("f_safe", -1) <= 1 or not 0 < r.get("share", 0) <= 1:
            err.append("%s: f_safe or share out of range" % r["id"])
        elif r["f_safe"] > 0 and not r.get("f_safe_basis"):
            err.append("%s claims safe faults without f_safe_basis" % r["id"])
        for w in ("rf", "latent"):
            for e in r.get("sm_" + w, []):
                ref(r["id"], [e["sm"]], sms, "mechanism")
                if "dc" in e and not 0 <= e["dc"] <= 1:
                    err.append("%s: dc of %s out of range" % (r["id"], e["sm"]))
                s = sms.get(e["sm"], {})
                own = s.get("dc_rf" if w == "rf" else "dc_latent", 0)
                if e.get("dc", 0) > own and not e.get("argument"):
                    err.append("%s raises the coverage of %s above the catalog value without an argument" % (r["id"], e["sm"]))
                elif e.get("dc", own) > 0.99 and not (
                        e.get("argument") or s.get("argument")):
                    err.append("%s claims more than 99 %% coverage by %s without an argument" % (r["id"], e["sm"]))
        shares[(r["block"], r.get("type"))] = shares.get((r["block"], r.get("type")), 0) + r.get("share", 0)
    if err:
        return err, warn
    for (b, t), v in sorted(shares.items()):
        if abs(v - 1) > 1e-6:
            err.append("%s %s failure mode shares add up to %.4f, not 1" % (b, t, v))
    for b in leaf.values():
        if not b.get("safety_related", True):
            if not b.get("not_related_reason"):
                err.append("%s is marked not safety related without a reason" % b["id"])
            if any(k[0] == b["id"] for k in shares):
                err.append("%s is not safety related but has FMEDA rows" % b["id"])
            continue
        fit = block_fit(model, b)
        for t in FAULT_TYPES:
            if fit[t] > 0 and (b["id"], t) not in shares:
                err.append("%s has a %s failure rate but no %s failure mode" % (b["id"], t, t))
        if fit["permanent"] == 0:
            err.append("%s has no size (gates, flops, mem_bits)" % b["id"])
    for r in model["routes"]:
        ref(r["id"], r["path"], blocks, "block")
        if len(set(r["path"])) != len(r["path"]):
            err.append("%s visits a block twice; split it into two routes" % r["id"])
        for s in r.get("spans", []):
            ref(r["id"], [s["sm"]], sms, "mechanism")
            if s["from"] not in r["path"] or s["to"] not in r["path"] or (
                    r["path"].index(s["from"]) >= r["path"].index(s["to"])):
                err.append("%s: span of %s must run forward between two blocks of the path" % (r["id"], s["sm"]))
        if not err:
            for a, b in zip(r["path"], r["path"][1:]):
                if not any(related(blocks, c["from"], a) and related(blocks, c["to"], b)
                           for c in model["connections"]):
                    err.append("%s: no connection from %s to %s" % (r["id"], a, b))
    for s in sms.values():
        if not any(e["sm"] == s["id"] for r in model["fmeda"] for w in ("sm_rf", "sm_latent") for e in r.get(w, [])):
            warn.append("%s covers no FMEDA row" % s["id"])
    # A code left in a memory must be picked up by a span that ends in a real check.
    ends = [(s["sm"], s["to"]) for r in model["routes"] for s in r.get("spans", []) if s.get("to_stored")]
    starts = [(s["sm"], s["from"]) for r in model["routes"] for s in r.get("spans", []) if s.get("from_stored")]
    for sm, b in sorted(set(ends) ^ set(starts)):
        err.append("%s is stored in %s but the %s span is missing" % (sm, b, "reading" if (sm, b) in ends else "writing"))
    err += check_recommendations(model, blocks, sms, cfgs)
    for part in (check_injection(model, sms), check_location(model, blocks, sms)):
        err += part[0]
        warn += part[1]
    if not model["dfa"]:
        err.append("dfa is empty: list the dependent failure initiators that were examined")
    if not err:
        part = sibling("vlsit_fusa_method").check(model)
        err += part[0]
        warn += part[1]
    if not err and evidence_level(model) == "ESTIMATE":
        warn.append("evidence level is ESTIMATE: sizes, FIT or coverage values rest on assumptions")
    return err, warn
