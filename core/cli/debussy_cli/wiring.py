"""wiring: where the CLI gets what it acts on. Three functions, replaced by the tests (monkeypatch), nothing else."""

from __future__ import annotations

from collections.abc import Callable

import typer

from debussy.build import Debussy, build
from debussy.kernel.settings import Settings
from debussy_cli import stack as _stack

debussy: Callable[[], Debussy] = build
settings: Callable[[], Settings] = Settings.from_env


def stack(s: _stack.Site) -> _stack.Stack:
    return _stack.Stack(s.logs, say=typer.echo)
