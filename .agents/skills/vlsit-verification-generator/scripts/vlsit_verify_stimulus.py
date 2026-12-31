"""Recognize explicit stimulus overrides in frozen build inputs and commands."""

import re


SV_SUFFIXES = {'.sv', '.svh', '.v', '.vh'}
SIM_SCRIPT_SUFFIXES = {'.tcl', '.do', '.sim', '.cmd', '.sh', '.ps1', '.bat'}
SV_TOKEN = re.compile(r'//[^\r\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"', re.S)
SV_OVERRIDE = re.compile(r'\bforce\s+(?=[\w$\\{])|\b(?:uvm_hdl_force|uvm_hdl_force_time|uvm_hdl_deposit)\s*\(')
SIM_OVERRIDE = re.compile(r"""(?:^|[;'"&])\s*(?:force(?:\s+-\S+)*\s+\S|deposit\s+\S)""", re.I | re.M)
IDENT = r'[A-Za-z_$][\w$]*'
SV_NAME = re.compile(rf'{IDENT}(?:\.{IDENT})*\Z')


def blank_sv(match):
    """Keep source locations when removing comments and string literals."""
    return re.sub(r'[^\r\n]', ' ', match.group())


def source_overrides(path, text, suffix, dut_instance='', top_inputs=None):
    """Yield path:line for explicitly recognizable overrides."""
    if suffix in SV_SUFFIXES:
        source = SV_TOKEN.sub(blank_sv, text)
        offsets = [m.start() for m in SV_OVERRIDE.finditer(source)]
        if dut_instance:
            # Recognize procedural writes through the declared path or its leaf
            # name. Model alternate aliases in the reviewed exception inventory.
            instance = re.escape(dut_instance)
            leaf = re.escape(dut_instance.rsplit('.', 1)[-1])
            select = r'(?:\s*\[[^\r\n\]]*\])*'
            writes = re.compile(
                rf'(?m)(?:^\s*|[;:]\s*|\bbegin\s+)(?:(?:\$root\s*\.\s*)?{instance}|{leaf})'
                rf'(?P<target>(?:\s*\.\s*{IDENT}{select})+)\s*(?:<=|=(?!=))'
            )
            for match in writes.finditer(source):
                names = re.findall(rf'\.\s*({IDENT}){select}', match['target'])
                if len(names) > 1 or (top_inputs is not None and names[0] not in top_inputs):
                    offsets.append(match.start('target'))
    elif suffix in SIM_SCRIPT_SUFFIXES:
        offsets = [m.start() for m in SIM_OVERRIDE.finditer(text)]
    else:
        return set()
    return {f'{path}:{text.count(chr(10), 0, offset) + 1}' for offset in offsets}


def command_overrides(command):
    return source_overrides('command', command, '.tcl')


def supported_source(suffix):
    return suffix in SV_SUFFIXES or suffix in SIM_SCRIPT_SUFFIXES
