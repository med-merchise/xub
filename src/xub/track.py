"""Keep a record of system changes.

The `xub track` command copies selected files from several sources into a
common tracking directory, so changes can be reviewed and versioned there.
Each source is a subcommand with its own subdirectory:

- `xub track etc` copies from `/etc` into `$TRACKING_DIR/etc`;
- `xub track home` copies from `$HOME` into `$TRACKING_DIR/home`.

Running `xub track` without a subcommand runs all of them.

The tracking directory is `$TRACKING_DIR`, read after the dotenv files of
:mod:`xub.config` are loaded, or `~/tracking/<HOST-NAME>-setup`.  Files are
selected by the `[etc]` and `[home]` tables of `~/.config/xub/track`:

- `include` -- shell-style wildcards, with `{a,b}` alternatives and `**` for
  any number of directories; relative patterns start at the source root;
- `exclude` -- regular expressions searched in the path relative to the
  source root.

Every file and directory written into the tracking directory is owned by the
current user and group, also when `xub` runs through `sudo`.

"""

import glob
import os
import pwd
import re
import shutil
import socket
import stat
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Annotated, Any

import typer

from xub.cli import add_group
from xub.config import CONFIG_DIR, Config, get_config, load

__all__ = [
    'SOURCES',
    'Owner',
    'Result',
    'Source',
    'app',
    'expand_braces',
    'get_owner',
    'get_tracking_dir',
    'select',
    'sync',
]

#: Environment variable with the tracking directory.
TRACKING_DIR_VAR = 'TRACKING_DIR'

#: Configuration key (file `~/.config/xub/track`) with the source settings.
CONFIG_KEY = 'track'


@dataclass(frozen=True)
class Owner:
    """User and group that own the tracked copies."""

    uid: int
    gid: int
    home: Path


@dataclass(frozen=True)
class Source:
    """A tree of files to track.

    :param name: Subcommand name and destination subdirectory.
    :param help: Short help of the subcommand.
    :param root: Source root; `None` means the home of the owner.

    """

    name: str
    help: str
    root: Path | None = None

    def get_root(self, owner: Owner) -> Path:
        """Return the source root for `owner`."""
        return self.root or owner.home


@dataclass
class Result:
    """Outcome of :func:`sync`, as paths relative to the source root."""

    copied: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


#: Tracked sources, in the order `xub track` runs them.
SOURCES = (
    Source('etc', "Track files from /etc.", Path('/etc')),
    Source('home', "Track files from the home directory."),
)


def get_owner() -> Owner:
    """Return the current user, or the invoking user under `sudo`."""
    uid = int(os.environ.get('SUDO_UID', os.getuid()))
    gid = int(os.environ.get('SUDO_GID', os.getgid()))
    try:
        home = Path(pwd.getpwuid(uid).pw_dir)
    except KeyError:  # pragma: no cover
        home = Path.home()
    return Owner(uid, gid, home)


def get_tracking_dir(owner: Owner | None = None) -> Path:
    """Return the tracking directory.

    Use `$TRACKING_DIR`, after loading the dotenv files of the project, or
    `<USER-HOME>/tracking/<HOST-NAME>-setup`.  A leading `~` is the home of
    `owner`.

    """
    owner = owner or get_owner()
    get_config()
    value = os.environ.get(TRACKING_DIR_VAR)
    if not value:
        host = socket.gethostname().split('.')[0]
        return owner.home / 'tracking' / f'{host}-setup'
    if value == '~' or value.startswith('~/'):
        value = str(owner.home) + value[1:]
    return Path(value)


def expand_braces(pattern: str) -> list[str]:
    """Expand shell-style `{a,b}` alternatives, including nested ones.

    Braces without a top-level comma, such as `{a}`, are kept literally.

    """
    for start, char in enumerate(pattern):
        if char != '{':
            continue
        depth, commas = 0, []
        for end in range(start, len(pattern)):
            if pattern[end] == '{':
                depth += 1
            elif pattern[end] == '}':
                depth -= 1
                if depth == 0:
                    break
            elif pattern[end] == ',' and depth == 1:
                commas.append(end)
        else:
            return [pattern]
        if not commas:
            continue
        head, tail = pattern[:start], pattern[end + 1 :]
        bounds = [start, *commas, end]
        options = [pattern[a + 1 : b] for a, b in pairwise(bounds)]
        return [
            expanded
            for option in options
            for expanded in expand_braces(head + option + tail)
        ]
    return [pattern]


def _is_excluded(relative: str, exclude: Iterable[re.Pattern[str]]) -> bool:
    return any(regex.search(relative) for regex in exclude)


