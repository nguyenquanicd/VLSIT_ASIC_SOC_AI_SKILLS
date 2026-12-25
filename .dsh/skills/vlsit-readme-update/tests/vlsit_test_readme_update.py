#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_test_readme_update.py
# Function : unit tests of vlsit_readme_update.py
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Run: python vlsit_test_readme_update.py   (standard library only; exit 0 when every test passes)."""
import contextlib
import io
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import vlsit_readme_update as R  # noqa: E402

TOP = """module m_x #(
  // Parameter Description: data width.
  // Parameter values: 8, 16; default is 8.
  // Parameter unit: bit
  parameter logic [31:0] PARA_W = 32'd8,
  parameter logic [31:0] PARA_DEPTH = 32'h10, // FIFO depth
  localparam logic [31:0] LPARA_A = PARA_W * 2
) (input wire i_clk);
  m_sub u_sub (.i_clk (i_clk));
endmodule
"""


class Readme(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "ip"
        self.put("rtl/m_x.sv", TOP)
        self.put("rtl/m_sub.sv", "module m_sub (input wire i_clk);\nendmodule\n")
        self.put("verification/tb_x.sv", "module tb_x;\n  m_x u_x ();\nendmodule\n")
        self.put("verification/coverage_report.md", "95 %\n")
        self.put("spec/block_diagram.svg", "<svg/>")
        self.put("spec/HDS.md", "# HDS\n")

    def put(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def run_tool(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = R.main([str(a) for a in args])
        return code, out.getvalue()

    def draft(self, kind="ip"):
        """A draft with every placeholder filled."""
        out = Path(self.tmp.name) / "draft.md"
        self.assertEqual(self.run_tool("new", "--type", kind, "--name", "X", "--root", self.root, "--out", out, "--force")[0], 0)
        text = out.read_text(encoding="utf-8")
        text = text.replace("{{path of the block diagram}}", "spec/block_diagram.svg").replace("{{path of the logo}}", "docs/logo.png")
        text = text.replace("{{link to the regression report}}", "[report](verification/coverage_report.md)")
        text = text.replace("{{result}}", "95 %").replace("{{link to the coverage report, date}}", "[report](verification/coverage_report.md)")
        return re.sub(r"\{\{.*?\}\}", "text", text)

    def errors(self, text, kind="ip", **kw):
        return R.check_text(text, kind, self.root, **kw)[0]

    def test_filled_draft_passes(self):
        self.assertEqual(self.errors(self.draft()), [])
        self.assertEqual(self.errors(self.draft("soc"), "soc"), [])
        self.put("docs/logo.png", "x")
        for kind in ("tool", "software"):
            self.assertEqual(self.errors(self.draft(kind), kind), [])

    def test_requested_sections(self):
        def titles(kind):
            return [re.sub(r"^[0-9]+[.] | /.*", "", h[0]) for h in R.headings(R.template(kind), 2)]
        self.assertEqual(titles("ip"), ["Contents", "Overview", "Features", "Parameters", "Block diagram", "Directory structure",
                                        "Verification status", "Documents", "Author and revision"])
        self.assertEqual(titles("tool"), ["Contents", "Overview", "Version and documents", "Features", "Tool structure", "Install",
                                          "Quick start", "Development status", "Examples", "Author"])

    def test_parameters_from_rtl(self):
        name, _, params, _ = R.rtl_top(self.root, R.repo_files(self.root))
        self.assertEqual(name, "m_x")
        self.assertEqual([p[:2] for p in params], [("PARA_W", "32'd8"), ("PARA_DEPTH", "32'h10")])
        self.assertEqual(params[1][2], "FIFO depth")
        self.assertIn("| `PARA_W` | `32'd8` | 8, 16 (bit) | data width. |", self.draft())

    def test_parameter_errors(self):
        text = self.draft()
        self.assertTrue(any("default of PARA_W" in e for e in self.errors(text.replace("`32'd8`", "`16`"))))
        self.assertEqual(self.errors(text.replace("`32'h10`", "16")), [])
        self.assertTrue(any("PARA_W of m_x is not listed" in e for e in self.errors(text.replace("`PARA_W`", "`PARA_V`"))))
        self.assertTrue(any("m_none" in e for e in self.errors(text, top="m_none")))

    def test_section_errors(self):
        text = self.draft()
        self.assertTrue(any("missing: '2. Features" in e for e in self.errors(text.replace("## 2. Features /", "## 2. Function /"))))
        self.assertTrue(any("not in the ip list" in e for e in self.errors(text + "\n## 9. License\nMIT\n")))
        self.assertTrue(any("R-004" in e for e in self.errors(text.replace("(#1-overview--tổng-quan)", "(#overview)"))))
        self.assertTrue(any("subsection missing" in e for e in self.errors(text.replace("### 6.4 ", "### 6.5 "))))
        self.assertTrue(any("R-005" in e for e in self.errors(text + "\n{{later}}\n")))

    def test_links(self):
        text = self.draft()
        self.assertTrue(any("not found" in e for e in self.errors(text + "\n[a](spec/none.md)\n")))
        self.assertTrue(any("not found" in e for e in self.errors(text + "\n[a](Spec/HDS.md)\n")))
        self.assertTrue(any("alternative text" in e for e in self.errors(text + "\n![](spec/block_diagram.svg)\n")))
        self.assertEqual(self.errors(text + "\n[a](spec/HDS.md#x) [b](https://example.com) `[c](none.md)`\n"), [])

    def test_unclosed_brackets_stay_fast(self):
        start = time.time()
        R.links("[ " + "[a](b) ![c](d) " * 60)
        self.assertLess(time.time() - start, 2)

    def test_numbers_need_a_report(self):
        text = self.draft()
        e = self.errors(text.replace("| 95 % | text | [report](verification/coverage_report.md) |", "| 95 % | text | today |"))
        self.assertTrue(any("R-008 result without a link" in x for x in e), e)

    def test_private_path_and_language_pair(self):
        text = self.draft()
        self.assertTrue(any("R-009" in e for e in self.errors(text + "\nC:\\Users\\someone\\x\n")))
        self.assertTrue(any("R-010" in e for e in self.errors(text.replace("**VI:**", "", 1))))

    def test_directory_tree(self):
        text = self.draft()
        self.assertTrue(any("folder new_dir/" in e for e in (self.put("new_dir/a.txt", "x"), self.errors(text))[1]))
        self.assertTrue(any("does not exist" in e for e in self.errors(text.replace("├── spec/", "├── spex/"))))
        self.assertEqual(R.tree_paths("r/\n├── a/\n│   ├── b/   # x\n│   └── c.md\n└── d/\n"), ["a", "a/b", "a/c.md", "d"])

    def test_tool_needs_a_logo(self):
        text = self.draft("tool")
        no_logo = re.sub(r"!\[X logo\]\([^)]*\)", "", text)
        self.assertTrue(any("no logo" in e for e in self.errors(no_logo, "tool")))
        self.assertEqual(self.errors(text.replace("![X logo](docs/logo.png)", "Logo: Not available / Chưa có"), "tool"), [])

    def test_dropped_content(self):
        old = "# X\n## License\nMIT\n## Features\n[a](LICENSE)\n```sh\nmake all\n```\n"
        gone = R.dropped(old, self.draft())
        self.assertEqual(gone, ["heading: License", "link: LICENSE", "code block: make all"])

    def test_new_does_not_overwrite(self):
        out = self.put("README.md", "mine")
        code, text = self.run_tool("new", "--type", "ip", "--name", "X", "--root", self.root, "--out", out)
        self.assertEqual((code, out.read_text(encoding="utf-8")), (1, "mine"))

    def test_scan_and_bad_input(self):
        code, text = self.run_tool("scan", self.root)
        self.assertEqual(code, 0)
        self.assertIn("type_guess: ip", text)
        self.assertIn("verification/coverage_report.md", text)
        self.assertEqual(self.run_tool("scan", self.root / "none")[0], 2)
        self.assertEqual(self.run_tool("check", self.root / "none.md", "--type", "ip")[0], 2)


if __name__ == "__main__":
    unittest.main()
