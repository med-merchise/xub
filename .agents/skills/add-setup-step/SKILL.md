---
name: add-setup-step
description: Document how a package is installed, how part of the system is configured, or where a step fits in the workstation setup sequence, in the xub Sphinx documentation. Use when the user installs or configures software on the workstation, asks to record a setup step, or adds pages to docs/source/reference or docs/source/setup.
---

# Document a workstation setup step

The documentation is the reproducible record of the workstation. A setup step is split across three places; create only those that apply.

| What                   | Where                                            | Example                          |
| ---------------------- | ------------------------------------------------ | -------------------------------- |
| Installing a package   | `docs/source/reference/packages/<pkg>.md`        | `reference/packages/git.md`      |
| Configuring the system | `docs/source/reference/configuration/<topic>.md` | `reference/configuration/git.md` |
| Order of the setup     | `docs/source/setup/NN-<stage>/index.md`          | `setup/00-bootstrap/index.md`    |
| Reusable procedure     | `docs/source/how-to/<task>.md`                   | `how-to/ssh.md`                  |

## Package page

Start with a label `(<pkg>-package)=` and follow `reference/packages/git.md`:

- `# <Name>` and a list with the package manager (for example, `pacman`, AUR helper, `uv tool`, Flatpak).
- `## Installation` -- idempotent commands, such as `sudo pacman -S --needed <pkg>`.
- `## Verification` -- commands that prove the installation, such as `<pkg> --version` and `pacman -Q <pkg>`.
- `## Configuration` -- a reference to the configuration page, if any.
- `## Official documentation` -- links.

The `packages` and `configuration` toctrees use `:glob:`, so new pages are included automatically.

## Configuration page

Start with a label `(<topic>-configuration)=`. Name every file changed with its full path, show the relevant content, and give the commands to apply and verify it. Replace personal values (names, e-mail addresses, hosts, keys) with placeholders such as `<email>`. If the files are tracked with `xub track`, add their patterns to the example `~/.config/xub/track` only when asked.

## Setup catalog

Stages in `docs/source/setup/` are ordered folders (`00-bootstrap`, `10-...`). Add a reference to the new package or configuration page in the stage where it must run, and create a stage only if none fits; add it to the toctree of `docs/source/setup/index.md`.

## Rules

- Do not run installation or configuration commands; only document them, unless the user explicitly asks you to run them.
- Use the `format-prose` skill.
- Check the build with the `check-project` skill.
