"""Functional behavior and SVA traceability regressions."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import vlsit_spec_tool as tool

TOP = """## 3. Requirements and traceability
| ID | Requirement | Source | Applies | Method |
| REQ-FUNC-001 | The FIFO shall accept writes. | Design | CFG-BASE | Simulation |

## 4. Features and configurations
| Configuration ID | Enabled features |
| CFG-BASE | FIFO |
| CFG-FAST | FIFO |

## 10. Detailed functional behavior
### 10.2 Operations
| Operation / scenario ID | Requirement | State | Trigger | Change | Hold | Timing | SVA |
| OP-001 | FIFO REQ-FUNC-001 | CFG-BASE, space available | write accepted | count increments | IRQ holds | next rising edge | Required |

### 10.4 Arbitration, buffering, and throughput
| Collision ID | Events | State | Priority | Result | Requirements | SVA |
| COL-001 | read and write | CFG-BASE, FIFO has data | both complete | count holds next edge | REQ-FUNC-001 | Required |

## 15. Verification specification
### 15.2 Requirement-based test plan
| Test ID | Requirements | Scenario | Outcome | Type | Config |
| TEST-001 | REQ-FUNC-001 | write | count increments | Simulation | CFG-BASE |

### 15.3 Assertions and coverage
| SVA ID | REQ and scenario | Trigger | Outcome | Timing | Clock/reset | Scope | Owner |
| SVA-001 | REQ-FUNC-001 / OP-001 | write alone | increment | next cycle | core posedge, reset disabled | CFG-BASE | FIFO |
| SVA-002 | REQ-FUNC-001 / COL-001 | both accepted | count holds | next cycle | core posedge, reset disabled | CFG-BASE | FIFO |

## 19. Requirement-to-verification traceability
| Requirement ID | Module | Check | Method | CFG | Scenario |
| REQ-FUNC-001 | FIFO | TEST-001, SVA-001 | Simulation | CFG-BASE | OP-001 |
| REQ-FUNC-001 | FIFO | SVA-002 | Simulation | CFG-BASE | COL-001 |
"""

MODULE = """## 3. Functions
| Function / scenario ID | TOP | State | Trigger | Change | Hold | Timing |
| MFN-01 | OP-001 / REQ-FUNC-001 | CFG-BASE | write | count increments | IRQ holds | next edge |

None: collisions are owned by the arbiter.

## 12. Verification notes
| Module function / collision ID | REQ | TOP check | Observation | Clock/reset, timing, scope | Owner |
| MFN-01 | REQ-FUNC-001 | SVA-001 | increments | core next edge, reset disabled, CFG-BASE | FIFO |
"""


def findings(text):
    return [e for e in tool.findings_for(text)
            if any("rule R-%03d" % n in e for n in (90, 91, 92))]


class DvChecks(unittest.TestCase):
    def test_valid_and_alternate(self):
        self.assertEqual(findings(TOP), [])
        alt = TOP.replace("next rising edge | Required",
                          "next rising edge | Alternative: TEST-001 - scoreboard checks payload")
        alt = "\n".join(line for line in alt.splitlines() if not line.startswith("| SVA-001"))
        self.assertEqual(findings(alt.replace("TEST-001, SVA-001", "TEST-001")), [])

    def test_escaped_pipe_in_cell(self):
        self.assertEqual(findings(TOP.replace("write accepted", r"write \| read accepted")), [])

    def test_missing_sva(self):
        text = "\n".join(line for line in TOP.splitlines() if not line.startswith("| SVA-001"))
        self.assertTrue(any("OP-001: missing required SVA" in e for e in findings(text)))

    def test_wrong_trace(self):
        good = "REQ-FUNC-001 | FIFO | SVA-002 | Simulation | CFG-BASE | COL-001"
        for wrong in (good.replace("COL-001", "OP-001"), good.replace("CFG-BASE", "CFG-FAST"),
                      good.replace("REQ-FUNC-001", "REQ-FUNC-002")):
            with self.subTest(wrong=wrong):
                self.assertTrue(any("incorrect REQ, scenario or CFG trace" in e
                                    for e in findings(TOP.replace(good, wrong))))

    def test_missing_changes_and_priority(self):
        text = TOP.replace("count increments | IRQ holds", " | IRQ holds")
        text = text.replace("both complete | count holds", " | count holds")
        errors = findings(text)
        self.assertTrue(any("missing expected changes (rule R-090)" in e for e in errors))
        self.assertTrue(any("missing priority or combined action (rule R-091)" in e for e in errors))

    def test_module_links(self):
        errors = []
        tool.dv_module_checks(MODULE, TOP, errors)
        self.assertEqual(errors, [])
        tool.dv_module_checks(MODULE.replace("SVA-001 | increments", "SVA-002 | increments"), TOP, errors)
        self.assertTrue(any("MFN-01: SVA-002 lacks matching TOP" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
