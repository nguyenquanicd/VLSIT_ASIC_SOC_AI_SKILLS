#!/usr/bin/env python3
# ---------------------------------------------------------------------------
# File     : vlsit_fake_lint.py
# Function : Test stand-in for a lint tool: prints Verilator-style messages for a few RTL patterns
# Author   : VLSI Technology
# GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
# ---------------------------------------------------------------------------
"""Test stand-in for a lint tool; used only by tests/vlsit_test_lint.py.

Usage: vlsit_fake_lint.py FILELIST
Prints Verilator-format warnings for a few patterns and exits 1 when any
warning was printed, as Verilator does.
"""
import re
import sys
from pathlib import Path


def main():
    flist = Path(sys.argv[1])
    count = 0
    print("Verilator 5.020 2024-01-01 rev v5.020 (fake test tool)")
    for raw in flist.read_text(encoding="utf-8").splitlines():
        path = flist.parent / raw.strip()
        if not raw.strip():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        text = "\n".join(lines)
        name = raw.strip()
        for no, ln in enumerate(lines, 1):
            if "r[8]" in ln:
                print("%%Warning-SELRANGE: %s:%d:16: Selection index out of range: 8 outside 7:0" % (name, no))
                count += 1
            if re.search(r"r <= a \+ 1", ln):
                print("%%Warning-WIDTHTRUNC: %s:%d:21: Operator ASSIGNDF expects 8 bits on the Assign RHS, but Assign RHS's ADD generates 9 bits." % (name, no))
                count += 1
            if re.search(r"logic unused_sig", ln):
                print("%%Warning-UNUSEDSIGNAL: %s:%d:9: Signal is not used: 'unused_sig'" % (name, no))
                count += 1
            if re.search(r"^\s*case \(", ln) and "default" not in text:
                print("%%Warning-CASEINCOMPLETE: %s:%d:5: Case values incompletely covered (example pattern 0x2)" % (name, no))
                print("%%Warning-LATCH: %s:%d:3: Latch inferred for signal 'demo.y' (not all control paths of combinational always assign a value)" % (name, no - 1))
                count += 2
    if count:
        print("%%Error: Exiting due to %d warning(s)" % count)
    return 1 if count else 0


if __name__ == "__main__":
    sys.exit(main())
