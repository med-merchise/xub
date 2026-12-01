# Use `rsync`'s native shell-style wildcards

The `expand_braces` function in the `track` module is entirely unnecessary; `rsync` natively supports shell-style wildcards.

For example:

```bash
rsync -auv $HOME/work/{system,common} /tmp/
```

Adjust the design to leverage this `rsync` feature. If necessary, propose a new structure for the configuration files associated with `track`.

Additionally, modify the exclusion logic to use `rsync`’s "FILTER RULES" instead of regular expressions.
Keep in mind that these "FILTER RULES" could also be utilized for future extensions to the `track` command.
