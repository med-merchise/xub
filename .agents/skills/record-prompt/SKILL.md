---
name: record-prompt
description: Save a prompt that generates or changes part of the xub project as a page in docs/source/prompts and add it to the prompts index. Use when the user asks to record, save, or document a prompt, or when executing a prompt file from docs/source/prompts that is not yet in the index.
---

# Record a prompt

Prompts that drive significant changes are kept as documentation in `docs/source/prompts/`.

## Steps

1. Create `docs/source/prompts/<slug>.md`, where `<slug>` is a short kebab-case summary (for example, `module-track.md`).
2. Start with a `#` heading that names the goal, then the prompt text as the user wrote it. Keep file references such as `@src/xub/assets`; do not rewrite or improve the prompt unless asked.
3. Add `<slug>` at the end of the toctree in `docs/source/prompts/index.md`.
4. Apply the `format-prose` skill to the prose, but keep lists and quoted prompt text intact.
5. Check that Sphinx reports no "document isn't included in any toctree" warning (`check-project` skill).

When executing a prompt file that is not in the index, do step 3 as part of the same change.
