# Bug report standard

This file is identical in every VLSIT skill that finds, records or fixes a bug. It says where the bugs of an Intellectual Property (IP) block go, how they are named and how the overall report is kept.

## 1. Files

| File, below the IP root folder | Content | Written by |
|---|---|---|
| `bug_report/vlsit_<ip>_<step>.md` | Every bug the step found, one table per bug | the skill of the step |
| `spec/VLSIT_<IP>_BUG_REPORT.md` | All bugs of all steps, status, history and links | `vlsit_bug_report.py summary` |

`bug_report/` is the only folder for bug reports. The IP root is the folder that holds `rtl/` and `spec/`; ask when it is not clear. `<ip>` is the lower-case IP name with underscores and stays the same in every step. A System-on-Chip (SoC) uses its own name and root.

| Skill | `<step>` | Typical source of a bug |
|---|---|---|
| `vlsit-ip-spec-review` | `spec_review` | findings `F-NN`, potential bugs `PB-NN` |
| `vlsit-ip-impl-review` | `impl_review` | findings `F-NN`, potential bugs `PB-NN` |
| `vlsit-cdc-review` | `cdc_review` | findings `F-NN` |
| `vlsit-rdc-review` | `rdc_review` | groups `G-NN` |
| `vlsit-lec-review` | `lec_review` | risks `C-NN`, traced fails and findings `F-NN` |
| `vlsit-sdc-timing-review` | `sdc_review` | findings `F-NN` |
| `vlsit-soc-review` | `soc_review` | findings `F-NN` |
| `vlsit-lint-review` | `lint_review` | violation groups |
| `vlsit-formal-verification` | `formal_verification` | failed properties |
| `vlsit-verification-generator` | `verification` | failing tests, checkers, assertions |
| `vlsit-rtl-generator` | `rtl_generation` | failing tests of the delivered testcase suite |
| `vlsit-rtl-spec-change-implementer` | `rtl_change` | pre-existing defects `PD-NNN` |
| `vlsit-rtl-bug-fix` | `bug_fix` | new bugs of the similar-bug sweep |

A review report such as `vlsit_cdc_<date>.md` keeps its name and place. It is the evidence of the review, not a bug report.

## 2. What becomes a bug

- Publish every finding, potential bug, violation group or failure that needs a change or an answer. Leave out a row whose verdict asks for no change (`waive`, `none`, `not CDC`, `not RDC`, and for lint `intent-ok`, `style`, `setup-or-false-positive`), and a row the engineer waived.
- Publish an unproven defect too, with `Confidence` = `INFERENCE` and the test that would show it.
- Merge findings with one root cause into one bug and list all of them in `Source ID`, separated by commas, each as `<report file name>#<finding ID>`. A lint group is written with its phase, for example `lint_review_report.md#P02-G03`, because the group numbers restart in every phase.
- When another step already recorded the root cause, do not create a second bug. Add the new source ID and evidence to the existing bug.
- `BUG-NNN` is unique over all steps of the IP and is never reused. `add` picks the next free number.
- A step that finds nothing still writes its report with "No bug found." and updates the overall report.

For a review finding, the trigger scenario goes in `Reproduction`, the behaviour in `Symptom`, the RTL location in `Root-cause analysis`, the impact in `Severity`, and the confirming test in `Proposed action`. `Testcase` and `Seed` are "not applicable" and `Log` is "not run" until a run exists.

## 3. Commands

```powershell
<python> "<skill folder>/scripts/vlsit_bug_report.py" init --root <IP root> --ip <ip> --step <step>
<python> "<skill folder>/scripts/vlsit_bug_report.py" add <IP root>/bug_report/vlsit_<ip>_<step>.md --title "<title>"
<python> "<skill folder>/scripts/vlsit_bug_report.py" sync <IP root>/bug_report/vlsit_<ip>_<step>.md
<python> "<skill folder>/scripts/vlsit_bug_report.py" check <IP root>/bug_report/vlsit_<ip>_<step>.md --source <review report>
<python> "<skill folder>/scripts/vlsit_bug_report.py" summary --root <IP root> --ip <ip> --step <step>
```

`init` keeps an existing report, so a repeated step adds to the same file. `add` appends a skeleton from [templates/vlsit_bug_report.md.tpl](templates/vlsit_bug_report.md.tpl); replace every placeholder, then run `sync`, which rebuilds the index and the counts. Use `--source` only for a report with a findings register: it fails while a row that needs a change is cited by no bug. At sign-off add `--require-confirmation`.

Run `summary` at the end of every step, and again after an engineer decision or a fix. It refuses to write while a step report has an error or two bugs share an ID. When the overall report exists but was written by hand, it stops; ask the user, then use `--adopt`, which keeps the text and appends the generated block.

## 4. Decisions

The bug report holds the decision. Where a review report has a findings register, copy the decision to its row so that both agree.

| Decision | Meaning | Older or review-specific spelling |
|---|---|---|
| `Pending` | The engineer has not decided | |
| `Fix RTL` | Change the RTL, normally with `vlsit-rtl-bug-fix` | |
| `Fix SDC` | Change the timing constraints | |
| `Fix setup` | Change the tool setup | `Fix lint setup` |
| `Update document` | Change the specification or another document | `Update specification`, `Update HAS` |
| `Waive` | Accept the bug, with a waiver ID | `Ignore (waive)` |
| `Need more info` | An open question; the bug stays open | |

Only the named engineer sets a decision, the name, the date and the resolution. The script still reads the older spellings; write the canonical ones.

## 5. Overall report

`summary` generates five sections between two markers: overview, step reports with links, all bugs with links, open bugs by severity, and history. The history gets one row per step run and one row per change of a bug (new, severity, classification, decision, status, resolution, removed). Never edit the generated block. Text outside the markers is kept.
