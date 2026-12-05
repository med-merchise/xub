(xub-assets-skills)=
# Shared skills `skills/`

The `src/xub/assets/agents/skills/` folder holds the skills shared by all the
AI coding agents. A skill is a packaged set of instructions that an agent
loads on demand, instead of on every turn as it does with
{ref}`xub-assets-agents-md`. Moving specialized rules out of `AGENTS.md` and
into skills keeps the global instructions short.

## Skills

| Skill                    | Purpose                                                |
| ------------------------ | ------------------------------------------------------ |
| `format-prose`           | Wrap Markdown and reStructuredText at the fill column. |
| `python-sphinx-scaffold` | Set up Sphinx, MyST, and autodoc for a Python package. |

## Format

Each skill is a folder with a `SKILL.md` file. The file starts with YAML
front matter that holds the `name` and `description` of the skill, followed
by its instructions in Markdown. Agents read the description to decide when
to load the skill. This format is understood by Claude Code, Codex, and
Gemini CLI.

## Claude Code plugin

The `agents` folder is also the root of a Claude Code plugin named `xub`,
declared in `.claude-plugin/plugin.json`. Claude Code finds the plugin skills
in `skills/` and prefixes them with the plugin name, so `format-prose` is
invoked as `/xub:format-prose`. Other agents use the bare skill name.

The same folder holds `.claude-plugin/marketplace.json`, a local marketplace
also named `xub` that lists the plugin with source `./`. Check both manifests
with:

```console
$ claude plugin validate src/xub/assets/agents
```

Install the plugin for every session from the stable path
`~/.config/xub/agents` (see {doc}`/how-to/shared-ai-files`):

```console
$ claude plugin marketplace add ~/.config/xub/agents
$ claude plugin install xub@xub
```

Claude Code reads a local marketplace in place, so edits to the skills apply
without reinstalling. To try the plugin for a single session without
installing it, run `claude --plugin-dir src/xub/assets/agents`.

## Other agents

Codex, Gemini CLI, and Antigravity read skills from a folder in the home
directory. Link each skill there, rather than the whole `skills` folder, to
keep the skills that each agent already ships:

```bash
src=~/.config/xub/agents/skills
for skill in format-prose python-sphinx-scaffold; do
    ln -sfn "$src/$skill" ~/.codex/skills/$skill          # Codex
    ln -sfn "$src/$skill" ~/.gemini/config/skills/$skill  # Antigravity
    gemini skills link --consent "$src/$skill"            # Gemini CLI
done
```

`gemini skills link` creates the link in `~/.gemini/skills/`. Check it with
`gemini skills list`.
