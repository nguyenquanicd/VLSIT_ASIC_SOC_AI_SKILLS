# Spec JSON format

Guidance only; the mandatory requirements are in [rule.md](../rule.md). `generate` reads
this file format; `check --spec` uses it to compare connector directions (R-011). A full
example is [vlsit_example_secure_block.json](vlsit_example_secure_block.json).

## Top level

| Key | Type | Meaning |
|---|---|---|
| `page` | string | page (tab) name in draw.io |
| `source` | string | where the components come from (R-003); informational |
| `nodes` | list | shapes and texts |
| `edges` | list | connectors, each one-way from `from` to `to` |
| `boundaries` | list | dashed async boundary lines, each `[x1, y1, x2, y2]` |
| `block` | object | `{"name": "<block>", "frame": "<frame id>"}`: the short block name and its frame; `check --spec` verifies the local names of R-014 inside that frame; `generate` draws every box outside it gray (R-015) |

Coordinates are absolute page pixels; y grows downward.

## Node

| Key | Required | Meaning |
|---|---|---|
| `id` | yes | unique id, used by edges and as the cell id |
| `label` | no | text; `<br>` breaks a line, `<b>` is allowed |
| `x`, `y`, `w`, `h` | yes | geometry |
| `kind` | no | `box` (default, library entry 32) or `text` (entry 0) |
| `physical` | no | `true` for a physical block frame; R-006 is checked between these frames |
| `gray` | no | overrides R-015: `true` draws the box gray, `false` keeps it white; by default a box outside the `block` frame is gray, except the Notes panel |
| `dashed` | no | `true` for optional, reserved or external-reference boxes |
| `align`, `verticalAlign`, `spacingLeft` | no | label placement, for example `verticalAlign: bottom` for a frame title |

## Edge

| Key | Required | Meaning |
|---|---|---|
| `from`, `to` | yes | node ids; the arrowhead is at `to` (manager to subordinate, see the direction table in [vlsit_block_structure.md](vlsit_block_structure.md)) |
| `from_side`, `to_side` | no | `L`, `R`, `T` or `B`; default `R` to `L` |
| `at` | no | the shared y (horizontal edge) or x (vertical edge); default is the middle of the overlap of both shapes, so the connector stays straight |
| `points` | no | list of `[x, y]` bend points; the connector then uses library entry 27 |
| `exit`, `entry` | no | explicit anchor `[fx, fy]` on the source / target shape (0..1 of its width and height); use them with `points` when the two ends are on sides that do not face each other |
| `jump` | no | default `true`: the connector draws an arc where it crosses an earlier one (`jumpStyle=arc`, R-016); `false` only for a connector that crosses nothing |
| `kind` | no | `bus`, `mailbox`, `irq`, `crm`, `debug`, `entropy`; informational, written as `vlsit_pbd_kind` |

## Notes

- A node or edge may be added only when the user said so or a named source shows it (R-003).
- Keep a spec next to the drawing (for example `<page>_spec.json`) so the page can be
  regenerated after a change instead of being edited by hand.
