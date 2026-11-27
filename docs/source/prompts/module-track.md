# Command `track`

I want to create a module with a `track` command, managed by `typer`, to keep a record of system changes.

This command will execute a set of sub-commands, all of which will use a common destination directory. The name of this directory is determined by the `TRACKING_DIR` environment variable; if this variable is not defined, it defaults to `<USER-HOME>/tracking/<HOST-NAME>-setup`.

Each subcommand uses a different source; initial examples include the `/etc` directory and the user's home directory (`$HOME`).

For `/etc`, tracking will be maintained in `$TRACKING_DIR/etc`; all target files and directories must be owned by the current user and group.

For `$HOME`, tracking will be maintained in `$TRACKING_DIR/home`; a configuration file should be defined with two entries: `include` and `exclude`.
Each line under `include` should specify shell-style wildcards—for example, `~/.config/{hypr,omarchy,git,foot}`.
The lines in the `exclude` section must be regular expressions.
