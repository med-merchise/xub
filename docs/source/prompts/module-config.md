# Module `config`

Create a module named `config` to manage application configurations.

The configuration must reside in a data structure compatible with a `dict`. This object should also recursively expose all keys as attributes, converting any hyphens (`-`) in the names into underscores (`_`).
The configuration should be loaded from `~/.config/xub/config`. Additionally, all other files within `~/.config/xub/` should be loaded as keys; for example, `~/.config/xub/track` should be accessible as the object `config.track`.
Furthermore, the module should load configuration from a `.env` or `.env.local` file at the project root, as applicable.

Generate documentation and tests for this module.
