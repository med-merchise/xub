"""Keep a record of system changes.

The `xub track` command copies selected files, with `rsync`, from several
sources into a common tracking directory, so changes can be reviewed and
versioned there.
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
import subprocess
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
    if value:
        if value == '~' or value.startswith('~/'):
            value = str(owner.home) + value[1:]
        return Path(value)
    else:
        host = socket.gethostname().split('.')[0]
        return owner.home / 'tracking' / f'{host}-setup'


def expand_braces(pattern: str) -> list[str]:
    """Expand shell-style `{a,b}` alternatives, including nested ones.

    Braces without a top-level comma, such as `{a}`, are kept literally.  An
    unclosed brace stops the expansion, and the rest is kept literally.

    """
    start, group, unclosed = 0, None, False
    while (group is None) and (not unclosed) and (start < len(pattern)):
        if pattern[start] == '{':
            end, commas = _match_brace(pattern, start)
            if end is not None:
                if commas:
                    group = (start, end, commas)
                else:
                    start += 1
            else:
                unclosed = True
        else:
            start += 1
    if group is not None:
        start, end, commas = group
        head, tail = pattern[:start], pattern[end + 1 :]
        bounds = [start, *commas, end]
        options = [pattern[a + 1 : b] for a, b in pairwise(bounds)]
        return [
            expanded
            for option in options
            for expanded in expand_braces(head + option + tail)
        ]
    else:
        return [pattern]


def _match_brace(pattern: str, start: int) -> tuple[int | None, list[int]]:
    """Find the brace that closes `pattern[start]`, and its top-level commas.

    Return the index of the closing brace, or `None` if there is none, and
    the indexes of the commas directly inside the braces.

    """
    end, depth, commas, closed = start, 0, [], False
    while (not closed) and (end < len(pattern)):
        if pattern[end] == '{':
            depth += 1
        elif pattern[end] == '}':
            depth -= 1
            closed = depth == 0
        elif pattern[end] == ',' and depth == 1:
            commas.append(end)
        if not closed:
            end += 1
    return (end if closed else None), commas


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
    excluded = any(
        _is_excluded(Path(*relative.parts[: i + 1]).as_posix(), exclude)
        for i in range(len(relative.parts))
    )
    if not excluded:
        if path.is_dir() and not path.is_symlink():
            try:
                children = sorted(path.iterdir())
            except OSError:
                # Unreadable directories are reported by `sync`.
                yield relative
            else:
                for child in children:
                    yield from _walk(root, child, exclude)
        elif path.is_symlink() or path.exists():
            yield relative


def _chown(path: Path, owner: Owner) -> None:
    info = path.lstat()
    if (info.st_uid, info.st_gid) != (owner.uid, owner.gid):
        os.lchown(path, owner.uid, owner.gid)


def _make_dirs(target: Path, owner: Owner) -> None:
    """Create `target` and missing ancestors, owned by `owner`."""
    for directory in reversed((target, *target.parents)):
        if not directory.exists():
            directory.mkdir()
            _chown(directory, owner)
        elif directory == target:
            _chown(directory, owner)


#: Wildcard characters of `rsync` filter patterns.
_WILDCARDS = re.compile(r'[*?[]')

#: An item of `rsync --out-format='%i %n'`: change summary and name.
_ITEM = re.compile(r'^(\*deleting +|[<>ch.][fdLDS].{9} )(.+)$')

#: An `rsync` error about a file: quoted path and reason.
_FILE_ERROR = re.compile(
    r'"(?P<path>[^"]+)"[^"]*: (?P<reason>[^:"]+?)(?: \(\d+\))?$'
)

#: `rsync` exit status for partial transfers (some files failed).
_PARTIAL = (23, 24)


def _pattern(relative: Path, directory: bool) -> str:
    """Return an anchored `rsync` filter pattern matching only `relative`.

    A backslash escapes wildcards only in patterns that contain wildcards.

    """
    name = relative.as_posix()
    if _WILDCARDS.search(name):
        name = re.sub(r'([*?[\\])', r'\\\1', name)
    return '/' + name + ('/' if directory else '')


def _rules(paths: Iterable[Path]) -> list[str]:
    """Return `rsync` include patterns for `paths` and their ancestors."""
    rules: dict[str, None] = {}
    for relative in paths:
        for parent in reversed(relative.parents[:-1]):
            rules[_pattern(parent, True)] = None
        rules[_pattern(relative, False)] = None
    return list(rules)


def _error(line: str, root: Path, dest: Path) -> str:
    """Rewrite an `rsync` error line as `<relative-path>: <reason>`."""
    match = _FILE_ERROR.search(line)
    if match is not None:
        path = Path(match['path'])
        base = next((b for b in (root, dest) if path.is_relative_to(b)), None)
        if base is not None:
            relative = path.relative_to(base).as_posix()
            return f"{relative}: {match['reason']}"
        else:
            return line
    else:
        return line


def sync(
    root: Path,
    dest: Path,
    paths: Iterable[Path],
    owner: Owner,
    *,
    delete: bool = False,
    dry_run: bool = False,
) -> Result:
    """Copy `paths`, relative to `root`, from `root` into `dest` with `rsync`.

    Regular files keep their contents, mode, and modification time; symbolic
    links are copied as links.  Files with the same size and modification
    time as their copy are skipped.  Every file and directory written is
    owned by `owner`.

    :param delete: Remove files in `dest` that are not in `paths`, and
        directories left empty.  A `.git` entry at any level is never
        removed.
    :param dry_run: Report what would change without writing anything.

    """
    result = Result()
    selected: list[Path] = []
    for relative in paths:
        source = root / relative
        if source.is_symlink() or not source.is_dir():
            selected.append(relative)
        else:
            result.errors.append(
                f"{relative.as_posix()}: cannot read directory"
            )
    command = shutil.which('rsync')
    if command is not None:
        if not dry_run:
            _make_dirs(dest, owner)
        args = [
            command,
            '--recursive',
            '--links',
            '--perms',
            '--times',
            f'--chown={owner.uid}:{owner.gid}',
            '--itemize-changes',
            '--itemize-changes',
            '--out-format=%i %n',
            '--filter=P .git',
            '--from0',
            '--include-from=-',
            '--exclude=*',
        ]
        if delete:
            args += ['--delete', '--delete-excluded']
        if dry_run:
            args.append('--dry-run')
        args += [f'{root}/', f'{dest}/']
        rules = ''.join(f'{rule}\0' for rule in _rules(selected))
        process = subprocess.run(
            args, input=rules, capture_output=True, text=True, check=False
        )
        _collect(process.stdout, result)
        for line in process.stderr.splitlines():
            if not line.startswith('rsync error:'):
                result.errors.append(_error(line, root, dest))
            elif process.returncode not in _PARTIAL:
                result.errors.append(line)
    else:
        result.errors.append("rsync: command not found")
    for names in (result.copied, result.unchanged, result.removed):
        names.sort()
    return result


def _collect(output: str, result: Result) -> None:
    """Add the files itemized by `rsync` in `output` to `result`."""
    for line in output.splitlines():
        match = _ITEM.match(line)
        if match is not None and not match[2].endswith('/'):
            change, name = match[1].rstrip(), match[2]
            if change == '*deleting':
                result.removed.append(name)
            elif change[0] == '.' and change[2:].strip() == '':
                result.unchanged.append(name)
            else:
                result.copied.append(name)


def _load_config(owner: Owner) -> Config:
    """Return the configuration of `owner`, also under `sudo`."""
    if owner.home == Path.home():
        return get_config()
    else:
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
    if settings['include']:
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
            ok = False
        else:
            result = sync(
                root,
                dest,
                paths,
                options.owner,
                delete=options.delete,
                dry_run=options.dry_run,
            )
            _report(source.name, dest, result, options)
            ok = not result.errors
    else:
        typer.echo(
            f"{source.name}: nothing to track; add 'include' to the"
            f" [{source.name}] table of ~/.config/xub/{CONFIG_KEY}.",
            err=True,
        )
        ok = True
    return ok


def _report(name: str, dest: Path, result: Result, options: _Options) -> None:
    """Print the outcome of tracking the source `name` into `dest`."""
    for path in result.copied:
        typer.echo(f"copied {name}/{path}")
    for path in result.removed:
        typer.echo(f"removed {name}/{path}")
    if options.verbose:
        for path in result.unchanged:
            typer.echo(f"unchanged {name}/{path}")
    for message in result.errors:
        typer.echo(f"error: {name}/{message}", err=True)
    prefix = "would copy" if options.dry_run else "copied"
    typer.echo(
        f"{name}: {prefix} {len(result.copied)},"
        f" unchanged {len(result.unchanged)}, removed {len(result.removed)},"
        f" errors {len(result.errors)} -> {dest}"
    )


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
