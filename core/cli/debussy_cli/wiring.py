"""wiring: where the CLI gets what it acts on, and whether a person answers on a terminal. Replaced by the tests (monkeypatch), nothing else."""

from __future__ import annotations

import sys
from collections.abc import Callable

import typer

from debussy.build import Debussy, build
from debussy.kernel.settings import Settings
from debussy_cli import stack as _stack

debussy: Callable[[], Debussy] = build
settings: Callable[[], Settings] = Settings.from_env


def interactive() -> bool:
    """A person can answer a question: the input is a terminal."""
    return sys.stdin.isatty()


def stack(s: _stack.Site) -> _stack.Stack:
    return _stack.Stack(s.logs, say=typer.echo)
