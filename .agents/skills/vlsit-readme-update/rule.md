# Rules

These rules are mandatory every time this skill runs. When this file, SKILL.md and a file in `reference/` differ, this file wins.

Each rule is one checkable requirement. It has a permanent ID (R-NNN) that is never reused or renumbered, a statement that starts with MUST or MUST NOT, a Why line and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Structure | R-003 .. R-005 | 3 |
| Content | R-006 .. R-011 | 6 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked, tested or installed only when a command or an inspection in the current run confirmed it, and list everything that was not confirmed.
- Why: the user acts on the report, and an unverified claim costs more than an honest "not checked".
- Check: manual - every claim in the final report points to a command output or to a file that was read.

### R-002 Protect existing files
MUST write the new README as a draft in the working folder and replace the existing README only after the user approved the draft; every other file of the repository stays unchanged.
- Why: the user may have edited the README by hand, and a silent overwrite destroys that work.
- Check: manual - the approval is in the conversation before the write, and the version control status shows no other changed file.

## Structure

### R-003 Fixed section list
MUST use the sections of the template of the design type with the same titles, numbers and order, add no other level-2 section, leave no section empty, and write `Not available / Chưa có` with a short reason where the repository has no content for a section.
- Why: a reader who knows one README finds the same information at the same place in every other one, and an open gap is visible instead of hidden.
- Check: `scripts/vlsit_readme_update.py check` reports no R-003 error.

### R-004 Contents list
MUST list every numbered section in `Contents / Mục lục` with a link to its heading, in the order of the document.
- Why: the contents list is how a reader moves through a long README, and a wrong anchor silently does nothing.
- Check: `scripts/vlsit_readme_update.py check` reports no R-004 error.

### R-005 No leftover placeholder
MUST NOT leave template placeholders or open-work markers in the finished README.
- Why: a placeholder on the first page of a project looks unfinished and tells the reader nothing.
- Check: `scripts/vlsit_readme_update.py check` reports no R-005 error.

## Content

### R-006 Every fact has a source
MUST take each fact from a file of the repository or from an answer of the user, list every configurable parameter of the top module with its default from the Register-Transfer Level (RTL) code, list every feature of the specification or tool with its real status, and show the folders that exist; a fact without a source is written as not available.
- Why: the README is what a user or an integrator trusts first, and an invented parameter, feature or status leads to a wrong integration.
- Check: `scripts/vlsit_readme_update.py check --top <module>` compares parameters, defaults and folders; manual - each feature, version and status was read from a named file or given by the user.

### R-007 Working links and figures
MUST write links to repository files as relative paths with the exact spelling, and give every image an alternative text.
- Why: GitHub and Linux distinguish upper and lower case, so a link that works on Windows can fail for every other reader.
- Check: `scripts/vlsit_readme_update.py check` reports no R-007 finding; web links are only counted, so state in the report whether they were opened.

### R-008 Verification status with evidence
MUST give the verification section of an IP or SoC its four parts (tools with versions, environment and test specification, test suite summary, coverage results), and link the report behind each pass count and coverage number in the same line; numbers come from the newest report, with its date.
- Why: a coverage number without its report cannot be checked, and a number of an older version misleads the reader about the current one.
- Check: `scripts/vlsit_readme_update.py check` reports no R-008 error; manual - the linked reports hold the stated numbers and match the current version.

### R-009 No private data
MUST NOT put paths of a personal computer, credentials, internal server names or a personal e-mail address into the README, unless the owner asks for the e-mail address.
- Why: a README is usually public, and what was pushed once stays in the history.
- Check: `scripts/vlsit_readme_update.py check` reports no R-009 finding; manual - author names come from the license, the file headers or the user.

### R-010 English and Vietnamese in one file
MUST write each prose passage as an `**EN:**` paragraph followed by a `**VI:**` paragraph with the same meaning, and share one table, figure and command block between the two languages.
- Why: both groups of readers get the full information, and numbers kept once cannot differ between the languages.
- Check: `scripts/vlsit_readme_update.py check` reports no R-010 error; manual - both paragraphs state the same facts.

### R-011 Report what is dropped
MUST leave content of the old README that fits no section out of the new one, and show the user the list of dropped headings, links and commands together with the draft before R-002 replaces the file.
- Why: the fixed list keeps the README short, but the user must be able to rescue something that exists nowhere else.
- Check: `scripts/vlsit_readme_update.py check --old <old README>` prints the list; manual - the list was shown before the approval, with a note when the old README is not committed.
