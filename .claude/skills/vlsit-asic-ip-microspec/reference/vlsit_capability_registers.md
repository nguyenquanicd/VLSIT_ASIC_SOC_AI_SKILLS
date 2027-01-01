# Capability registers

Capability registers let software discover the elaborated configuration of an
IP instance. Declare ordinary `ro` fields in the CSR JSON/workbook and drive
the generated `i_<reg>_<field>` inputs from the effective parameters or
constants in the owning child module. Capability metadata is consumed by the
skill checkers. The CSR-Generator uses its existing register definitions and
port interface.

## Contract in the CSR JSON

Link the source JSON from HDS section 11.3:

```markdown
**Capability contract:** [CSR source](regs.json)
```

Add a `capabilities` object next to `registers` in the existing CSR JSON:

```json
{
  "mode": "local",
  "parameters": {
    "PARA_FIFO_DEPTH": {
      "field": "dma_cap.fifo_depth", "unit": "entries",
      "default": 16, "options": [16, 32]
    },
    "PARA_ARB_PIPE": { "internal_reason": "Does not affect the software contract." }
  }
}
```

The existing `registers` list defines each register's offset, field bit range,
`ro` access, and encoded default in the existing `reset` field. Capability
registers are dedicated words at fixed nonzero offsets. Unused bits read zero.
Use an `encoding` object whose keys match the option values when the register
encodes a mode or uses a representation different from the parameter value.
For an integer range, use `"range": [min, max]` with direct encoding. A
`fixed` map can describe a constant capability: each key is `register.field`
and each value contains a numeric `value` and a `unit`.

For wrapper-owned registers use `"mode": "wrapper"` and an `owner` identifying
the wrapper/subsystem CSR and the IP instance. The linked CSR definition must
contain the fields for that instance. For a design without a software
consumer link a JSON with `"capabilities": {"mode": "none", "reason": "...",
"approved_by": "..."}` and retain the approval in the spec.

## Measured bus results

Collect one record per build or instance with a unique ID. Obtain the actual
parameter values from the build/elaboration record and the raw register words
from completed software-visible bus transactions. Preserve the build command
and the simulation log with the evidence. Run each legal enumerated option
and the range boundaries in legal configurations, including the default
build and any combinations required by the specification.

```json
{
  "runs": [
    {
      "id": "default",
      "parameters": {"PARA_FIFO_DEPTH": 16},
      "registers": {
        "0x4": {"before": "0x10", "write": "0xEF", "write_result": "ignored", "after": "0x10"}
      }
    },
    {
      "id": "depth_32",
      "parameters": {"PARA_FIFO_DEPTH": 32},
      "registers": {
        "0x4": {"before": "0x20", "write": "0xDF", "write_result": "ignored", "after": "0x20"}
      }
    }
  ]
}
```

The example uses an eight-bit capability field. Issue a full-access bus write
whose data challenges every capability bit. Record the observed response as
`ignored` or `rejected` according to the bus specification, then read again.
Set `capabilities.write_result` to `rejected` if the bus specification returns
an error on such a write. The default is `ignored`.
Check both reads and reserved bits. A successful read in the default build
does not cover an overridden build.

```text
python vlsit_capability_check.py regs.json
python vlsit_capability_check.py regs.json --results capability_results.json
```
