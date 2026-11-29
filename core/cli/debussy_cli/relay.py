"""relay: every `debussy` command for an instance runs the Debussy that instance runs on this machine, whichever `debussy` it was
started with. `main` calls `handover` before anything else.

- An installed Debussy (no checkout: the `debussy` that install.sh puts on the PATH) hands the command to the version the
  instance pins in its `pyproject.toml` (`uv run --project <instance> debussy <argv>`: uv syncs the instance's environment first),
  unless it already runs from that environment (`<instance>/.venv`, or UV_PROJECT_ENVIRONMENT). A checkout runs its own code.
- Which Debussy serves the ledger is no more checked here: the work's `debussy` is the launcher, which reaches the instance through
  the gateway, and a Debussy of the work that finds an instance by its folder is refused by the kernel (IN_THE_WORK, ADR 0075).

    handover(argv)    run the same command there instead, in this process; else return, and it runs here

`uv` missing is said and the command runs here.
Nothing is handed over without an instance, or while its definition does not read: the command says why."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import typer

from debussy.kernel.errors import DomainError
from debussy.kernel.settings import Settings, checkout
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
    if where() is None:
        _to_pin(argv, s, s.instance.folder, prefix or Path(sys.prefix), run)


def _to_pin(argv: Sequence[str], s: Settings, folder: Path, prefix: Path, run: Exec) -> bool:
    if not (folder / "pyproject.toml").is_file():
        return False
    venv = Path(s.env.get("UV_PROJECT_ENVIRONMENT") or ".venv")
    if prefix.resolve() == (venv if venv.is_absolute() else folder / venv).resolve():
        return False
    env = {k: v for k, v in s.env.items() if k != "DEBUSSY_HOME"}  # the pinned Debussy is installed: no checkout
    return _exec(argv, folder, {**env, "DEBUSSY_INSTANCE": str(folder), "DEBUSSY_RUNTIME": str(s.runtime)}, run, "as the instance pins it")


def _exec(argv: Sequence[str], project: Path, env: dict[str, str], run: Exec, how: str) -> bool:
    """Whether the command was handed over (False: it could not be, and runs here)."""
    try:
        run("uv", ["uv", "run", "--project", str(project), "debussy", *argv], env)
    except OSError as e:
        typer.echo(f"RELAY: cannot run Debussy {how} ({e}); this Debussy runs instead", err=True)
        return False
    return True
