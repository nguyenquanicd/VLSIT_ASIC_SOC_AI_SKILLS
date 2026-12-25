#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_functional_safety_analysis.py
# Function : Check the safety model and write the safety specification, FMEDA workbook and draw.io pages from it
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Functional safety analysis from one JSON model.

Actions:
  check    check the model: references, traceability, failure mode shares, routes
  score    print the pass or fail table of every configuration
  fmeda    write <ip>_fmeda.xlsx
  drawio   write <ip>_safety.drawio
  spec     write <ip>_safety_spec.md
  all      check, then write the three files
  suggest  rank further mechanisms by their effect and show a path to a passing configuration
  compare  list the changes against an earlier model (--with OLD.json)

Exit codes: 0 success, 1 error in the model or the arguments, 2 the selected
configuration fails a gate (files are still written).

Standard library only; all text is UTF-8.

Examples:
  vlsit_functional_safety_analysis.py check safety.json
  vlsit_functional_safety_analysis.py score safety.json --asil D
  vlsit_functional_safety_analysis.py all safety.json --out output
  vlsit_functional_safety_analysis.py suggest safety.json --config CFG-RTL
  vlsit_functional_safety_analysis.py compare safety.json --with safety_v1.json
"""
import argparse
import sys
from pathlib import Path

import vlsit_fusa_drawio as drawio
import vlsit_fusa_model as m
import vlsit_fusa_xlsx as xlsx


def table(head, rows):
    def cell(v):
        return str(v).replace("|", "\\|").replace("\n", "<br>")
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
                     + ["| " + " | ".join(cell(c) for c in r) + " |" for r in rows]) + "\n"


def pct(v):
    # Floor, so that 98.999 % is never shown as 99.00 %.
    return "%.2f %%" % (int(v * 10000 + 1e-9) / 100.0)


def verdict(ok, level):
    return ("PASS" if ok else "FAIL") + (" (estimate)" if level == "ESTIMATE" else "")


def score_rows(model, asil=None):
    level, out = m.evidence_level(model), []
    for c in model["configs"]:
        r = m.compute_config(model, c, asil)
        fails = [k for k, ok in r["gates"].items() if not ok]
        ext = m.integration(model, c)
        own = m.compute_config(model, m.element_only(model, c), asil)
        out.append([c["id"], c["name"], pct(r["spfm_p"]), pct(r["spfm_t"]), pct(r["lfm"]), "%.4f" % r["pmhf"],
                    pct(r["area"]), "%.1f" % r["score"], verdict(r["pass"], level), ", ".join(fails) or "-",
                    r["worst"][1] or "-", ", ".join(ext) or "-",
                    "%s, %.1f" % (verdict(own["pass"], level), own["score"]) if ext else "same"])
    return out


INTEGRATION_NOTE = ("Mechanisms under `At integration` are implemented outside this element, by the integrator, and are credited in "
                    "the metrics, score and verdict. The credit is valid only when the integrator fulfils the named Assumption of "
                    "Use; `Element alone` shows the result without it. Their hardware, failure rate and area are not in this FMEDA.")


def integration_note(model):
    aou = m.index(model, "assumptions")
    ext = [s for s in model["mechanisms"] if s.get("location") == "integration"]
    if not ext:
        return ""
    return "> **Note:** %s\n\n%s" % (INTEGRATION_NOTE, table(["ID", "Mechanism at integration", "Assumption of Use", "Text"], [
        [s["id"], s["name"], s["aou"], aou[s["aou"]]["text"]] for s in ext]))


INJECTION_STATE = {"not_applicable": "not applicable"}


def injection_text(model):
    """Table of the error injection of each mechanism, and the software test sequence."""
    rows, steps = [], []
    for s in model["mechanisms"]:
        if s.get("location") == "integration":
            rows.append([s["id"], s["name"], "by the integrator", "-", "-", "-", s["alarm"], "-", "-", s["aou"]])
            continue
        x = s["injection"]
        rows.append([s["id"], s["name"], INJECTION_STATE.get(x["status"], x["status"]), x.get("scope", "-"), x.get("control", "-"),
                     x.get("stimulus", "-"), x.get("expected", "-"), x.get("restore", "-"), x.get("guard", "-"),
                     x.get("reason") or ", ".join(x.get("evidence", [])) or x.get("hardware", "-")])
        if x["status"] in ("implemented", "planned", "partial"):
            steps.append([s["id"], x["control"], x["expected"], x["restore"]])
    o = ["### Error injection for software tests in silicon\n",
         "Software uses these controls on the real chip to prove that each mechanism still detects an error and that its alarm arrives. "
         "Scope `detector`: the error enters before the check. Scope `alarm`: only the alarm is forced, so the detector stays "
         "untested.\n",
         table(["ID", "Mechanism", "State", "Scope", "Software control", "Injected error", "Expected reaction", "Return to normal",
                "Guard against unintended use", "Hardware, evidence or reason"], rows)]
    if steps:
        o.append("Software test sequence, for each row: bring the element into the state that the guard requires, clear the status, "
                 "activate the control, wait for the expected reaction within FDTI + FRTI, then return to normal and check that no "
                 "alarm is left. A missing reaction is a failure of the mechanism.\n")
        o.append(table(["ID", "Activate", "Check", "Return to normal"], steps))
    return "\n".join(o)


def metric_cells(r):
    fails = [k for k, ok in r["gates"].items() if not ok]
    return [pct(r["spfm_p"]), pct(r["spfm_t"]), pct(r["lfm"]), "%.4f" % r["pmhf"], pct(r["area"]), "%.1f" % r["score"],
            ", ".join(fails) or "none"]


METRIC_HEAD = ["SPFM perm.", "SPFM trans.", "LFM", "PMHF (FIT)", "Area", "Score", "Failed gates"]


def suggest_text(model, cfg):
    """Effect tables of the mechanisms that cfg does not have, and the failure modes that remain."""
    start, alone, path = m.suggest(model, cfg)
    blocks = m.index(model, "blocks")
    names = {s["id"]: {"name": s["name"] + (" (at integration, %s)" % s["aou"] if s.get("location") == "integration" else "")}
             for s in model["mechanisms"]}
    o = ["Start: %s %s\n" % (cfg["id"], cfg["name"]), table(METRIC_HEAD, [metric_cells(start)])]
    if alone:
        o.append("Each further mechanism alone:\n")
        o.append(table(["Add", "Name"] + METRIC_HEAD, [[s, names[s]["name"]] + metric_cells(r) for s, r in alone]))
    end = start
    if path:
        o.append("Step by step, largest gain first:\n")
        o.append(table(["Step", "Add", "Name"] + METRIC_HEAD, [
            [k, s, names[s]["name"]] + metric_cells(r) for k, (s, r) in enumerate(path, 1)]))
        end = path[-1][1]
    last = m.with_mechanisms(cfg, [s for s, _ in path])
    if end["pass"]:
        o.append("%s reaches every gate%s.\n" % (last["id"], " (estimate)" if m.evidence_level(model) == "ESTIMATE" else ""))
    else:
        o.append("No combination on this path reaches every gate; the model needs further mechanisms or a design change.\n")
    rk = sorted(((m.compute_row(model, r, last), r) for r in model["fmeda"]), key=lambda x: -x[0]["rf"])[:8]
    o.append("Largest residual failure modes that remain at the end of the path:\n")
    o.append(table(["Row", "Block", "Type", "Failure mode", "DC RF", "Residual (FIT)"], [
        [r["id"], blocks[r["block"]]["name"], r["type"], r["mode"], pct(v["dc"]), "%.6f" % v["rf"]] for v, r in rk if v["rf"] > 0]))
    return "\n".join(o)


SCORE_HEAD = ["Config", "Name", "SPFM perm.", "SPFM trans.", "LFM", "PMHF (FIT)", "Area", "Score", "Verdict",
              "Failed gates", "Worst row", "At integration", "Element alone"]


def spec_text(model, files):
    meta, cfg = model["meta"], m.selected(model)
    res, level = m.compute_config(model, cfg), m.evidence_level(model)
    blocks, sec = m.index(model, "blocks"), model.get("sections", {})
    o = ["# %s Safety Specification\n" % meta["ip"]]
    o.append(table(["Item", "Value"], [
        ["Version / date", "%s / %s" % (meta["version"], meta["date"])], ["Target", "ASIL %s" % meta["asil"]],
        ["Source specification", meta["source_spec"]],
        ["Development", meta.get("development", "Safety Element out of Context (SEooC)")],
        ["Selected configuration", "%s %s" % (cfg["id"], cfg["name"])],
        ["Result", "%s, score %.1f" % (verdict(res["pass"], level), res["score"])],
        ["Credited mechanisms at integration", ", ".join(m.integration(model, cfg)) or "none"],
        ["Evidence level", level], ["Diagrams", files["drawio"]], ["FMEDA workbook", files["fmeda"]]]))
    o.append("> This document supports an ISO 26262:2018 safety case. It is not a certificate, a confirmation review "
             "or a functional safety assessment.%s\n" % (
                 " Failure rates or coverages are assumptions, so the verdict compares configurations and is not "
                 "sign-off evidence." if level == "ESTIMATE" else ""))
    o.append("## Tóm tắt tiếng Việt (Vietnamese summary)\n")
    o.append(sec.get("summary_vi", "") + "\n")

    def head(n, t, key=None):
        o.append("## %d. %s\n" % (n, t))
        if key and sec.get(key):
            o.append(sec[key] + "\n")
    head(1, "Scope and element description", "scope")
    src = meta.get("source_rtl")
    if src:
        o.append("This analysis describes the RTL below `%s` (%s files, inventory `%s`). Blocks, sizes and mechanisms come from "
                 "the RTL; %s is the design as built.\n" % (src["top"], src.get("files", "?"), src.get("inventory", "-"),
                                                            m.as_built(model)["id"]))
        if src.get("parameters"):
            o.append(table(["Top parameter", "Value"], [[k, v] for k, v in src["parameters"].items()]))
    o.append(table(["Block", "Name", "Parent", "Function", "Gates", "Flops", "Memory bits", "Safety related"], [
        [b["id"], b["name"], b.get("parent") or "-", b.get("function", ""), b.get("gates", "-"), b.get("flops", "-"),
         b.get("mem_bits", "-"), "external" if b.get("kind") == "external" else
         ("yes" if b.get("safety_related", True) else "no: " + b["not_related_reason"])] for b in model["blocks"]]))
    head(2, "Assumptions and Assumptions of Use", "assumptions")
    o.append(table(["ID", "Topic", "Status", "Assumption"], [[a["id"], a.get("topic", ""), a.get("status", "open"), a["text"]]
                                                            for a in model["assumptions"]]))
    head(3, "Malfunctions", "malfunctions")
    o.append(table(["ID", "Function", "Guide word", "Malfunction", "Effect at the element boundary"], [
        [x["id"], x.get("function", ""), x.get("guide_word", ""), x["text"], x.get("effect", "")] for x in model["malfunctions"]]))
    head(4, "Safety goals", "safety_goals")
    o.append(table(["ID", "Safety goal", "ASIL", "Status", "Safe state", "FTTI (ms)", "Malfunctions"], [
        [g["id"], g["text"], g.get("asil", meta["asil"]), g["status"], g["safe_state"], g["ftti_ms"],
         ", ".join(g["malfunctions"])] for g in model["safety_goals"]]))
    head(5, "Safety requirements", "requirements")
    for lvl, name in (("FSR", "Functional"), ("TSR", "Technical"), ("HSR", "Hardware")):
        o.append("### %s safety requirements (%s)\n" % (name, lvl))
        o.append(table(["ID", "Requirement", "ASIL", "Parents", "Allocated to", "Verification"], [
            [r["id"], r["text"], r.get("asil", meta["asil"]), ", ".join(r["parents"]),
             ", ".join(r.get("mechanisms", []) + r.get("blocks", [])) or "-", r.get("verification", "-")]
            for r in model["requirements"] if r["level"] == lvl]))
    if model.get("decomposition"):
        o.append("### ASIL decomposition\n")
        o.append(table(["Requirement", "Decomposed into", "Independence argument"], [
            [d["requirement"], d["into"], d["independence"]] for d in model["decomposition"]]))
    head(6, "Safety mechanisms", "mechanisms")
    o.append(table(["ID", "Name", "Type", "Principle", "Alarm", "DC RF", "DC latent", "FDTI + FRTI (ms)", "FTTI (ms)",
                    "Coverage basis", "Confidence"], [
        [s["id"], s["name"] + (" (at integration, %s)" % s["aou"] if s.get("location") == "integration" else ""), s["type"],
         s["principle"], s["alarm"], pct(s.get("dc_rf", 0)), pct(s.get("dc_latent", 0)),
         "%g" % (s["fdti_ms"] + s["frti_ms"]), m.sm_ftti(model, s["id"]) or "n/a", s["dc_basis"], s["confidence"]]
        for s in model["mechanisms"]]))
    o.append(integration_note(model))
    o.append(injection_text(model))
    if src:
        o.append("### Mechanisms found in the RTL\n")
        o.append(table(["ID", "Name", "State in the RTL", "Evidence", "Note"], [
            [s["id"], s["name"], s.get("rtl_status", "?"), ", ".join(s.get("rtl_evidence", [])) or "-", s.get("rtl_note", "")]
            for s in model["mechanisms"]]))
        for key, title in (("rtl_findings", "Answers to the findings of the RTL scan"),
                           ("rtl_candidates", "Answers to the mechanism candidates of the RTL scan")):
            if model.get(key):
                o.append("### %s\n" % title)
                o.append(table(["ID", "Answer"], sorted(model[key].items())))
    o.append("### Protection of each block (%s)\n" % cfg["id"])
    words = {"full": "covered", "part": "partly covered", "none": "NOT covered", "sm": "safety mechanism", "nsr": "not safety related"}
    rows = []
    for b in m.leaves(model):
        if m.exists(b, cfg):
            st, sms, opened = drawio.protection(model, cfg, b)
            rows.append(["/".join(blocks[k]["name"] for k in m.lineage(blocks, b["id"])), words[st],
                         ", ".join(sms) or "-", ", ".join(opened) or "-"])
    o.append(table(["Block", "State", "Protected by", "Failure modes without a mechanism"], rows))
    o.append("### Protection of each data route (%s)\n" % cfg["id"])
    for r in model["routes"]:
        o.append("**%s %s**\n" % (r["id"], r["name"]))
        rows = []
        for (a, b), sm in zip(zip(r["path"], r["path"][1:]), m.route_hops(r, cfg)):
            rows.append([blocks[a]["name"], blocks[b]["name"], ", ".join(sm) or "UNPROTECTED",
                         "" if sm else r.get("gaps", {}).get("%s>%s" % (a, b), "no active mechanism")])
        o.append(table(["From", "To", "Protected by", "Note"], rows))
    head(7, "Dependent failure analysis", "dfa")
    o.append(table(["ID", "Initiator", "Elements", "Coupling mechanism", "Measure", "Residual"], [
        [d["id"], d["initiator"], d["elements"], d["coupling"], d["measure"], d.get("residual", "")] for d in model["dfa"]]))
    head(8, "FMEDA results", "fmeda")
    lim = res["limits"]
    if lim:
        o.append("Limits for ASIL %s: SPFM >= %.0f %%, LFM >= %.0f %%, PMHF < %g FIT (%g %% share of the item target).\n" % (
            meta["asil"], lim["spfm"] * 100, lim["lfm"] * 100, lim["pmhf"], model["budget"]["pmhf_share"] * 100))
    else:
        o.append("ASIL A has no quantitative target; only the FTTI gate applies.\n")
    o.append("Selected configuration, failure modes ranked by residual failure rate:\n")
    rk = sorted(((m.compute_row(model, r, cfg), r) for r in model["fmeda"]), key=lambda x: -x[0]["rf"])[:15]
    o.append(table(["Row", "Block", "Type", "Failure mode", "Lambda (FIT)", "DC RF", "Residual (FIT)"], [
        [r["id"], r["block"], r["type"], r["mode"], "%.5f" % v["lambda"], pct(v["dc"]), "%.6f" % v["rf"]] for v, r in rk]))
    o.append("The complete tables are in the workbook.\n")
    head(9, "Safety score of each configuration", "configs")
    o.append(table(SCORE_HEAD, score_rows(model)))
    o.append(integration_note(model))
    o.append("A configuration passes only when every gate passes. The score ranks configurations and never offsets a failed gate.\n")
    o.append(table(["Config", "Mechanisms", "Note"], [[c["id"], ", ".join(c["mechanisms"]) or "none", c.get("note", "")]
                                                     for c in model["configs"]]))
    head(10, "Verification and fault injection plan", "verification")
    if model.get("fault_injection"):
        o.append(table(["ID", "Target", "Fault model", "Mechanism", "Pass criterion"], [
            [x["id"], x["target"], x["fault_model"], x["sm"], x["criterion"]] for x in model["fault_injection"]]))
    head(11, "Open issues", "open_issues")
    if model.get("open_issues"):
        o.append(table(["ID", "Issue", "Owner", "Impact"], [[x["id"], x["text"], x.get("owner", ""), x.get("impact", "")]
                                                           for x in model["open_issues"]]))
    head(12, "Improvement recommendations", "recommendations")
    base = m.as_built(model) or cfg
    if model.get("recommendations"):
        rank = {"must": 0, "should": 1, "could": 2}
        rows = []
        for x in sorted(model["recommendations"], key=lambda x: (rank[x["priority"]], x["id"])):
            r = m.compute_config(model, m.with_mechanisms(base, x.get("mechanisms", [])))
            b = m.compute_config(model, base)
            gain = "%.4f -> %.4f FIT, score %.1f -> %.1f, area %s" % (
                b["pmhf"], r["pmhf"], b["score"], r["score"], pct(r["area"])) if set(x.get("mechanisms", [])) - set(
                    base["mechanisms"]) else "not visible in the metrics"
            rows.append([x["id"], x["priority"], x["finding"], x["change"], ", ".join(x.get("mechanisms", [])) or "-",
                         ", ".join(blocks[i]["name"] for i in x.get("blocks", [])) or "-", gain, x.get("alternative", "-"),
                         x["verification"], x.get("status", "proposed")])
        o.append("The effect is that of the recommendation alone, added to %s.\n" % base["id"])
        o.append(table(["ID", "Priority", "Finding", "Change", "Mechanisms", "Blocks", "Effect", "Alternative", "Verification",
                        "Status"], rows))
    o.append("### Effect of further mechanisms\n")
    o.append(suggest_text(model, base))
    head(13, "Abbreviations")
    o.append(table(["Term", "Meaning"], [list(x) for x in drawio.ABBR] + [
        ["DFA", "Dependent Failure Analysis"], ["FMEDA", "Failure Modes, Effects and Diagnostic Analysis"]]
        + [list(x) for x in meta.get("abbreviations", [])]))
    return "\n".join(o)


def run_check(model):
    err, warn = m.check(model)
    for e in err[:40]:
        print("ERROR: " + e)
    for w in warn:
        print("WARN: " + w)
    print("CHECK: %s (%d errors, %d warnings)" % ("FAIL" if err else "PASS", len(err), len(warn)))
    return not err


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["check", "score", "fmeda", "drawio", "spec", "all", "suggest", "compare"])
    ap.add_argument("model", help="safety model JSON")
    ap.add_argument("--out", help="output folder (default: folder of the model)")
    ap.add_argument("--config", help="configuration to draw and report instead of meta.selected_config")
    ap.add_argument("--asil", choices=list("ABCD"), help="evaluate against another ASIL")
    ap.add_argument("--with", dest="old", help="earlier model for compare")
    ap.add_argument("--force", action="store_true", help="overwrite existing output files")
    a = ap.parse_args()
    try:
        model = m.load(a.model)
        if a.action == "compare":
            if not a.old:
                print("ERROR: compare needs --with OLD.json")
                return 1
            rows = m.compare(m.load(a.old), model)
            print(table(["Section", "ID", "Change"], rows), end="")
            print("COMPARE: %d change(s)" % len(rows))
            return 0
        if a.asil:
            model.setdefault("meta", {})["asil"] = a.asil
        if a.config:
            model.setdefault("meta", {})["selected_config"] = a.config
        if not run_check(model):
            return 1
        if a.action == "check":
            return 0
        if a.action == "suggest":
            print(suggest_text(model, m.selected(model) if a.config else m.as_built(model) or m.selected(model)))
            return 0
        cfg = m.selected(model)
        res = m.compute_config(model, cfg)
        ip = "".join(ch if ch.isalnum() else "_" for ch in model["meta"]["ip"].lower()).strip("_")
        names = {"fmeda": ip + "_fmeda.xlsx", "drawio": ip + "_safety.drawio", "spec": ip + "_safety_spec.md"}
        todo = [] if a.action == "score" else (list(names) if a.action == "all" else [a.action])
        out = Path(a.out) if a.out else Path(a.model).resolve().parent
        old = [str(out / names[k]) for k in todo if (out / names[k]).exists()]
        if old and not a.force:
            print("ERROR: output exists, pass --force to overwrite: " + ", ".join(old))
            return 1
        if todo:
            out.mkdir(parents=True, exist_ok=True)
        if "fmeda" in todo:
            xlsx.save(xlsx.build(model), out / names["fmeda"])
        if "drawio" in todo:
            pages, bad = drawio.build(model, cfg)
            drawio.save(pages, out / names["drawio"])
            for b in bad[:20]:
                print("ERROR: diagram " + b)
            print("DIAGRAM: %d tabs (%s), %d layout defects" % (len(pages), ", ".join(p.name for p in pages), len(bad)))
            for p in pages:
                if len(p.wires) > drawio.MAX_WIRES:
                    print("WARN: tab %s has %d connections and is hard to read; group blocks or set draw to false on minor "
                          "connections" % (p.name, len(p.wires)))
            if bad:
                return 1
        if "spec" in todo:
            (out / names["spec"]).write_text(spec_text(model, names), encoding="utf-8")
        for k in todo:
            print("WROTE: %s" % (out / names[k]))
        print("ASIL %s, evidence level %s" % (model["meta"]["asil"], m.evidence_level(model)))
        print(table(SCORE_HEAD, score_rows(model)), end="")
        if m.integration(model):
            print("NOTE: " + INTEGRATION_NOTE)
        return 0 if res["pass"] else 2
    except m.ModelError as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
