---
name: add-cli-command
description: Add a new command or group of commands to the xub command-line interface, with its module, registration, tests, and documentation page. Use when creating a `xub <command>` or `xub <group> <command>`, or when moving an existing command into its own module.
---

# Add a `xub` command

Load the `python-conventions` and `formal-code-logic` skills first. Use `src/xub/track.py`, `tests/test_track.py`, and `docs/source/xub/track.md` as the reference implementation.

## Steps

1. **Module.** Create `src/xub/<name>.py` with:
   - a module docstring that explains what the command does, its sources and destinations, and the configuration it reads;
   - `__all__` with the public names;
   - module-level constants documented with `#:` comments;
   - the logic in plain, typed functions, separate from the Typer callbacks, so they can be tested without the CLI.
2. **Registration.**
   - A single command: decorate it with `xub.cli.command()`.
   - Several commands: create `app = typer.Typer(help="...")` and call `xub.cli.add_group(app, '<name>')`.
   - Import the module in `src/xub/__init__.py` (`from xub import <name>  # noqa: F401`) so it registers before `main` runs.
3. **Options.** Use `typing.Annotated` with `typer.Option`/`typer.Argument`. Give every option a help text. Provide `-n`/`--dry-run` for commands that change the system, and `-v`/`--verbose` when useful, as `xub track` does.
4. **Configuration.** Read settings from `xub.config.config` (file `~/.config/xub/<name>` becomes key `<name>`). Accept an explicit argument that overrides the configuration, for tests.
5. **System changes.** Call external programs with `subprocess.run([...], check=...)` and an argument list, never `shell=True` with interpolated values. Check required programs with `shutil.which` and fail with a clear message. Keep operations idempotent.
6. **Tests.** Create `tests/test_<name>.py`. Test the functions with `tmp_path` fixtures and the CLI with `typer.testing.CliRunner` against `xub.cli.app`. Never touch the real `$HOME`, `/etc`, or `~/.config/xub`.
7. **Documentation.** Use the `python-sphinx-scaffold` skill: create `docs/source/xub/<name>.md` with a `(xub-<name>)=` label, `automodule`, a **Usage** section with the command and option tables, a **Configuration** section, and an **API** section; add the page to the toctree of `docs/source/xub/index.md`.
8. **Backlog.** Update `docs/source/backlog.md` if the command completes or creates a task.
9. **Verify.** Use the `check-project` skill and run `uv run xub <name> --help`.
