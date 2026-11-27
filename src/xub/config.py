"""Application configuration for `xub`.

The configuration is a :class:`Config`, a :class:`dict` whose keys are also
exposed as attributes, recursively.  Hyphens in key names become underscores
in attribute names, so `config['dry-run']` is also `config.dry_run`.

:func:`load` builds the configuration from these sources, in order; a later
source overrides the keys of an earlier one:

1. `~/.config/xub/config`, merged at the top level;
2. every other regular file in `~/.config/xub/`, each one stored under a key
   named after the file (`~/.config/xub/track` becomes `config.track`);
3. `.env` at the project root;
4. `.env.local` at the project root.

Files in the configuration directory use the TOML format.  Variables from the
`.env` files are also exported to :data:`os.environ`, without overriding
variables already defined in the environment.

The module attribute `config` is the configuration of the application.  It
is loaded on first access and cached.

"""

import os
import re
import tomllib
from collections.abc import Iterable, Mapping
from functools import cache
from pathlib import Path
from typing import Any, Self

__all__ = [
    'CONFIG_DIR',
    'Config',
    'ConfigError',
    'find_project_root',
    'get_config',
    'load',
    'read_dotenv',
]

#: Directory that holds the user configuration files.
CONFIG_DIR = Path('~/.config/xub')

#: Name of the main configuration file inside :data:`CONFIG_DIR`.
MAIN_FILE = 'config'

#: Dotenv files read from the project root; later files take precedence.
DOTENV_FILES = ('.env', '.env.local')

#: Entries whose presence marks a directory as a project root.
ROOT_MARKERS = ('pyproject.toml', '.git')

_DOTENV_LINE = re.compile(
    r'''^\s*(?:export\s+)?(?P<key>[A-Za-z_][A-Za-z0-9_.-]*)\s*=\s*(?P<value>.*?)\s*$'''
)

_ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '"': '"', '\\': '\\'}
_ESCAPE = re.compile(r'\\([ntr"\\])')


class ConfigError(Exception):
    """Error raised when a configuration file cannot be read."""


def _wrap(value: Any) -> Any:
    """Convert mappings into `Config` instances, recursively."""
    if isinstance(value, Config):
        return value
    if isinstance(value, Mapping):
        return Config(value)
    if isinstance(value, list):
        return [_wrap(item) for item in value]
    if isinstance(value, tuple):
        return tuple(_wrap(item) for item in value)
    return value


class Config(dict):  # noqa: FURB189 (must be a real `dict`)
    """Dictionary whose keys are also available as attributes.

    Nested mappings are converted into `Config` instances when they are
    stored, also inside lists and tuples.  An attribute name matches a key
    either literally or after replacing the hyphens of the key with
    underscores::

        >>> cfg = Config({'log-level': 'info', 'track': {'max-depth': 2}})
        >>> cfg.log_level
        'info'
        >>> cfg.track.max_depth
        2

    Missing attributes raise :exc:`AttributeError`; missing keys raise
    :exc:`KeyError`.

    """

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__()
        self.update(*args, **kwargs)

    def __setitem__(self, key: Any, value: Any) -> None:
        super().__setitem__(key, _wrap(value))

    def update(self, *args: Any, **kwargs: Any) -> None:
        """Update the configuration, converting nested mappings."""
        for key, value in dict(*args, **kwargs).items():
            self[key] = value

    def setdefault(self, key: Any, default: Any = None) -> Any:
        """Return `self[key]`, storing `default` first if it is missing."""
        if key not in self:
            self[key] = default
        return self[key]

    def copy(self) -> Config:
        """Return a shallow copy as a `Config`."""
        return Config(self)

    def __or__(self, other: Any) -> Config:
        if not isinstance(other, Mapping):
            return NotImplemented
        result = self.copy()
        result.update(other)
        return result

    def __ior__(self, other: Any) -> Self:
        self.update(other)
        return self

    def _key_for(self, name: str) -> Any:
        """Return the key that matches attribute `name`, or raise."""
        if name in self:
            return name
        for key in self:
            if isinstance(key, str) and key.replace('-', '_') == name:
                return key
        raise AttributeError(name)

    def __getattr__(self, name: str) -> Any:
        if name.startswith('__'):
            raise AttributeError(name)
        return self[self._key_for(name)]

    def __setattr__(self, name: str, value: Any) -> None:
        try:
            key = self._key_for(name)
        except AttributeError:
            key = name
        self[key] = value

    def __delattr__(self, name: str) -> None:
        del self[self._key_for(name)]

    def __dir__(self) -> Iterable[str]:
        names = {
            key.replace('-', '_')
            for key in self
            if isinstance(key, str) and key.replace('-', '_').isidentifier()
        }
        return sorted(set(super().__dir__()) | names)

    def __repr__(self) -> str:
        return f'{type(self).__name__}({super().__repr__()})'


