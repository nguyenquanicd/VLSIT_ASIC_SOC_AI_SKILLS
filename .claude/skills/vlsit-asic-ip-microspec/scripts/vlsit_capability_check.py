"""Validate software-visible capability CSR mappings and observed bus reads."""

import argparse
import itertools
import json
import re
import sys
from pathlib import Path


def require(condition, message):
    if not condition:
        raise ValueError(message)


def uint(value, label, maximum=0xFFFFFFFF):
    if isinstance(value, str) and re.fullmatch(r"(?:[0-9]+|0[xX][0-9a-fA-F]+)", value):
        value = int(value, 16 if value.lower().startswith("0x") else 10)
    require(type(value) is int and 0 <= value <= maximum, f"{label}: expected unsigned value <= {maximum}")
    return value


def present(value):
    return isinstance(value, str) and bool(value.strip())


def options_for(item, parameter):
    if "range" in item:
        bounds = item["range"]
        require(isinstance(bounds, list) and len(bounds) == 2 and "options" not in item and "encoding" not in item,
                f"{parameter}: range needs [min, max] and direct encoding")
        lo, hi = (uint(value, parameter) for value in bounds)
        default = uint(item["default"], parameter)
        require(lo <= default <= hi, f"{parameter}: default outside the legal range")
        return default, {lo, hi, default}, {}, (lo, hi)
    options = item["options"]
    require(isinstance(options, list) and options and
            all(type(option) is int or present(option) for option in options),
            f"{parameter}: list legal options as integers or strings")
    require(len({str(option) for option in options}) == len(options), f"{parameter}: duplicate option")
    require(item["default"] in options and type(item["default"]) is not bool, f"{parameter}: default is not a legal option")
    encoding = item.get("encoding")
    if encoding is not None:
        require(set(encoding) == {str(option) for option in options}, f"{parameter}: encoding must cover every option")
    codes = {option: uint(encoding[str(option)] if encoding is not None else option, parameter) for option in options}
    require(len(set(codes.values())) == len(codes), f"{parameter}: options must have distinct encodings")
    return item["default"], set(options), codes, None


def contract(doc, spec_parameters=None):
    cap = doc["capabilities"]
    mode = cap["mode"]
    require(mode in ("local", "wrapper", "none"), "capabilities.mode must be local, wrapper or none")
    if mode == "none":
        require(present(cap.get("reason")) and present(cap.get("approved_by")),
                "mode none needs a reason and recorded user approval")
        require(not doc.get("registers") and not cap.get("parameters") and not cap.get("fixed"),
                "mode none cannot declare software-visible CSR or capability fields")
        return {}, {}
    if mode == "wrapper":
        require(present(cap.get("owner")), "wrapper mode needs a named CSR owner")
    require(cap.get("write_result", "ignored") in ("ignored", "rejected"), "invalid capability RO write response")
    parameters = cap["parameters"]
    require(isinstance(parameters, dict) and all(re.fullmatch(r"PARA_[A-Z0-9_]+", name) for name in parameters),
            "capabilities.parameters must map top-level PARA_ names")
    if spec_parameters is not None:
        missing = set(spec_parameters) - parameters.keys()
        unknown = parameters.keys() - set(spec_parameters)
        require(not (missing or unknown),
                f"section 8 capability inventory differs: missing {sorted(missing)}, unknown {sorted(unknown)}")

    fields, visible = {}, {}
    for name, item in parameters.items():
        if "internal_reason" in item:
            require(present(item["internal_reason"]) and "field" not in item, f"{name}: internal classification needs a reason")
            continue
        default, required, codes, bounds = options_for(item, name)
        field = item["field"]
        require(field not in fields and present(item.get("unit")), f"{name}: duplicate field or missing unit")
        fields[field] = (name, codes.get(default, default), max(codes.values()) if codes else max(required))
        visible[name] = (default, required, codes, bounds)
    for field, item in cap.get("fixed", {}).items():
        require(field not in fields and present(item.get("unit")), f"{field}: duplicate field or missing unit")
        value = uint(item["value"], field)
        fields[field] = (None, value, value)
    require(bool(fields), "software-visible IP needs at least one capability field")

    registers = {}
    offsets = set()
    for register in doc["registers"]:
        name = register["name"]
        offset = uint(register["offset"], name)
        require(offset % 4 == 0 and offset not in offsets and name not in registers, f"{name}: duplicate name or invalid/colliding offset")
        offsets.add(offset)
        registers[name] = (offset, register)
    layouts = {}
    for name in sorted({field.split(".")[0] for field in fields}):
        require(name in registers, f"{name}: capability register is missing")
        offset, register = registers[name]
        require(offset != 0 and (register.get("repeat") or {}).get("mode", "NONE").upper() == "NONE",
                f"{name}: capabilities must have fixed offsets outside VERSION (0x0)")
        for other_name, (base, other) in registers.items():
            repeat = other.get("repeat") or {}
            if repeat.get("mode", "NONE").upper() in ("FIXED", "PARAMETERIZED") and offset >= base:
                stride = uint(repeat.get("stride", 4), other_name)
                count = uint(repeat.get("max", repeat.get("count", 1)), other_name)
                require(stride > 0, f"{other_name}: invalid register stride")
                index, remainder = divmod(offset - base, stride)
                require(remainder != 0 or index >= count, f"{name}: address overlaps {other_name} bank")
        layout, occupied = {}, 0
        for field in register["fields"]:
            key = f"{name}.{field['name']}"
            require(field["type"] == "ro", f"{key}: capability register fields must be RO")
            bits = re.fullmatch(r"\[(\d+)(?::(\d+))?\]", field["bits"].strip())
            require(bits is not None, f"{key}: invalid bit range")
            hi, lo = int(bits[1]), int(bits[2] or bits[1])
            require(0 <= lo <= hi < 32, f"{key}: invalid bit range")
            mask = ((1 << (hi - lo + 1)) - 1) << lo
            require(not occupied & mask, f"{key}: overlapping field")
            occupied |= mask
            if field["name"] == "reserved":
                require(uint(field["reset"], key) == 0, f"{key}: reserved bits must read zero")
                continue
            require(key in fields and key not in layout, f"{key}: missing or duplicate capability mapping")
            source, default, maximum = fields[key]
            require(maximum <= (mask >> lo), f"{key}: encoding does not fit field")
            require(uint(field["reset"], key) == default, f"{key}: workbook reset must describe the encoded default")
            layout[key] = (source, default, mask, lo)
        layouts[offset] = layout
    mapped = set(itertools.chain.from_iterable(layouts.values()))
    require(mapped == fields.keys(), f"unknown capability fields: {sorted(fields.keys() - mapped)}")
    return visible, layouts


