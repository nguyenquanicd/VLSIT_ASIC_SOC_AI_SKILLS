# DEMO - Bug Report

| Item | Value |
|---|---|
| Document | `bug_report/vlsit_demo_verification.md` |
| Version | 0.2 |

## 1. Index

| Bug ID | Title | Severity | Classification | Proposed action | Engineer Confirmation | Status |
|---|---|---|---|---|---|---|
| BUG-001 | Request lost in REL | High | RTL defect | Fix RTL | Fix RTL | Closed |
| BUG-002 | Busy timing differs from SVA | Medium | Specification defect | Update document | Update document | Open |
| BUG-003 | Missing reproduction | Low | RTL defect | Fix RTL | Fix RTL | Open |

## 3. Bugs

### BUG-001 Request lost in REL

| Field | Value |
|---|---|
| ID | BUG-001 |
| Title | Request lost in REL |
| Testcase | TEST-010 CFG-BASE |
| Seed | 1 |
| Reproduction | `python run.py --test TEST-010 --seed 1` |
| Symptom | The FSM returns to RUN and never enters REQ again. |
| Expected | REQ-SRST-008: a request in REL starts a new sequence. |
| Root-cause analysis | REL does not keep the request: `rtl/vlsit_sample_fsm.sv:24`. |
| Evidence | Fail-before `run_before_1`, pass-after `run_after_1`. |
| Classification | RTL defect |
| Proposed action | Fix RTL: add a pending flop. |
| Engineer Confirmation | Fix RTL |
| Engineer | Designer |
| Date | 2026-12-17 |
| Resolution | Commit `f131fba`; fail-before `run_before_1`, pass-after `run_after_1`. |
| Status | Closed |

### BUG-002 Busy timing differs from SVA

| Field | Value |
|---|---|
| ID | BUG-002 |
| Title | Busy timing differs from SVA |
| Testcase | TEST-012 CFG-MACRO |
| Seed | 1 |
| Reproduction | `python run.py --test TEST-012 --seed 1` |
| Symptom | Busy rises at the same edge as the FSM. |
| Expected | SVA-010 says one cycle behind. |
| Root-cause analysis | Busy decodes the next state: `rtl/vlsit_sample_fsm.sv:30`. |
| Evidence | Waveform window 100 ns to 200 ns. |
| Classification | Specification defect |
| Proposed action | Update document |
| Engineer Confirmation | Update document |
| Status | Open |

### BUG-003 Missing reproduction

| Field | Value |
|---|---|
| ID | BUG-003 |
| Title | Missing reproduction |
| Testcase | TEST-001 |
| Seed | 1 |
| Reproduction |  |
| Engineer Confirmation | Fix RTL |
| Status | Open |
