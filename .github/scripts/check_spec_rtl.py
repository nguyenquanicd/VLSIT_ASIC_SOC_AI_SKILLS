#!/usr/bin/env python3
"""Exercise the VLSIT spec and RTL checkers against a small design contract."""

import argparse
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile


SKILLS = Path(__file__).resolve().parents[2] / ".claude" / "skills"
SPEC = SKILLS / "vlsit-asic-ip-microspec"
RTL = SKILLS / "vlsit-rtl-generator"
SCAN = SKILLS / "vlsit-rtl-hierarchy-diagram" / "scripts" / "vlsit_rtl_hier.py"
CHECK = RTL / "scripts" / "vlsit_rtl_check.py"
RULE_FILE = "VLSIT_RTL_Design_Rule.md"

HEADER = """// Project: Spec and RTL CI
// Author: VLSI Technology (user)
// AI Flow: CI fixture
// AI Flow Page: Local fixture
// Date: 2026-12-17
// Description: Small logic fixture for the RTL rule checker.
`timescale 1ns/1ps

"""
TOP = HEADER + """module m_top (
  // Data path
  input  wire  i_data,
  output logic o_data
);
    logic w_data;

    // Invert the input in the leaf; the top holds connections only.
    m_leaf u_leaf (
        .i_data (i_data),
        .o_data (w_data)
    );

    // Rename the leaf output to the port.
    assign o_data = w_data;
endmodule
"""
LEAF = HEADER + """module m_leaf (
  // Data path
  input  wire  i_data,
  output logic o_data
);
    // Invert the input.
    assign o_data = ~i_data;
endmodule
"""


def require(condition, detail):
    if not condition:
        raise SystemExit(detail)


def run(script, *args, expected=0):
    result = subprocess.run([sys.executable, "-B", str(script), *map(str, args)],
                            capture_output=True, text=True, encoding="utf-8")
    output = result.stdout + result.stderr
    require(result.returncode == expected, output)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--templates", type=Path, required=True)
    args = parser.parse_args()
    templates = args.templates
    sys.path.insert(0, str(SPEC / "scripts"))  # run_path does not add the folder of the script
    spec_tool = runpy.run_path(str(SPEC / "scripts" / "vlsit_spec_tool.py"))
    hds = (templates / "VLSIT_ASIC_IP_Design_Specification_Template.md").read_text(encoding="utf-8")
    module = (templates / "VLSIT_Module_Specification_Template.md").read_text(encoding="utf-8")
    require(spec_tool["hierarchy_rows"](hds), "HDS template has no valid section 14.2 hierarchy table")
    require(spec_tool["subsection"](module, "4.1"), "module specification is missing function blocks")

    baseline = (RTL / "reference" / RULE_FILE).read_text(encoding="utf-8").splitlines()
    published = (templates / RULE_FILE).read_text(encoding="utf-8").splitlines()
    for rule in ("HIE-02", "CMT-01"):
        prefix = f"- **{rule}** "
        expected = next(line for line in baseline if line.startswith(prefix))
        require([line for line in published if line.startswith(prefix)] == [expected],
                f"{rule} differs between the spec templates and RTL checker baseline")

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        rtl = root / "rtl"
        rtl.mkdir()
        top = rtl / "m_top.sv"
        top.write_text(TOP, encoding="utf-8")
        leaf = rtl / "m_leaf.sv"
        leaf.write_text(LEAF, encoding="utf-8")
        template_table = [line for line in spec_tool["subsection"](hds, "14.2").splitlines()
                          if line.strip().startswith("|")]
        spec = root / "design.md"
        spec.write_text("\n".join(["## 14. RTL implementation contract", "### 14.2 RTL hierarchy", "",
                                   *template_table[:2],
                                   "| m_top | Connect the leaf | Top | None | Data | top | N/A (in TOP) |",
                                   "| m_leaf | Invert the input | m_top/u_leaf | None | Data | new | [Leaf](leaf.md) |",
                                   ""]), encoding="utf-8")
        spec_script = SPEC / "scripts" / "vlsit_spec_tool.py"
        missing_spec = run(spec_script, "modules", spec, expected=1)
        require("module specification leaf.md of m_leaf is missing" in missing_spec, missing_spec)
        (root / "leaf.md").write_text(module, encoding="utf-8")
        run(spec_script, "modules", spec)

        extracted = run(SCAN, rtl, "--top", "m_top", "--md")
        inventory = [(columns[1], columns[2]) for line in extracted.splitlines()
                     for columns in [[field.strip() for field in line.strip("|").split("|")]]
                     if len(columns) == 6 and columns[0].isdigit()]
        require(inventory == [("TOP", "m_top"), ("u_leaf", "m_leaf")], extracted)
        run(SCAN, rtl, "--top", "missing_top", expected=2)

        clean = run(CHECK, "check", rtl)
        require(not any(line.startswith(("ERROR HIE-02", "WARN HIE-02", "WARN CMT-01")) for line in clean.splitlines()), clean)
        leaf.write_text(LEAF.replace("    // Invert the input.\n", ""), encoding="utf-8")
        missing_comment = run(CHECK, "check", rtl)
        require("WARN CMT-01" in missing_comment, missing_comment)
        leaf.write_text(LEAF, encoding="utf-8")
        top.write_text(TOP.replace("o_data = w_data", "o_data = ~w_data"), encoding="utf-8")
        top_logic = run(CHECK, "check", rtl, "--top", "m_top", expected=1)
        require(any(line.startswith("ERROR HIE-02 ") for line in top_logic.splitlines()), top_logic)
        existing = run(CHECK, "check", rtl, "--top", "m_top", "--existing-rtl", expected=1)
        require(any(line.startswith("ERROR HIE-02 ") for line in existing.splitlines()), existing)
        for options in ([], ["--existing-rtl"]):
            spec_logic = run(spec_script, "check", spec, *options, expected=1)
            require(any(line.startswith("ERROR: ") and "R-089" in line for line in spec_logic.splitlines()),
                    spec_logic)
        top.write_text(TOP.replace("`timescale", "`default_nettype none\n`timescale"), encoding="utf-8")
        forbidden = run(CHECK, "check", rtl, expected=1)
        require(any(line.startswith("ERROR R-038 ") for line in forbidden.splitlines()), forbidden)
    print("PASS: spec template, module links, RTL hierarchy, and positive/negative RTL rule checks")


if __name__ == "__main__":
    main()
