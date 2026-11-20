"""relay: every `debussy` command for an instance runs the Debussy that instance runs on this machine, whichever `debussy` it was
started with. `main` calls `handover` before anything else.

- A dev instance (`debussy instance dev`) runs Debussy from the checkout its ledger names (`debussy.runtime.runs_from`): the
  command goes there (`uv run --project <checkout>/core debussy <argv>`, with DEBUSSY_HOME, DEBUSSY_INSTANCE and DEBUSSY_RUNTIME
  set so that it runs for the same instance and state), unless it already runs that checkout's code.
- Otherwise an installed Debussy (no checkout: the `debussy` that install.sh puts on the PATH) hands the command to the version the
  instance pins in its `pyproject.toml` (`uv run --project <instance> debussy <argv>`: uv syncs the instance's environment first),
  unless it already runs from that environment (`<instance>/.venv`, or UV_PROJECT_ENVIRONMENT).
- A checkout hands it there too when the instance installs its Debussy (a `.venv` in its folder) and the command is for the instance's
  own ledger, the runtime it has by default: a branch's code is not the Debussy that serves that ledger, which refuses it when their
  schemas differ (ADR 0064). Elsewhere (no such `.venv`, a runtime of its own: `DEBUSSY_RUNTIME=$(mktemp -d)`) a checkout runs its own code.

    handover(argv)    run the same command there instead, in this process; else return, and the command runs here

A checkout gone, or `uv` missing, is said and the command runs here (so that `debussy instance dev --off` can still undo it).
Nothing is handed over without an instance, or while its definition does not read: the command says why."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import typer

from debussy.kernel.errors import DomainError
from debussy.kernel.settings import Settings, checkout, default_runtime
from debussy.runtime import runs_from
from debussy_cli import wiring

Exec = Callable[[str, list[str], dict[str, str]], object]


def handover(
    argv: Sequence[str],
    *,
    where: Callable[[], Path | None] = checkout,
    prefix: Path | None = None,
    run: Exec = os.execvpe,
) -> None:
    """`where`: the checkout this code lives in (None when installed); `prefix`: the environment it runs from (`sys.prefix`)."""
    try:
        s = wiring.settings()
    except DomainError:
        return
    if s.instance is None:
        return
    to, here = runs_from(s), where()
    if to is not None:
        if here is None or here.resolve() != to.resolve():
            _to_checkout(argv, s, s.instance.folder, to, run)
    elif here is None or _serves_its_ledger(s):
        _to_pin(argv, s, s.instance.folder, prefix or Path(sys.prefix), run)


def _serves_its_ledger(s: Settings) -> bool:
    """The instance installs its Debussy and the command is for the ledger that one serves: its own runtime, not one named elsewhere."""
    inst = s.instance
    if inst is None or not (inst.folder / ".venv").is_dir():
        return False
    return s.runtime.resolve() == default_runtime(s.home, inst, s.env, Path.cwd()).resolve()


def _to_checkout(argv: Sequence[str], s: Settings, folder: Path, to: Path, run: Exec) -> None:
    project = to / "core"
    if not (project / "pyproject.toml").is_file():
        typer.echo(
            f"RELAY: {to} is no checkout of Debussy any more; this Debussy runs instead (`debussy instance dev --checkout <path>`, or --off)",
            err=True,
        )
        return
    env = {**s.env, "DEBUSSY_HOME": str(to), "DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(s.runtime)}
    _exec(argv, project, env, run, f"from {to}")


def _to_pin(argv: Sequence[str], s: Settings, folder: Path, prefix: Path, run: Exec) -> None:
    if not (folder / "pyproject.toml").is_file():
        return
    venv = Path(s.env.get("UV_PROJECT_ENVIRONMENT") or ".venv")
    if prefix.resolve() == (venv if venv.is_absolute() else folder / venv).resolve():
        return
    env = {k: v for k, v in s.env.items() if k != "DEBUSSY_HOME"}  # the pinned Debussy is installed: no checkout
    _exec(argv, folder, {**env, "DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(s.runtime)}, run, "as the instance pins it")


def _exec(argv: Sequence[str], project: Path, env: dict[str, str], run: Exec, how: str) -> None:
    try:
        run("uv", ["uv", "run", "--project", str(project), "debussy", *argv], env)
    except OSError as e:
        typer.echo(f"RELAY: cannot run Debussy {how} ({e}); this Debussy runs instead", err=True)
