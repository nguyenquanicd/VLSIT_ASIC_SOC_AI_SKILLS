# Official models of external devices

Guidance only; the mandatory requirements are R-323 to R-325 in [rule.md](../rule.md).

## Two models with two jobs

| Model | Job | Source |
|---|---|---|
| Official device model | Plays the real part: answers commands, stores data, drives timing, reports timing violations | Manufacturer or standards body, unmodified |
| Self-written verification model (R-320) | Watches the interface, computes the expected behaviour from the specification and judges the DUT | Written in the project |

The environment needs both. The official model reacts only to what the DUT sends: it usually says nothing about a legal but wrong command, wrong data returned to the bus, a wrong register value or a wrong interrupt. It can also contain defects, so it is evidence and not a judge.

```text
DUT <----- interface -----> official device model (peer)
              |
              +--> monitor --> self-written model and scoreboard --> pass or fail
```

## When it applies

The DUT connects, directly or through a PHY, to a part that somebody else makes. Examples: NOR and NAND flash, HyperRAM, PSRAM, SDRAM and DDR memory, EEPROM, camera sensor on a DVP or CSI-2 interface, display panel, audio codec, Ethernet or USB PHY, I2C, I3C and SPI sensors. When the DUT only has on-chip bus interfaces, set `no_external_device` in the register with the reason.

When the specification names a part, search for that part. When it names only a class, for example "SPI NOR flash", choose with the user two or more representative parts from different manufacturers that differ in the features the DUT uses: command set, address width, dummy cycles, data strobe, page and sector size.

## Search order

1. Files that the project or the user already has, including a kit received from the manufacturer.
2. Manufacturer: the product page of the part (design files, simulation models, tools and software), then its support contact. Memory manufacturers often publish Verilog models. Camera sensor and PHY manufacturers often give them only on request or under a non-disclosure agreement, so ask the user whether the project has access.
3. The body that owns the standard: reference models, test vectors, conformance streams.
4. A qualified VIP or memory model of a tool vendor for which the project has a license (R-254).
5. A maintained open-source model of the same part, with a license that allows the use.
6. Only then a self-written device model, from the datasheet. It needs the qualification of R-263, and its author should not be the author of the checking model.

Levels 1 to 3 are `official`. Levels 4 and 5 are `third_party`. A file from a forum, a file-sharing site or a copy without a known origin is not official, also when the header names the manufacturer.

Search the part number together with `verilog model`, `simulation model`, `BFM` or `behavioral model`. Record each source with date and result, also a search without result. Do not write that no model exists; write where it was not found.

## Before using it

| Question | Where it goes |
|---|---|
| Same part, density, voltage, package option and speed grade as the target? | `part_number`, `model.configuration` |
| Which revision, and which datasheet revision does it follow? | `model.version` |
| May the project use it, and may it be stored in the repository or delivered? | `model.license`, `model.redistribution` |
| Who agreed to the download or the terms? | `model.approved_by`, `model.approved_on` |
| Does it run on the simulator of the project? | `outcome` `not_usable` with the reason when it does not |
| Known limits: unsupported commands, shortened erase time, encrypted source | `model.limitations` |

When redistribution is not allowed or unknown, keep the files outside the repository, name them in the filelist through an environment variable, add the location to `.gitignore`, and write in the README how an engineer gets the same version. A run on a machine without the files is "not run", never a pass.

## Integration

- Never edit the model. Put pin mapping, pull-ups, initial memory content and delays in a wrapper of the project. When a simulator needs a change in the file, ask the manufacturer or record the model as `not_usable`.
- Keep `specify` blocks and timing checks active, and use the time scale and precision the model asks for. A timing violation message of the model fails the test; add its text to the failure patterns of the pass rule.
- Shorten long times such as erase or power-up only through a parameter that the model offers, and keep at least one test with the real value.
- Keep a list of the commands and modes the model supports. A function of the DUT that it does not support stays covered by the self-written model and is named in section 12.2 of the design verification specification.
- Run the regression with the official model as peer. A light self-written BFM may be used beside it for error injection and speed, because an official model rarely sends a wrong answer.

## When the three do not agree

Compare the DUT, the official model and the self-written model with the datasheet or the standard.

| Finding | Action |
|---|---|
| The datasheet is clear and the DUT deviates | `rtl_wrong`, R-311 |
| The datasheet is clear and the self-written model deviates | `model_wrong`, R-243 |
| The datasheet is clear and the official model deviates | record it in `model.limitations` with the clause, report it to the user for the manufacturer, look for a newer version; do not edit the file |
| The datasheet is not clear | `undecided`; the behaviour of the official model is an argument, and the user decides (R-322) |

## The register

`devices` in `model_register.json` has one entry for each external device.

| Field | Content |
|---|---|
| `id`, `function`, `manufacturer`, `part_number` | the part |
| `search` | list of `source_kind` (`project`, `manufacturer`, `standards_body`, `tool_vendor`, `open_source`), `source`, `date`, `result` |
| `outcome` | `official`, `third_party`, `not_usable`, `none_found` or `not_searched` |
| `reason`, `replacement` | needed for every outcome except `official` and `not_searched` |
| `links` | the links whose peer is this device |
| `model` | needed for `official` and `third_party`; its `files` carry the SHA-256 of the received files |

A link whose peer is an official or third-party device model has `peer_kind` `device_model`. It needs a self-written model in `models` like every other link.
