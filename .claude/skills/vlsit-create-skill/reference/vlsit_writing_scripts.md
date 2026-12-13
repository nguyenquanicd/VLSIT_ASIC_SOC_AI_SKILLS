# Writing scripts

<!-- VLSIT_TOC_START -->
**Contents**

- [What belongs in a script](#what-belongs-in-a-script)
- [Interface pattern](#interface-pattern)
- [Names, header and operating systems](#names-header-and-operating-systems)
- [Python on Windows](#python-on-windows)
- [Finding and installing Python](#finding-and-installing-python)
- [Testing](#testing)
- [Another runtime](#another-runtime)
<!-- VLSIT_TOC_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md). The starter
script is [templates/vlsit_script.py.tpl](templates/vlsit_script.py.tpl), created by
`vlsit_skillkit.py new --with-script`, together with a copy of
[vlsit_find_python.ps1](../scripts/vlsit_find_python.ps1).

## What belongs in a script

A step is a script candidate when its result does not depend on judgment: scaffold a
folder, parse or validate a file, convert a format, download and verify, copy and
compare. The assistant then runs one command and reads a few lines instead of
reasoning through the step each time. Keep judgment (choosing, drafting, deciding
what the result means) in SKILL.md.

## Interface pattern

- One script per topic, with `argparse` sub-commands (`check`, `run`, ...).
- A read-only `check` action that reports `READY` or `NOT READY` plus a `missing:`
  line, so SKILL.md can branch on it.
- Output: one verdict line, then numbered problems. Summarize; do not echo whole
  files or lists. Offer `--json` only if another program consumes the output.
- Exit codes: `0` success, `1` error (message on the last line), and a distinct code
  for each outcome that SKILL.md handles differently (for example `3` prerequisite
  missing). Document them in the docstring and in SKILL.md.
- Destructive actions are opt-in: stop when the output exists, overwrite only with
  `--force`.
- Print the path of every file written.

## Names, header and operating systems

- **Name.** Every file in `scripts/` starts with `vlsit_`, for example
  `vlsit_check_spec.py`, then lowercase letters, digits and underscores (R-042).
- **Header.** Start Python, PowerShell, shell, Rust and JavaScript-family sources with comments containing
  three fields, which `validate` looks for (R-043):

  ```
  # ---------------------------------------------------------------------------
  # File     : vlsit_example.py
  # Function : one line - what the script does
  # Author   : VLSI Technology
  # GitHub   : https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
  # ---------------------------------------------------------------------------
  ```

  `vlsit_skillkit.py new` fills Author and GitHub from the constants `AUTHOR` and
  `GITHUB_URL` at the top of `vlsit_skillkit.py`; change them there once.
- **Windows, Linux and macOS (R-040, R-041).** Pair `vlsit_x.ps1` with `vlsit_x.sh` for platform-specific startup. Portable Python, Rust and Node.js operations each use one codebase. Write the `.sh` file in POSIX sh with LF endings. Test it with the host's `/bin/sh` and test `.ps1` with Windows PowerShell 5.1.

## Python on Windows

- **Standard library only.** It covers most needs. `urllib.request` (HTTP), `json`,
  `csv`, `zipfile` and `xml.etree` (Word and Excel files are zip archives of XML),
  `hashlib`, `re`, `pathlib`, `shutil`, `subprocess`, `argparse`, `difflib`,
  `sqlite3`, `tempfile`, `datetime`. Reach for a package only when none of these can
  do the job, then ask the user, name the package and its version in
  `compatibility`, and record the approval: either pass `--allow-package <name>` to `validate`, or list the package in
  `scripts/vlsit_approved_packages.txt` of the skill (one package per line, `#` starts a comment that says who
  approved it and when), which `validate` reads, so that the approval stays with the skill.
- **Explicit UTF-8.** Python on Windows opens text files in the local code page, so
  Vietnamese text is corrupted silently. Always write `open(path, encoding="utf-8")`,
  `path.read_text(encoding="utf-8")` and `path.write_text(text, encoding="utf-8")`.
  Start `main()` with `sys.stdout.reconfigure(encoding="utf-8")` so that printing
  accented text does not raise `UnicodeEncodeError` in a console or a pipe. When
  writing a file that must have no byte-order mark (SKILL.md), `encoding="utf-8"` is
  correct; `utf-8-sig` would add one.
- **Stay compatible with Python 3.8.** No `match` statements, no `X | Y` type hints,
  no `str.removeprefix`; `sys.stdlib_module_names` exists only from 3.10, so guard it
  with `getattr`.
- **Paths with `pathlib`**, and `subprocess.run([...])` with a list, never
  `shell=True` with user text inside.
- **No hidden state.** Do not write outside the folders the user named, except the
  temporary folder, and clean that up.

## Finding and installing Python

The `python` command on a Windows PATH is often the Microsoft Store shortcut, which
prints an error instead of running Python; and a python.org install is often not on
PATH. `vlsit_find_python.ps1` therefore tries `py -3`, then `python` and `python3`, then the
default install folders, and accepts a candidate only if it really runs and reports
3.8 or later. Keep the locator pair with each skill that invokes Python. The PowerShell locator uses ASCII for Windows PowerShell 5.1.

When it prints `NOT FOUND` and an operation requires Python:

1. Tell the user in one or two sentences that Python 3 is needed and why.
2. Offer the two ways: they install it (python.org downloads page, or the Microsoft
   Store), or you install it with `vlsit_find_python.ps1 -Install`, which runs
   `winget install --id Python.Python.3.13 --exact`. The python.org installer
   normally installs for the current user, but Windows may still ask for approval.
3. Install only after they say yes. Then run the locator again; it searches the
   default folders, so it finds the new Python even though the PATH of the running
   session has not been refreshed.
4. If winget is missing or the install fails, fall back to the first way.

## Testing

Run every script on a small sample input: once to see the output and the exit code,
and once more on the same output location to confirm that it refuses to overwrite.
Run the failure paths too (missing input, missing prerequisite) so the message is one
the assistant can act on. Run `validate` again after editing a script: it parses each
`.py` file, lists imports outside the standard library and flags text files opened
without an encoding. Record in the final report what was run and what could not be
run.

## Another runtime

Use Python for ordinary portable file and validation work, PowerShell and POSIX shell for platform startup, Rust for a standalone native binary where running without Python matters, and Node.js where the operation already relies on JavaScript tooling. Record the runtime and platform support in `compatibility`. Use ASCII-only PowerShell for Windows PowerShell 5.1 (R-025).

Use `vlsit_skillkit.py new --with-launcher` to copy [the Windows launcher](../scripts/vlsit_run.ps1) and [the POSIX launcher](../scripts/vlsit_run.sh) with the starter Python script and Python locators. For example, call `vlsit_run.ps1` or `sh vlsit_run.sh` with `--python vlsit_task.py --rust vlsit_task -- <operation arguments>`. Use `--backend python` or `--backend rust` to force a selection. Declare the Rust backend only for operations it implements.

The launcher looks for Python 3.8 or later, then an executable Rust binary for its operating system and architecture. It searches `scripts/bin/<os>-<arch>/` or the same platform subdirectory under `VLSIT_BIN_DIR`. Targets use `windows`, `linux` or `macos` and `x86_64` or `aarch64`. A Windows executable ends in `.exe`. The launcher uses the native PowerShell host on Windows and `uname` on POSIX systems, including Linux in WSL. It reports its choice on standard error, forwards arguments and returns the backend's exit code. An unavailable backend returns 3. Installation and compilation are separate operations.

Keep binaries out of the mirrored source trees. Build with the native toolchain or an explicitly supported cross toolchain. Publish the executable as an archive or CI artifact with its target and SHA-256 checksum. Test both launchers, explicit and automatic selection, fallback when Python is unavailable, and equivalent output and failure behavior using the same fixtures before documenting a backend as supported (R-045).
