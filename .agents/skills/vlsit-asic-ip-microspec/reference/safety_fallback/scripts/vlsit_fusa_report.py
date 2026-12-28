#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fusa_report.py
# Function : Tables shared by the specification and the workbook, and the safety manual for the integrator
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Each function returns (head, rows) so that the specification and the workbook always show the same facts."""
import vlsit_fusa_method as method
import vlsit_fusa_model as m
import vlsit_fusa_optimize as opt


def table(head, rows):
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", "<br>")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]) + "\n"


def pct(v):
    # Floor, so that 98.999 % is never shown as 99.00 %.
    return "%.2f %%" % (int(v * 10000 + 1e-9) / 100.0 if v >= 0 else -(int(-v * 10000) / 100.0))


def pf(ok):
    return "PASS" if ok else "FAIL"


def goals(model, cfg, asil=None):
    res, names = m.compute_config(model, cfg, asil), m.index(model, "safety_goals")
    rows = []
    for g, x in res["goals"].items():
        lim = x["limits"]
        fails = [k for k, ok in x["gates"].items() if not ok]
        rows.append([g, names[g]["text"], m.goal_asil(model, names[g], asil), pct(x["spfm_p"]), pct(x["spfm_t"]), pct(x["lfm"]),
                     "%.4f" % x["pmhf"], ">= %.0f %%, >= %.0f %%, < %.4g FIT" % (lim[0] * 100, lim[1] * 100, lim[2]) if lim
                     else "none", pct(x["margin"]) if lim else "-", pct(x["focus"]),
                     pf(not fails) if lim else "no target", ", ".join(fails) or "-"])
    return ["Goal", "Text", "ASIL", "SPFM perm.", "SPFM trans.", "LFM", "PMHF (FIT)", "Limits (SPFM, LFM, PMHF)", "Unused allowance",
            "Own modes controlled", "Verdict", "Failed gates"], rows


GOALS_NOTE = ("Each safety goal is judged on its own and the weakest one decides. A goal counts all failure modes of the blocks that "
              "can violate it; modes without effect on it are safe faults. `Own modes controlled` leaves these safe faults out: a low "
              "value next to a PASS means that the logic of this goal is weak and only small compared with its blocks. "
              "`Unused allowance` is the part of the permitted uncovered failure rate that is still free.")


def blocks(model, cfg):
    res, names, out = m.compute_config(model, cfg), m.index(model, "blocks"), []
    lim = res["limits"]["spfm"] if res["limits"] else 0
    total = sum(v["rf"] for v in res["blocks"].values()) or 1.0
    for b in m.leaves(model):
        p, t = (res["blocks"].get((b["id"], k)) for k in m.FAULT_TYPES)
        if not p and not t:
            continue
        rf = sum(x["rf"] for x in (p, t) if x)
        low = min(x["spfm"] for x in (p, t) if x)
        note = "mechanism, counted in the LFM" if b.get("sm") else (
            "UNPROTECTED" if low <= 0 and rf else "weak" if low < 0.6 else "below the target" if low < lim else "-")
        out.append((rf, [b["id"], names[b["id"]]["name"], pct(p["spfm"]) if p else "-", pct(t["spfm"]) if t else "-",
                         "%.6f" % rf, pct(rf / total), note]))
    return ["Block", "Name", "SPFM perm.", "SPFM trans.", "Residual (FIT)", "Part of all residual", "Note"], [
        r for _, r in sorted(out, key=lambda x: -x[0])]


def sensitivity(model, cfg, asil=None):
    s = opt.sensitivity(model, cfg, asil)
    names = m.index(model, "mechanisms")

    def line(name, r):
        return [name, pct(r["spfm_p"]), pct(r["spfm_t"]), pct(r["lfm"]), "%.4f" % r["pmhf"], r["weakest_goal"] or "-", pf(r["pass"])]
    first = [line("As modelled", s["base"])] + [line(n, r) for n, r in s["variants"]]
    second = [[i, names[i]["name"], "none is needed" if k >= 1 else pct(k), "DECIDES THE VERDICT" if k < opt.CRITICAL else "-",
               names[i].get("dc_method", "not stated")] for i, k in s["margins"]]
    return (["Changed input", "SPFM perm.", "SPFM trans.", "LFM", "PMHF (FIT)", "Weakest goal", "Verdict"], first), (
        ["Mechanism", "Name", "Coverage that may be lost", "Meaning", "Coverage method"], second)


def fit_record(model):
    base, rows = model.get("base_rate") or {}, []
    words = {"method": "Method", "technology": "Technology", "mission_profile": "Mission profile",
             "junction_temp_c": "Junction temperature (C)", "confidence_level": "Confidence level",
             "soft_error_conditions": "Soft error conditions", "package": "Package", "scaling": "Scaling to the target conditions",
             "set_reason": "Transients of combinational logic"}
    for k in method.BASE_RATE + ("set_reason",):
        if k == "set_reason" and not base.get(k):
            continue
        rows.append([words[k], base.get(k, "NOT STATED")])
    for k, e in model["fit_basis"].items():
        rows.append(["%s = %g FIT" % (k, e["value"]), "%s (%s)" % (e["source"], e["confidence"])])
    if base.get("die_model"):
        rows.append(["Rate from the die model", "%.5g FIT for %s" % (method.die_rate(base["die_model"]),
                                                                   base["die_model"]["result_key"])])
    return ["Item", "Value and source"], rows


def evidence(model):
    rows = []
    camp = {}
    for x in model.get("fault_injection", []):
        camp.setdefault(x.get("sm"), []).append(x["id"])
    for s in model["mechanisms"]:
        rows.append([s["id"], s["name"], s.get("runs", "not stated"), pct(s.get("dc_rf", 0)),
                     pct(m.entry_dc(s, {}, "rf", "transient")), pct(s.get("dc_latent", 0)), s.get("dc_method", "not stated"),
                     s.get("dc_formula") or s["dc_basis"], ", ".join(camp.get(s["id"], [])) or "-", s["confidence"]])
    return ["ID", "Name", "Runs", "DC permanent", "DC transient", "DC latent", "Method", "Formula or basis", "Campaigns",
            "Confidence"], rows


def campaigns(model):
    rows = []
    for x in model.get("fault_injection", []):
        got = method.measured_dc(x) if x.get("result") and x.get("confidence") else None
        full = x.get("population") and x.get("confidence") and x.get("error_margin")
        rows.append([x["id"], x["target"], x["fault_model"], x.get("level", "-"), x["sm"], "%s / %s" % (x.get("sample", "-"),
                     x.get("population", "-")), method.sample_size(x["population"], x["confidence"], x["error_margin"]) if full else "-",
                     "%g %%, +/- %g %%" % (100 * x["confidence"], 100 * x["error_margin"]) if full else "-", x.get("workload", "-"),
                     x.get("observation", "-"), x.get("diagnostic", "-"), x.get("window_ms", "-"), x["criterion"],
                     "%s, lower bound %s" % (pct(got[0]), pct(got[1])) if got else "not run"])
    return ["ID", "Target", "Fault model", "Level", "Mechanism", "Faults / fault list", "Faults needed", "Confidence", "Workload",
            "Observation points", "Diagnostic points", "Window (ms)", "Pass criterion", "Measured coverage"], rows


def dfa(model):
    rows = []
    for d in model["dfa"]:
        rows.append([d["id"], method.INITIATORS.get(d.get("class"), "-"), d["initiator"], ", ".join(d.get("applies_to", [])) or "-",
                     d["elements"], d["coupling"], d.get("not_applicable") and "Not applicable: " + d["not_applicable"] or d["measure"],
                     ", ".join(d.get("mechanisms", [])) or "-", d.get("recheck", "-"), d.get("verification", "-"),
                     d.get("result") or d.get("residual", "-")])
    return ["ID", "Class", "Initiator", "Redundancy", "Elements", "Coupling", "Avoid or control", "Mechanisms", "Measure checked against "
            "the same initiator", "Verification", "Result"], rows


def costs(model, cfg, asil=None):
    names, rows = m.index(model, "mechanisms"), []
    for i, gain, kg, why in sorted(opt.contributions(model, cfg["mechanisms"], asil), key=lambda x: (-x[2], x[0])):
        c = names[i].get("cost") or {}
        rows.append([i, names[i]["name"], "%.2f" % kg, c.get("latency_cycles", "-"), c.get("power", "-"), c.get("verification", "-"),
                     "%.6f" % gain, "%.6f" % (gain / kg) if kg else "no gates", ", ".join(why) or cfg.get("extra_reason", {}).get(i)
                     and "extra: " + cfg["extra_reason"][i] or "NOT NEEDED by a gate"])
    return ["Mechanism", "Name", "Added kgate", "Latency (cycles)", "Power", "Verification effort", "Residual FIT it removes",
            "FIT per kgate", "What fails without it"], rows


def designs(model, cfg, asil=None):
    rows, have = [], set(cfg["mechanisms"])

    def line(name, how, ids, r, state, lat):
        return [name, how, ", ".join(ids) or "none", pct(r["area"]), lat, pct(r["margin"]) if r["limits"] else "-",
                r["weakest_goal"] or "-", pf(r["pass"]), state]
    p = opt.Problem(model, (), asil)
    rows.append(line("Selected: " + cfg["id"], "choice of the user", cfg["mechanisms"], m.compute_config(model, cfg, asil), "-",
                     p.latency(cfg["mechanisms"])))
    for name, how, x in opt.designs(model, (), asil):
        if x["set"] is None:
            rows.append([name, how, "no set found", "-", "-", "-", "-", "FAIL",
                         "proven: none exists" if x["proven"] else "none found"])
        else:
            rows.append(line(name, how, x["set"], x["result"], "proven minimum" if x["proven"] else "best found", x["latency"])
                        if set(x["set"]) != have else [name, how, "same as selected"] + line(
                            "", "", x["set"], x["result"], "proven minimum" if x["proven"] else "best found", x["latency"])[3:])
    return ["Design", "Aim", "Mechanisms", "Area", "Latency (cycles)", "Unused allowance", "Weakest goal", "Verdict", "Proof"], rows


DESIGNS_NOTE = ("The search obeys every gate of every goal, the fault tolerant time, the alarm path, `requires` and `excludes`, the measures "
                "against dependent failures, and the limits in `optimize`. It cannot know a reason that is missing in the model: a "
                "mechanism that serves availability, debug or a customer requirement belongs in `optimize.must`.")


def systematic(model):
    done = {x["activity"]: x for x in model.get("systematic", [])}
    rows = []
    for k, text in method.SYSTEMATIC.items():
        x = done.get(k, {"status": "NOT STATED"})
        rows.append([text, x["status"].replace("_", " "), x.get("evidence") or x.get("reason") or "-", x.get("owner", "-")])
    return ["Activity", "Status", "Evidence or reason", "Owner"], rows


def preserved(model):
    sms = m.index(model, "mechanisms")
    return ["ID", "Mechanism", "Kept through synthesis, test insertion and layout by"], [
        [i, sms[i]["name"], sms[i].get("preserved", "NOT STATED")] for i in method.redundant(model)]


def interference(model):
    return ["ID", "Kind", "From", "To", "Interference", "Measure", "Verification"], [
        [x[k] for k in ("id", "kind", "source", "target", "interference", "measure", "verification")] for x in model.get("ffi", [])]


def ports(model, cfg):
    res = m.compute_config(model, cfg)
    return ["Port", "Failure mode", "Goals", "Residual rate of these goals (FIT, upper bound)", "How the integrator sees it"], [
        [x["port"], x["failure"], ", ".join(x["goals"]), "%.4f" % max(res["goals"][g]["pmhf"] for g in x["goals"]), x["indication"]]
        for x in model.get("port_failures", [])]


def manual(model):
    """Safety manual: what the integrator needs, without the internals of the element."""
    meta, cfg, budget = model["meta"], m.selected(model), model["budget"]
    res, level = m.compute_config(model, cfg), m.evidence_level(model)
    aou, sms = m.index(model, "assumptions"), m.index(model, "mechanisms")
    active = [s for s in model["mechanisms"] if s["id"] in cfg["mechanisms"]]
    ext = [s for s in active if s.get("location") == "integration"]
    react = model["fault_reaction"]
    o = ["# %s Safety Manual\n" % meta["ip"],
         "For the integrator of this element. The analysis behind it is in the safety specification and the FMEDA workbook.\n",
         table(["Item", "Value"], [
             ["Version / date", "%s / %s" % (meta["version"], meta["date"])], ["Capability", "ASIL %s" % meta["asil"]],
             ["Development", meta.get("development", "Safety Element out of Context (SEooC)")],
             ["Configuration", "%s %s" % (cfg["id"], cfg["name"])],
             ["Result", pf(res["pass"]) + (" (estimate, not for sign-off)" if level == "ESTIMATE" else "")],
             ["PMHF of the weakest goal", "%.4f FIT" % res["pmhf"]],
             ["Share of the item target used as budget", pct(budget["pmhf_share"])],
             ["Operating hours", budget["lifetime_h"]],
             ["Multiple-point fault detection interval", "%g h" % budget["mpfdi_h"] if budget.get("mpfdi_h") else "NOT STATED"]]),
         "## 1. Safety goals and safe states\n",
         table(["Goal", "Text", "ASIL", "Status", "Safe state", "FTTI (ms)"], [
             [g["id"], g["text"], m.goal_asil(model, g), g["status"], g["safe_state"], g["ftti_ms"]] for g in model["safety_goals"]]),
         "## 2. What the integrator must do\n",
         "The capability above is valid only when every row is confirmed for the target system.\n",
         table(["ID", "Topic", "Assumption of Use", "How to confirm it", "Status"], [
             [a["id"], a.get("topic", ""), a["text"], a.get("check", "NOT STATED"), a.get("status", "open")]
             for a in model["assumptions"]])]
    if ext:
        o.append("These mechanisms are outside the element, but the result counts them. %s\n" % (
            "Without them the element has the result %s." % pf(m.compute_config(model, m.element_only(model, cfg))["pass"])))
        o.append(table(["ID", "Mechanism to provide", "Coverage needed", "Detection and reaction (ms)", "Assumption of Use"], [
            [s["id"], s["name"], pct(s.get("dc_rf", 0)), "%g" % (s["fdti_ms"] + s["frti_ms"]), aou[s["aou"]]["id"]] for s in ext]))
    o += ["## 3. Alarms and reaction\n",
          "Collector: %s. Output: %s. Reaction: %s\n" % (react.get("collector", "-"), react.get("output", "-"), react.get("reaction", "-")),
          table(["ID", "Mechanism", "Alarm", "Detection (ms)", "Reaction (ms)", "Corrected error visible through"], [
              [s["id"], s["name"], s["alarm"], s["fdti_ms"], s["frti_ms"], s.get("corrected_report", "-")] for s in active])]
    o += ["## 4. Tests that software runs\n",
          table(["ID", "Mechanism", "Runs", "Longest interval (h)", "Error injection", "Expected reaction", "Return to normal", "Guard"], [
              [s["id"], s["name"], s.get("runs", "-"), s.get("test_interval_h", "-")] + [
                  s.get("injection", {}).get(k, "-") for k in ("control", "expected", "restore", "guard")]
              for s in active if s.get("location") != "integration"]),
          "For each row with an error injection: bring the element into the state that the guard requires, clear the status, activate the "
          "control, wait for the expected reaction, return to normal and check that no alarm is left. Treat a missing reaction as a "
          "failure of the mechanism.\n"]
    o += ["## 5. Configurations\n", table(["Config", "Mechanisms", "Result", "Area", "PMHF (FIT)", "Note"], [
        [c["id"] + (" (this manual)" if c["id"] == cfg["id"] else ""), ", ".join(c["mechanisms"]) or "none", pf(r["pass"]),
         pct(r["area"]), "%.4f" % r["pmhf"], c.get("note", "")] for c in model["configs"] for r in [m.compute_config(model, c)]])]
    o += ["## 6. Failure modes at the boundary\n"]
    if model.get("port_failures"):
        o.append("The rate is the total of the goals that the failure can violate. It must not be added over the rows.\n")
        o.append(table(*ports(model, cfg)))
    else:
        o.append("NOT STATED.\n")
    o += ["## 7. Failure rate assumptions\n", table(*fit_record(model)),
          "The integrator scales the rates when the mission profile, the package or the technology differs.\n",
          "## 8. Responsibilities\n"]
    o.append(table(["Activity", "Supplier of the element", "Integrator"], [
        [x["activity"], x["supplier"], x["integrator"]] for x in model["responsibilities"]]) if model.get("responsibilities")
        else "NOT STATED.\n")
    lost = [s["id"] for s in model["mechanisms"] if s["id"] not in cfg["mechanisms"]]
    if lost:
        o.append("Not part of this configuration: %s.\n" % ", ".join("%s %s" % (i, sms[i]["name"]) for i in lost))
    return "\n".join(o)
