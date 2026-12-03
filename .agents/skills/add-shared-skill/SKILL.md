---
name: add-shared-skill
description: Create, change, or extract a user-level skill shared by all AI coding agents in src/xub/assets/agents, keeping the global AGENTS.md, the Claude Code plugin, and the documentation consistent. Use when adding a skill for every project of the workstation, or when moving a section of the global AGENTS.md into a skill.
---

# Add a shared skill

Shared skills are installed on the workstation for every project, as the `xub` Claude Code plugin (`/xub:<skill>`) and as links in the skill folders of Codex and Gemini (`<skill>`). Skills that only apply to this repository belong in `.agents/skills/` instead.

## Steps

1. **Skill.** Create `src/xub/assets/agents/skills/<skill>/SKILL.md`:
   - YAML front matter with `name` (equal to the folder name, kebab-case) and `description`;
   - the description says what the skill does and when to use it, in one or two sentences, because agents load the skill from it;
   - concise instructions in Markdown, with examples; do not wrap with `format-prose`.
   - Keep the skill agent-neutral: no tool names or syntax specific to one agent.
2. **Global instructions.** If agents must use the skill in a situation, reference it from a section of `src/xub/assets/agents/AGENTS.md`, and remove any rule that the skill now holds.
3. **Documentation.** Update:
   - the skills table in `docs/source/xub/assets/agents/skills/index.md`, and the skill names in its installation loop;
   - the sections in `docs/source/xub/assets/agents/instructions/index.md`, if step 2 changed `AGENTS.md`;
   - the user-level rows in the skills table of the project `AGENTS.md`, if the skill is useful here.
4. **Plugin.** Bump `version` in `src/xub/assets/agents/.claude-plugin/plugin.json` when the skill set changes.
5. **Verify.** Run `claude plugin validate src/xub/assets/agents` if available, and the `check-project` skill.

Do not install or link the skill into `~` without approval; tell the user to rerun the linking loop in `docs/source/how-to/shared-ai-files.md`.
