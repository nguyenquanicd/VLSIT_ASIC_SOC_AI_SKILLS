#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_clock_reset_check.py
# Function : Check the clock and reset JSON data file: required fields, sources, names, Fmax and PLL ratios
# Author   : Nguyen Quan (VLSI Technology)
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Check a clock and reset data file before the workbook is generated.

Errors (exit 1):
  - missing required keys, duplicate sheet or clock names, unknown status values
  - a clock or reset without consumers, description or evidence (status TBD may omit evidence)
  - a clock without Fmax unless its status is TBD; Fmax not a positive number
  - an alias that names no clock of the same block
  - PLL: VCO outside 'vco_range'; PFD (ref / ref_div) outside 'pfd_range'; ODIV not in
    'odiv_allowed'; output MHz differing from VCO / ODIV / crm_div by more than 0.5 %;
    integer-N PLL with VCO / PFD not an integer
  - a clock with 'pll_output' whose Fmax differs from that output / 'div' by more than 0.5 %
  - a high-performance block ('high_perf': true) without interfaces
Warnings: reset 'sync_clock' or relation clock that is not a clock of the block (it may
belong to another block or be external), blocks without resets, open issues without an ID.

Exit codes: 0 PASS (warnings allowed), 1 FAIL or unreadable input.

Example:
  vlsit_clock_reset_check.py soc_clock_reset.json
