# Rules

These rules are mandatory every time this skill runs. When instructions differ, follow `rule.md` first, then `SKILL.md`, then the reference files. `rule.md` overrides `SKILL.md`, and `SKILL.md` overrides the reference files.

Each rule has a permanent ID (R-NNN), a checkable statement beginning with MUST or MUST NOT, a Why line, and a Check line. No two rules may repeat or contradict each other.

<!-- VLSIT_RULE_MAP_START -->
**Rule map** (generated; the rules below are the authority)

| Section | Rules | Count |
|---|---|---:|
| General | R-001 .. R-002 | 2 |
| Product name and visual standard | R-003 .. R-007 | 5 |
| Output files | R-008 .. R-011 | 4 |
<!-- VLSIT_RULE_MAP_END -->

## General

### R-001 Report only verified results
MUST report a result as checked only when a visual inspection or command in the current run confirms it, and list what was not verified.
- Why: the user needs to know whether spelling, transparency, and file output were actually checked.
- Check: manual - every final claim points to a current visual inspection or command result.

### R-002 Preserve source images
MUST keep the approved standard and any user-supplied source logo unchanged while creating or revising an output.
- Why: source artwork may be the only approved reference or editable original.
- Check: manual - confirm that source paths were not used as output paths and were not overwritten.

## Product name and visual standard

### R-003 Use the approved fallback
MUST use the image bundled in this skill at `assets/q3aformal-vlsit-standard.png` as the visual fallback when the user provides no reference image.
- Why: the approved sample is the shared reference for the product family.
- Check: manual - confirm the prompt or editing context used the supplied reference or the fallback path.

### R-004 Parse branch and product names
MUST treat a single backslash in `Branch\Product` as a separator, omit it from the rendered name, and use the branch as the prefix and the product as the suffix.
- Why: the separator describes the name structure and is not part of the displayed wordmark.
- Check: manual - compare the input parts with the rendered order and confirm that the backslash is absent.

### R-005 Match the approved wordmark style
MUST preserve the approved custom italic angular lettering, color roles, horizontal layout, and small lower-right `VLSIT` signature.
- Why: consistent typography and hierarchy identify the product family.
- Check: manual - compare the result side by side with the bundled `assets/q3aformal-vlsit-standard.png` in this skill folder.

### R-006 Render exact, legible text
MUST render the user-specified branch and product text exactly and make any O or M visually distinguishable from similar letters.
- Why: incorrect or ambiguous product names undermine recognition and technical identification.
- Check: manual - read the final wordmark at full size and compare it character by character with the request.

### R-007 Do not add unrequested content
MUST NOT add visible words, descriptors, icons, or symbols beyond the specified branch/product name and `VLSIT` unless the user requests them.
- Why: extra elements depart from the approved standard.
- Check: manual - confirm the output contains only the requested name and `VLSIT`.

## Output files

### R-008 Require transparency
MUST save the final artwork as a transparent Portable Network Graphics (PNG) image with Red, Green, Blue, and Alpha (RGBA) pixel data.
- Why: the logo must work on backgrounds other than white.
- Check: run `scripts/vlsit_product_logo.py`; it rejects PNG files without transparent pixels or supported RGBA data.

### R-009 Crop to visible artwork
MUST crop the output to the bounds of its nontransparent pixels.
- Why: close cropping removes unnecessary canvas and makes logos easier to place.
- Check: run `scripts/vlsit_product_logo.py`; it reports the cropped dimensions.

### R-010 Protect existing output files
MUST stop when the chosen output path already exists, and overwrite it only after explicit user approval with the `--force` option.
- Why: an existing logo may contain a user's accepted revision.
- Check: run the script twice at one path; the second run must fail without `--force` and succeed only when explicitly authorized.

### R-011 Save to a product-specific path
MUST save the finalized image under `assets/logo/` by default, using a safe product or branch-product filename.
- Why: predictable names keep the product family assets together and findable.
- Check: inspect the script's `OK` output and confirm the path and filename.
