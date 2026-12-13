# Snapshot runtime

Run the snapshot helper before RTL analysis under RHD-106 and RHD-112. The launcher selects Python 3.8+ first, or a matching Rust binary if Python is unavailable. It reports the selection on standard error. Add `--backend python` or `--backend rust` before `--` to require one implementation. It forwards the operation's status without retrying a failed operation. Status 3 means the requested backend is unavailable.

Windows PowerShell, from the skill directory:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/vlsit_run.ps1 --python vlsit_rtl_hier.py --rust vlsit_rtl_prepare -- "C:/path/to/rtl" --prepare "C:/path/to/scratch/rtl_nocomment"
```

Linux and macOS, from the skill directory:

```sh
sh scripts/vlsit_run.sh --python vlsit_rtl_hier.py --rust vlsit_rtl_prepare -- "/path/to/rtl" --prepare "/path/to/scratch/rtl_nocomment"
```

The parent of the scratch destination must exist. Both backends refuse an existing destination and mask comments with ASCII spaces, preserving source length in bytes and line breaks. Paths in the snapshot remain relative to the source root. The original Python entry point remains available as `python scripts/vlsit_rtl_hier.py RTL_DIR --prepare NEW_SCRATCH_DIR`.

## Native binary

Use the [CI workflow](../../../../.github/workflows/vlsit-rtl-backends.yml) artifact for the matching operating system and architecture once CI has built it, or compile [the Rust source](../scripts/vlsit_rtl_prepare.rs) with Rust 1.70 or newer. The launchers look for `vlsit_rtl_prepare` under `<package>/<os>-<arch>/`, with `.exe` on Windows. Set `VLSIT_BIN_DIR` to the package root. Without this variable, the launchers check `scripts/bin/`.

For a local build, create the platform directory and run `rustc --edition=2021 -O scripts/vlsit_rtl_prepare.rs -o OUTPUT`, with `OUTPUT` set to that binary's path. Add `-C target-feature=+crt-static` on Windows to match CI. The CI artifacts include a SHA-256 checksum beside the executable. A prebuilt binary runs on its compatible platform without the Rust compiler or Python. The hierarchy scanner and figure generators still require Python.

Run [the parity check](../scripts/vlsit_test_rtl_backends.py) with Python and a working Rust compiler to compare both implementations and exercise fallback, missing-runtime and failure behavior. Add `--artifact-dir` to retain a tested platform binary and checksum outside the mirrored skills.