def _read_toml(path: Path) -> dict[str, Any]:
    """Parse the TOML file at `path`."""
    try:
        with path.open('rb') as file:
            return tomllib.load(file)
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise ConfigError(
            f"Cannot read configuration file {path}: {error}"
        ) from error


def _unquote(value: str) -> str:
    """Return a dotenv value without quotes or trailing comments."""
    if value[:1] in {'"', "'"}:
        quote = value[0]
        end = value.find(quote, 1)
        if end != -1:
            inner = value[1:end]
            if quote == '"':
                inner = _ESCAPE.sub(lambda m: _ESCAPES[m[1]], inner)
            return inner
    return re.sub(r'\s+#.*$', '', value)


def read_dotenv(path: Path) -> dict[str, str]:
    """Return the variables defined in the dotenv file at `path`.

    Each line has the form `KEY=VALUE`, optionally preceded by `export`.
    Blank lines and lines starting with `#` are ignored.  Values may be
    enclosed in single or double quotes; escape sequences are only processed
    inside double quotes.  Unquoted values end at a ` #` comment.  Variable
    references such as `${HOME}` are not expanded.

    """
    try:
        text = path.read_text(encoding='utf-8')
    except OSError as error:
        raise ConfigError(
            f"Cannot read dotenv file {path}: {error}"
        ) from error
    result = {}
    for line in text.splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        match = _DOTENV_LINE.match(line)
        if match is None:
            raise ConfigError(f"Invalid line in dotenv file {path}: {line!r}")
        result[match['key']] = _unquote(match['value'])
    return result


def find_project_root(start: Path | None = None) -> Path | None:
    """Return the nearest project root at or above `start`.

    A project root is a directory that contains one of :data:`ROOT_MARKERS`.
    `start` defaults to the current working directory.  Return `None` if no
    ancestor qualifies.

    """
    start = (start or Path.cwd()).resolve()
    for directory in (start, *start.parents):
        if any((directory / marker).exists() for marker in ROOT_MARKERS):
            return directory
    return None


def load(
    config_dir: Path | str | None = None,
    project_root: Path | str | None = None,
    *,
    export: bool = True,
) -> Config:
    """Load and return the application configuration.

    :param config_dir: Directory with the configuration files; defaults to
        :data:`CONFIG_DIR`.  A missing directory yields no keys.
    :param project_root: Directory with the dotenv files; defaults to
        :func:`find_project_root`.
    :param export: If true, add the dotenv variables to :data:`os.environ`
        unless they are already defined there.
    :raises ConfigError: If a file exists but cannot be parsed.

    """
    config = Config()
    directory = Path(config_dir or CONFIG_DIR).expanduser()
    main = directory / MAIN_FILE
    if main.is_file():
        config.update(_read_toml(main))
    if directory.is_dir():
        for path in sorted(directory.iterdir()):
            if path.name == MAIN_FILE or path.name.startswith('.'):
                continue
            if path.is_file():
                config[path.name] = _read_toml(path)

    root = Path(project_root) if project_root else find_project_root()
    variables: dict[str, str] = {}
    if root is not None:
        for name in DOTENV_FILES:
            path = root / name
            if path.is_file():
                variables.update(read_dotenv(path))
    config.update(variables)
    if export:
        for key, value in variables.items():
            os.environ.setdefault(key, value)
    return config


@cache
def get_config() -> Config:
    """Return the application configuration, loading it on the first call.

    Call `get_config.cache_clear()` to load it again on the next call.

    """
    return load()


def __getattr__(name: str) -> Any:
    """Load the module attribute `config` lazily."""
    if name == 'config':
        return get_config()
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
