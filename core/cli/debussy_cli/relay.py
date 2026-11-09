"""relay: on a machine where the instance runs as a dev instance (`debussy instance dev`), every `debussy` command for it runs
Debussy from the checkout its ledger names (`debussy.instance.runs_from`), whichever Debussy it was started with: the instance pins
a tag for everyone, and here it runs the clone. `main` calls `handover` before anything else.

    handover(argv)    when this Debussy is not that checkout's code, run the same command there instead, in this process
                      (`uv run --project <checkout>/core debussy <argv>`, with DEBUSSY_HOME, DEBUSSY_INSTANCE and DEBUSSY_RUNTIME set
                      so that it runs for the same instance and state); else return, and the command runs here

A checkout gone, or `uv` missing, is said and the command runs here (so that `debussy instance dev --off` can still undo it).
Nothing is handed over without an instance, or while its definition does not read: the command says why."""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from pathlib import Path

import typer

from debussy.instance import runs_from
from debussy.kernel.errors import DomainError
from debussy.kernel.settings import checkout
from debussy_cli import wiring

Exec = Callable[[str, list[str], dict[str, str]], object]


def handover(argv: Sequence[str], *, here: Path | None = None, run: Exec = os.execvpe) -> None:
    """`here`: the checkout this code lives in (default: found from this file; None when installed)."""
    try:
        s = wiring.settings()
    except DomainError:
        return
    to, here = runs_from(s), here if here is not None else checkout()
    if s.instance is None or to is None or (here is not None and here.resolve() == to.resolve()):
        return
    project = to / "core"
    if not (project / "pyproject.toml").is_file():
        typer.echo(
            f"RELAY: {to} is no checkout of Debussy any more; this Debussy runs instead (`debussy instance dev --checkout <path>`, or --off)",
            err=True,
        )
        return
    env = {**s.env, "DEBUSSY_HOME": str(to), "DEBUSSY_INSTANCE": str(s.instance.folder), "DEBUSSY_RUNTIME": str(s.runtime)}
    try:
        run("uv", ["uv", "run", "--project", str(project), "debussy", *argv], env)
    except OSError as e:
        typer.echo(f"RELAY: cannot run Debussy from {to} ({e}); this Debussy runs instead", err=True)
