(xub-config)=
# Module `xub.config`

```{eval-rst}
.. automodule:: xub.config
```

## Usage

```python
from xub.config import config

config.log.level           # key `level` of table `log` in ~/.config/xub/config
config.track.include       # key `include` of ~/.config/xub/track
config['my-tool'].enabled  # same as config.my_tool.enabled
config.TRACKING_DIR        # variable from .env or .env.local
```

The configuration is loaded the first time `config` is accessed. To load it
again, call `get_config.cache_clear()`. To load from other locations, for
example in tests, call {func}`load` directly:

```python
from xub.config import load

cfg = load('/tmp/xub', project_root='/tmp/project', export=False)
```

## Sources

| Source                      | Stored as      | Format |
|-----------------------------|----------------|--------|
| `~/.config/xub/config`      | Top-level keys | TOML   |
| `~/.config/xub/<name>`      | Key `<name>`   | TOML   |
| `<project-root>/.env`       | Top-level keys | dotenv |
| `<project-root>/.env.local` | Top-level keys | dotenv |

Sources are read in the order of the table; a later source overrides the keys
of an earlier one. Missing files are skipped. A file that cannot be parsed
raises {exc}`ConfigError` with the file path in the message.

In `~/.config/xub/`, hidden files and directories are ignored. For example,
`~/.config/xub/track` might contain:

```toml
[home]
include = ['~/.config/{hypr,git,foot}']
exclude = ['(^|/)cache/']
```

See {ref}`xub-track` for the meaning of these keys.

The project root is the nearest directory, starting at the current working
directory, that contains `pyproject.toml` or `.git`.

## Dotenv files

Dotenv files are parsed with [python-dotenv]. Each line has the form
`KEY=VALUE`, optionally preceded by `export`:

```bash
# Comments and blank lines are ignored.
TRACKING_DIR=~/tracking/laptop-setup
export TEXT_COLUMN_LIMIT=78
GREETING="hello\nworld"   # escapes are processed inside double quotes
PATTERN='a\nb'            # but not inside single quotes
```

Variable references such as `${HOME}` are not expanded. Values are strings;
a key without `=` has an empty value. Lines that cannot be parsed are skipped
with a warning.

[python-dotenv]: https://pypi.org/project/python-dotenv/

The dotenv variables are also added to `os.environ`, so code that reads
environment variables sees them. A variable already set in the process
environment is not overridden there, although the configuration keeps the
value from the file. Pass `export=False` to {func}`load` to leave
`os.environ` unchanged. Commit `.env` if it holds shared defaults, and keep
`.env.local` out of version control for local values and secrets.

## Attribute names

An attribute matches a key literally or after replacing hyphens in the key
with underscores, so `config.my_tool` finds the key `my-tool`. Assigning to
an attribute updates the matching key. Nested mappings, including those in
lists, become {class}`Config` instances.

Keys that are not valid identifiers, or that match a `dict` method such as
`items` or `keys`, are only available by subscription: `config['items']`.

## API

```{eval-rst}
.. autoclass:: Config
   :members: update, setdefault, copy

.. autoexception:: ConfigError

.. autofunction:: load

.. autofunction:: get_config

.. autofunction:: read_dotenv

.. autofunction:: find_project_root

.. autodata:: CONFIG_DIR

.. autodata:: MAIN_FILE

.. autodata:: DOTENV_FILES

.. autodata:: ROOT_MARKERS
```
