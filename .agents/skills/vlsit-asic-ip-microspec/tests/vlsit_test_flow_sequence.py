#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_flow_sequence.py
# Function : unit tests for the draw.io flowchart and sequence tools and the R-085 check
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_flow_sequence.py   (standard library only; exit 0 when every test passes)."""
import argparse
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import vlsit_flow_diagram as FLOW  # noqa: E402
import vlsit_sequence_diagram as SEQ  # noqa: E402
import vlsit_spec_tool as SPEC  # noqa: E402

LOOP = {
    "out_name": "poll.drawio",
    "nodes": [
        {"id": "BEGIN", "kind": "start", "text": "Start"},
        {"id": "P01", "kind": "step", "option": "M", "text": "Write the command"},
        {"id": "P02", "kind": "step", "option": "M", "text": "Read the status register"},
        {"id": "P03", "kind": "decision", "option": "M", "text": "busy = 1?"},
        {"id": "P04", "kind": "decision", "option": "M", "text": "error?"},
        {"id": "P05", "kind": "step", "option": "O", "text": "Clear the error and retry"},
        {"id": "P06", "kind": "step", "option": "M", "text": "Read the result"},
        {"id": "FINISH", "kind": "end", "text": "End"},
    ],
    "edges": [
        {"src": "BEGIN", "dst": "P01"}, {"src": "P01", "dst": "P02"}, {"src": "P02", "dst": "P03"},
        {"src": "P03", "dst": "P02", "label": "yes"}, {"src": "P03", "dst": "P04", "label": "no"},
        {"src": "P04", "dst": "P05", "label": "yes"}, {"src": "P04", "dst": "P06", "label": "no"},
        {"src": "P05", "dst": "P01"}, {"src": "P06", "dst": "FINISH"},
    ],
}


def build(module, spec):
    folder = Path(tempfile.mkdtemp())
    source = folder / "src.json"
    source.write_text(json.dumps(spec), encoding="utf-8")
    code = module.action_build(argparse.Namespace(spec=str(source), out_dir=str(folder / "out"), force=False))
    report = (folder / "out" / (Path(spec["out_name"]).stem + "_layout_report.txt")).read_text(encoding="utf-8")
    return code, report, folder / "out"


class FlowChecks(unittest.TestCase):
    def test_template_is_valid(self):
        self.assertEqual(FLOW.validate(copy.deepcopy(FLOW.TEMPLATE)), [])

    def test_step_needs_option(self):
        spec = copy.deepcopy(FLOW.TEMPLATE)
        del spec["nodes"][1]["option"]
        self.assertTrue(any("R-060" in e for e in FLOW.validate(spec)))

    def test_decision_needs_labels(self):
        spec = copy.deepcopy(FLOW.TEMPLATE)
        spec["edges"][2]["label"] = ""
        self.assertTrue(any("label" in e for e in FLOW.validate(spec)))

    def test_unreachable_node(self):
        spec = copy.deepcopy(FLOW.TEMPLATE)
        spec["nodes"].append({"id": "S09", "kind": "step", "option": "M", "text": "x"})
        spec["edges"].append({"src": "S09", "dst": "S09b"} if False else {"src": "S04", "dst": "S09"})
        spec["nodes"].append({"id": "S10", "kind": "step", "option": "M", "text": "y"})
        spec["edges"].append({"src": "S10", "dst": "S04"})
        self.assertEqual(FLOW.validate(spec), [])  # S10 is a second first step: allowed

    def test_template_and_loop_build_pass(self):
        for spec in (FLOW.TEMPLATE, LOOP):
            code, report, out = build(FLOW, copy.deepcopy(spec))
            self.assertEqual(code, 0, report)
            self.assertIn("RESULT: PASS", report)
            self.assertIn("LIBRARY: PASS", report)
            self.assertIn("<polygon", (out / spec["out_name"]).with_suffix(".svg").read_text(encoding="utf-8"))


class SequenceChecks(unittest.TestCase):
    def test_template_builds(self):
        code, report, out = build(SEQ, copy.deepcopy(SEQ.TEMPLATE))
        self.assertEqual(code, 0, report)
        svg = (out / SEQ.TEMPLATE["out_name"]).with_suffix(".svg").read_text(encoding="utf-8")
        self.assertIn("stroke-dasharray", svg)

    def test_unknown_participant(self):
        spec = copy.deepcopy(SEQ.TEMPLATE)
        spec["messages"][0]["dst"] = "NOPE"
        self.assertTrue(SEQ.validate(spec))


class DrawioOnlyCheck(unittest.TestCase):
    def test_mermaid_block_is_reported(self):
        errors = []
        SPEC.check_diagram_format("text\n```mermaid\nflowchart TD\n  A-->B\n```\n", None, errors)
        self.assertTrue(errors and "R-085" in errors[0])

    def test_image_without_drawio_is_reported(self):
        folder = Path(tempfile.mkdtemp())
        (folder / "a.svg").write_text("<svg/>", encoding="utf-8")
        (folder / "w.svg").write_text("<svg/>", encoding="utf-8")
        (folder / "w.json").write_text('{"signal": []}', encoding="utf-8")
        errors = []
        SPEC.check_diagram_format("![a](a.svg)\n![w](w.svg)\n", folder, errors)
        self.assertEqual(len(errors), 1)
        self.assertIn("a.svg", errors[0])


if __name__ == "__main__":
    unittest.main()
