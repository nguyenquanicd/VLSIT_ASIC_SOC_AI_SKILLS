# What each README section holds

A README answers four questions in a few minutes: what is this, can I use it, does it work, where do I read more. Details stay in the linked documents.

## IP and SoC

| Section | Content | Where the facts are |
|---|---|---|
| Overview | Two to five sentences: purpose, interfaces, standard with revision, status | Specification sections 1 to 3 |
| Features | Every feature, one per row, grouped (interface, function, low power, safety, debug), with status | Feature list of the specification, compared with the RTL and the reports |
| Parameters | Every parameter a user can set at the top module: default, valid values, meaning | Module header of the top; the comments above each parameter |
| Block diagram | One figure of the top level and the role of the main blocks | Specification figures (`.svg` first, so that it stays sharp) |
| IP and subsystem list (SoC) | Instance, module, function, version, document | Top RTL, submodules, integration specification |
| Memory map (SoC) | Address windows of the main view; link the full workbook | Address map workbook |
| Clock and reset (SoC) | Main clocks with frequency, resets with type, domains | Clock and reset workbook |
| Directory structure | Each folder of the root with one phrase; a second level only where it helps | `scan` |
| Verification status | Tools with version, environment and specification, test summary, coverage | Newest regression log, coverage report, verification specification |
| Documents | Specification, register workbook, verification documents, reviews, license, external standards by name | `scan` |
| Author and revision | Author or organization, contact page, revision table with date and change | License, file headers, version tags, revision table of the specification |

Verification results:

- Take the numbers from one run of the current version. When the RTL is newer than the report, say so next to the number.
- Give the number of tests run, passed and failed, also when some fail.
- State waived or excluded coverage together with the percentage.
- A review or lint result is not a test result; name it in the tools table and link its report.

## Tool and software

| Section | Content | Where the facts are |
|---|---|---|
| Logo and name | Logo image, then the contents | `scan`, entry `logo` |
| Overview | Problem it solves, for whom, what it does not do | Existing README, documents |
| Version and documents | Current version with date, manuals, change log, license | Version tags, release notes |
| Features | Every feature with its status | Command help, documents, tests |
| Tool structure | Folder tree and the data flow between the components | `scan`, source |
| Install | Platforms, prerequisites, commands for each platform | Install files, build files, automated build configuration |
| Quick start | Shortest run from input to result, then how to read the result | Command help; run it |
| Development status | Released, in progress and planned items; known limits | Release notes, issue list, reports |
| Examples | Runnable examples with purpose and command | `examples/` |
| Author | Author or organization, contact page, license | License, file headers |

## Writing

- Short sentences and present tense. No advertising words such as "powerful" or "best".
- Table cells may hold both languages separated by ` / `, or English only when the content is a name, number or code.
- Use subsections (`###`) freely inside a section; never add a section of level 2.
- Do not repeat a table from the specification that changes often; link it.
