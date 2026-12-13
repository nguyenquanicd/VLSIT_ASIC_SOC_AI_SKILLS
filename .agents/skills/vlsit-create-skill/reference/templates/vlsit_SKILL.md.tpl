---
name: {{NAME}}
description: {{DESCRIPTION}}
{{#SCRIPTS}}
compatibility: Windows PowerShell 5.1 or POSIX sh on Linux or macOS. Python 3.8 or later for Python steps. TODO(fill) - list native binary targets and network or installation needs.
{{/SCRIPTS}}
---

# {{TITLE}}

TODO(fill): two or three sentences - what this skill does and what it deliberately does not do.

Reply to the user in the language they use.

If instructions differ, follow them in this order: [rule.md](rule.md) first, then this file, then the files in `reference/`.

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

{{#SCRIPTS}}
### 2. Find Python

Locate a working Python before running a Python-only step:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>\scripts\vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

The first line is for Windows, the second for Linux and macOS. The locator prints the verified Python path or reports it missing. If a required Python-only step cannot run, identify the missing runtime. Run an installer only with approval.

{{/SCRIPTS}}
{{#LAUNCHER}}
### 2. Run operations with multiple backends

Call `scripts/vlsit_run.ps1` on Windows or `scripts/vlsit_run.sh` on Linux and macOS. Pass `--python {{SCRIPT}}`, add `--rust TOOL` only when an equivalent binary is supplied, and put arguments for the operation after `--`. Use `--backend python` or `--backend rust` to force a backend for verification. The launcher preserves the selected backend's exit status.

{{/LAUNCHER}}
### 2. TODO(fill): first working step

TODO(fill): what to do, in order. Ask the user for any required input that is missing instead of guessing it. Explain why a step matters when the reason is not obvious.

### 3. Verify against the rules

Check the result against every rule ID in [rule.md](rule.md). Run the checks that name a script, and inspect the rest by hand. Report which rules were verified and how, and say plainly what could not be verified.

## Reference

Read a file only when the step needs it.

| File | Read it when |
|---|---|
| TODO(fill) | TODO(fill) |

## Scripts

{{#SCRIPTS}}
Run Python-only scripts as `<python> "<skill folder>/scripts/<script>.py" <action>`. Document matching launchers when an operation uses multiple backends.

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` (Windows) and `scripts/vlsit_find_python.sh` (Linux, macOS) | Before the first Python script, and again after Python was installed |
| `scripts/{{SCRIPT}}` | TODO(fill) |
{{/SCRIPTS}}
{{#NOSCRIPTS}}
TODO(fill): list each script in `scripts/` and when to run it, or delete this section if the skill needs none. Add the runtime checks for the scripts you choose.
{{/NOSCRIPTS}}

## Output

TODO(fill): where results are saved, how files are named, and what to report back to the user.
