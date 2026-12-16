#!/usr/bin/env python3
# Function: Differential simulation of a VHDL entity (GHDL) against its SystemVerilog translation (Verilator).
# Author: VLSI Technology
# GitHub: https://github.com/nguyenquanicd/VLSIT_ASIC_SOC_AI_SKILLS
"""Differential simulation of a VHDL entity (GHDL) against its SystemVerilog translation (Verilator).

Purpose : drive identical pseudo-random cycle stimuli into the VHDL baseline and the SV candidate
          and compare every output bit at a fixed sampling point of every cycle.
Usage   : python vlsit_diffsim.py <spec.json> <work_dir>
Tools   : GHDL and Verilator. Found through VLSIT_GHDL / VLSIT_VERILATOR, else PATH. On Windows an
          MSYS2 UCRT64 installation (VLSIT_MSYS2, else derived from the GHDL path or the usual
          folders) is used to build the Verilator model inside a UCRT64 login shell.
Spec keys (JSON):
  vhdl_lib, vhdl_entity, vhdl_generics {name: vhdl literal}, vhdl_work_dir (GHDL library directory
    of the analyzed baseline), vhdl_uses [..], ghdl_opts [..], ghdl_run_opts [..]
  sv_module, sv_params {name: value}, sv_files [..], sv_defines [..] (Verilator options),
    sv_ties [{"sv": port, "value": expr}] (inputs present only in SV), sv_run_args [..]
  clock {"vhdl": name, "sv": name}; reset {"vhdl": name, "sv": name, "active": "0"|"1"}
  ports [{"vhdl": name, "sv": name, "dir": "in"|"out", "w": bits, ...}]
    inputs : "p1" probability of a 1 bit, "choices" [ints] (with "elem_w" per element), "hold"
             probability of keeping the previous value, "change_at_reset" (constant between resets),
             "vhdl_actual" / "sv_actual" glue expression connected instead of in_<k>
    outputs: "qual": <sv name of a 1-bit output>: compared only in cycles where that VHDL output is 1
    both   : "vhdl_parts" [element expressions, MSB first] map a VHDL array port to one SV vector
             (1-bit parts are scalars unless "part_vec": true)
  vhdl_signals [{"name","type"}], vhdl_glue [..], sv_signals [..], sv_glue [..]: glue logic computed
    from in_<k> and out_<k> (for example a register-write sequencer); vhdl_reset_actual: VHDL actual
    of the reset port instead of <reset>_tb (for example a glue-synchronized reset)
  cycles (2000), reset_cycles (3), mid_resets (2), seed (1)
  settle_cycles (0): outputs of the first N cycles are not compared (counted as excluded): before
    the first clock edge an asynchronously reset SV register has not seen a reset event
  config_assert_check (default: true when ghdl_run_opts disables assertions): first run the VHDL
    model for 1 ns with assertions at failure level, so that configuration asserts of the source
    (generic constraints) stop an illegal configuration instead of passing silently
  activity [{"port": <sv output>, "min_cycles": n} | {"port": ..., "min_rises": n}]: evidence that
    the design did work, counted on the VHDL trace (bit 0 of the port). If a criterion is not met,
    the result is NOT_RUN even with 0 mismatches
  probe {"from": k0, "to": k1, "signals": [{"name", "vhdl": "/tb_diff/dut/...", "sv":
    "dut.u_x.w_y", "enum_map": {..}}]}: internal signals of both models in a cycle window; writes
    probe_vhdl.vcd, probe_sv.txt and probe_diff.txt (earliest differing signal, see
    vlsit_vcd_trace.py)
Outputs : <work_dir>/stim.txt, vectors.txt (VHDL trace), result.txt, logs. Prints one status line:
          PASS, FAIL or NOT_RUN followed by the RESULT line.
Exit    : 0 PASS, 1 FAIL or tool error, 2 bad arguments, 3 NOT_RUN (activity not met).
Notes   : VHDL bits that are not '0'/'1' (U, X, Z, ...) are excluded from comparison and counted.
          Inputs change at 10k ns, outputs are sampled at 10k+4 ns, the rising edge is at 10k+5 ns.
"""
import glob
import json
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import vlsit_vcd_trace  # noqa: E402

