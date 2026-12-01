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

- `include` -- shell-style patterns, with `{a,b}` alternatives and `**` for
  any number of directories, expanded by `bash` into the source arguments of
  `rsync`; relative patterns start at the source root;
- `filter` -- `rsync` filter rules, such as `- cache/`, to exclude files.

Every file and directory written into the tracking directory is owned by the
current user and group, also when `xub` runs through `sudo`.

"""

import os
import pwd
import re
import shlex
import shutil
import socket
import subprocess
from collections.abc import Iterable
from dataclasses import dataclass, field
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


#: Characters that `bash` may expand in `include` patterns: braces,
#: wildcards, and those of plain names.  Any other character is quoted.
_EXPANDABLE = re.compile(r'[\w{},*?\[\]!^.\-/@%+=:]')

#: `bash` script that prints its arguments expanded from the directory `$1`.
_EXPAND = 'shopt -s globstar dotglob nullglob; cd -- "$1" && printf "%s\\0"'


def _word(pattern: str) -> str:
    """Quote `pattern` for `bash`, except for its expandable characters."""
    return ''.join(
        char if _EXPANDABLE.fullmatch(char) else shlex.quote(char)
        for char in pattern
    )


def select(
    root: Path, include: Iterable[str], home: Path | None = None
) -> list[Path]:
    """Return the paths under `root` selected by the `include` patterns.

    The patterns are expanded by `bash`, as command arguments are: `{a,b}`
    alternatives, wildcards, and `**` for any number of directories; hidden
    files match `*`.  Any other shell expansion, such as `$VAR` or command
    substitution, is disabled by quoting.  A relative pattern starts at
    `root`, and a leading `~` is `home`.

    Paths are relative to `root`, and sorted.  Missing paths, paths outside
    `root`, and paths inside another selected directory are ignored.

    :raises OSError: If `bash` fails, for instance when `root` is missing.

    """
    home = home or Path.home()
    root = Path(os.path.abspath(root))
    words = []
    for pattern in include:
        if pattern == '~' or pattern.startswith('~/'):
            pattern = str(home) + pattern[1:]
        words.append(_word(pattern))
    process = subprocess.run(
        ['bash', '--noprofile', '--norc', '-c', ' '.join([_EXPAND, *words])]
        + ['bash', str(root)],
        capture_output=True,
        text=True,
        check=False,
    )
    if process.returncode == 0:
        found: set[Path] = set()
        for name in process.stdout.split('\0')[:-1]:
            path = Path(os.path.abspath(root / name))
            if (
                path != root
                and path.is_relative_to(root)
                and os.path.lexists(path)
            ):
                found.add(path.relative_to(root))
        return sorted(
            path
            for path in found
            if not any(parent in found for parent in path.parents)
        )
    else:
        message = process.stderr.strip()
        raise OSError(message or f"bash exited with {process.returncode}")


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


def _pattern(relative: Path, suffix: str = '') -> str:
    """Return an anchored `rsync` filter pattern matching only `relative`.

    The `suffix` is `/` for a directory, or `/***` for a whole tree.  A
    backslash escapes wildcards only in patterns that contain wildcards.

    """
    name = relative.as_posix()
    if _WILDCARDS.search(name + suffix):
        name = re.sub(r'([*?[\\])', r'\\\1', name)
    return '/' + name + suffix


def _rules(root: Path, paths: Iterable[Path]) -> list[str]:
    """Return `rsync` include patterns for `paths` and their ancestors.

    Directories under `root` are included with all their contents.

    """
    rules: dict[str, None] = {}
    for relative in paths:
        for parent in reversed(relative.parents[:-1]):
            rules[_pattern(parent, '/')] = None
        source = root / relative
        if source.is_dir() and not source.is_symlink():
            rules[_pattern(relative, '/***')] = None
        else:
            rules[_pattern(relative)] = None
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
    filters: Iterable[str] = (),
    delete: bool = False,
    dry_run: bool = False,
) -> Result:
    """Copy `paths`, relative to `root`, from `root` into `dest` with `rsync`.

    The paths are the source arguments of `rsync --relative`; directories are
    copied with all their contents.  Regular files keep their contents, mode,
    and modification time; symbolic links are copied as links.  Files with
    the same size and modification time as their copy are skipped.  Every
    file and directory written is owned by `owner`.

    :param filters: `rsync` filter rules, such as `- cache/`; patterns
        starting with `/` are anchored at `root`.
    :param delete: Remove files in `dest` that are not in `paths`, or that
        are excluded by `filters`, and the directories left empty.  A `.git`
        entry at any level is never removed.
    :param dry_run: Report what would change without writing anything.

    """
    result = Result()
    root = Path(os.path.abspath(root))
    selected = list(paths)
    rules = [f'--filter={rule}' for rule in filters]
    command = shutil.which('rsync')
    if command is not None:
        options = [
            command,
            '--recursive',
            '--links',
            '--perms',
            '--times',
            f'--chown={owner.uid}:{owner.gid}',
            '--out-format=%i %n',
        ]
        if dry_run:
            options.append('--dry-run')
        else:
            _make_dirs(dest, owner)
        if selected:
            sources = [f'{root}/./{path.as_posix()}' for path in selected]
            copy = [
                *options,
                '--relative',
                '--itemize-changes',
                '--itemize-changes',
                *rules,
                *sources,
                f'{dest}/',
            ]
            _rsync(copy, '', root, dest, result)
        if delete:
            prune = [
                *options,
                '--existing',
                '--ignore-existing',
                '--delete',
                '--delete-excluded',
                '--filter=P .git',
                *rules,
                '--from0',
                '--include-from=-',
                '--exclude=*',
                f'{root}/',
                f'{dest}/',
            ]
            includes = ''.join(f'{rule}\0' for rule in _rules(root, selected))
            _rsync(prune, includes, root, dest, result)
    else:
        result.errors.append("rsync: command not found")
    for names in (result.copied, result.unchanged, result.removed):
        names.sort()
    return result


def _rsync(
    args: list[str], stdin: str, root: Path, dest: Path, result: Result
) -> None:
    """Run `rsync` with `args` and `stdin`; add its outcome to `result`."""
    process = subprocess.run(
        args, input=stdin, capture_output=True, text=True, check=False
    )
    _collect(process.stdout, result)
    for line in process.stderr.splitlines():
        if not line.startswith('rsync error:'):
            result.errors.append(_error(line, root, dest))
        elif process.returncode not in _PARTIAL:
            result.errors.append(line)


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
        'filter': list(settings.get('filter', [])),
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
            paths = select(root, settings['include'], options.owner.home)
        except OSError as error:
            typer.echo(
                f"{source.name}: cannot expand 'include': {error}", err=True
            )
            ok = False
        else:
            result = sync(
                root,
                dest,
                paths,
                options.owner,
                filters=settings['filter'],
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
