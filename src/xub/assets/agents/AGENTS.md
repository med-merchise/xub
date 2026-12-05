# AI coding-agent instructions

- Inspect the project and its existing conventions before modifying files.
- Prefer small, verifiable changes and run relevant tests.
- Prefer concise documentation.
- Do not disclose secrets or execute destructive operations without explicit approval.
- Follow project-local instructions when they are more specific and compatible.
- Use the available `xub` skills when relevant (`/xub:<skill>` in Claude Code, `<skill>` in other agents); do not assume all agents support the same invocation syntax.

## Git Guidelines

- Always end the subject line or summary of a commit message with a period (`.`). For example: "Initialize documentation project."
- Create worktrees only if a task is large enough to require multiple commits, or if a task is accidentally initiated on the `main` branch.

## Documentation Formatting

When creating or editing Markdown (`.md`) or reStructuredText (`.rst`) files, use the `format-prose` skill.

## Source Code

For all possible programming languages, when generating source code, follow the `formal-code-logic` skill.

## Python

- Always load and follow the `python-conventions` skill before creating, modifying, refactoring, reviewing, or formatting Python code or Python project configuration files.
- When creating or extending the documentation of a Python package, use the `python-sphinx-scaffold` skill.
