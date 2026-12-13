#!/usr/bin/env python3
# Function: Build the native RTL snapshot tool and verify both launcher backends.
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS

import argparse
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
RUST_TOOL = "vlsit_rtl_prepare"
PYTHON_TOOL = "vlsit_rtl_hier.py"
WINDOWS = os.name == "nt"


def package_binary(directory):
    system = {"Windows": "windows", "Linux": "linux", "Darwin": "macos"}[platform.system()]
    machine = (os.environ.get("PROCESSOR_ARCHITEW6432") or platform.machine()).lower()
    arch = {"amd64": "x86_64", "x86_64": "x86_64", "arm64": "aarch64", "aarch64": "aarch64"}[machine]
    binary = directory / f"{system}-{arch}" / (RUST_TOOL + (".exe" if WINDOWS else ""))
    binary.parent.mkdir(parents=True, exist_ok=True)
    if binary.exists():
        raise FileExistsError(binary)
    link_options = ["-C", "target-feature=+crt-static"] if WINDOWS else []
    subprocess.run(["rustc", "--edition=2021", "-O", *link_options, str(HERE / (RUST_TOOL + ".rs")),
                    "-o", str(binary)], check=True)
    return binary


def launch(scripts, package, backend, source, destination, expected_code, selected):
    if WINDOWS:
        command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                   str(scripts / "vlsit_run.ps1")]
    else:
        command = ["sh", str(scripts / "vlsit_run.sh")]
    result = subprocess.run(command + ["--backend", backend, "--python", PYTHON_TOOL,
                                      "--rust", RUST_TOOL, "--", str(source), "--prepare",
                                      str(destination)],
                            env=dict(os.environ, VLSIT_BIN_DIR=str(package)), capture_output=True,
                            encoding="utf-8", errors="replace")
    backend_lines = [line for line in result.stderr.splitlines() if line.startswith("backend: ")]
    matches_selection = (len(backend_lines) == 1 and backend_lines[0].startswith(f"backend: {selected} (")
                         if selected else not backend_lines)
    if result.returncode != expected_code or not matches_selection:
        raise AssertionError(f"{backend} returned {result.returncode}, expected {expected_code}\n"
                             f"{result.stdout}\n{result.stderr}")
    return result


def snapshot(folder):
    return {path.relative_to(folder): path.read_bytes() for path in folder.rglob("*") if path.is_file()}


def compare_backends(work, package):
    source = work / "rtl with spaces"
    (source / "include").mkdir(parents=True)
    line = b'`include "include/defs.SVH" // Unicode and invalid byte: \xc3\xa9\xff\r\n'
    body = b'module/* gap */top;\rstring s="http://abc /*literal*/ \\"";\nwire \\id//keep ; /*\r\nabc*/\nendmodule\n'
    (source / "top.sv").write_bytes(line + body)
    (source / "include" / "defs.SVH").write_bytes(b"`define WIDTH 32 // header\r\n")
    (source / "filelist.txt").write_bytes(b"top.sv\n")
    before = snapshot(source)
    masked_line = line[:line.index(b"//")] + b" " * (len(line) - line.index(b"//") - 2) + b"\r\n"
    expected = {Path("top.sv"): masked_line + body.replace(b"/* gap */", b" " * 9)
                .replace(b"/*\r\nabc*/", b"  \r\n     "),
                Path("include/defs.SVH"): b"`define WIDTH 32          \r\n"}
    for backend, selected in (("python", "python"), ("rust", "rust"), ("auto", "python")):
        destination = work / f"clean {backend}"
        launch(HERE, package, backend, source, destination, 0, selected)
        assert snapshot(destination) == expected, f"incorrect {backend} output"
        launch(HERE, package, backend, source, destination, 2, selected)
        assert snapshot(destination) == expected, f"{backend} modified an existing snapshot"
        launch(HERE, package, backend, source, source / "forbidden", 2, selected)
    assert snapshot(source) == before, "original RTL changed"
    assert not (source / "forbidden").exists()

    broken = work / "broken"
    broken.mkdir()
    (broken / "bad.vh").write_bytes(b"module top; /*/")
    for backend in ("python", "rust", "auto"):
        result = launch(HERE, package, backend, broken, work / f"failed {backend}",
                        2, "python" if backend == "auto" else backend)
        assert "unterminated block comment" in result.stderr
        if backend == "auto":
            assert "backend: rust" not in result.stderr, "the launcher retried a failed operation"

    # A local locator that reports unavailable exercises automatic native fallback.
    isolated = work / "no python"
    isolated.mkdir()
    extension = "ps1" if WINDOWS else "sh"
    shutil.copyfile(HERE / f"vlsit_run.{extension}", isolated / f"vlsit_run.{extension}")
    shutil.copyfile(HERE / PYTHON_TOOL, isolated / PYTHON_TOOL)
    (isolated / f"vlsit_find_python.{extension}").write_text("exit 3\n", encoding="utf-8")
    launch(isolated, package, "auto", source, work / "fallback", 0, "rust")
    assert snapshot(work / "fallback") == expected
    launch(isolated, package, "python", source, work / "forced unavailable", 3, None)
    launch(isolated, work / "missing package", "auto", source, work / "unavailable", 3, None)
    assert not (work / "forced unavailable").exists() and not (work / "unavailable").exists()


def main():
    parser = argparse.ArgumentParser(description="Build and test the native RTL snapshot backend.")
    parser.add_argument("--artifact-dir", type=Path, help="keep the verified binary and checksum here")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="vlsit-backends-") as directory:
        work = Path(directory)
        package = (args.artifact_dir or work / "package").resolve()
        binary = package_binary(package)
        compare_backends(work, package)
        if args.artifact_dir:
            digest = hashlib.sha256(binary.read_bytes()).hexdigest()
            checksum = binary.with_name(binary.name + ".sha256")
            with checksum.open("x", encoding="utf-8") as output:
                output.write(f"{digest}  {binary.name}\n")
            print(f"Verified artifact: {binary}")
        print("RESULT: PASS (Python/Rust parity, launcher selection and failure handling)")


if __name__ == "__main__":
    main()
