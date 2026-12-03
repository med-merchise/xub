---
name: check-project
description: Verify a change to the xub project by running its tests, linters, formatters, and documentation build with uv. Use before finishing any change to source code, tests, pyproject.toml, or documentation, and when asked to check, lint, test, or build the project.
---

# Check the project

Run the checks from the project root. Use `uv run`; if `uv` warns that `VIRTUAL_ENV` does not match `.venv`, ignore the warning (do not pass `--active`).

## Checks

Run only the checks relevant to the change, or all of them when in doubt:

| Change            | Command                                                                       |
| ----------------- | ----------------------------------------------------------------------------- |
| Python code       | `uv run pytest`                                                               |
| Python code       | `uv run ruff check src tests`                                                 |
| Python code       | `uv run ruff format --check src tests`                                        |
| Python imports    | `uv run isort --check-only --diff src tests`                                  |
| Documentation     | `uv run sphinx-build -W -q -b html docs/source "${TMPDIR:-/tmp}/xub-docs"`    |
| Agent skill files | Check the YAML front matter: `name` matches the folder and `description` is set. |

For the Claude Code plugin in `src/xub/assets/agents`, also run `claude plugin validate src/xub/assets/agents` if `claude` is installed.

## Rules

- Run a single test file or test while iterating (`uv run pytest tests/test_track.py -k name`), then the full suite at the end.
- Write the documentation build into a temporary directory, never into the repository.
- Fix failures introduced by the change. Report, but do not fix, failures that already existed before it, unless asked.
- Do not reformat files unrelated to the change; apply `ruff format` or `isort` only to the files you touched.
- Tests must not need root, network access, or the real `$HOME`; report any that do.

## Report

Summarize each check as passed or failed, with the relevant output of each failure.
