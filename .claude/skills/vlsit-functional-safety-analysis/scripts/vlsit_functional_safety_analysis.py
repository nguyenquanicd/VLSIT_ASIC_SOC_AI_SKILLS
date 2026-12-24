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

Exit codes: 0 success, 1 error in the model or the arguments, 2 the selected
configuration fails a gate (files are still written).

Standard library only; all text is UTF-8.

Examples:
  vlsit_functional_safety_analysis.py check safety.json
  vlsit_functional_safety_analysis.py score safety.json --asil D
  vlsit_functional_safety_analysis.py all safety.json --out output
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
        out.append([c["id"], c["name"], pct(r["spfm_p"]), pct(r["spfm_t"]), pct(r["lfm"]), "%.4f" % r["pmhf"],
                    pct(r["area"]), "%.1f" % r["score"], verdict(r["pass"], level), ", ".join(fails) or "-",
                    r["worst"][1] or "-"])
    return out


SCORE_HEAD = ["Config", "Name", "SPFM perm.", "SPFM trans.", "LFM", "PMHF (FIT)", "Area", "Score", "Verdict",
              "Failed gates", "Worst row"]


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
        [s["id"], s["name"], s["type"], s["principle"], s["alarm"], pct(s.get("dc_rf", 0)), pct(s.get("dc_latent", 0)),
         "%g" % (s["fdti_ms"] + s["frti_ms"]), m.sm_ftti(model, s["id"]) or "n/a", s["dc_basis"], s["confidence"]]
        for s in model["mechanisms"]]))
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
    head(12, "Abbreviations")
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
    ap.add_argument("action", choices=["check", "score", "fmeda", "drawio", "spec", "all"])
    ap.add_argument("model", help="safety model JSON")
    ap.add_argument("--out", help="output folder (default: folder of the model)")
    ap.add_argument("--config", help="configuration to draw and report instead of meta.selected_config")
    ap.add_argument("--asil", choices=list("ABCD"), help="evaluate against another ASIL")
    ap.add_argument("--force", action="store_true", help="overwrite existing output files")
    a = ap.parse_args()
    try:
        model = m.load(a.model)
        if a.asil:
            model.setdefault("meta", {})["asil"] = a.asil
        if a.config:
            model.setdefault("meta", {})["selected_config"] = a.config
        if not run_check(model):
            return 1
        if a.action == "check":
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
            if bad:
                return 1
        if "spec" in todo:
            (out / names["spec"]).write_text(spec_text(model, names), encoding="utf-8")
        for k in todo:
            print("WROTE: %s" % (out / names[k]))
        print("ASIL %s, evidence level %s" % (model["meta"]["asil"], m.evidence_level(model)))
        print(table(SCORE_HEAD, score_rows(model)), end="")
        return 0 if res["pass"] else 2
    except m.ModelError as exc:
        print("ERROR: %s" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
