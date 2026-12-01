(xub-track)=
# Module `xub.track`

```{eval-rst}
.. automodule:: xub.track
```

## Usage

```console
$ xub track [OPTIONS] [COMMAND]
```

| Command          | Source  | Destination          |
|------------------|---------|----------------------|
| `xub track`      | All     | All                  |
| `xub track etc`  | `/etc`  | `$TRACKING_DIR/etc`  |
| `xub track home` | `$HOME` | `$TRACKING_DIR/home` |

Options go before the command name:

| Option                     | Description                                       |
|----------------------------|---------------------------------------------------|
| `-d`, `--tracking-dir DIR` | Destination directory; overrides `$TRACKING_DIR`. |
| `-n`, `--dry-run`          | Show what would change, write nothing.            |
| `--delete`                 | Remove tracked files that are no longer selected. |
| `-v`, `--verbose`          | Also list unchanged files.                        |

For example:

```console
$ xub track -n home
$ sudo uv run xub track etc
```

Many files in `/etc` can only be read by root; run `xub track etc` through
`sudo` to copy them. Unreadable files are reported as errors, and the command
exits with status 1.

## Tracking directory

The destination is, in order of precedence:

1. the `--tracking-dir` option;
2. the `TRACKING_DIR` variable, from the environment or from the `.env` and
   `.env.local` files of the project (see {ref}`xub-config`);
3. `~/tracking/<HOST-NAME>-setup`, where `<HOST-NAME>` is the short host
   name.

A leading `~` in `TRACKING_DIR` is the home of the current user.

## Configuration

Each source reads `include` and `filter` from its table in
`~/.config/xub/track`:

```toml
[etc]
include = ['NetworkManager', 'pacman.conf', 'systemd/{logind,sleep}.conf']

[home]
include = [
    '~/.config/{hypr,omarchy,git,foot}',
    '~/.bash*',
]
filter = [
    '- cache/',
    '- *.log',
]
```

`include`
: Shell-style patterns, expanded by `bash` into the source arguments of
  `rsync`, like `rsync ~/.config/{git,foot} DEST` in a shell. Besides `*`,
  `?`, and `[...]`, a pattern can use `{a,b}` alternatives, which can be
  nested, and `**` for any number of directories. Hidden files match `*`. Any
  other shell expansion, such as `$VAR` or `$(command)`, is disabled. A
  relative pattern starts at the source root, and `~` is the home of the
  current user. A matching directory is copied with all its contents. Missing
  paths and paths outside the source root are ignored.

`filter`
: `rsync` filter rules (see "FILTER RULES" in `man rsync`), passed as
  `--filter` options in order. Use them to exclude files: `- cache/` skips
  every directory named `cache`, and a pattern starting with `/`, such as
  `- /.config/foot/foot.ini`, is anchored at the source root. They do not
  select files, so a `+` rule cannot add files outside `include`.

A source with no `include` patterns copies nothing and prints a hint.

## Copying

Files are copied with `rsync` and patterns are expanded with `bash`; both
must be installed. Each matching path is a source argument of
`rsync --relative`, so only the selected paths are visited.

- Regular files keep their contents, mode, and modification time.
- Symbolic links are copied as links, not followed.
- Directories keep the mode and modification time of their source.
- A file with the same size and modification time as its copy is unchanged
  and skipped.
- Every file and directory written into the tracking directory is owned by
  the current user and group. Under `sudo`, that is the user that ran `sudo`
  (`SUDO_UID` and `SUDO_GID`), whose home and `~/.config/xub` are also used.
- With `--delete`, files in the destination that are no longer selected, or
  that `filter` excludes, are removed, and so are directories left empty.
  Entries named `.git` are kept, so the tracking directory can be a Git
  repository.

## API

```{eval-rst}
.. autodata:: app
   :no-value:

.. autodata:: SOURCES
   :no-value:

.. autodata:: TRACKING_DIR_VAR

.. autodata:: CONFIG_KEY

.. autoclass:: Source
   :members: get_root

.. autoclass:: Owner

.. autoclass:: Result

.. autofunction:: get_owner

.. autofunction:: get_tracking_dir

.. autofunction:: select

.. autofunction:: sync
```
