#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_fusa.py
# Function : unit tests of the RTL scan, the metrics by goal, the search for the least hardware, and the evidence checks
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_fusa.py [class]   (standard library only; exit 0 when every test passes).

The classes are independent: run them in parallel to save time."""
import copy
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import vlsit_fusa_method as method  # noqa: E402
import vlsit_fusa_model as m  # noqa: E402
import vlsit_fusa_optimize as opt  # noqa: E402
import vlsit_fusa_rtl as rtl  # noqa: E402
import vlsit_fusa_rtl_parse as rp  # noqa: E402

RTL = {
    "defs.svh": "`define DEPTH 64\n",
    "pkg.sv": "package p; typedef struct packed { logic [7:0] a; logic v; } rec_t; localparam int W = 32; endpackage\n",
    "core.sv": """
// module fake (input a);  a comment must not create a module
module m_core #(parameter int W = 8, localparam int D = $clog2(W)) (
  input logic i_clk, input logic i_rst_n, input logic [W-1:0] i_d, output logic [W-1:0] o_q, output logic o_busy);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t reg_state;
  logic [D-1:0] reg_cnt;
  always_ff @(posedge i_clk or negedge i_rst_n)
    if (!i_rst_n) begin reg_state <= IDLE; reg_cnt <= '0; o_q <= '0; end
    else begin
      case (reg_state)
        IDLE: if (|i_d) reg_state <= RUN;
        RUN: begin reg_cnt <= reg_cnt + 1'b1; if (&reg_cnt) reg_state <= DONE; end
        DONE: reg_state <= IDLE;
      endcase
      o_q <= i_d ^ {W{reg_cnt[0]}};
    end
  assign o_busy = reg_state != IDLE;
endmodule
""",
    "top.sv": """
