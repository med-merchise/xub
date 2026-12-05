# Xub agent instructions

Xub is a Python project for managing the installation and configuration of a development workstation using Linux. It provides the `xub` command-line tool and documents every setup step so the workstation can be reproduced.

These instructions apply to every AI coding agent (Claude Code, Codex, Gemini CLI, Antigravity). They extend the user-level instructions in `src/xub/assets/agents/AGENTS.md`; follow both, and these when they are more specific.

## Skills

Skills are invoked by name. In Claude Code, project skills use `/<skill>` and the shared user-level skills use `/xub:<skill>`; other agents use the bare `<skill>` name.

- Project skills live in `.agents/skills/` (read by Codex and Gemini CLI); `.claude/skills` is a symbolic link to it for Claude Code.
- Shared user-level skills live in `src/xub/assets/agents/skills/` and are installed as the `xub` plugin (see `docs/source/how-to/shared-ai-files.md`). If they are not installed, read the `SKILL.md` file at that path instead.

| Skill                    | Level   | Use it to                                                   |
| ------------------------ | ------- | ----------------------------------------------------------- |
| `check-project`          | project | Run tests, linters, and the documentation build.            |
| `add-cli-command`        | project | Add a `xub` command or group of commands.                   |
| `add-setup-step`         | project | Document a package, configuration, or setup step.           |
| `add-shared-skill`       | project | Create or change a shared skill in `src/xub/assets/agents`. |
| `record-prompt`          | project | Save a prompt in `docs/source/prompts`.                     |
| `python-conventions`     | user    | Write Python code and `pyproject.toml`.                     |
| `formal-code-logic`      | user    | Structure control flow in any source code.                  |
| `format-prose`           | user    | Wrap Markdown and reStructuredText prose.                   |
| `python-sphinx-scaffold` | user    | Document Python modules with Sphinx and autodoc.            |

## Project layout

- `src/xub/` -- the `xub` package; one module per command or concern.
  - `cli.py` -- root Typer application and command registry.
  - `config.py` -- configuration from `~/.config/xub/` and `.env` files.
  - `track.py` -- the `xub track` command.
  - `assets/agents/` -- user-level agent instructions, skills, and the Claude Code plugin; installed on the workstation, not used by this repository directly.
- `tests/` -- `pytest` tests, one `test_<module>.py` per module.
- `docs/source/` -- Sphinx documentation in Markdown (MyST).
  - `xub/` -- mirrors `src/xub/`, one page per module.
  - `setup/` -- catalog of workstation setup steps.
  - `reference/` -- installed packages and system configuration.
  - `how-to/`, `explanation/`, `tutorials/` -- user documentation.
  - `prompts/` -- prompts used to generate parts of the project.
  - `backlog.md`, `history/` -- pending tasks and changelog.

## Commands

Use `uv` for everything; do not call `pip` or activate other virtual environments.

```bash
uv sync                      # install the project and the dev groups
uv run xub --help            # run the CLI
uv run pytest                # run the tests
```

Before finishing a change, use the `check-project` skill.

## Python

- Load the `python-conventions` skill before touching Python code or `pyproject.toml`.
- Follow the `formal-code-logic` skill for control flow.
- Require Python `>=3.15`, as declared in `pyproject.toml`.
- Register commands through `xub.cli.command()` or `xub.cli.add_group()`, never by editing `app` elsewhere; use the `add-cli-command` skill.
- Read settings through `xub.config.config`; do not parse `~/.config/xub/` or `.env` files directly.
- Keep shell-outs explicit (`subprocess.run` with a list of arguments) and testable.

## Workstation safety

Xub changes a real system. When writing or running code:

- Never run commands that change the system (`sudo`, `pacman`, `systemctl`, writes under `/etc` or `$HOME`) without explicit approval.
- Prefer `--dry-run` paths and temporary directories (`tmp_path`) in tests; tests must not touch the real `$HOME`, `/etc`, or `~/.config/xub`.
- Make operations idempotent: running a command twice must leave the system in the same state.
- Do not read, print, or commit secrets, `.env.local`, SSH keys, or tracked copies of private files.

## Documentation

- Use the `format-prose` skill for every `.md` or `.rst` file, except agent documents such as this one and `SKILL.md` files.
- Use the `python-sphinx-scaffold` skill when adding modules; each module has a page in `docs/source/xub/`.
- Document packages, configuration, and setup steps with the `add-setup-step` skill.
- Update `docs/source/backlog.md` when a task is completed or discovered.

## Agent assets

- Edit user-level instructions in `src/xub/assets/agents/AGENTS.md` and keep `docs/source/xub/assets/agents/` in sync.
- Use the `add-shared-skill` skill for skills meant for every project; put skills that only make sense here in `.agents/skills/`.

## Git

- Follow the commit message style of the user-level instructions: the subject ends with a period.
- Save the prompts that drive significant changes with the `record-prompt` skill.
