#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_safety_link.py
# Function : unit tests of the link between the HDS and the functional safety analysis (R-087, R-088)
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_safety_link.py   (standard library only; exit 0 when every test passes)."""
import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import vlsit_safety_link as L  # noqa: E402
import vlsit_spec_tool as T  # noqa: E402

HDS = """# X
## 3. Requirements and traceability

| ID | Requirement using shall/should/may | Source | Applies to | Verification method |
|---|---|---|---|---|
| REQ-FUNC-001 | The IP shall work | user | all | simulation |

## 18. Security, safety, and reliability

| Topic | Requirement / rationale | Verification method / expected behavior |
|---|---|---|
| Safety goal / integrity level | %s | fault injection |

## 19. Requirement-to-verification traceability

Text.

## 20. Assumptions, dependencies, and decisions

Text.
"""


class Link(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.hds = self.dir / "X_HDS.md"
        self.hds.write_text(HDS % "ASIL D, assumed", encoding="utf-8")
        (self.dir / "safety").mkdir()
        self.model = self.dir / "safety" / "safety.json"
        shutil.copyfile(str(L.BUNDLE / "reference" / "vlsit_example_safety.json"), str(self.model))

    def generate(self):
        r = subprocess.run([sys.executable, "-B", str(L.BUNDLE / "scripts" / L.MAIN), "all", str(self.model), "--out",
                            str(self.dir / "safety"), "--force"], capture_output=True, text=True, encoding="utf-8")
        self.assertIn(r.returncode, (0, 2), r.stdout + r.stderr)

    def link(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            L.link(self.hds, self.model)
        return out.getvalue()

    def findings(self):
        return L.findings(self.hds.read_text(encoding="utf-8"), self.dir)

    def test_bundle_alone_is_complete(self):
        """Without the safety skill the bundled copy analyses, links and passes the check."""
        with mock.patch.object(L, "installed", return_value=None):
            self.assertEqual(L.analysis()[2], "bundled copy")
            self.assertTrue(L.analysis()[1].is_file())
            self.assertTrue(any("no functional safety analysis" in e for e in self.findings()))
            with self.assertRaises(L.LinkError):
                self.link()
            self.generate()
            rows = [x for x in self.link().splitlines() if x.startswith("| REQ-SAFE-")]
            self.assertTrue(rows)
            self.assertEqual(len([e for e in self.findings() if "has no requirement in section 3" in e]), len(rows))
            text = self.hds.read_text(encoding="utf-8")
            self.hds.write_text(text.replace("| simulation |\n", "| simulation |\n" + "\n".join(rows) + "\n", 1), encoding="utf-8")
            self.assertNotIn("ADD to section 3", self.link())
            self.assertEqual(self.findings(), [])
            text = self.hds.read_text(encoding="utf-8")
            self.assertNotIn("not traced", text)
            self.assertEqual(text.count("### 18.1 Functional safety analysis"), 1)
            self.assertEqual([n for n, _, _, _ in T.split_sections(text)], [3, 18, 19, 20])
            self.assertEqual(T.section_status(L.body(text, 18)), "filled")

    def test_defects(self):
        self.generate()
        self.link()
        good = self.hds.read_text(encoding="utf-8")

        def has(text, want):
            self.assertTrue(any(want in e for e in L.findings(text, self.dir)), (want, L.findings(text, self.dir)))
        has(good.replace("ASIL D, assumed", "ASIL B, assumed"), "asks for ASIL B")
        has(good.replace("ASIL D, assumed", "none"), "does not state the ASIL")
        has(good.replace(L.END, ""), "no end marker")
        has(re.sub(r"(\(selected\).*?)\| PASS", r"\1| FAIL", good), "section 20 has no open item")
        next((self.dir / "safety").glob("*_fmeda.xlsx")).unlink()
        has(good, "linked file not found")
        self.model.write_text(self.model.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        has(good, "changed after the link")
        with self.assertRaises(L.LinkError):
            self.link()

    def test_no_safety_requirement(self):
        self.assertEqual(L.findings(HDS % "**Not required (confirmed by user, 2026-12-24):** no ASIL D use", self.dir), [])
        self.assertEqual(L.findings(HDS % "none", self.dir), [])

    def test_checker_uses_the_link(self):
        self.assertTrue(any("R-087" in e for e in T.findings_for(self.hds.read_text(encoding="utf-8"), self.dir)))

    def test_bundle_equals_the_skill(self):
        if L.installed() is None or L.installed().parent != SKILL.parent:
            self.skipTest("the safety skill is not beside this skill")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(L.sync(True), 0, out.getvalue())


if __name__ == "__main__":
    unittest.main()