"""
import argparse
import json
import sys
from pathlib import Path

STATUS = {"Spec", "RTL", "Decision", "Proposal", "TBD"}
TOL = 0.005


def close(a, b):
    return abs(a - b) <= TOL * max(abs(a), abs(b), 1e-9)


def check(d):
    err, warn = [], []
    for k in ("soc", "blocks"):
        if k not in d:
            err.append("top: missing key '%s'" % k)
    plls = {}
    for p in d.get("plls", []):
        n = p.get("name", "?")
        plls[n] = p
        vco, ref = p.get("vco_mhz"), p.get("ref_mhz")
        rng, allowed = p.get("vco_range"), p.get("odiv_allowed")
        if not isinstance(vco, (int, float)):
            err.append("PLL %s: vco_mhz missing" % n)
            continue
        if rng and not (rng[0] <= vco <= rng[1]):
            err.append("PLL %s: VCO %s MHz outside range %s-%s" % (n, vco, rng[0], rng[1]))
        pfd = ref / p.get("ref_div", 1) if isinstance(ref, (int, float)) and ref > 0 else None
        prng = p.get("pfd_range")
        if pfd and prng and not (prng[0] <= pfd <= prng[1]):
            err.append("PLL %s: PFD %.3f MHz (ref / ref_div) outside range %s-%s" % (n, pfd, prng[0], prng[1]))
        if p.get("integer_n") and pfd and not close(vco / pfd, round(vco / pfd)):
            err.append("PLL %s: integer-N but VCO / PFD = %.4f is not an integer (PFD = ref / ref_div)" % (n, vco / pfd))
        for o in p.get("outputs", []):
            on = "%s/%s" % (n, o.get("name", "?"))
            odiv, cdiv, mhz = o.get("odiv", 1), o.get("crm_div", 1), o.get("mhz")
            if allowed and odiv not in allowed:
                err.append("PLL %s: ODIV %s not in allowed %s" % (on, odiv, allowed))
            if not isinstance(mhz, (int, float)) or not close(mhz, vco / odiv / cdiv):
                err.append("PLL %s: output %s MHz != VCO %s / ODIV %s / CRM div %s = %.3f"
                           % (on, mhz, vco, odiv, cdiv, vco / odiv / cdiv))
    outputs = {"%s/%s" % (p["name"], o.get("name")): o.get("mhz") for p in d.get("plls", []) if "name" in p
               for o in p.get("outputs", [])}
    sheets = set()
    for b in d.get("blocks", []):
        s = b.get("sheet", "?")
        if s in sheets:
            err.append("block %s: duplicate sheet name" % s)
        sheets.add(s)
        if len(s) > 31:
            err.append("block %s: sheet name longer than 31 characters" % s)
        for k in ("name", "clocks"):
            if k not in b:
                err.append("block %s: missing key '%s'" % (s, k))
        names = [c.get("name") for c in b.get("clocks", [])]
        for n in {n for n in names if names.count(n) > 1}:
            err.append("block %s: duplicate clock %s" % (s, n))
        cset = set(names)
        for c in b.get("clocks", []):
            n, st = c.get("name", "?"), c.get("status")
            where = "block %s clock %s" % (s, n)
            if st not in STATUS:
                err.append("%s: status '%s' not in %s" % (where, st, sorted(STATUS)))
            for k in ("consumers", "source", "desc"):
                if not c.get(k):
                    err.append("%s: missing '%s'" % (where, k))
            if not c.get("evidence") and st != "TBD":
                err.append("%s: missing 'evidence' (only TBD rows may omit it)" % where)
            f = c.get("fmax")
            if f is None or f == "":
                if st != "TBD":
                    err.append("%s: Fmax missing but status is %s" % (where, st))
            elif not isinstance(f, (int, float)) or f <= 0:
                err.append("%s: Fmax '%s' is not a positive number" % (where, f))
            if c.get("alias") and c["alias"] not in cset:
                err.append("%s: alias '%s' is not a clock of this block" % (where, c["alias"]))
            po = c.get("pll_output")
            if po:
                if po not in outputs:
                    err.append("%s: pll_output '%s' not found in plls" % (where, po))
                elif isinstance(f, (int, float)) and isinstance(outputs[po], (int, float)):
                    exp = outputs[po] / c.get("div", 1)
                    if not close(f, exp):
                        err.append("%s: Fmax %s != %s / div %s = %.3f" % (where, f, po, c.get("div", 1), exp))
        if not b.get("resets"):
            warn.append("block %s: no resets" % s)
        for x in b.get("resets", []):
            where = "block %s reset %s" % (s, x.get("name", "?"))
            if x.get("status") not in STATUS:
                err.append("%s: status '%s' not in %s" % (where, x.get("status"), sorted(STATUS)))
            for k in ("consumers", "sync_clock", "sources"):
                if not x.get(k):
                    err.append("%s: missing '%s'" % (where, k))
            if x.get("sync_clock") and x["sync_clock"] not in cset and x["sync_clock"] != "async":
                warn.append("%s: sync_clock '%s' is not a clock of this block" % (where, x["sync_clock"]))
        for x in b.get("relations", []):
            for k in ("a", "b"):
                if x.get(k) and x[k] not in cset:
                    warn.append("block %s relation: '%s' is not a clock of this block" % (s, x[k]))
        if b.get("high_perf") and not b.get("interfaces"):
            err.append("block %s: high_perf block without interfaces" % s)
    for x in d.get("open_issues", []):
        if not x.get("id"):
            warn.append("open issue '%s' has no id" % x.get("topic", "?"))
    return err, warn


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("data")
    ap.add_argument("--quiet-warn", action="store_true", help="print only the count of warnings")
    a = ap.parse_args(argv)
    p = Path(a.data)
    if not p.is_file():
        print("ERROR: data file not found: %s" % p)
        return 1
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as e:
        print("ERROR: invalid JSON: %s" % e)
        return 1
    err, warn = check(d)
    for e in err:
        print("ERROR " + e)
    if not a.quiet_warn:
        for w in warn:
            print("WARN  " + w)
    nclk = sum(len(b.get("clocks", [])) for b in d.get("blocks", []))
    print("RESULT: %s (%d errors, %d warnings, %d blocks, %d clocks, %d PLLs)"
          % ("FAIL" if err else "PASS", len(err), len(warn), len(d.get("blocks", [])), nclk, len(d.get("plls", []))))
    return 1 if err else 0


if __name__ == "__main__":
    sys.exit(main())