WIN = os.name == 'nt'


def find_msys():
    cand = [os.environ.get('VLSIT_MSYS2')]
    g = os.environ.get('VLSIT_GHDL') or shutil.which('ghdl')
    if g and '/ucrt64/bin' in g.replace('\\', '/').lower():
        cand.append(g.replace('\\', '/').lower().split('/ucrt64/bin')[0])
    cand += ['C:/msys64', str(Path.home() / 'Tools' / 'msys64'), str(Path.home() / 'msys64')]
    for c in cand:
        if c and Path(c, 'ucrt64', 'bin').is_dir():
            return str(c).replace('\\', '/')
    return None


MSYS = find_msys() if WIN else None


def tool(env_name, names):
    v = os.environ.get(env_name)
    if v:
        return v
    if MSYS:
        for n in names:
            p = Path(MSYS, 'ucrt64', 'bin', n + '.exe')
            if p.exists():
                return str(p)
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


GHDL = tool('VLSIT_GHDL', ['ghdl'])
VERILATOR = tool('VLSIT_VERILATOR', ['verilator_bin', 'verilator'])


def env():
    e = dict(os.environ)
    if MSYS:
        # Only the MSYS2 UCRT64 toolchain and the Windows system folders: other MinGW copies on the
        # inherited PATH (for example Git for Windows) break the Verilator C++ link.
        e['PATH'] = ';'.join([MSYS + '/ucrt64/bin', MSYS + '/usr/bin', 'C:/windows/system32', 'C:/windows'])
        e['VERILATOR_ROOT'] = MSYS + '/ucrt64/share/verilator'
    return e


def run(cmd, cwd, log):
    with open(log, 'w', encoding='utf-8') as h:
        return subprocess.run(cmd, cwd=cwd, stdout=h, stderr=subprocess.STDOUT, env=env()).returncode


