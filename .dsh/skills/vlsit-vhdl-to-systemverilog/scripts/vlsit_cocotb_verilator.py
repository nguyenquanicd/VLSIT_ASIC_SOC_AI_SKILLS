#!/usr/bin/env python3
# Function: Build and run a cocotb test bench on Verilator (SV candidate) and GHDL (VHDL baseline).
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Build and run a cocotb test bench on Verilator (SV candidate) and GHDL (VHDL baseline).

Purpose
    Run the release cocotb test bench of a converted design on both sides, so that the
    candidate (SV on Verilator) and the baseline (VHDL on GHDL) produce comparable results
    (V2S-050, V2S-058). On Windows cocotb ships no libcocotbvpi_verilator library (a DLL cannot
    leave the vpi_* symbols unresolved), so `build` compiles the cocotb VPI sources into the
    Verilator executable. Background, error table and the sampling adapter:
    reference/vlsit_cocotb_verilator.md.

Usage
    python vlsit_cocotb_verilator.py doctor  [--python PY] [--cocotb-src DIR] [--msys2 DIR]
    python vlsit_cocotb_verilator.py vlt     --top TOP --out FILE.vlt
    python vlsit_cocotb_verilator.py build   --top TOP --build DIR --python PY --cocotb-src DIR
                                             [-F LIST]... [--src FILE]... [--param NAME=VALUE]...
                                             [--vflag ARG]... [--jobs N] [--msys2 DIR] [--dry-run]
    python vlsit_cocotb_verilator.py run     --sim verilator|ghdl --exe EXE --top TOP
                                             --module MOD --run-dir DIR --python PY
                                             [--pythonpath DIR]... [--filter REGEX]
                                             [--env NAME=VALUE]... [--generic NAME=VALUE]...
                                             [--ghdl-opt ARG]... [--msys2 DIR] [--dry-run]

    --python      the Python of the virtual environment where cocotb is installed
    --cocotb-src  the unpacked cocotb source distribution (contains share/lib/vpi/*.cpp); it
                  must be the same version as the installed package
    --msys2       MSYS2 root on Windows (default: VLSIT_MSYS2, then C:/msys64); the build and
                  the run are executed in its UCRT64 login shell
    --param       Verilator top parameter (-G), set at build time
    --generic     GHDL top generic, passed at run time as -gNAME=VALUE (GHDL needs lowercase -g)

Inputs
    The SV file list or sources, a cocotb top (the design top or a test top with the sampling
    adapter), the cocotb test module and its Python path.

Outputs
    build: <build>/build.sh (the exact commands) and <build>/Vtop[.exe].
    run:   <run-dir>/run.sh, the simulator log on stdout, <run-dir>/results.xml; the last line
           is 'RESULT tests=N failures=N errors=N' or 'RESULT NOT_RUN <reason>'.
    vlt:   a Verilator configuration file that makes every signal of TOP visible to cocotb
           (metacomments on a declaration list only reach its last name).

Exit codes
    0 success (run: all tests passed); 1 test failure or build error; 2 usage error;
    3 a required tool is missing (NOT_RUN, V2S-051).

Status: tested on Windows 11, MSYS2 UCRT64 (Verilator 5.050, GHDL 6.0.0, gcc 16.2),
cocotb 2.0.1. The Linux branch is written but untested.
"""
import argparse
import os
import platform
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

IS_WIN = platform.system() == 'Windows'
VPI_SOURCES = ['VpiImpl.cpp', 'VpiCbHdl.cpp', 'VpiObj.cpp', 'VpiIterator.cpp', 'VpiSignal.cpp']


def fail(msg, code=2):
    print(f'ERROR: {msg}', file=sys.stderr)
    sys.exit(code)


def msys_root(arg):
    for cand in (arg, os.environ.get('VLSIT_MSYS2'), 'C:/msys64'):
        if cand and Path(cand, 'usr/bin/bash.exe').is_file():
            return Path(cand)
    return None


def posix(p):
    """Path as seen by the MSYS2 shell (C:/x -> /c/x); unchanged elsewhere."""
    s = str(Path(p).resolve()).replace('\\', '/')
    if IS_WIN and len(s) > 1 and s[1] == ':':
        s = '/' + s[0].lower() + s[2:]
    return s


def winpath(p):
    return str(Path(p).resolve()).replace('\\', '/')


def cocotb_config(py, opt):
    r = subprocess.run([py, '-m', 'cocotb_tools.config', opt], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def run_shell(script_path, msys, dry):
    if dry:
        print(f'DRY-RUN: script written to {script_path}')
        return 0
    if IS_WIN:
        env = dict(os.environ, MSYSTEM='UCRT64', CHERE_INVOKING='1')
        env['PATH'] = f'{msys}/ucrt64/bin;{msys}/usr/bin;' + env.get('PATH', '')
        cmd = [str(msys / 'usr/bin/bash.exe'), '-lc', f'sh {shlex.quote(posix(script_path))}']
    else:
        env = dict(os.environ)
        cmd = ['sh', str(script_path)]
    return subprocess.run(cmd, env=env).returncode


def cmd_doctor(a):
    ok = True
    msys = msys_root(a.msys2) if IS_WIN else None
    if IS_WIN:
        print(f'MSYS2 UCRT64: {msys or "NOT FOUND (set --msys2 or VLSIT_MSYS2)"}')
        ok &= msys is not None
    for tool in ('verilator_bin', 'ghdl', 'g++', 'make'):
        found = shutil.which(tool) or (msys and next(
            (str(p) for p in (msys / 'ucrt64/bin' / f'{tool}.exe', msys / 'usr/bin' / f'{tool}.exe')
             if p.is_file()), None))
        print(f'{tool}: {found or "NOT FOUND"}')
        ok &= bool(found) or tool == 'ghdl'
    if a.python:
        ver = cocotb_config(a.python, '--version')
        print(f'cocotb: {ver or "NOT IMPORTABLE with " + a.python}')
        ok &= ver is not None
        if ver:
            print(f'cocotb lib dir: {cocotb_config(a.python, "--lib-dir")}')
    if a.cocotb_src:
        miss = [s for s in VPI_SOURCES if not Path(a.cocotb_src, 'share/lib/vpi', s).is_file()]
        print('cocotb VPI sources: ' + ('found' if not miss else f'missing {miss}'))
        ok &= not miss
    print('RESULT ' + ('PASS' if ok else 'NOT_RUN missing tools above'))
    return 0 if ok else 3


def cmd_vlt(a):
    Path(a.out).write_text('`verilator_config\n'
                           f'public_flat_rw -module "{a.top}" -var "*"\n', encoding='utf-8')
    print(f'written {a.out}')
    return 0


def cmd_build(a):
    msys = msys_root(a.msys2) if IS_WIN else None
    if IS_WIN and msys is None:
        print('RESULT NOT_RUN MSYS2 UCRT64 not found')
        return 3
    pkg = cocotb_config(a.python, '--share')
    libs = cocotb_config(a.python, '--lib-dir')
    if not pkg or not libs:
        print(f'RESULT NOT_RUN cocotb not importable with {a.python}')
        return 3
    vpi = Path(a.cocotb_src, 'share/lib/vpi')
    srcroot = Path(a.cocotb_src)
    if not all((vpi / s).is_file() for s in VPI_SOURCES):
        fail(f'cocotb VPI sources not found under {vpi}', 3)
    build = Path(a.build).resolve()
    build.mkdir(parents=True, exist_ok=True)
    (build / 'tmp').mkdir(exist_ok=True)
    msys_p = posix(msys) if msys else ''
    q = shlex.quote
    if IS_WIN:
        cflags = ('-fno-declone-ctor-dtor -O2 -DPLI_DLLISPEC= -DVERILATOR -DCOCOTBVPI_EXPORTS '
                  f'-D__STDC_FORMAT_MACROS -I{winpath(srcroot)} -I{winpath(srcroot / "share/include")} '
                  f'-I{winpath(vpi)}')
        ldflags = f'-L{winpath(libs)} -l:libgpi.dll -l:libgpilog.dll'
        vpi_src = [q(winpath(vpi / s)) for s in VPI_SOURCES]
        make_extra = 'CFG_LDFLAGS_DYNAMIC='
    else:
        cflags = '-O2 -DVERILATOR'
        ldflags = f'-Wl,-rpath,{libs} -L{libs} -lcocotbvpi_verilator'
        vpi_src = []
        make_extra = ''
    vflags = ['--cc', '--exe', '--vpi', '--timing', '--prefix', 'Vtop', '-o', 'Vtop',
              '-Mdir', q(posix(build)), '--top-module', a.top, '-O3', '--x-assign', 'fast',
              '--x-initial', 'fast', '-Wno-fatal', '-Wno-lint', '-Wno-style'] + list(a.vflag)
    vflags += [f'-G{p}' for p in a.param]
    srcs = []
    for f in a.F:
        srcs += ['-F', q(posix(f))]
    srcs += [q(posix(s)) for s in a.src]
    srcs.append(q(winpath(Path(pkg, 'lib/verilator/verilator.cpp')) if IS_WIN
                  else str(Path(pkg, 'lib/verilator/verilator.cpp'))))
    srcs += vpi_src
    lines = ['#!/bin/sh', '# Generated by vlsit_cocotb_verilator.py build', 'set -e']
    if IS_WIN:
        lines += [f'export PATH="{msys_p}/ucrt64/bin:{msys_p}/usr/bin:$PATH"',
                  f'export VERILATOR_ROOT="{msys_p}/ucrt64/share/verilator"',
                  f'TMP=$(cd {q(posix(build / "tmp"))} && pwd -W); export TMP TEMP="$TMP" TMPDIR="$TMP"']
    lines += ['verilator_bin ' + ' '.join(vflags) + ' \\',
              f'  -CFLAGS {q(cflags)} -LDFLAGS {q(ldflags)} \\',
              '  ' + ' '.join(srcs),
              f'make -C {q(posix(build))} -j{a.jobs} -f Vtop.mk OPT_FAST=-O2 OPT_SLOW=-O1 {make_extra}']
    script = build / 'build.sh'
    script.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    rc = run_shell(script, msys, a.dry_run)
    if a.dry_run:
        return 0
    exe = build / ('Vtop.exe' if IS_WIN else 'Vtop')
    print(f'RESULT {"PASS" if rc == 0 and exe.is_file() else "FAIL"} {exe}')
    return 0 if rc == 0 and exe.is_file() else 1


def cmd_run(a):
    msys = msys_root(a.msys2) if IS_WIN else None
    if IS_WIN and msys is None:
        print('RESULT NOT_RUN MSYS2 UCRT64 not found')
        return 3
    cfg = {k: cocotb_config(a.python, f'--{k}') for k in ('lib-dir', 'python-bin', 'libpython')}
    if not all(cfg.values()):
        print(f'RESULT NOT_RUN cocotb not importable with {a.python}')
        return 3
    run = Path(a.run_dir).resolve()
    (run / 'tmp').mkdir(parents=True, exist_ok=True)
    q = shlex.quote
    sep = ';' if IS_WIN else ':'
    libs = cfg['lib-dir']
    env = {'PYGPI_PYTHON_BIN': cfg['python-bin'], 'LIBPYTHON_LOC': cfg['libpython'],
           'COCOTB_TEST_MODULES': a.module, 'COCOTB_TOPLEVEL': a.top,
           'TOPLEVEL_LANG': 'vhdl' if a.sim == 'ghdl' else 'verilog',
           'COCOTB_RESULTS_FILE': 'results.xml'}
    if a.pythonpath:
        env['PYTHONPATH'] = sep.join(winpath(p) if IS_WIN else str(Path(p).resolve())
                                     for p in a.pythonpath)
    if a.filter:
        env['COCOTB_TEST_FILTER'] = a.filter
    for kv in a.env:
        k, _, v = kv.partition('=')
        env[k] = v
    lines = ['#!/bin/sh', '# Generated by vlsit_cocotb_verilator.py run', 'set -e']
    if IS_WIN:
        m = posix(msys)
        # The library folder must be in PATH in MSYS form: a C:/ entry splits at the colon.
        lines.append(f'export PATH="{posix(libs)}:{m}/ucrt64/bin:{m}/ucrt64/lib:{m}/usr/bin:'
                     '/c/windows/system32:/c/windows"')
    lines += [f'export {k}={q(v)}' for k, v in env.items()]
    lines.append(f'cd {q(posix(run))}')
    if IS_WIN:
        lines.append('TMP=$(cd tmp && pwd -W); export TMP TEMP="$TMP" TMPDIR="$TMP"')
    if a.sim == 'ghdl':
        vpi = Path(libs, 'libcocotbvpi_ghdl.dll' if IS_WIN else 'libcocotbvpi_ghdl.so')
        gens = ' '.join(q(f'-g{g}') for g in a.generic)
        opts = ' '.join(q(o) for o in a.ghdl_opt)
        lines.append(f'{q(posix(a.exe))} --vpi={q(winpath(vpi) if IS_WIN else str(vpi))} '
                     f'--ieee-asserts=disable {gens} {opts}')
    else:
        if a.generic:
            fail('--generic applies to GHDL; give Verilator parameters to build --param')
        lines.append(q(posix(a.exe)))
    script = run / 'run.sh'
    script.write_text('\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
    rc = run_shell(script, msys, a.dry_run)
    if a.dry_run:
        return 0
    res = run / 'results.xml'
    if not res.is_file():
        print(f'RESULT NOT_RUN no results.xml (simulator rc={rc})')
        return 1
    import xml.etree.ElementTree as ET
    root = ET.parse(res).getroot()
    cases = root.findall('.//testcase')
    failures = sum(1 for c in cases if c.find('failure') is not None)
    errors = sum(1 for c in cases if c.find('error') is not None)
    print(f'RESULT tests={len(cases)} failures={failures} errors={errors}')
    return 0 if cases and not failures and not errors else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    d = sub.add_parser('doctor')
    d.add_argument('--python')
    d.add_argument('--cocotb-src')
    d.add_argument('--msys2')
    v = sub.add_parser('vlt')
    v.add_argument('--top', required=True)
    v.add_argument('--out', required=True)
    b = sub.add_parser('build')
    b.add_argument('--top', required=True)
    b.add_argument('--build', required=True)
    b.add_argument('--python', required=True)
    b.add_argument('--cocotb-src', required=True)
    b.add_argument('-F', action='append', default=[])
    b.add_argument('--src', action='append', default=[])
    b.add_argument('--param', action='append', default=[])
    b.add_argument('--vflag', action='append', default=[])
    b.add_argument('--jobs', type=int, default=6)
    b.add_argument('--msys2')
    b.add_argument('--dry-run', action='store_true')
    r = sub.add_parser('run')
    r.add_argument('--sim', choices=['verilator', 'ghdl'], required=True)
    r.add_argument('--exe', required=True)
    r.add_argument('--top', required=True)
    r.add_argument('--module', required=True)
    r.add_argument('--run-dir', required=True)
    r.add_argument('--python', required=True)
    r.add_argument('--pythonpath', action='append', default=[])
    r.add_argument('--filter')
    r.add_argument('--env', action='append', default=[])
    r.add_argument('--generic', action='append', default=[])
    r.add_argument('--ghdl-opt', action='append', default=[])
    r.add_argument('--msys2')
    r.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if a.cmd == 'build' and not (a.F or a.src):
        fail('build needs -F or --src')
    return {'doctor': cmd_doctor, 'vlt': cmd_vlt, 'build': cmd_build, 'run': cmd_run}[a.cmd](a)


if __name__ == '__main__':
    sys.exit(main())