`include "defs.svh"
module m_top #(parameter bit SAFE = 1, parameter int N = 2) (
  input wire i_clk, input wire i_rst_n, input wire [p::W-1:0] i_data, input wire i_we,
  output logic [p::W-1:0] o_data, output wire o_fault);
  localparam logic [31:0] CFG = {30'd0, (N > 1), SAFE};
  logic [p::W-1:0] mem [0:`DEPTH-1];
  logic [5:0] reg_ptr;
  p::rec_t [N-1:0] reg_rec;
  wire [p::W-1:0] w_q;
  always_ff @(posedge i_clk) if (i_we) mem[reg_ptr] <= w_q;
  always_ff @(posedge i_clk or negedge i_rst_n)
    if (!i_rst_n) reg_ptr <= '0; else reg_ptr <= reg_ptr + 1'b1;
  always_ff @(posedge i_clk) o_data <= mem[reg_ptr];
  for (genvar g = 0; g < N; g++) begin : gen_rec
    always_ff @(posedge i_clk) begin reg_rec[g].a <= i_data[8*g +: 8]; reg_rec[g].v <= i_we; end
  end
  m_core #(.W(p::W)) u_core (.i_clk, .i_rst_n(i_rst_n), .i_d(i_data), .o_q(w_q), .o_busy());
  if (CFG[1:0] == 2'b11) begin : gen_safe
    m_lockstep u_lockstep (.i_clk(i_clk), .i_rst_n(i_rst_n), .i_d(i_data), .i_q(w_q), .o_err(o_fault), .o_err_sticky());
  end else begin : gen_none
    assign o_fault = 1'b0;
  end
`ifdef NEVER
  m_missing u_missing ();
`endif
endmodule
module m_lockstep (input i_clk, input i_rst_n, input [31:0] i_d, input [31:0] i_q, output o_err, output reg o_err_sticky);
  wire [31:0] w_dup_q;
  m_core #(32) u_shadow (i_clk, i_rst_n, i_d, w_dup_q, );
  assign o_err = w_dup_q != i_q;
  always @(posedge i_clk or negedge i_rst_n) if (!i_rst_n) o_err_sticky <= 0; else if (o_err) o_err_sticky <= 1;
endmodule
"""}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        (self.dir / "rtl").mkdir()
        for name, text in RTL.items():
            (self.dir / "rtl" / name).write_text(text, encoding="utf-8")

    def run_script(self, script, *args):
        r = subprocess.run([sys.executable, "-B", str(SKILL / "scripts" / script)] + [str(a) for a in args],
                           capture_output=True, text=True, encoding="utf-8")
        return r.returncode, r.stdout + r.stderr

    def scan(self, *args):
        code, out = self.run_script("vlsit_fusa_rtl.py", "scan", self.dir / "rtl", "--top", "m_top", "--merge-below", 50,
                                    "--out", self.dir / "work", "--force", *args)
        self.assertEqual(code, 0, out)
        return (json.loads((self.dir / "work" / ("m_top_" + n)).read_text(encoding="utf-8"))
                for n in ("rtl_inventory.json", "safety_draft.json"))


class Scan(Base):
    def test_state_and_memory(self):
        inv, _ = self.scan()
        i = {x["path"]: x for x in inv["instances"]}
        self.assertEqual(inv["issues"], [])
        self.assertEqual(sorted(i), ["m_top", "m_top.gen_safe.u_lockstep", "m_top.gen_safe.u_lockstep.u_shadow", "m_top.u_core"])
        self.assertEqual((i["m_top"]["mem_bits"], i["m_top"]["flops"]), (2048, 6 + 32 + 2 * 9))
        self.assertEqual(i["m_top.u_core"]["flops"], 2 + 5 + 32)
        self.assertEqual(i["m_top.gen_safe.u_lockstep"]["flops"], 1)
        self.assertEqual(i["m_top.gen_safe.u_lockstep.u_shadow"]["clocks"], ["m_top.i_clk"])

    def test_findings(self):
        inv, _ = self.scan()
        got = {f["kind"] for f in inv["findings"]}
        self.assertEqual(got, {"memory without code", "state machine without default", "alarm not connected", "redundant pair",
                               "no error injection"})
        self.assertIn("lockstep or duplicate", {c["kind"] for c in inv["candidates"]})

    def test_parameters_select_the_design(self):
        inv, _ = self.scan("--param", "SAFE=0")
        self.assertEqual(len(inv["instances"]), 2)
        self.assertEqual(inv["unused_modules"], ["m_lockstep"])
        code, out = self.run_script("vlsit_fusa_rtl.py", "scan", self.dir / "rtl", "--top", "m_top", "--param", "SAVE=0",
                                    "--out", self.dir / "x")
        self.assertEqual(code, 1)
        self.assertIn("no parameter SAVE", out)

    def test_unresolved_is_reported(self):
        inv, _ = self.scan("--define", "NEVER")
        self.assertTrue(any(f["kind"] == "module not found" for f in inv["findings"]))
        self.assertEqual(inv["conditional_macros"], {"NEVER": True})

    def test_measured_sizes(self):
        (self.dir / "s.csv").write_text("instance,gates,flops,mem_bits\nm_top.u_core,777,39,0\n", encoding="utf-8")
        _, draft = self.scan("--sizes", self.dir / "s.csv")
        b = next(b for b in draft["blocks"] if b.get("rtl") == ["m_top.u_core/**"])
        self.assertEqual((b["gates"], b["size_confidence"]), (777, "measured"))

    def test_existing_output_is_kept(self):
        self.scan()
        code, out = self.run_script("vlsit_fusa_rtl.py", "scan", self.dir / "rtl", "--top", "m_top", "--out", self.dir / "work")
        self.assertEqual(code, 1)
        self.assertIn("--force", out)

    def test_gate_estimate_ignores_macros_and_constant_slices(self):
        (self.dir / "ram.sv").write_text("""
module m_ram (input i_clk, input [9:0] i_a, input [31:0] i_d, input [31:0] i_m, input [1023:0] i_bus, output [31:0] o_q);
  localparam int SLOT = 5;
  logic [31:0] mem [0:1023];
  always_ff @(posedge i_clk) mem[i_a] <= (mem[i_a] & i_m) | (i_d & ~i_m);
  assign o_q = i_bus[SLOT * 32 +: 32];
endmodule
""", encoding="utf-8")
        code, out = self.run_script("vlsit_fusa_rtl.py", "scan", self.dir / "ram.sv", "--out", self.dir / "ram")
        self.assertEqual(code, 0, out)
        inv = json.loads((self.dir / "ram" / "m_ram_rtl_inventory.json").read_text(encoding="utf-8"))
        self.assertEqual((inv["totals"]["mem_bits"], inv["totals"]["flops"]), (32768, 0))
        self.assertLess(inv["totals"]["gates"], 200)

    def test_cone_shares(self):
        (self.dir / "cone.sv").write_text("""
module m_cone (input i_clk, input i_rst_n, input [7:0] i_d, input i_en, output reg [7:0] o_data, output reg o_valid);
  reg [7:0] r_dead;
  always @(posedge i_clk) o_data <= i_d;
  always @(posedge i_clk or negedge i_rst_n) if (!i_rst_n) o_valid <= 1'b0; else o_valid <= i_en;
  always @(posedge i_clk) r_dead <= i_d;
endmodule
""", encoding="utf-8")
        code, out = self.run_script("vlsit_fusa_rtl.py", "scan", self.dir / "cone.sv", "--out", self.dir / "cone")
        self.assertEqual(code, 0, out)
        d = json.loads((self.dir / "cone" / "m_cone_safety_draft.json").read_text(encoding="utf-8"))
        got = [(r["mode_class"], r["share"]) for r in d["fmeda"] if r["type"] == "transient"]
        self.assertEqual([k for k, _ in got], ["value", "omission", "commission", "timing", "value"])
        for (_, have), want in zip(got, (8 / 17, 1 / 51, 1 / 51, 1 / 51, 8 / 17)):
            self.assertAlmostEqual(have, want, delta=0.0003)
        self.assertAlmostEqual(sum(x for _, x in got), 1.0)
        self.assertEqual({r["share_basis"] for r in d["fmeda"]}, {"cone"})

    def test_memory_rows_of_the_draft(self):
        _, draft = self.scan()
        mem = next(b["id"] for b in draft["blocks"] if b.get("mem_bits"))
        self.assertEqual([r["mode_class"] for r in draft["fmeda"] if r["block"] == mem],
                         ["cell", "address", "control", "output", "cell", "cell_multi"])

    def test_expressions(self):
        def ev(text):
            return rp.Expr(rp.TOKEN.findall(text), {"A": 5, "L": [3, 9]}.__getitem__).value()
        for text, want in (("8'hF0 >> 4", 15), ("A > 4 ? 32'd7 : 1", 7), ("$clog2(A * 13)", 7), ("{2'b10, {2{1'b1}}}", 11),
                           ("L[1] + 1", 10), ("(A == 5) && !0", 1), ("16'(A) - 1", 4), ("|8'd4", 1), ("2 ** A - 1", 31)):
            self.assertEqual(ev(text), want, text)


class RtlModel(Base):
    """A complete small model of the RTL above."""

    def model(self):
        inv, d = self.scan()
        ids = {b["rtl"][0]: b["id"] for b in d["blocks"] if b.get("rtl")}
        core, shadow = ids["m_top.u_core/**"], next(v for k, v in ids.items() if "lockstep" in k)
        top = ids["m_top"]
        for b in d["blocks"]:
            b["function"] = "test"
            b.pop("modes_excluded", None)
        d["blocks"].append({"id": "ECC", "name": "u_ecc", "function": "planned ECC", "parent": next(
            b["parent"] for b in d["blocks"] if b["id"] == top), "gates": 400, "flops": 0, "mem_bits": 448, "sm": "SM-02",
            "planned": True, "size_basis": "estimate", "size_confidence": "assumed"})
        for b in d["blocks"]:
            if b["id"] == shadow:
                b["sm"] = "SM-01"
        rows = []
        for b in m.leaves(d):
            for t in ("permanent", "transient"):
                rows.append({"id": "F%02d" % len(rows), "block": b["id"], "type": t, "mode": "wrong value", "local_effect": "x",
                             "goal_effect": "x", "goals": ["SG-01"], "share": 1, "f_safe": 0,
                             "violation": "multiple" if b.get("sm") else "single", "sm_rf": [{"sm": "SM-01"}] if b["id"] == core
                             else [{"sm": "SM-02"}] if b["id"] == top else [], "sm_latent": [{"sm": "SM-01"}, {"sm": "SM-02"}]})

        def sm(i, name, state, ev):
            return {"id": i, "name": name, "type": "t", "principle": "p", "alarm": "a", "dc_rf": 0.99, "dc_latent": 0.9,
                    "fdti_ms": 0.1, "frti_ms": 0.1, "dc_basis": "b", "confidence": "assumed", "effects": "e",
                    "rtl_status": state, "rtl_evidence": ev, "injection": {
                        "status": "absent"} if state != "absent" else {
                        "status": "planned", "scope": "detector", "control": "ERR_INJ.ecc", "stimulus": "flip", "expected": "a",
                        "restore": "self-clearing", "guard": "key", "hardware": "u_ecc"}}
        ex = json.loads((SKILL / "reference" / "vlsit_example_safety.json").read_text(encoding="utf-8"))
        d["meta"].pop("schema")                          # these tests use the older schema, where evidence gaps are warnings
        d["meta"].update(date="2026-12-24", asil="B", source_spec="none", selected_config="CFG-2")
        d.update(budget=ex["budget"], fit_basis=ex["fit_basis"], assumptions=[], fmeda=rows, routes=[], fault_reaction={
            "collector": "u_lockstep", "reaction": "flag", "output": "o_fault"},
            malfunctions=[{"id": "MF-01", "text": "wrong data"}],
            safety_goals=[{"id": "SG-01", "text": "no wrong data", "status": "assumed", "safe_state": "s", "ftti_ms": 10,
                           "malfunctions": ["MF-01"]}],
            requirements=[{"id": "FSR-01", "level": "FSR", "text": "f", "parents": ["SG-01"]},
                          {"id": "TSR-01", "level": "TSR", "text": "t", "parents": ["FSR-01"]},
                          {"id": "HSR-01", "level": "HSR", "text": "h", "parents": ["TSR-01"], "mechanisms": ["SM-01", "SM-02"],
                           "injection_for": ["SM-02"], "verification": "fault injection"}],
            mechanisms=[sm("SM-01", "Lockstep", "implemented", ["top.sv:30"]), sm("SM-02", "ECC", "absent", [])],
            configs=[{"id": "CFG-0", "name": "none", "mechanisms": []},
                     {"id": "CFG-1", "name": "as built", "mechanisms": ["SM-01"], "as_built": True},
                     {"id": "CFG-2", "name": "with ECC", "mechanisms": ["SM-01", "SM-02"]}],
            dfa=[{"id": "DFI-01", "initiator": "clock", "elements": "u_core, u_shadow", "coupling": "one clock", "measure": "-"}],
            recommendations=[{"id": "REC-01", "priority": "must", "finding": "mem has no code", "change": "add ECC",
                              "mechanisms": ["SM-02"], "blocks": [top], "alternative": "parity", "verification": "inject",
                              "injection_for": ["SM-01"]}],
            rtl_candidates={c["id"]: "SM-01" for c in inv["candidates"]},
            rtl_findings={f["id"]: "REC-01" for f in inv["findings"]})
        return inv, d

    def test_complete_model(self):
        inv, d = self.model()
        self.assertEqual(m.check(d)[0], [])
        self.assertEqual(rtl.verify(d, inv)[0], [])
        p = self.dir / "safety.json"
        p.write_text(json.dumps(d), encoding="utf-8")
        code, out = self.run_script("vlsit_functional_safety_analysis.py", "all", p, "--out", self.dir / "out")
        self.assertIn(code, (0, 2), out)
        text = (self.dir / "out" / "m_top_safety_spec.md").read_text(encoding="utf-8")
        for want in ("## 12. Improvement recommendations", "REC-01", "Mechanisms found in the RTL", "top.sv:30"):
            self.assertIn(want, text)
        code, out = self.run_script("vlsit_functional_safety_analysis.py", "suggest", p)
        self.assertEqual(code, 0, out)
        self.assertIn("Start: CFG-1", out)
        self.assertIn("| 1 | SM-02 |", out)

    def test_defects_are_found(self):
        inv, good = self.model()

        def broken(change, want, checker):
            d = copy.deepcopy(good)
            change(d)
            self.assertTrue(any(want in e for e in checker(d)), (want, checker(d)))

        def ver(d):
            return rtl.verify(d, inv)[0]

        def chk(d):
            return m.check(d)[0]
        leaf = next(k for k, b in enumerate(good["blocks"]) if b.get("rtl") == ["m_top.u_core/**"])
        broken(lambda d: d["blocks"][leaf].update(rtl=["m_top"]), "is counted in", ver)
        broken(lambda d: d["blocks"][leaf].update(rtl=["m_top"]), "RTL not covered by a block: m_top.u_core", ver)
        broken(lambda d: d["blocks"][leaf].update(flops=500), "500 flops in the model", ver)
        broken(lambda d: d["blocks"][leaf].pop("rtl"), "has no rtl", ver)
        broken(lambda d: d["mechanisms"][0].update(rtl_evidence=[]), "without rtl_evidence", ver)
        broken(lambda d: d["mechanisms"][0].update(rtl_evidence=["top.sv:9999"]), "evidence is not file:line", ver)
        broken(lambda d: d["rtl_findings"].update({"RF-001": ""}), "RF-001 is not answered", ver)
        broken(lambda d: d["rtl_findings"].update({"RF-001": "REC-99"}), "unknown REC-99", ver)
        broken(lambda d: d["configs"][1].pop("as_built"), "exactly one configuration", chk)
        broken(lambda d: d["configs"][1].update(mechanisms=["SM-01", "SM-02"]), "SM-02 is absent", chk)
        broken(lambda d: d.update(recommendations=[]), "no recommendation names it", chk)
        broken(lambda d: d["fmeda"][0].update(share=None), "share is not filled in", chk)
        (self.dir / "rtl" / "core.sv").write_text(RTL["core.sv"] + "\n", encoding="utf-8")
        self.assertTrue(any("RTL changed after the scan" in e for e in ver(good)))

    def test_error_injection_is_required(self):
        _, good = self.model()

        def broken(change, want):
            d = copy.deepcopy(good)
            change(d)
            self.assertTrue(any(want in e for e in m.check(d)[0]), (want, m.check(d)))

        def inj(d, k, **kw):
            d["mechanisms"][k]["injection"].update(kw)
        full = dict(good["mechanisms"][1]["injection"])
        broken(lambda d: d["mechanisms"][0].pop("injection"), "SM-01.injection.status must be one of")
        broken(lambda d: inj(d, 0, status="not_applicable"), "not applicable without a reason")
        broken(lambda d: d["recommendations"][0].pop("injection_for"), "SM-01 has absent error injection but no recommendation")
        broken(lambda d: d["requirements"][-1].pop("injection_for"), "SM-02 has an error injection that no HSR requires")
        broken(lambda d: inj(d, 1, guard=""), "SM-02.injection.guard is empty")
        broken(lambda d: inj(d, 1, scope="alarm"), "only forces the alarm")
        broken(lambda d: inj(d, 0, **full), "not planned")
        broken(lambda d: inj(d, 0, **dict(full, status="implemented")), "without evidence")
        broken(lambda d: d["requirements"][-1].update(injection_for=["SM-02", "SM-99"]), "unknown mechanism SM-99")

    def test_monitor_at_integration(self):
        inv, d = self.model()
        mon = dict(d["mechanisms"][1], id="SM-03", name="Clock monitor", alarm="soc")
        mon.pop("injection")
        d["mechanisms"].append(mon)
        self.assertTrue(any("SM-03 is a clock or reset monitor" in e for e in m.check(d)[0]), m.check(d))
        mon.update(location="integration", aou="AOU-01")
        self.assertTrue(any("must name its Assumption of Use" in e for e in m.check(d)[0]))
        d["assumptions"].append({"id": "AOU-01", "text": "the SoC monitors the clock"})
        self.assertTrue(any("rtl_status is external" in e for e in m.check(d)[0]))
        mon["rtl_status"] = "external"
        d["configs"][1]["mechanisms"].append("SM-03")
        self.assertEqual(m.check(d)[0], [])                    # allowed in the as-built configuration
        self.assertEqual(rtl.verify(d, inv)[0], [])
        d["blocks"][-1]["sm"] = "SM-03"
        self.assertTrue(any("a block of the element implements it" in e for e in m.check(d)[0]))

    def test_draft_is_refused(self):
        _, d = self.scan()
        d.update({k: {} if k in ("budget", "fit_basis", "fault_reaction") else [] for k in m.REQUIRED if k not in d})
        self.assertTrue(m.check(d)[0])


class Example(Base):
    def test_suggest_and_compare(self):
        ex = m.load(SKILL / "reference" / "vlsit_example_safety.json")
        start, alone, path = m.suggest(ex, ex["configs"][0])
        self.assertFalse(start["pass"])
        self.assertTrue(path[-1][1]["pass"])
        self.assertEqual(len(alone), len(ex["mechanisms"]))
        new = copy.deepcopy(ex)
        new["mechanisms"][0]["dc_rf"] = 0.9
        new["dfa"].pop()
        self.assertEqual([c[2] for c in m.compare(ex, new)], ["changed: dc_rf", "removed"])
        self.assertEqual({s for s, _ in path}, set(opt.search(ex)["set"]))

    def test_injection_and_integration_in_the_outputs(self):
        ex = m.load(SKILL / "reference" / "vlsit_example_safety.json")
        err, warn = m.check(ex)
        self.assertEqual(err, [])
        self.assertTrue(any("CFG-3 passes only with SM-09" in w for w in warn), warn)
        cfg = m.selected(ex)
        self.assertTrue(m.compute_config(ex, cfg)["pass"])
        self.assertFalse(m.compute_config(ex, m.element_only(ex, cfg))["pass"])
        code, out = self.run_script("vlsit_functional_safety_analysis.py", "all", SKILL / "reference" / "vlsit_example_safety.json",
                                    "--out", self.dir / "out")
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE: Mechanisms under `At integration`", out)
        text = (self.dir / "out" / "demo_sramc_safety_spec.md").read_text(encoding="utf-8")
        for want in ("### Error injection for software tests in silicon", "Software test sequence", "ERR_INJ.lockstep",
                     "| Credited mechanisms at integration | SM-09 |", "Clock and reset monitor (at integration, AOU-02)"):
            self.assertIn(want, text)
        with zipfile.ZipFile(self.dir / "out" / "demo_sramc_fmeda.xlsx") as z:
            self.assertIn("Error_Injection", z.read("xl/workbook.xml").decode("utf-8"))


class Goals(unittest.TestCase):
    """Metrics of each goal on a model that is small enough to check by hand."""

    def model(self):
        def sm(i, **kw):
            return dict({"id": i, "name": i, "type": "t", "dc_rf": 0.99, "dc_latent": 0.9, "fdti_ms": 1, "frti_ms": 1}, **kw)

        def row(i, block, goal, share, sms, typ="permanent", **kw):
            return dict({"id": i, "block": block, "type": typ, "goals": [goal], "share": share, "f_safe": 0, "violation": "single",
                         "sm_rf": [{"sm": s} for s in sms], "sm_latent": [{"sm": s} for s in sms or ["S1"]]}, **kw)
        return {"meta": {"asil": "B"}, "budget": {"pmhf_share": 1, "lifetime_h": 1, "area_overhead_limit": 1},
                "fit_basis": {k: {"value": 1e6 if "flop" in k else 1.0} for k in m.FIT_KEYS},
                "safety_goals": [{"id": "G1", "ftti_ms": 10}, {"id": "G2", "ftti_ms": 10}],
                "blocks": [{"id": "BIG", "name": "big", "parent": None, "gates": 9e6}, {"id": "TINY", "name": "tiny", "parent": None, "gates": 1e6},
                           {"id": "H1", "name": "h1", "parent": None, "gates": 1e5, "sm": "S1"}],
                "mechanisms": [sm("S1"), sm("S2", cost={"gates": 5e4}), sm("S3", cost={"gates": 1e6})],
                "fmeda": [row("R1", "BIG", "G1", 1, ["S1"]), row("R2", "TINY", "G2", 0.5, ["S2", "S3"]),
                          row("R3", "TINY", "G2", 0.5, ["S2"]),
                          row("R4", "H1", "G1", 1, [], violation="multiple")],
                "configs": [{"id": "C1", "name": "c", "mechanisms": ["S1"]}], "dfa": []}

    def test_weak_goal_is_not_hidden(self):
        d = self.model()
        r = m.compute_config(d, d["configs"][0])
        self.assertGreater(r["pooled"]["spfm_p"], 0.89)
        self.assertEqual(r["goals"]["G2"]["spfm_p"], 0.0)
        self.assertEqual((r["pass"], r["weakest_goal"]), (False, "G2"))
        self.assertAlmostEqual(r["goals"]["G1"]["spfm_p"], 1 - 0.09 / 9.1)

    def test_goal_asil_and_view(self):
        d = self.model()
        d["safety_goals"][1]["asil"] = "A"                 # no quantitative target
        self.assertEqual(m.compute_config(d, d["configs"][0])["weakest_goal"], "G1")
        self.assertTrue(m.compute_config(d, d["configs"][0])["gates"]["SPFM permanent"])
        d = self.model()
        d["fmeda"][1]["goal_view"] = {"G2": {"f_safe": 1.0, "f_safe_basis": "x"}}
        self.assertAlmostEqual(m.compute_config(d, d["configs"][0])["goals"]["G2"]["spfm_p"], 0.5)

    def test_safe_faults_of_the_element_count(self):
        d = self.model()
        d["fmeda"][1]["goals"] = ["G1"]                    # TINY now serves both goals
        x = m.compute_config(d, d["configs"][0])["goals"]["G2"]
        self.assertAlmostEqual(x["spfm_p"], 0.5)
        self.assertAlmostEqual(x["focus"], 0.0)

    def test_self_test_has_no_transient_credit(self):
        s = {"id": "S", "dc_rf": 0.9, "dc_latent": 0.9}
        self.assertEqual(m.entry_dc(s, {}, "rf", "transient"), 0.9)
        for runs in ("startup", "on_demand", "periodic"):
            self.assertEqual(m.entry_dc(dict(s, runs=runs), {}, "rf", "transient"), 0.0)
            self.assertEqual(m.entry_dc(dict(s, runs=runs), {}, "latent", "permanent"), 0.9)
        self.assertEqual(m.entry_dc(dict(s, dc_rf_transient=0.5), {}, "rf", "transient"), 0.5)

    def test_search_is_minimal(self):
        d = self.model()
        got = opt.search(d)
        self.assertEqual((got["set"], got["proven"]), (["S1", "S2"], True))
        ex = m.load(SKILL / "reference" / "vlsit_example_safety.json")
        for asil in ("B", "C", "D"):
            p, got = opt.Problem(ex, (), asil), opt.search(ex, asil=asil)
            ids = list(p.sms)
            sets = [set(c) for n in range(len(ids) + 1) for c in itertools.combinations(ids, n)]
            best = min(p.key(c) for c in sets if p.must <= c and p.ok(c))
            self.assertEqual((p.key(set(got["set"])), got["proven"]), (best, True), asil)

    def test_search_obeys_relations(self):
        d = self.model()
        d["mechanisms"][1]["requires"] = ["S3"]
        self.assertEqual(set(opt.search(d)["set"]), {"S1", "S2", "S3"})
        d["mechanisms"][1]["excludes"] = ["S1"]
        self.assertIsNone(opt.search(d)["set"])
        d = self.model()
        d["dfa"] = [{"id": "D1", "applies_to": ["S1"], "mechanisms": ["S3"]}]
        self.assertIn("S3", opt.search(d)["set"])
        d = self.model()
        d["blocks"][2]["sm"], d["fault_reaction"] = "S3", {"collector": "h1"}
        self.assertIn("S3", opt.search(d)["set"])          # the alarm collector is never removed
        d["blocks"][2]["name"], d["fault_reaction"] = "Alarm block", {"collector": "alarm block (new) in the IP"}
        self.assertIn("S3", opt.search(d)["set"])          # also when prose names it

    def test_margins(self):
        d = self.model()
        k = dict(opt.margins(d, {"id": "C", "name": "", "mechanisms": ["S1", "S2"]}))
        self.assertAlmostEqual(k["S2"], 1 - 0.9 / 0.99, delta=0.001)


class Evidence(Base):
    def test_every_activity_is_in_the_guide(self):
        text = (SKILL / "reference" / "vlsit_asic_implementation_guide.md").read_text(encoding="utf-8")
        self.assertEqual([k for k in method.SYSTEMATIC if "`%s`" % k not in text], [])

    def example(self):
        return m.load(SKILL / "reference" / "vlsit_example_safety.json")

    def test_gaps_are_errors_or_warnings(self):
        def broken(change, want):
            d = self.example()
            change(d)
            err = m.check(d)[0]
            self.assertTrue(any(want in e for e in err), (want, err))

        def sm(d, i):
            return m.index(d, "mechanisms")[i]
        broken(lambda d: sm(d, "SM-01").pop("dc_method"), "SM-01.dc_method must be")
        broken(lambda d: sm(d, "SM-04").update(dc_rf=0.995, argument="x"), "needs another method")
        broken(lambda d: sm(d, "SM-04").pop("runs"), "SM-04.runs is missing")
        broken(lambda d: sm(d, "SM-01").pop("corrected_report"), "corrects errors silently")
        broken(lambda d: sm(d, "SM-01").pop("covers_address"), "for an address fault")
        broken(lambda d: sm(d, "SM-07").update(test_interval_h=100), "longer than the multiple-point")
        broken(lambda d: sm(d, "SM-04").update(dc_method="fault_injection"), "no campaign with a result")
        broken(lambda d: d["configs"][3]["mechanisms"].remove("SM-09"), "SM-04 needs SM-09")
        broken(lambda d: d["configs"][3]["mechanisms"].append("SM-02"), "no gate needs SM-02")
        broken(lambda d: d["fault_reaction"].update(collector="somewhere"), "names no block")
        broken(lambda d: d["base_rate"].pop("technology"), "base_rate needs technology")
        broken(lambda d: d["base_rate"].pop("set_reason"), "combinational logic")
        broken(lambda d: d["dfa"].pop(), "does not examine: latch_up")
        broken(lambda d: d["dfa"][0].pop("recheck"), "recheck must say")
        broken(lambda d: d["fault_injection"][0].update(sample=100), "664 are needed")
        broken(lambda d: d["fault_injection"][2].update(level="rtl"), "stuck-at faults in RTL")
        broken(lambda d: d["systematic"].pop(), "systematic does not list: tools")
        broken(lambda d: d["systematic"].remove(next(x for x in d["systematic"] if x["activity"] == "netlist")), "does not list: netlist")
        broken(lambda d: sm(d, "SM-04").pop("preserved"), "SM-04: preserved must say")
        broken(lambda d: d["ffi"].pop(), "ffi does not examine: information")
        broken(lambda d: d["assumptions"][0].pop("check"), "without check")
        broken(lambda d: d["fmeda"][0].pop("share_basis"), "share_basis must be")
        broken(lambda d: d["blocks"][2].pop("modes_excluded"), "no permanent row for commission, timing")
        perm = next(k for k, r in enumerate(self.example()["fmeda"]) if r["type"] == "permanent" and r["f_safe"] > 0)
        broken(lambda d: d["fmeda"][perm].update(f_safe_method="usage_time"), "does not become safe")
        old = self.example()
        old["meta"].pop("schema")
        old["dfa"].pop()
        self.assertEqual(m.check(old)[0], [])
        self.assertTrue(any(w.startswith("older schema: dfa does not examine") for w in m.check(old)[1]))

    def test_campaign_result_limits_the_claim(self):
        d = self.example()
        fi, sm = d["fault_injection"][2], m.index(d, "mechanisms")["SM-04"]
        sm["dc_method"] = "fault_injection"
        fi["result"] = {"detected": 640, "undetected": 0, "safe": 7}
        self.assertTrue(any("lower bound of its campaign" in e for e in m.check(d)[0]))
        fi.update(sample=900, result={"detected": 880, "undetected": 0, "safe": 20})
        self.assertEqual(m.check(d)[0], [])
        fi["result"]["safe"] = 10
        self.assertTrue(any("do not add up" in e for e in m.check(d)[0]))

    def test_formulas(self):
        self.assertEqual(method.sample_size(10 ** 9, 0.95, 0.01), 9604)
        self.assertAlmostEqual(method.z_value(0.99), 2.5758, places=3)
        flat = {"areas": [{"fit_per_transistor": 1e-3, "transistors": 1000}], "years_since_1998": 0, "process_fit": 1.0,
                "arrhenius_k": 3480, "phases": [{"tj_c": 55, "hours": 100}], "off_hours": 100}
        self.assertAlmostEqual(method.die_rate(flat), 1.0)   # 2 FIT, at the reference temperature, half of the time
        hot = dict(flat, phases=[{"tj_c": 100, "hours": 100}])
        self.assertGreater(method.die_rate(hot), 3.0)

    def test_outputs(self):
        code, out = self.run_script("vlsit_functional_safety_analysis.py", "all", SKILL / "reference" / "vlsit_example_safety.json",
                                    "--out", self.dir / "out")
        self.assertEqual(code, 0, out)
        self.assertIn("Safety goals of CFG-3", out)
        text = (self.dir / "out" / "demo_sramc_safety_manual.md").read_text(encoding="utf-8")
        self.assertNotIn("NOT STATED", text)
        for want in ("What the integrator must do", "Clock and reset monitor", "Failure modes at the boundary", "Responsibilities"):
            self.assertIn(want, text)
        spec = (self.dir / "out" / "demo_sramc_safety_spec.md").read_text(encoding="utf-8")
        for want in ("### Result of each safety goal", "### Sensitivity of the verdict", "### Least hardware for ASIL D", "proven minimum",
                     "## 13. Systematic faults", "### Redundancy in the netlist"):
            self.assertIn(want, spec)
        with zipfile.ZipFile(self.dir / "out" / "demo_sramc_fmeda.xlsx") as z:
            book = z.read("xl/workbook.xml").decode("utf-8")
        for want in ("Goals", "Sensitivity", "Cost", "DFA", "Systematic"):
            self.assertIn('name="%s"' % want, book)


if __name__ == "__main__":
    unittest.main()