def gen_stimuli(spec):
    rnd = random.Random(spec.get('seed', 1))
    n = spec.get('cycles', 2000)
    rc = spec.get('reset_cycles', 3)
    mids = sorted(rnd.sample(range(rc + 10, max(rc + 11, n - 5)),
                             min(spec.get('mid_resets', 2), max(0, n - rc - 15))))
    ins = [p for p in spec['ports'] if p['dir'] == 'in']
    rows = []
    for k in range(n):
        rst_active = k < rc or any(m <= k < m + 2 for m in mids)
        vals = []
        for i, p in enumerate(ins):
            if rows and p.get('change_at_reset') and not rst_active:
                vals.append(rows[-1][1][i])
            elif rows and 'hold' in p and not p.get('change_at_reset') and rnd.random() < p['hold']:
                vals.append(rows[-1][1][i])
            elif p.get('choices') and p.get('elem_w'):
                ew = p['elem_w']
                vals.append(''.join(format(rnd.choice(p['choices']), '0%db' % ew) for _ in range(p['w'] // ew)))
            elif p.get('choices'):
                vals.append(format(rnd.choice(p['choices']), '0%db' % p['w']))
            else:
                p1 = p.get('p1', 0.5)
                vals.append(''.join('1' if rnd.random() < p1 else '0' for _ in range(p['w'])))
        rows.append(('1' if rst_active else '0', vals))
    return rows


def _parts(p, sig, i):
    pw = p['w'] // len(p['vhdl_parts'])
    out = []
    for j, part in enumerate(p['vhdl_parts']):
        hi = p['w'] - 1 - j * pw
        out.append(f"{part} => {sig}_{i}({hi})" if pw == 1 and not p.get('part_vec')
                   else f"{part} => {sig}_{i}({hi} downto {hi - pw + 1})")
    return out


def vhdl_tb(spec, n):
    ins = [p for p in spec['ports'] if p['dir'] == 'in']
    outs = [p for p in spec['ports'] if p['dir'] == 'out']
    clk = spec.get('clock', {}).get('vhdl')
    rst = spec.get('reset')
    gm = ', '.join(f"{k} => {v}" for k, v in spec.get('vhdl_generics', {}).items())
    L = ['library ieee; use ieee.std_logic_1164.all; use std.textio.all;',
         f"library {spec['vhdl_lib']}; use {spec['vhdl_lib']}.all;"]
    L += [f"use {u};" for u in spec.get('vhdl_uses', [])]
    L += ['entity tb_diff is end;', 'architecture sim of tb_diff is',
          '  function s2c(b : std_logic) return character is begin',
          "    case b is when '0' => return '0'; when '1' => return '1'; when 'U' => return 'U';",
          "      when 'X' => return 'X'; when 'Z' => return 'Z'; when others => return 'W'; end case; end;",
          '  procedure wv(l : inout line; v : std_logic_vector) is begin',
          "    for i in v'range loop write(l, s2c(v(i))); end loop; write(l, ' '); end;",
          '  procedure rv(l : inout line; v : out std_logic_vector) is variable c : character; begin',
          "    for i in v'range loop read(l, c); if c = '1' then v(i) := '1'; else v(i) := '0'; end if; end loop;",
          '    read(l, c); end;']
    L += [f"  signal {p['name']} : {p['type']};" for p in spec.get('vhdl_signals', [])]
    if clk:
        L.append(f"  signal {clk}_tb : std_logic := '0';")
    if rst:
        L.append(f"  signal {rst['vhdl']}_tb : std_logic;")
    L += [f"  signal in_{i} : std_logic_vector({p['w']-1} downto 0);" for i, p in enumerate(ins)]
    L += [f"  signal out_{i} : std_logic_vector({p['w']-1} downto 0);" for i, p in enumerate(outs)]
    L.append('begin')
    L += spec.get('vhdl_glue_in', [])
    pm = []
    for i, p in enumerate(ins):
        if p.get('glue'):
            continue
        if p.get('vhdl_parts'):
            pm += _parts(p, 'in', i)
            continue
        tgt = f"in_{i}" if p['w'] > 1 or p.get('vec') else f"in_{i}(0)"
        pm.append(f"{p['vhdl']} => {p.get('vhdl_actual', tgt)}")
    for i, p in enumerate(outs):
        if p.get('glue'):
            continue
        if p.get('vhdl_parts'):
            pm += _parts(p, 'out', i)
            continue
        tgt = f"out_{i}" if p['w'] > 1 or p.get('vec') else f"out_{i}(0)"
        pm.append(f"{p['vhdl']} => {tgt}")
    if clk:
        pm.append(f"{clk} => {clk}_tb")
    if rst:
        pm.append(f"{rst['vhdl']} => {spec.get('vhdl_reset_actual', rst['vhdl'] + '_tb')}")
    pm += spec.get('vhdl_extra_map', [])
    L.append(f"  dut: entity {spec['vhdl_lib']}.{spec['vhdl_entity']}")
    if gm:
        L.append(f"    generic map ({gm})")
    L.append('    port map (' + ', '.join(pm) + ');')
    L += [f"  {g}" for g in spec.get('vhdl_glue', [])]
    L += ['  process', '    file fi : text open read_mode is "stim.txt";',
          '    file fo : text open write_mode is "vectors.txt";',
          '    variable li, lo : line; variable c : character;']
    L += [f"    variable vi_{i} : std_logic_vector({p['w']-1} downto 0);" for i, p in enumerate(ins)]
    L += ['  begin', f'    for k in 0 to {n-1} loop', '      readline(fi, li);', '      read(li, c);']
    if rst:
        act = rst.get('active', '0')
        ina = '1' if act == '0' else '0'
        L.append(f"      if c = '1' then {rst['vhdl']}_tb <= '{act}'; else {rst['vhdl']}_tb <= '{ina}'; end if;")
    L.append('      read(li, c);')
    L += [f"      rv(li, vi_{i}); in_{i} <= vi_{i};" for i in range(len(ins))]
    if clk:
        L.append(f"      {clk}_tb <= '0';")
    L.append('      wait for 4 ns;')
    L += [f"      wv(lo, out_{i});" for i in range(len(outs))]
    L.append('      writeline(fo, lo);')
    L.append(f"      wait for 1 ns; {clk}_tb <= '1'; wait for 5 ns;" if clk else '      wait for 6 ns;')
    L += ['    end loop;', '    wait;', '  end process;', 'end;']
    return '\n'.join(L) + '\n'


def sv_tb(spec, n):
    ins = [p for p in spec['ports'] if p['dir'] == 'in']
    outs = [p for p in spec['ports'] if p['dir'] == 'out']
    clk = spec.get('clock', {}).get('sv')
    rst = spec.get('reset')
    probe = spec.get('probe')
    L = ['`timescale 1ns/1ps', 'module tb_diff;']
    if clk:
        L.append(f"  logic {clk} = 1'b0;")
    if rst:
        # Start inactive so that the active value of cycle 0 is an edge for asynchronous resets.
        L.append(f"  logic {rst['sv']} = 1'b{'1' if rst.get('active', '0') == '0' else '0'};")
    L += [f"  logic [{p['w']-1}:0] in_{i};" for i, p in enumerate(ins)]
    for i, p in enumerate(outs):
        L += [f"  logic [{p['w']-1}:0] out_{i};", f"  logic [{p['w']-1}:0] exp_{i};",
              f"  logic [{p['w']-1}:0] msk_{i};"]
    L += [f"  {s};" for s in spec.get('sv_signals', [])]
    L += spec.get('sv_glue', [])
    pm = []
    if clk:
        pm.append(f".{clk}({clk})")
    if rst:
        pm.append(f".{rst['sv']}({rst['sv']})")
    pm += [f".{t['sv']}({t['value']})" for t in spec.get('sv_ties', [])]
    pm += [f".{p['sv']}({p.get('sv_actual', f'in_{i}')})" for i, p in enumerate(ins) if not p.get('sv_glue')]
    pm += [f".{p['sv']}(out_{i})" for i, p in enumerate(outs) if not p.get('sv_glue')]
    pm += spec.get('sv_extra_map', [])
    prm = ', '.join(f".{k}({v})" for k, v in spec.get('sv_params', {}).items())
    L.append(f"  {spec['sv_module']} " + (f"#({prm}) " if prm else '') + 'dut (' + ', '.join(pm) + ');')
    L += ['  integer fi, fo, fp, r, k, errs, xbits, chk, qskip; string tok;', '  initial begin',
          '    fi = $fopen("stim.txt", "r"); fo = $fopen("vectors.txt", "r");']
    if probe:
        L.append('    fp = $fopen("probe_sv.txt", "w");')
    L += ['    errs = 0; xbits = 0; chk = 0; qskip = 0;', f'    for (k = 0; k < {n}; k++) begin',
          '      r = $fscanf(fi, "%s", tok);']
    if rst:
        act = rst.get('active', '0')
        ina = '1' if act == '0' else '0'
        L.append(f"      {rst['sv']} = (tok == \"1\") ? 1'b{act} : 1'b{ina};")
    L += [f'      r = $fscanf(fi, "%b", in_{i});' for i in range(len(ins))]
    if clk:
        L.append(f"      {clk} = 1'b0;")
    L.append('      #4;')
    if probe:
        sigs = probe['signals']
        fmt = ' '.join(f"{s['name']}=" + ('%s' if s.get('enum_map') is not None or s.get('sv_fmt') == 's' else '%b')
                       for s in sigs)
        args = ', '.join(s['sv'] + ('.name()' if s.get('enum_map') is not None and '.name()' not in s['sv'] else '')
                         for s in sigs)
        L.append(f"      if (k >= {probe['from']} && k <= {probe['to']}) $fwrite(fp, \"%0d {fmt}\\n\", k, {args});")
    for i, p in enumerate(outs):
        L += [f'      r = $fscanf(fo, "%s", tok);', f"      for (int b = 0; b < {p['w']}; b++) begin",
              f"        msk_{i}[{p['w']-1}-b] = (tok[b] == \"0\" || tok[b] == \"1\");",
              f"        exp_{i}[{p['w']-1}-b] = (tok[b] == \"1\");", '      end']
    sv_idx = {p['sv']: i for i, p in enumerate(outs)}
    settle = spec.get('settle_cycles', 0)
    for i, p in enumerate(outs):
        if settle:
            L.append(f"      if (k < {settle}) msk_{i} = '0;")
        if p.get('qual'):
            q = sv_idx[p['qual']]
            L.append(f"      if (!(exp_{q}[0] && msk_{q}[0])) begin qskip += $countones(msk_{i}); msk_{i} = '0; end")
        L += [f"      xbits += {p['w']} - $countones(msk_{i}); chk += $countones(msk_{i});",
              f"      if (((out_{i} ^ exp_{i}) & msk_{i}) != '0) begin",
              f"        errs++; if (errs <= 20) $display(\"MISMATCH cycle %0d port {p['sv']} exp=%b got=%b mask=%b\", k, exp_{i}, out_{i}, msk_{i});",
              '      end']
    L.append(f"      #1 {clk} = 1'b1; #5;" if clk else '      #6;')
    L += ['    end',
          '    $display("RESULT cycles=%0d checked_bits=%0d excluded_bits=%0d qual_skipped_bits=%0d mismatches=%0d", k, chk, xbits - qskip, qskip, errs);']
    if probe:
        L.append('    $fclose(fp);')
    L += ['    $finish;', '  end', 'endmodule']
    return '\n'.join(L) + '\n'


def activity(spec, wd):
    """Return a list of unmet activity criteria, evaluated on the VHDL trace."""
    crit = spec.get('activity', [])
    if not crit:
        return []
    outs = [p['sv'] for p in spec['ports'] if p['dir'] == 'out']
    cnt = {c['port']: [0, 0, '0'] for c in crit}
    idx = {c['port']: outs.index(c['port']) for c in crit}
    with open(wd / 'vectors.txt', encoding='utf-8') as h:
        for line in h:
            f = line.split()
            for name, i in idx.items():
                b = f[i][-1]
                c = cnt[name]
                c[0] += b == '1'
                c[1] += b == '1' and c[2] != '1'
                c[2] = b
    miss = []
    for c in crit:
        got = cnt[c['port']]
        if 'min_cycles' in c and got[0] < c['min_cycles']:
            miss.append(f"{c['port']} high {got[0]} < {c['min_cycles']} cycles")
        if 'min_rises' in c and got[1] < c['min_rises']:
            miss.append(f"{c['port']} rises {got[1]} < {c['min_rises']}")
    return miss


def build_sv(spec, wd):
    vcmd = [VERILATOR, '--binary', '--timing', '-Wno-fatal', '-Wno-lint', '-Wno-style'] + spec.get('sv_defines', [])
    vcmd += ['--top-module', 'tb_diff', '-j', '4', '--Mdir', 'obj_dir', 'tb_diff.sv', '-f', 'sv_files.f']
    # The file list goes through a command file: a whole-design list overflows the Windows command line.
    (wd / 'sv_files.f').write_text('\n'.join(spec['sv_files']) + '\n', encoding='utf-8')
    if not MSYS:
        return run(vcmd, wd, wd / 'verilator.log')
    # gcc 16 at -Os references the unified C4 std::string constructor that the MSYS2 libstdc++ does
    # not export; decloning off keeps the C1/C2 references. The build runs in a UCRT64 login shell:
    # a plain Windows process environment links against a mismatched libstdc++.
    vcmd[1:1] = ['-CFLAGS', '-fno-declone-ctor-dtor']

    def q(a):
        return "'" + str(a).replace("'", "'\\''") + "'"
    script = ('export VERILATOR_ROOT=' + q(MSYS + '/ucrt64/share/verilator') + '; cd '
              + q(str(wd.resolve()).replace('\\', '/')) + ' && ' + ' '.join(q(str(a).replace('\\', '/')) for a in vcmd))
    be = env()
    be['MSYSTEM'] = 'UCRT64'
    be['CHERE_INVOKING'] = '1'
    with open(wd / 'verilator.log', 'w', encoding='utf-8') as h:
        return subprocess.run([MSYS + '/usr/bin/bash.exe', '-lc', script], stdout=h,
                              stderr=subprocess.STDOUT, env=be).returncode


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    if not GHDL or not VERILATOR:
        print('NOT_RUN tool missing: ' + ', '.join(n for n, t in (('GHDL', GHDL), ('Verilator', VERILATOR)) if not t))
        return 3
    spec = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    wd = Path(sys.argv[2])
    wd.mkdir(parents=True, exist_ok=True)
    n = spec.get('cycles', 2000)
    with open(wd / 'stim.txt', 'w', newline='\n', encoding='utf-8') as h:
        for rst, vals in gen_stimuli(spec):
            h.write(rst + ' ' + ' '.join(vals) + ' \n')
    (wd / 'tb_diff.vhd').write_text(vhdl_tb(spec, n), encoding='utf-8')
    (wd / 'tb_diff.sv').write_text(sv_tb(spec, n), encoding='utf-8')
    opts = spec.get('ghdl_opts', ['--std=93c', '-fsynopsys', '-fexplicit', '-frelaxed', '--ieee=synopsys'])
    libs = [f"-P{spec['vhdl_work_dir']}"]
    if run([GHDL, '-a'] + opts + libs + ['--work=work', 'tb_diff.vhd'], wd, wd / 'ghdl_a.log'):
        print('FAIL ghdl analyze, see ghdl_a.log'); return 1
    if run([GHDL, '-e'] + opts + libs + ['--work=work', 'tb_diff'], wd, wd / 'ghdl_e.log'):
        print('FAIL ghdl elaborate, see ghdl_e.log'); return 1
    ropts = spec.get('ghdl_run_opts', [])
    if spec.get('config_assert_check', any('assert-level=none' in o for o in ropts)):
        if run([GHDL, '-r'] + opts + libs + ['--work=work', 'tb_diff', '--ieee-asserts=disable',
                                              '--assert-level=failure', '--stop-time=1ns'], wd, wd / 'ghdl_cfg.log'):
            print('FAIL configuration assertion at time 0, see ghdl_cfg.log'); return 1
    probe = spec.get('probe')
    if probe:
        (wd / 'probe.opt').write_text('$ version 1.1\n' + ''.join(s['vhdl'] + '\n' for s in probe['signals']), encoding='utf-8')
        ropts = ropts + ['--vcd=probe_vhdl.vcd', '--vcd-enums', '--read-wave-opt=probe.opt']
    if run([GHDL, '-r'] + opts + libs + ['--work=work', 'tb_diff', '--ieee-asserts=disable'] + ropts, wd, wd / 'ghdl_r.log'):
        print('FAIL ghdl run, see ghdl_r.log'); return 1
    if build_sv(spec, wd):
        print('FAIL verilator build, see verilator.log'); return 1
    exe = next((p for p in (wd / 'obj_dir' / 'Vtb_diff.exe', wd / 'obj_dir' / 'Vtb_diff') if p.exists()), None)
    if exe is None:
        print('FAIL verilator build produced no executable'); return 1
    rc = run([str(exe)] + spec.get('sv_run_args', []), wd, wd / 'sv_run.log')
    out = (wd / 'sv_run.log').read_text(encoding='utf-8', errors='replace')
    res = [l for l in out.splitlines() if l.startswith(('RESULT', 'MISMATCH'))]
    last = [l for l in res if l.startswith('RESULT')]
    ok = bool(last) and last[-1].endswith('mismatches=0') and rc == 0
    miss = activity(spec, wd) if ok else []
    if miss:
        res.append('ACTIVITY NOT MET: ' + '; '.join(miss))
    (wd / 'result.txt').write_text('\n'.join(res) + '\n', encoding='utf-8')
    if probe:
        mp = {s['name']: {'vhdl': s['vhdl'], 'enum_map': s.get('enum_map')} for s in probe['signals']}
        stdout = sys.stdout
        with open(wd / 'probe_diff.txt', 'w', encoding='utf-8') as h:
            sys.stdout = h
            try:
                vlsit_vcd_trace.diff(str(wd / 'probe_vhdl.vcd'), str(wd / 'probe_sv.txt'), mp)
            finally:
                sys.stdout = stdout
    status = 'NOT_RUN' if miss else ('PASS' if ok else 'FAIL')
    print(status + ' ' + (last[-1] if last else 'no RESULT line') + (' | ' + '; '.join(miss) if miss else ''))
    for l in res[:5]:
        if l.startswith('MISMATCH'):
            print(l)
    return 3 if miss else (0 if ok else 1)


if __name__ == '__main__':
    sys.exit(main())