def select(
    root: Path,
    include: Iterable[str],
    exclude: Iterable[str] = (),
    home: Path | None = None,
) -> Iterator[Path]:
    """Yield the paths under `root` selected by the patterns.

    Each `include` pattern is expanded (`{a,b}`, `~`, wildcards); matching
    directories are walked recursively.  Paths are relative to `root`, and
    sorted; paths outside `root` are ignored.  Directories are not yielded,
    only regular files and symbolic links.  A path, or one of its parent
    directories, that matches an `exclude` regular expression is skipped.

    """
    home = home or Path.home()
    regexes = [re.compile(pattern) for pattern in exclude]
    root = Path(os.path.abspath(root))
    found: set[Path] = set()
    for pattern in include:
        for expanded in expand_braces(pattern):
            if expanded == '~' or expanded.startswith('~/'):
                expanded = str(home) + expanded[1:]
            full = os.path.join(root, expanded)
            for match in glob.glob(full, recursive=True, include_hidden=True):
                path = Path(os.path.abspath(match))
                if path.is_relative_to(root):
                    found.update(_walk(root, path, regexes))
    yield from sorted(found)


def _walk(
    root: Path, path: Path, exclude: list[re.Pattern[str]]
) -> Iterator[Path]:
    relative = path.relative_to(root)
    if relative.parts and any(
        _is_excluded(Path(*relative.parts[: i + 1]).as_posix(), exclude)
        for i in range(len(relative.parts))
    ):
        return
    if path.is_dir() and not path.is_symlink():
        try:
            children = sorted(path.iterdir())
        except OSError:
            # Unreadable directories are reported by `sync`.
            yield relative
            return
        for child in children:
            yield from _walk(root, child, exclude)
    elif path.is_symlink() or path.exists():
        yield relative


def _same(source: Path, target: Path) -> bool:
    """Tell whether `target` is already an up-to-date copy of `source`."""
    try:
        src, dst = source.lstat(), target.lstat()
    except OSError:
        return False
    if stat.S_ISLNK(src.st_mode) or stat.S_ISLNK(dst.st_mode):
        return (
            stat.S_ISLNK(src.st_mode)
            and stat.S_ISLNK(dst.st_mode)
            and os.readlink(source) == os.readlink(target)
        )
    return (
        stat.S_ISREG(dst.st_mode)
        and src.st_size == dst.st_size
        and src.st_mtime_ns == dst.st_mtime_ns
    )


def _chown(path: Path, owner: Owner) -> None:
    info = path.lstat()
    if (info.st_uid, info.st_gid) != (owner.uid, owner.gid):
        os.lchown(path, owner.uid, owner.gid)


def _make_dirs(base: Path, relative: Path, owner: Owner) -> None:
    """Create `base / relative` and missing ancestors, owned by `owner`.

    Existing directories from `base` down are also given to `owner`.

    """
    target = base / relative
    for directory in reversed((target, *target.parents)):
        if not directory.exists():
            directory.mkdir()
            _chown(directory, owner)
        elif directory == base or directory.is_relative_to(base):
            _chown(directory, owner)


def sync(
    root: Path,
    dest: Path,
    paths: Iterable[Path],
    owner: Owner,
    *,
    delete: bool = False,
    dry_run: bool = False,
) -> Result:
    """Copy `paths`, relative to `root`, from `root` into `dest`.

    Regular files keep their contents, mode, and modification time; symbolic
    links are copied as links.  Unchanged files are skipped.  Every file and
    directory written is owned by `owner`.

    :param delete: Remove files in `dest` that are not in `paths`.  A `.git`
        entry at any level is never removed.
    :param dry_run: Report what would change without writing anything.

    """
    result = Result()
    expected: set[Path] = set()
    for relative in paths:
        expected.add(relative)
        source, target = root / relative, dest / relative
        name = relative.as_posix()
        if source.is_dir() and not source.is_symlink():
            result.errors.append(f"{name}: cannot read directory")
            continue
        if _same(source, target):
            result.unchanged.append(name)
            continue
        if not dry_run:
            try:
                _make_dirs(dest, relative.parent, owner)
                if target.is_symlink() or target.is_file():
                    target.unlink()
                elif target.is_dir():
                    shutil.rmtree(target)
                shutil.copy2(source, target, follow_symlinks=False)
                _chown(target, owner)
            except OSError as error:
                result.errors.append(f"{name}: {error.strerror or error}")
                continue
        result.copied.append(name)
    if delete and dest.is_dir():
        _prune(dest, dest, expected, result, dry_run)
    return result


