"""wiring: where the CLI gets what it acts on, and whether a person answers on a terminal. Replaced by the tests (monkeypatch), nothing else."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from typing import TYPE_CHECKING

import typer

from debussy.kernel.settings import Settings

if TYPE_CHECKING:
    from debussy.build import Debussy
    from debussy_cli import stack as _stack

settings: Callable[[], Settings] = Settings.from_env


def debussy(s: Settings | None = None) -> Debussy:
    """Every brick, on the ledger of the settings `s` (default: `settings()`, those the environment names)."""
    from debussy.build import build  # deferred: the domain loads when a command needs it, not at import

    return build(s or settings())


def reexec() -> None:
    """Run the same command again in this process (same pid, same terminal): after an update, the new code takes over."""
    os.execv(sys.executable, sys.orig_argv)


def interactive() -> bool:
    """A person can answer a question: the input is a terminal."""
    return sys.stdin.isatty()


def stack(s: _stack.Site) -> _stack.Stack:
    from debussy_cli import stack as _stack  # deferred: only `start` needs it

    return _stack.Stack(s.logs, say=typer.echo)
