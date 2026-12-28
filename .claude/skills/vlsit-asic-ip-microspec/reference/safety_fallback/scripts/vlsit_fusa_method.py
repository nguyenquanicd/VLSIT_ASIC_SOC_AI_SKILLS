#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_method.py
# Function : Check the evidence of a safety model: coverage, shares, base rates, dependent failures, campaigns, process
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Checks of rules R-029 to R-042.

A model with meta.schema "vlsit-fusa/2" must satisfy all of them. An older model still loads: the same findings are
warnings, one for each kind, so that a stored analysis can be reproduced and updated step by step.
"""
import math
import re

import vlsit_fusa_model as m

SCHEMA = "vlsit-fusa/2"
DC_METHODS = ("deterministic", "formula", "fault_injection", "expert")
SHARE_BASES = ("uniform", "expert", "cone", "netlist")
SAFE_METHODS = ("structural", "usage_time", "fault_injection")
MODES = ("omission", "commission", "timing", "value")
MEMORY = ("cell", "cell_multi", "address", "control", "output")
MEMORY_NEEDS = {"permanent": ("cell", "address", "control"), "transient": ("cell", "cell_multi")}
INITIATORS = {"clock": "clock source and tree", "clock_glitch": "clock glitch", "reset": "reset", "supply": "supply voltage",
              "test_debug": "test and debug logic", "shared_bus": "shared bus or resource", "configuration": "common configuration",
              "short": "short circuit between signals", "latch_up": "latch-up or local heating"}
SYSTEMATIC = {
    "requirements": "Requirements are traced to design and tests",
    "robust_design": "Robust design principles are kept: synchronous, modular, defined after reset", "coding": "RTL coding rules are checked",
    "lint": "Lint is clean or every finding is explained", "cdc": "Clock domain crossings are reviewed",
    "rdc": "Reset domain crossings are reviewed",
    "reuse": "Third-party macros are validated and used within their constraints", "verification": "Functional verification covers every requirement",
    "coverage": "Code and functional coverage are closed", "constraints": "Timing constraints and timing are reviewed",
    "equivalence": "Netlist is equivalent to the RTL, safety logic is not optimised away",
    "dft": "Production test and its isolation in operation are reviewed",
    "netlist": "Equivalence, timing and clock crossings are checked again after test insertion and after layout",
    "layout": "Physical independence is checked in the layout",
    "power": "Voltage drop, electromigration and crosstalk are signed off",
    "physical": "Design rules and layout against schematic are clean",
    "production": "Manufacturing test coverage and screening of early failures are defined",
    "silicon": "Characterisation, error injection and qualification are done on silicon",
    "configuration": "Versions of specification, RTL, model and evidence are recorded", "tools": "Confidence in the tools is assessed"}
FFI = ("memory", "time", "information")
BASE_RATE = ("method", "technology", "mission_profile", "junction_temp_c", "confidence_level", "soft_error_conditions", "package",
             "scaling")
SELF_TEST = re.compile(r"\b(?:lbist|mbist|bist|march|self[- ]?test|start[- ]?up|power[- ]?up)\b", re.I)
CODE = re.compile(r"\b(?:ecc|secded|parity|edc|hamming)\b", re.I)


def strict(model):
    return model["meta"].get("schema") == SCHEMA


# ------------------------------------------------------------------ calculations
def die_rate(d):
    """FIT of a die area from the constants of the reliability handbook that the user gives.

    lambda = (sum(l1 * N * exp(-0.35 * a)) + l2) * sum(pi_t * hours) / (on + off), pi_t from the junction temperature.
    """
    bulk = sum(x["fit_per_transistor"] * x["transistors"] for x in d["areas"]) * math.exp(-0.35 * d["years_since_1998"])
    weight = sum(math.exp(d["arrhenius_k"] * (1 / d.get("reference_k", 328.0) - 1 / (273.0 + p["tj_c"]))) * p["hours"]
                 for p in d["phases"])
    on = sum(p["hours"] for p in d["phases"])
    return (bulk + d["process_fit"]) * weight / (on + d["off_hours"])


def z_value(confidence):
    """Two-sided normal quantile by bisection."""
    lo, hi = 0.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if math.erf(mid / math.sqrt(2)) < confidence else (lo, mid)
    return hi


def sample_size(population, confidence, margin, p=0.5):
    """Random faults needed for an error margin at a confidence level, for a finite fault list."""
    return int(math.ceil(population / (1 + margin ** 2 * (population - 1) / (z_value(confidence) ** 2 * p * (1 - p)))))


def lower_bound(hits, n, confidence):
    """Wilson lower bound of a measured fraction."""
    if not n:
        return 0.0
    z, p = z_value(confidence), hits / float(n)
    return max(0.0, (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4.0 * n * n))) / (1 + z * z / n))


def measured_dc(x):
    """(measured coverage, lower bound) of a finished campaign, or None. Safe faults do not count as detected."""
    r = x.get("result")
    if not r:
        return None
    n = r["detected"] + r["undetected"]
    return (r["detected"] / float(n) if n else 0.0), lower_bound(r["detected"], n, x["confidence"])


def silent_blocks(model, cfg):
    """[(block, type, SPFM)] of the blocks whose dangerous faults the configuration does not control enough."""
    res, blocks = m.compute_config(model, cfg), m.index(model, "blocks")
    out = []
    for (b, t), v in res["blocks"].items():
        if not blocks[b].get("sm") and v["rf"] > 0 and v["spfm"] < 0.6:
            out.append((b, t, v["spfm"]))
    return sorted(out, key=lambda x: (x[2], x[0]))


def relations(model, ids):
    """Broken relations between the mechanisms of a set."""
    ids, out, sms = set(ids), [], m.index(model, "mechanisms")
    for i in sorted(ids):
        out += ["%s needs %s" % (i, k) for k in sms[i].get("requires", []) if k not in ids]
        out += ["%s excludes %s" % (i, k) for k in sms[i].get("excludes", []) if k in ids]
    for d in model.get("dfa", []):
        for i in ids & set(d.get("applies_to", [])):
            out += ["%s needs %s against %s" % (i, k, d["id"]) for k in d.get("mechanisms", []) if k not in ids]
    return out


# ------------------------------------------------------------------ checks
class Findings(object):
    """Collects findings by kind: errors for a strict model, one warning for each kind otherwise."""

    def __init__(self):
        self.kinds, self.order = {}, []

    def add(self, kind, text):
        if kind not in self.kinds:
            self.kinds[kind] = []
            self.order.append(kind)
        self.kinds[kind].append(text)


def numbers(d, keys):
    return all(isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool) for k in keys)


def check_coverage(model, f, err):
    campaigns = {}
    for x in model.get("fault_injection", []):
        campaigns.setdefault(x.get("sm"), []).append(x)
    used = {(e["sm"], r["type"]) for r in model["fmeda"] for e in r.get("sm_rf", [])}
    for s in model["mechanisms"]:
        i = s["id"]
        if not s.get("runs"):
            f.add("runs", "%s.runs is missing (%s)" % (i, "/".join(m.RUNS)))
            if (i, "transient") in used and SELF_TEST.search(s["name"] + " " + s["type"]):
                f.add("selftest", "%s looks like a self-test but is credited for transient faults" % i)
        if not 0 <= s.get("dc_rf_transient", 0) <= 1:
            err.append("%s.dc_rf_transient must be 0..1" % i)
        how = s.get("dc_method")
        if how not in DC_METHODS:
            f.add("dc_method", "%s.dc_method must be one of %s" % (i, "/".join(DC_METHODS)))
        top = max(s.get("dc_rf", 0), s.get("dc_latent", 0), s.get("dc_rf_transient", 0))
        if how == "expert" and top > 0.99:
            err.append("%s claims %.4g %% from a table or judgement; more than 99 %% needs another method" % (i, top * 100))
        if how == "formula" and not s.get("dc_formula"):
            err.append("%s.dc_formula is empty" % i)
        if how == "fault_injection":
            done = [measured_dc(x) for x in campaigns.get(i, []) if x.get("result")]
            if not done:
                err.append("%s: dc_method is fault_injection but no campaign with a result names it" % i)
            elif min(d[1] for d in done) < s.get("dc_rf", 0) - 1e-9:
                err.append("%s claims %.2f %%, the lower bound of its campaign is %.2f %%" % (
                    i, 100 * s.get("dc_rf", 0), 100 * min(d[1] for d in done)))
        if s.get("corrects") and not s.get("corrected_report"):
            err.append("%s corrects errors silently; corrected_report must say how a corrected error becomes visible" % i)
        if s.get("dc_latent") and s.get("runs") in ("startup", "on_demand", "periodic"):
            h, lim = s.get("test_interval_h"), model["budget"].get("mpfdi_h")
            if not h or not lim:
                f.add("interval", "%s needs test_interval_h, and the budget needs mpfdi_h" % i)
            elif h > lim:
                err.append("%s is tested every %g h, longer than the multiple-point fault detection interval of %g h" % (i, h, lim))
    for r in model["fmeda"]:
        if r.get("mode_class") == "address" or "mode_class" not in r and re.search(r"address dec|decoder|wrong row", r["mode"], re.I):
            for e in r.get("sm_rf", []):
                s = m.index(model, "mechanisms")[e["sm"]]
                if CODE.search(s["name"] + " " + s["type"]) and m.index(model, "blocks")[r["block"]].get("mem_bits") \
                        and not s.get("covers_address"):
                    f.add("address", "%s credits %s for an address fault; set covers_address when the address is in the code" % (
                        r["id"], s["id"]))


def check_rates(model, f, err, warn):
    base = model.get("base_rate") or {}
    miss = [k for k in BASE_RATE if base.get(k) in (None, "")]
    if miss:
        f.add("base_rate", "base_rate needs %s" % ", ".join(miss))
    if m.SET_KEY not in model["fit_basis"] and not base.get("set_reason"):
        f.add("set", "transient faults of combinational logic: give fit_basis.%s or base_rate.set_reason" % m.SET_KEY)
    if base.get("die_model"):
        try:
            v = die_rate(base["die_model"])
            have = model["fit_basis"][base["die_model"]["result_key"]]["value"]
            if abs(v - have) > 0.02 * max(v, have):
                err.append("base_rate.die_model gives %.4g FIT, fit_basis.%s is %.4g" % (v, base["die_model"]["result_key"], have))
        except (KeyError, TypeError, ZeroDivisionError) as exc:
            err.append("base_rate.die_model is incomplete: %r" % exc)
    blocks = {b["id"]: b for b in m.leaves(model)}
    groups = {}
    for r in model["fmeda"]:
        groups.setdefault((r["block"], r["type"]), []).append(r)
        if r.get("share_basis") not in SHARE_BASES:
            f.add("share_basis", "%s.share_basis must be one of %s" % (r["id"], "/".join(SHARE_BASES)))
        if r.get("mode_class") not in MODES + MEMORY:
            f.add("mode_class", "%s.mode_class must be one of %s" % (r["id"], "/".join(MODES + MEMORY)))
        views = [r] + list(r.get("goal_view", {}).values())
        for v in views:
            if v.get("f_safe", 0) > 0:
                if v.get("f_safe_method") not in SAFE_METHODS:
                    f.add("f_safe", "%s.f_safe_method must be one of %s" % (r["id"], "/".join(SAFE_METHODS)))
                elif v["f_safe_method"] == "usage_time" and r["type"] == "permanent":
                    err.append("%s: a permanent fault does not become safe because the function is used for a short time" % r["id"])
    for (b, t), rows in sorted(groups.items()):
        x = blocks[b]
        if x.get("sm"):
            continue
        have, no = {r.get("mode_class") for r in rows}, x.get("modes_excluded", {})
        need = MEMORY_NEEDS[t] if x.get("mem_bits") else MODES
        lack = [k for k in need if k not in have and not no.get(k)]
        if lack:
            f.add("modes", "%s has no %s row for %s and no reason in modes_excluded" % (b, t, ", ".join(lack)))
        if len(rows) > 1 and all(r.get("share_basis") == "uniform" for r in rows):
            warn.append("%s: the %s shares are equal by default; read the sensitivity before the verdict is used" % (b, t))


def check_cost(model, f, err, warn):
    sms, blocks = m.index(model, "mechanisms"), model["blocks"]
    own = {b.get("sm") for b in blocks}
    for i, s in sms.items():
        c = s.get("cost") or {}
        if s.get("location") != "integration" and (not c.get("source") or i not in own and "gates" not in c):
            f.add("cost", "%s.cost needs source and latency_cycles, and gates when no block implements it" % i)
        if i in own and c.get("gates"):
            err.append("%s.cost.gates counts the hardware twice; its block has the size" % i)
        for k in ("requires", "excludes"):
            err.extend("%s.%s names unknown mechanism %s" % (i, k, x) for x in s.get(k, []) if x not in sms)
    if not m.sibling("vlsit_fusa_optimize").collector_blocks(model):
        f.add("collector", "fault_reaction.collector names no block, so the search for the least hardware may remove the alarm path")
    opt = model.get("optimize") or {}
    for k in ("must", "forbid"):
        err.extend("optimize.%s names unknown mechanism %s" % (k, x) for x in opt.get(k, []) if x not in sms)
    if set(opt.get("must", [])) & set(opt.get("forbid", [])):
        err.append("optimize.must and optimize.forbid name the same mechanism")
    for d in model["dfa"]:
        for k in ("applies_to", "mechanisms"):
            err.extend("%s.%s names unknown mechanism %s" % (d["id"], k, x) for x in d.get(k, []) if x not in sms)
    if err:
        return
    cfg = m.selected(model)
    for x in relations(model, cfg["mechanisms"]):
        err.append("%s: %s" % (cfg["id"], x))
    spare = [i for i in m.sibling("vlsit_fusa_optimize").removable(model, cfg) if not cfg.get("extra_reason", {}).get(i)]
    if spare:
        f.add("extra", "%s: no gate needs %s (each alone); remove it or give extra_reason" % (cfg["id"], ", ".join(spare)))


def check_dfa(model, f, err):
    seen = set()
    for d in model["dfa"]:
        k = d.get("class")
        if k not in INITIATORS:
            f.add("dfa_class", "%s.class must be one of %s" % (d["id"], "/".join(INITIATORS)))
            continue
        seen.add(k)
        if d.get("not_applicable"):
            continue
        lack = [x for x in ("applies_to", "verification", "result") if not d.get(x)]
        if lack:
            f.add("dfa_fields", "%s needs %s" % (d["id"], ", ".join(lack)))
        if d.get("mechanisms") and not d.get("recheck"):
            f.add("dfa_recheck", "%s adds a measure; recheck must say why the same initiator does not defeat it" % d["id"])
    lack = [k for k in INITIATORS if k not in seen]
    if lack:
        f.add("dfa_missing", "dfa does not examine: %s" % ", ".join(lack))


def redundant(model):
    """Mechanisms of the element that rest on redundancy, as the dependent failure entries name them."""
    sms = m.index(model, "mechanisms")
    named = {i for d in model.get("dfa", []) for i in d.get("applies_to", [])}
    return [i for i in sms if i in named and sms[i].get("location") != "integration"]


def check_campaigns(model, f, err):
    sms = m.index(model, "mechanisms")
    need = ("level", "population", "sample", "confidence", "error_margin", "workload", "observation", "diagnostic", "window_ms")
    for x in model.get("fault_injection", []):
        i = x["id"]
        if x.get("sm") not in sms:
            f.add("fi_sm", "%s names unknown mechanism %s" % (i, x.get("sm")))
            continue
        lack = [k for k in need if x.get(k) in (None, "")]
        if lack:
            f.add("fi_fields", "%s needs %s" % (i, ", ".join(lack)))
            continue
        if x["level"] not in ("rtl", "netlist"):
            err.append("%s.level must be rtl or netlist" % i)
        elif x["level"] == "rtl" and re.search(r"stuck", str(x.get("fault_model")), re.I) and not x.get("level_argument"):
            err.append("%s injects stuck-at faults in RTL; use the netlist or give level_argument" % i)
        if not numbers(x, ("population", "sample", "confidence", "error_margin", "window_ms")) or not (
                0 < x["confidence"] < 1 and 0 < x["error_margin"] < 1 and x["population"] > 0):
            err.append("%s: population, sample, confidence, error_margin or window_ms is out of range" % i)
            continue
        want = sample_size(x["population"], x["confidence"], x["error_margin"])
        if x["sample"] < want:
            err.append("%s injects %d faults; %d are needed for a margin of %g %% at %g %% confidence" % (
                i, x["sample"], want, 100 * x["error_margin"], 100 * x["confidence"]))
        r = x.get("result")
        if r and not numbers(r, ("detected", "undetected", "safe")):
            err.append("%s.result needs detected, undetected and safe" % i)
        elif r and r["detected"] + r["undetected"] + r["safe"] != x["sample"]:
            err.append("%s: the results do not add up to the sample" % i)
    if not model.get("fault_injection"):
        f.add("fi_none", "fault_injection is empty: plan at least the campaigns of the mechanisms that decide the verdict")


def check_process(model, f, err):
    done = {}
    for x in model.get("systematic", []):
        done[x.get("activity")] = x
        if x.get("status") not in ("done", "open", "not_applicable"):
            err.append("%s.status must be done, open or not_applicable" % x["id"])
        else:
            k = {"done": "evidence", "open": "owner", "not_applicable": "reason"}[x["status"]]
            if not x.get(k):
                err.append("%s is %s without %s" % (x["id"], x["status"].replace("_", " "), k))
    lack = [k for k in SYSTEMATIC if k not in done]
    if lack:
        f.add("systematic", "systematic does not list: %s" % ", ".join(lack))
    lack = [i for i in redundant(model) if not m.index(model, "mechanisms")[i].get("preserved")]
    if lack:
        f.add("preserved", "%s: preserved must say how synthesis, test insertion and layout keep the redundancy, and how the netlist "
              "is checked" % ", ".join(lack))
    mixed = [b["id"] for b in m.leaves(model) if not b.get("safety_related", True)] or len(
        {m.goal_asil(model, g) for g in model["safety_goals"]}) > 1
    kinds = {x.get("kind") for x in model.get("ffi", [])}
    for x in model.get("ffi", []):
        if x.get("kind") not in FFI or not all(x.get(k) for k in ("source", "target", "interference", "measure", "verification")):
            err.append("%s needs kind (%s), source, target, interference, measure and verification" % (x["id"], "/".join(FFI)))
    if mixed and set(FFI) - kinds:
        f.add("ffi", "blocks of different criticality share the element; ffi does not examine: %s" % ", ".join(
            k for k in FFI if k not in kinds))
    lack = [a["id"] for a in model["assumptions"] if not a.get("check")]
    if lack:
        f.add("aou_check", "%d assumption(s) without check, the way the integrator confirms them: %s" % (len(lack), ", ".join(lack[:6])))
    if not model.get("port_failures"):
        f.add("ports", "port_failures is empty: the integrator needs the failure modes at the boundary")
    goals = m.index(model, "safety_goals")
    for x in model.get("port_failures", []):
        if not all(x.get(k) for k in ("port", "failure", "goals", "indication")) or any(g not in goals for g in x["goals"]):
            err.append("port_failures %s needs port, failure, known goals and indication" % x.get("port"))
    if not model.get("responsibilities"):
        f.add("responsibilities", "responsibilities is empty: say what the supplier and what the integrator does")


def check(model):
    """Return (errors, warnings)."""
    f, err, warn = Findings(), [], []
    check_coverage(model, f, err)
    check_rates(model, f, err, warn)
    check_cost(model, f, err, warn)
    check_dfa(model, f, err)
    check_campaigns(model, f, err)
    check_process(model, f, err)
    if strict(model):
        for k in f.order:
            err += f.kinds[k]
    else:
        for k in f.order:
            t = f.kinds[k]
            warn.append("older schema: " + t[0] + (" (and %d more)" % (len(t) - 1) if len(t) > 1 else ""))
    if not err:
        cfg = m.selected(model)
        res = m.compute_config(model, cfg)
        for b, t, v in silent_blocks(model, cfg):
            warn.append("%s: %s faults of %s are controlled only to %.1f %%, whatever the verdict says" % (cfg["id"], t, b, 100 * v))
        for g, x in res["goals"].items():
            if x["limits"] and x["focus"] < x["limits"][0] <= min(x["spfm_p"], x["spfm_t"]):
                warn.append("%s passes %s, but only %.1f %% of the failure modes that can violate it are controlled; the element "
                            "is large compared with the logic of this goal" % (cfg["id"], g, 100 * x["focus"]))
    return err, warn
