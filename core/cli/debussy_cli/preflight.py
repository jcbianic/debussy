"""preflight: what `debussy start` makes sure of before it starts anything, and what it shows the Director once it is up.

    banner()                        the brand, in ASCII art: `debussy start` alone shows it, on a terminal
    ensure(settings)                Claude Code is there and the shell reaches it, and the Director's login is set; else it refuses (1)
    door(settings, s, console)      the block `debussy start` ends on: version, instance, the one address to open, the login

`ensure` says what is missing and the command that fixes it. A login that is not set is asked for on a terminal, the way
`debussy director password` does; with none, or with no answer, nothing starts: the console's door is never open on a key alone.
The account Claude Code is logged in to does not stop a start (the console's page Account signs it in): it is a warning."""

from __future__ import annotations

import shutil
from typing import TYPE_CHECKING

import typer

from debussy.kernel.errors import DomainError
from debussy.kernel.instance import debussy_version
from debussy_cli import wiring

if TYPE_CHECKING:
    from debussy.kernel.settings import Settings
    from debussy_cli import stack

BANNER = r"""
     _      _
  __| | ___| |__  _   _ ___ ___ _   _
 / _` |/ _ \ '_ \| | | / __/ __| | | |
| (_| |  __/ |_) | |_| \__ \__ \ |_| |
 \__,_|\___|_.__/ \__,_|___/___/\__, |
                                |___/
"""


def banner() -> None:
    """The brand, on a terminal only: a session or a script reads the CLI's output, and has no use for a drawing."""
    if wiring.interactive():
        typer.echo(BANNER.strip("\n"))


def claude_found(settings: Settings) -> str | None:
    """Where the shell finds Claude Code (`DEBUSSY_CLAUDE`, else `claude`, in the PATH of the environment Debussy runs in)."""
    name = settings.env.get("DEBUSSY_CLAUDE", "claude")
    return shutil.which(name, path=settings.env.get("PATH"))


def ensure(settings: Settings) -> None:
    """Refuse (1) to start while Claude Code is out of the shell's reach or the Director has no login; ask for the login on a terminal."""
    if claude_found(settings) is None:
        name = settings.env.get("DEBUSSY_CLAUDE", "claude")
        typer.echo(
            f"START: Claude Code ({name}) is not found by this shell, and no session can run without it.\n"
            "  Install it (https://docs.claude.com/en/docs/claude-code), make sure `claude` runs from this terminal"
            " (it must be in the PATH, or DEBUSSY_CLAUDE must name it), then `debussy start` again.",
            err=True,
        )
        raise typer.Exit(1)
    if settings.director.login() is None:
        _ask_login(settings)


def _ask_login(settings: Settings) -> None:
    how = "set it with `debussy director password --name <name>` in a terminal, then `debussy start` again"
    if not wiring.interactive():
        typer.echo(f"START: the Director has no login, and the console does not open without one: {how}", err=True)
        raise typer.Exit(1)
    typer.echo("The Director has no login yet: the console's door asks one. Set it now.")
    for _ in range(3):
        name = typer.prompt("Name")
        secret = typer.prompt("Password", hide_input=True, confirmation_prompt=True)
        try:
            login = settings.director.set_login(name, secret)
        except DomainError as e:
            typer.echo(str(e), err=True)
            continue
        typer.echo(f"the Director's login is set: {login.name}")
        return
    typer.echo(f"START: no valid login set: {how}", err=True)
    raise typer.Exit(1)


def door(settings: Settings, s: stack.Site, *, console: bool) -> str:
    """The block `debussy start` ends on: the version, the instance, the one address to open (the console's; the gateway's only
    where there is no console), and how to stop. The ports and the rest are said above it."""
    i = settings.instance
    version = f"debussy {debussy_version()}" + (
        " (dev)" if settings.home else ""
    )  # installed: the version alone; the path is for the first line
    rows = [("version", version)]
    if i:
        rows.append(("instance", f"{i.name} ({i.id}) {i.version}"))
    login = settings.director.login()
    rows.append(("login", f"the Director, {login.name}" if login else "-"))
    rows.append(("open", f"{s.console_url}/login" if console else s.gateway_url))
    width = max(len(k) for k, _ in rows)
    lines = ["", "  debussy is up", ""] + [f"  {k:<{width}}  {v}" for k, v in rows] + ["", "  Ctrl-C to stop (or `debussy stop`)", ""]
    return "\n".join(lines)
