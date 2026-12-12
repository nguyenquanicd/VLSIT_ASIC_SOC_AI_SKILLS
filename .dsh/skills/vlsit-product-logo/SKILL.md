---
name: vlsit-product-logo
description: Create or revise product logos from a name such as Q3AFORMAL or Branch\Product using the approved VLSIT visual standard, and save tightly cropped transparent Portable Network Graphics (PNG) images. Use when the user asks to create a product logo from its name or adapt an existing logo to the product family.
compatibility: Python 3.8 or later using the standard library for local PNG finalization. Requires an available visual image-generation/editing capability; network needs are governed by that capability. No third-party packages are needed.
---

# VLSIT Product Logos

Create or revise product wordmarks from a product name, using the approved VLSIT logo as the visual standard. The skill does not invent extra slogans, descriptors, or symbols unless the user asks for them.

Reply to the user in the language they use. The skill files are written in English.

When instructions differ, follow `rule.md` first, then this file, then the reference files. `rule.md` overrides this file, and this file overrides the reference files.

<!-- VLSIT_CHECKLIST_START -->
## Progress checklist

Copy this list into your working notes and tick each step as it is done; it mirrors the workflow below and adds nothing to it.

- [ ] 1. Read the rules
- [ ] 2. Find Python
- [ ] 3. Get the exact product name
- [ ] 4. Select the visual reference
- [ ] 5. Create or revise the wordmark
- [ ] 6. Finalize the transparent PNG
- [ ] 7. Verify against the rules
<!-- VLSIT_CHECKLIST_END -->

## Workflow

### 1. Read the rules

Read [rule.md](rule.md) completely before doing anything else. Every rule in it is mandatory.

### 2. Find Python

The finalization script needs Python 3.8 or later and uses only the standard library. Run the platform locator before any Python script:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File "<skill folder>/scripts/vlsit_find_python.ps1"
```

```sh
sh "<skill folder>/scripts/vlsit_find_python.sh"
```

Use the full Python path printed by the locator as `<python>`. `NOT FOUND` exits 3; stop and offer the installation choices in the locator instructions. Do not guess a Python path or install Python without the user's approval.

### 3. Get the exact product name

Accept a product name such as `Q3AFORMAL`, or one branch and one product separated by a backslash as `Branch\Product`. The backslash is a separator and is not drawn. Render the branch in the dark-purple prefix role and the product in the lavender product-name role. Ask one concise question if either part is missing or the intended split is unclear.

### 4. Select the visual reference

Use a user-supplied logo when the user asks to edit that logo. Otherwise, use the approved standard bundled with this skill at [`assets/q3aformal-vlsit-standard.png`](assets/q3aformal-vlsit-standard.png). If no sample is attached or mentioned, this approved file is the fallback. Read [vlsit_logo_standard.md](reference/vlsit_logo_standard.md) when choosing the reference or checking layout and color roles.

### 5. Create or revise the wordmark

Use the available visual generation or editing capability with the approved logo as the reference. Read [vlsit_logo_prompt_guide.md](reference/vlsit_logo_prompt_guide.md) before preparing the prompt. Put the exact visible name and `VLSIT` in the prompt. Keep the custom italic angular lettering, the dark-purple branch or `Q3` prefix, the lavender product name, and the small `VLSIT` signature at the lower right. Do not display the separator. Do not add `ASIC DESIGN`, extra words, icons, or other symbols unless requested.

Request a transparent background. Visually inspect the result before finalizing: confirm every character, the position of `VLSIT`, and that `O` reads as O and `M` reads as M. If lettering is wrong, regenerate or edit it; do not silently accept a misspelling. If the available image capability cannot preserve the lettering, tell the user and ask for a vector or font source rather than claiming an exact match. Keep a supplied source image unchanged.

### 6. Finalize the transparent PNG

Run the read-only check:

```text
<python> "<skill folder>/scripts/vlsit_product_logo.py" check
```

`READY` exits 0. `NOT READY` exits 3; resolve the reported Python prerequisite before continuing.

Then crop the transparent image tightly and save a new file under `assets/logo/`.

Run the command from the repository root so the default `assets/logo/` path resolves correctly.

```text
<python> "<skill folder>/scripts/vlsit_product_logo.py" run "<generated-image.png>" --name "<Product>"
```

For a branch and product, pass the separator in `--name`, for example `--name "Q3\AFORMAL"`. The default output directory is `assets/logo/`; an explicit `--output-dir` may be used when the user names another location. The script accepts 8-bit, non-interlaced Red, Green, Blue, and Alpha (RGBA) Portable Network Graphics (PNG) input, confirms fully transparent pixels are present, crops to the nontransparent bounds, preserves RGBA data, and prints the saved path. A successful run prints `OK` and exits 0. Input, format, or existing-output errors print `ERROR` and exit 1.

If the target filename already exists, choose a new product-specific filename or ask before replacing it. Pass `--force` only after the user explicitly approves overwriting that path. Never use `--force` on the approved standard or a user source image.

### 7. Verify against the rules

Check the final image and the saved file against every rule ID in [rule.md](rule.md). Run the script checks named there, inspect visual requirements by hand, and report the saved path, checks performed, and any limitation.

## Reference

Read a file only when the workflow calls for it.

| File | Read it when |
|---|---|
| [reference/vlsit_logo_standard.md](reference/vlsit_logo_standard.md) | Selecting or comparing the approved visual reference |
| [reference/vlsit_logo_prompt_guide.md](reference/vlsit_logo_prompt_guide.md) | Creating or editing a wordmark |
| [reference/vlsit_logo_glossary.md](reference/vlsit_logo_glossary.md) | Resolving logo and image-format terms |

## Scripts

| Script | Run it when |
|---|---|
| `scripts/vlsit_find_python.ps1` and `scripts/vlsit_find_python.sh` | Locating Python before the first Python script and after any approved installation |
| `scripts/vlsit_product_logo.py check` | Checking Python and the required standard-library PNG support |
| `scripts/vlsit_product_logo.py run` | Cropping a transparent PNG and saving it under a safe product filename |

## Output

Save a tightly cropped transparent PNG in `assets/logo/`, named from the product or `branch-product` slug. Report the exact visible product text, the output path, whether the image was visually checked, and any issue that could not be verified.

## Limits

The script checks PNG structure and transparency, not the spelling or visual quality of letters. Those remain a manual visual check. The approved logo is a raster reference, so exact font outlines cannot be recovered from it; report any visible deviation rather than describing it as an exact font match.
