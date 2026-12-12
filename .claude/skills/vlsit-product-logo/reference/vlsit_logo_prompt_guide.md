# Product Logo Prompt Guide

Use this guide when preparing a prompt for the available visual generation or editing capability. The prompt is guidance for the assistant, not a fixed tool invocation.

## Prompt fields

State these items explicitly:

1. Exact visible name, preserving capitalization and punctuation. For `Branch\Product`, say that the backslash separates the branch and product and must not be printed.
2. Reference roles: approved VLSIT standard, user-supplied logo to edit, or optional product-specific sample.
3. Typography and hierarchy: preserve the angular italic letter style, dark-purple prefix, pale-lavender product text, and lower-right `VLSIT` signature.
4. Background and framing: transparent background and a horizontal logo composition that can be tightly cropped.
5. Prohibitions: do not alter the name, add `ASIC DESIGN`, invent icons or slogans, or change the source image.

## Prompt template

```text
Create or revise a VLSIT product logo.
Exact visible product text: "<branch><product>".
Company signature: "VLSIT".
Reference: <approved sample and any user-supplied reference, with each role stated>.
Preserve the approved custom italic angular wordmark, dark-purple prefix, pale-lavender product name, and small VLSIT signature at the lower right.
Use a transparent background and a wide horizontal composition.
Do not print the Branch\Product separator. Do not add other text or symbols. Keep every character accurate and make O and M recognizable.
```

For an edit, identify the existing logo as the edit target and state exactly which elements may change. Ask the visual tool to preserve the source wordmark and all other invariants. If the result misspells the name or changes the type style, revise it before finalization.
