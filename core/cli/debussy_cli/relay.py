"""relay: every `debussy` command for an instance runs the Debussy that instance runs on this machine, whichever `debussy` it was
started with. `main` calls `handover` before anything else.

- An installed Debussy (no checkout: the `debussy` that install.sh puts on the PATH) hands the command to the version the
  instance pins in its `pyproject.toml` (`uv run --project <instance> debussy <argv>`: uv syncs the instance's environment first),
  unless it already runs from that environment (`<instance>/.venv`, or UV_PROJECT_ENVIRONMENT). A checkout runs its own code.
- A command that runs here, in a session, must be the Debussy that serves the ledger (`debussy.runtime.own`): one that is not is
  refused (NOT_ITS_DEBUSSY, exit 3) before anything opens the ledger, version equal or not. A command handed over is checked
  where it lands. The Director is never refused.

    handover(argv)    run the same command there instead, in this process; else check it may run here, return, and it runs here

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
from debussy.runtime import own
from debussy_cli import wiring
from debussy_cli.common import EXIT

Exec = Callable[[str, list[str], dict[str, str]], object]


def handover(
    argv: Sequence[str],
    *,
    where: Callable[[], Path | None] = checkout,
    prefix: Path | None = None,
    run: Exec = os.execvpe,
    code: Path | None = None,
) -> None:
    """`where`: the checkout this code lives in (None when installed); `prefix`: the environment it runs from (`sys.prefix`); `code`:
    a file of the Debussy that runs (default: this one)."""
    try:
        s = wiring.settings()
    except DomainError:
        return
    if s.instance is None:
        return
    handed = where() is None and _to_pin(argv, s, s.instance.folder, prefix or Path(sys.prefix), run)
    if not handed:
        try:
            own(s, code or Path(__file__))
        except DomainError as e:
            typer.echo(str(e), err=True)
            raise typer.Exit(EXIT[e.kind]) from None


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