def check_observations(doc, evidence):
    visible, layouts = contract(doc)
    if not layouts:
        require(not evidence.get("runs"), "approved non-software IP has no capability runs")
        return
    defaults = {name: item[0] for name, item in visible.items()}
    write_result = doc["capabilities"].get("write_result", "ignored")
    seen = {name: set() for name in visible}
    run_ids, default_checked = set(), False
    for run in evidence["runs"]:
        run_id = run["id"]
        require(present(run_id) and run_id not in run_ids, "missing or duplicate build/run ID")
        run_ids.add(run_id)
        values = run["parameters"]
        require(values.keys() == visible.keys(), f"{run_id}: record the actual values of every software-visible parameter")
        default_checked |= values == defaults
        for name, value in values.items():
            _, required, _, bounds = visible[name]
            require(type(value) in (int, str) and (value in required if bounds is None else
                    type(value) is int and bounds[0] <= value <= bounds[1]), f"{run_id}: illegal {name}={value}")
            seen[name].add(value)
        words = {uint(address, run_id): access for address, access in run["registers"].items()}
        require(len(words) == len(run["registers"]) and words.keys() == layouts.keys(),
                f"{run_id}: missing, duplicate or unexpected capability CSR bus address")
        for address, layout in layouts.items():
            expected, mask = 0, 0
            for source, fixed, field_mask, lo in layout.values():
                code = fixed if source is None else visible[source][2].get(values[source], values[source])
                expected |= code << lo
                mask |= field_mask
            access = words[address]
            label = f"{run_id} CSR 0x{address:X}"
            require(access["write_result"] == write_result, f"{label}: expected RO write response {write_result}")
            written = uint(access["write"], label)
            require((written ^ expected) & mask == mask, f"{label}: the software write must challenge every capability bit")
            for phase in ("before", "after"):
                actual = uint(access[phase], label)
                require(actual == expected, f"{label} {phase}: read 0x{actual:X}; expected 0x{expected:X} from {values}")
    require(default_checked, "missing capability readback for the default build")
    for name, (_, required, _, _) in visible.items():
        missing = required - seen[name]
        require(not missing, f"{name}: missing capability readback for {sorted(missing, key=str)}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csr", type=Path)
    parser.add_argument("--results", type=Path, help="check measured bus results against the capability contract")
    args = parser.parse_args(argv)
    try:
        doc = json.loads(args.csr.read_text(encoding="utf-8-sig"))
        if args.results:
            check_observations(doc, json.loads(args.results.read_text(encoding="utf-8-sig")))
        else:
            contract(doc)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
        print(f"ERROR capability check: {error}", file=sys.stderr)
        return 1
    print("PASS capability check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
