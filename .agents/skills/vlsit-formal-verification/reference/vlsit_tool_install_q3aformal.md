# Finding, downloading and installing Q3AFORMAL

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Property Directed Reachability (PDR). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-028, R-029). The skill never downloads or installs a tool without the user's agreement.

## Find an installed copy

```sh
<python> "<skill folder>/scripts/vlsit_formal_run.py" find-tool
```

It looks in the environment variable `Q3AFORMAL_EXE`, on `PATH`, in `%LOCALAPPDATA%\Q3AFORMAL` and in `~/.local/opt/q3aformal`. If the user installed the tool elsewhere, take the path of `prototype/bin/q3aformal-sourcecheck` (`.exe` on Windows) from the user and pass it with `--exe`. Print the build with `q3aformal-sourcecheck --version`; the `build_configuration` field shows which development profiles the build enables (`-DQ3A_ENABLE_DEVELOPMENT_SAMPLED_VALUES`, `..._FOUR_STATE`, `..._LIVENESS`, `..._EVENT_MASK`, `..._MEMORY`).

## Builds and profiles

A packaged release (R17 Preview) and a source build (R151, base commit 445cd66 with local changes, no tag) exist. The released baseline profile needs no build flag. Each development profile needs its build switch, given to `prototype/source/source_manager/build.ps1` with a separate `-Output` path:

`-EnableDevelopmentMemory -EnableDevelopmentEventMask -EnableDevelopmentSampledValues -EnableDevelopmentLiveness -EnableDevelopmentFourState`

The R17 Preview Windows package of source commit 33f2e4a is built with all five development profiles, and the profile of this skill was probed on it on 2026-12-07. The profile was probed again on 2026-12-09 on a source build of commit 011ca5e, which adds the sequence operators `and`, `or`, `intersect` and `first_match` to Event Mask; the package of 33f2e4a rejects them there. Check `build_configuration` of the user's copy instead of assuming this from the release name, and probe it (workflow step 3).

`--version` lists the enabled switches in `build_configuration` and, for a source build, `source_commit` and `source_dirty`. Record them in the plan (R-019) and in the report.

## When no tool is installed: suggest and ask

Say that Q3AFORMAL is an open-source formal tool for SystemVerilog RTL, link `https://github.com/nguyenquanicd/Q3AFORMAL` (release page `.../releases/tag/r17-preview`), and ask whether the user wants to install it. State, as the repository README gives them (check them at download time):

| Item | Value |
|---|---|
| Windows x64 | `q3aformal-windows-x64-development-preview-r16.zip`, about 2.9 MiB, installed size about 10 MiB |
| Ubuntu 24.04 x86-64 | `q3aformal-linux-x64.tar.gz`, about 1.3 MiB, installed size about 3.4 MiB |
| macOS 15 | GitHub Actions artifact per architecture (arm64 or x86-64), size not published |
| Installer | `install.py` and `INSTALL_SHA256SUMS` from the same release; the installer verifies the checksums |
| Default location | `%LOCALAPPDATA%\Q3AFORMAL` (Windows), `~/.local/opt/q3aformal` (Ubuntu, macOS); `--prefix PATH` changes it |
| Licence | Apache License 2.0 (`LICENSE` in the repository) |

Proceed only on a clear yes, then run the installer of the release (`python install.py`), and report the installed path and `--version` output. If the user declines, offer another tool (R-021) or finish with the plan and the SVA only.

## Another formal tool

Accept any tool the user provides (a link or a path). Ask for its documentation of the SVA subset, build a profile (R-021), and run it with `vlsit_formal_run.py run --tool custom --command-template "{exe} ... {property}"`, giving the regular expressions that mark a pass and a fail. The report then labels the results `TOOL_PASS`, `TOOL_FAIL` or `INCONCLUSIVE` and says that the mapping was set by the user.