def _prune(
    dest: Path,
    directory: Path,
    expected: set[Path],
    result: Result,
    dry_run: bool,
) -> bool:
    """Remove unexpected files below `directory`; tell if it became empty."""
    empty = True
    for path in sorted(directory.iterdir()):
        if path.name == '.git':
            empty = False
            continue
        relative = path.relative_to(dest)
        if path.is_dir() and not path.is_symlink():
            if _prune(dest, path, expected, result, dry_run) and not dry_run:
                path.rmdir()
            else:
                empty = False
        elif relative not in expected:
            result.removed.append(relative.as_posix())
            if not dry_run:
                path.unlink()
        else:
            empty = False
    return empty


def _load_config(owner: Owner) -> Config:
    """Return the configuration of `owner`, also under `sudo`."""
    if owner.home == Path.home():
        return get_config()
    relative = CONFIG_DIR.expanduser().relative_to(Path.home())
    return load(owner.home / relative)


def _settings(config: Config, name: str) -> dict[str, Any]:
    settings = config.get(CONFIG_KEY, {}).get(name, {})
    return {
        'include': list(settings.get('include', [])),
        'exclude': list(settings.get('exclude', [])),
    }


@dataclass
class _Options:
    tracking_dir: Path
    owner: Owner
    config: Config
    delete: bool
    dry_run: bool
    verbose: bool


def _run(source: Source, options: _Options) -> bool:
    """Track `source`; return whether it finished without errors."""
    settings = _settings(options.config, source.name)
    if not settings['include']:
        typer.echo(
            f"{source.name}: nothing to track; add 'include' to the"
            f" [{source.name}] table of ~/.config/xub/{CONFIG_KEY}.",
            err=True,
        )
        return True
    root = source.get_root(options.owner)
    dest = options.tracking_dir / source.name
    try:
        paths = list(
            select(
                root,
                settings['include'],
                settings['exclude'],
                options.owner.home,
            )
        )
    except re.error as error:
        typer.echo(
            f"{source.name}: invalid exclude pattern: {error}", err=True
        )
        return False
    result = sync(
        root,
        dest,
        paths,
        options.owner,
        delete=options.delete,
        dry_run=options.dry_run,
    )
    for name in result.copied:
        typer.echo(f"copied {source.name}/{name}")
    for name in result.removed:
        typer.echo(f"removed {source.name}/{name}")
    if options.verbose:
        for name in result.unchanged:
            typer.echo(f"unchanged {source.name}/{name}")
    for message in result.errors:
        typer.echo(f"error: {source.name}/{message}", err=True)
    prefix = "would copy" if options.dry_run else "copied"
    typer.echo(
        f"{source.name}: {prefix} {len(result.copied)},"
        f" unchanged {len(result.unchanged)}, removed {len(result.removed)},"
        f" errors {len(result.errors)} -> {dest}"
    )
    return not result.errors


#: The `track` group of commands.
app = typer.Typer(help="Keep a record of system changes.")


@app.callback(invoke_without_command=True)
def _track(
    ctx: typer.Context,
    tracking_dir: Annotated[
        Path | None,
        typer.Option(
            '--tracking-dir',
            '-d',
            help="Destination directory [default: $TRACKING_DIR or ~/tracking/<HOST-NAME>-setup].",
            show_default=False,
        ),
    ] = None,
    delete: Annotated[
        bool,
        typer.Option(
            '--delete',
            help="Remove tracked files that are no longer selected.",
        ),
    ] = False,
    dry_run: Annotated[
        bool,
        typer.Option(
            '--dry-run', '-n', help="Show what would change, write nothing."
        ),
    ] = False,
    verbose: Annotated[
        bool,
        typer.Option('--verbose', '-v', help="Also list unchanged files."),
    ] = False,
) -> None:
    """Keep a record of system changes; without a command, run all of them."""
    owner = get_owner()
    ctx.obj = _Options(
        tracking_dir=tracking_dir or get_tracking_dir(owner),
        owner=owner,
        config=_load_config(owner),
        delete=delete,
        dry_run=dry_run,
        verbose=verbose,
    )
    if ctx.invoked_subcommand is None:
        ok = [_run(source, ctx.obj) for source in SOURCES]
        if not all(ok):
            raise typer.Exit(1)


def _make_command(source: Source) -> None:
    def command(ctx: typer.Context) -> None:
        current = next(s for s in SOURCES if s.name == source.name)
        if not _run(current, ctx.obj):
            raise typer.Exit(1)

    command.__doc__ = source.help
    app.command(source.name)(command)


for _source in SOURCES:
    _make_command(_source)

add_group(app, 'track')
