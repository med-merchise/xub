"""Set up and manage a Linux-based workstation."""

# Modules that register commands must be imported before `main` runs.
from xub import track  # noqa: F401
from xub.cli import main

__all__ = ['main']
