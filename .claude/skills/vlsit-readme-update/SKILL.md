---
name: vlsit-readme-update
description: Write or update the README of an ASIC IP, SoC, software or tool with a fixed bilingual section list, taking parameters, directories, documents and verification results from the repository only. Use when the user asks to create, update, standardize or check a README.
compatibility: Windows PowerShell 5.1 or POSIX sh on Linux or macOS. Python 3.8 or later, standard library only. Git is optional and gives the file list and version tags. No network access.
---

# Update a README

Terminology: Application-Specific Integrated Circuit (ASIC), intellectual property (IP) block, System on Chip (SoC), Register-Transfer Level (RTL). Read [reference/vlsit_readme_glossary.md](reference/vlsit_readme_glossary.md) for the other terms.

This skill writes the README of one IP, SoC, software or tool in a fixed section list, so that every project of a collection reads the same way. It collects the facts with a script, writes a draft, checks it against the repository and replaces the README after approval. It does not write specifications, run regressions or measure coverage; it reports what the repository already holds.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

| Type | Sections after the title and the contents |
|---|---|
| `ip` | 1 Overview, 2 Features, 3 Parameters, 4 Block diagram, 5 Directory structure, 6 Verification status, 7 Documents, 8 Author and revision |
| `soc` | 1 to 4 as for an IP, 5 IP and subsystem list, 6 Memory map, 7 Clock and reset, 8 Directory structure, 9 Verification status, 10 Documents, 11 Author and revision |
| `tool`, `software` | Logo and name above the contents; 1 Overview, 2 Version and documents, 3 Features, 4 Tool structure, 5 Install, 6 Quick start, 7 Development status, 8 Examples, 9 Author |

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Settle the type and collect the facts (rules: R-006, R-008)
- [ ] 4. Create the draft (rules: R-002)
- [ ] 5. Fill the sections (rules: R-005, R-006, R-003, R-008, R-010, R-001)
- [ ] 6. Check the draft (rules: R-011)
- [ ] 7. Show the draft and replace the README
- [ ] 8. Verify against the rules
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the Python path or reports it missing. Run an installer only with approval.

### 3. Settle the type and collect the facts

```powershell
<python> "<skill folder>/scripts/vlsit_readme_update.py" scan "<repository>" --top <top module>
```

Leave out `--top` when it is not known; the script then takes the root of the largest instance tree and lists the other roots. `type_guess` is only a hint: use the type the user named, and ask when the request and the repository do not settle it. For a collection of IPs, run the workflow once per IP.

Then read what the scan points to (R-006): the current README, the specification for overview and features, the newest regression and coverage reports for the results (R-008), the version tags and change log for the revision, the license and file headers for the author. [reference/vlsit_readme_content_guide.md](reference/vlsit_readme_content_guide.md) says for each section what belongs there and where to find it. Ask the user once, in one message, for facts that no file holds, such as the author name.

### 4. Create the draft

```powershell
<python> "<skill folder>/scripts/vlsit_readme_update.py" new --type ip --name "<name>" --root "<repository>" --out "<working folder>/README.draft.md" --top <top module>
```

The script fills the contents list, the parameter table, the directory tree and the document table from the repository. The draft stays outside the repository until it is approved (R-002).

### 5. Fill the sections

Replace every `{{...}}` with facts from step 3 (R-005, R-006):

- Keep titles, numbers and order (R-003). Write `Not available / Chưa có` and a short reason where nothing exists.
- List all features and all parameters, one per row. Give a planned feature the status `Planned`, never `Implemented`.
- Fill the four verification parts and link each number to its report (R-008).
- Reduce the document table to what a reader needs: specification, register workbook, verification plan and reports, reviews, license.
- Write prose as an `**EN:**` and a `**VI:**` paragraph; tables, figures and commands appear once (R-010).
- For a tool, run the install and quick-start commands when the environment allows it, and say in the report when they were not run (R-001).
- When a tool has no logo or an IP has no block diagram, write `Logo: Not available / Chưa có` or `Not available / Chưa có`, and suggest making the figure as separate work.

### 6. Check the draft

```powershell
<python> "<skill folder>/scripts/vlsit_readme_update.py" check "<working folder>/README.draft.md" --type ip --root "<repository>" --top <top module> --old "<repository>/README.md"
```

Fix every ERROR and run it again until the result is PASS. Judge each WARN. Leave out `--old` when there is no README yet. The first lines list what the draft does not carry over from the old README (R-011).

### 7. Show the draft and replace the README

Show the user the draft, the dropped content and the facts that are not available, and ask for approval to replace `README.md`. After the approval copy the draft over `README.md`, then run the check on the final file. Commit only when the user asks.

### 8. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). Run the checks that name a script, and inspect the rest by hand. Report which rules were verified and how, and say plainly what could not be verified, for example web links and commands that were not run.

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| [reference/vlsit_readme_content_guide.md](reference/vlsit_readme_content_guide.md) | Steps 3 and 5: what each section holds and where the facts are |
| [reference/vlsit_readme_glossary.md](reference/vlsit_readme_glossary.md) | A term or abbreviation is unclear |
| [vlsit_readme_ip.md.tpl](reference/templates/vlsit_readme_ip.md.tpl), [vlsit_readme_soc.md.tpl](reference/templates/vlsit_readme_soc.md.tpl), [vlsit_readme_tool.md.tpl](reference/templates/vlsit_readme_tool.md.tpl) | Used by `new` and `check`; read them only to change a section list |

## Scripts

Run `<python> "<skill folder>/scripts/vlsit_readme_update.py" <action>`. Exit codes: 0 success, 1 findings or refused, 2 bad input.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Step 2, and again after Python was installed |
| `scripts/vlsit_readme_update.py scan` | Step 3: list the facts of the repository; `--json` gives the full lists |
| `scripts/vlsit_readme_update.py new` | Step 4: write the draft |
| `scripts/vlsit_readme_update.py check` | Steps 6 and 7, or alone when the user only wants an existing README checked |

## Output

`README.md` in the root of the IP, SoC, software or tool, and a short report in the conversation: type, sections filled, facts not available, content dropped, check result and what was not verified. The draft stays in the working folder.
