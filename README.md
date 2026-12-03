# xub -- Linux Workstation Configuration System

Xub is a Python project for managing the installation and configuration of a
development workstation using Linux. It combines a command-line tool, `xub`,
with documentation that records every setup step, so a workstation can be
reviewed, versioned, and reproduced.

## Goals

- **Reproducible**: every package, configuration file, and service is
  documented with the commands to install, apply, and verify it.
- **Traceable**: system and user configuration files are copied into a
  tracking directory that can be versioned with Git.
- **Idempotent**: running a step twice leaves the system in the same state.
- **Safe**: commands support dry runs and never change the system silently.
- **Agent-ready**: AI coding agents (Claude Code, Codex, Gemini CLI,
  Antigravity) share one set of instructions and skills.

## Features

| Command     | Status  | Description                                       |
| ----------- | ------- | ------------------------------------------------- |
| `xub track` | Ready   | Copy selected files from `/etc` and `$HOME`.      |
| `xub ...`   | Planned | Install, configure, and maintain packages.        |

The package also ships the user-level instructions and skills for AI coding
agents in `src/xub/assets/agents/`.

## Requirements

- Linux; the examples use Arch-based distributions (`pacman`).
- Python 3.15 or later and [uv](https://docs.astral.sh/uv/).
- `bash` and `rsync`, for `xub track`.

## Quickstart

```console
$ git clone <repository-url> xub && cd xub
$ uv sync
$ uv run xub --help
$ uv run xub track --dry-run home
```

Install the command for the current user:

```console
$ uv tool install --editable .
```

## Configuration

Xub reads TOML files from `~/.config/xub/` and variables from the `.env` and
`.env.local` files of the project. For example, `~/.config/xub/track`
selects the files to track:

```toml
[home]
include = ['~/.config/{git,foot}', '~/.bash*']
filter = ['- cache/']
```

## Development

```console
$ uv run pytest
$ uv run ruff check src tests
$ uv run sphinx-build -b html docs/source docs/build/html
```

## AI coding agents

`AGENTS.md` holds the project instructions for every agent; `CLAUDE.md`
imports it for Claude Code. Project skills live in `.agents/skills/`, linked
from `.claude/skills`, and the user-level skills of the `xub` plugin live in
`src/xub/assets/agents/skills/`. See `docs/source/how-to/shared-ai-files.md`
to install them.

## Documentation

The Sphinx documentation in `docs/source/` covers the `xub` package, the
setup catalog, installed packages, system configuration, and how-to guides.

## Roadmap

See `docs/source/backlog.md`. The next step is a command system to install,
configure, and maintain packages.

## License

See [LICENSE](LICENSE).
