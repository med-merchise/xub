---
name: python-conventions
description: Apply Python coding, type-checking, and string quotation conventions. Use when creating, modifying, refactoring, reviewing, or formatting Python code, initializing Python projects, or generating and updating pyproject.toml configuration files.
---

# Python Conventions

Apply the following conventions consistently when working with Python projects, packages, modules, scripts, and configuration files.

## Type Checking

- Enable static type checking by default when creating Python projects or modules.
- Generate fully typed Python code, including parameter and return type annotations.
- Configure the project's static type checker when applicable.
- Never generate conditional code that depends on `typing.TYPE_CHECKING`.
- Do not generate `if TYPE_CHECKING:` or `if typing.TYPE_CHECKING:` blocks.
- Do not reassign or override `typing.TYPE_CHECKING`.

## String Quoting

Select string quotation marks according to the semantic purpose of each string, rather than enforcing a uniform quotation style.

### Double Quotes (`"`)

Use double quotes for natural language text intended for human consumption, including:

- User-facing messages.
- Error and exception messages.
- Logging messages.
- Descriptions and help text.
- Documentation strings other than docstrings.
- Human-readable output.

### Single Quotes (`'`)

Use single quotes for all other string literals, including:

- Identifiers and symbolic names.
- Dictionary keys.
- Machine-readable values.
- Configuration values.
- File and directory paths.
- Regular expressions.
- Command-line arguments and flags.
- Protocol and serialization literals.

### Docstrings

Always use triple double quotes (`"""`) for docstrings, in accordance with PEP 257.

### Embedded Quotes

Prefer the quotation style designated by the string's semantic purpose.  Use the alternative quotation style when doing so avoids unnecessary escaping.

### Examples

```python
parser.add_argument('--verbose', help="Enable verbose output.")

config = {
    'host': 'localhost',
    'port': 8080,
    'description': "Local development server.",
}

path = Path('/etc/config.toml')
pattern = r'^\d+$'

logger.info("Configuration loaded successfully.")

raise ValueError("Invalid configuration value.")
```

```python
def get_config_path(name: str) -> Path:
    """Return the path to the specified configuration file."""
    return Path('config') / f'{name}.toml'
```

## Ruff Configuration

When creating or updating `pyproject.toml`, configure the Ruff formatter to preserve existing string quotation styles:

```toml
[tool.ruff.format]
quote-style = "preserve"
```

- Merge this setting into any existing Ruff configuration.
- Do not create duplicate TOML tables.
- Do not introduce linting or formatting rules that conflict with the semantic quotation conventions defined in this skill.

## Consistency

- Apply these conventions to all newly generated and modified code.
- Preserve the semantic distinction between human-readable and machine-readable strings.
- Avoid unrelated formatting changes to existing code.
- Do not normalize all strings to a single quotation style.

## Validation

Before completing a Python-related task, verify that:

- Generated code includes appropriate type annotations.
- No conditional `TYPE_CHECKING` blocks have been introduced.
- Human-readable strings use double quotes.
- Other string literals use single quotes.
- Docstrings use triple double quotes.
- Ruff preserves the designated quotation styles.
- Generated configuration files are syntactically valid.
