# Standards and compliance

<!-- VLSIT_TERMINOLOGY_START -->
Terminology: Register-Transfer Level (RTL); Advanced Peripheral Bus (APB); Advanced eXtensible Interface (AXI). See the [skill glossary](vlsit_glossary.md) for context and other abbreviations. Preserve identifiers and use the exact specification/tool revision.
<!-- VLSIT_TERMINOLOGY_END -->

Guidance only; the mandatory requirements are in [rule.md](../rule.md) (R-007 to R-011).

## Order of work

1. `vlsit_formal_spec.py extract <spec>` lists the standards the specification names, and whether the line claims compliance (`complian*`, `conform*`, `follows`, `implements`, `supports`).
2. Confirm the list with the user. Ask for the revision of every standard whose revision the specification does not state (R-007).
3. `vlsit_formal_spec.py standards <spec> --docs <folders>` reports which standards have a document in the folders the user gave. For each `MISSING` standard ask the user to provide the document (R-008).
4. When the user has none, propose a download in one message: the file name, the source link, the size when known and the licence. Download only after the user agrees, into the user's workspace. A standard of a standards body is usually licensed and may not be redistributed (R-011); keep it local and cite short passages only.
5. Read the document, list the rules that the design must follow in its role (requester, completer, host, device), and keep the checkable ones that the profile can express.
6. Fill the compliance matrix of the plan: one row per rule, the property, the clause, and the verdict plan.

## What counts as a limitation

A limitation is a statement of the specification that narrows its claim, such as "burst transfers are not supported", "only the 32-bit data width is implemented" or "error responses are not generated". Only such a statement removes a standard rule from the checks (R-009). Record it as `Not verified: limitation <locator>` in the matrix and as an excluded item in section 2.4 of the plan (R-006). A statement that is vague ("limited support") is not enough: ask the user to state precisely which rules it excludes (R-004).

## What to check

Check the rules whose violation is visible at the interface of the design and expressible in the profile: handshake and stability rules, ordering, response codes, reserved values, protocol-defined reset values, timing relations between signals. A rule that needs a data model larger than the formal configuration, an unbounded wait, or a keyword outside the profile is planned as `Not verified: tool limit` and reported (R-020); it is not rewritten into a weaker property without telling the user.

## Reuse of documents

If the skill `vlsit-asic-ip-microspec` is installed, its `reference/md_doc/` holds some standards converted to Markdown (for example the OpenTitan TileLink documents); look there before asking the user. Do not copy a licensed document from another skill's folder into a report.
