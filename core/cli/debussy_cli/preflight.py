"""preflight: what `debussy start` makes sure of before it starts anything, and what it shows the Director once it is up.

    ensure(settings)                Claude Code is there and the shell reaches it; else it refuses (1)
    first_login(settings, s, console=)  the first login, asked on a terminal where the console's door cannot found it
    door(settings, s, console)      the block `debussy start` ends on: version, instance, the one address to open, the login

`ensure` says what is missing and the command that fixes it. The first login is asked for on a terminal (its login, its name, its
password: whoever types the password is whoever will use it) only where the console's door cannot found it: a hub that listens off
loopback, or with no console. On a local hub with a console nothing is asked: `door` prints the link `/login#<key>` and the console founds the
first login (ADR 0107, card 413). The others are invited by `debussy director invite` (ADR 0107).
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


def claude_found(settings: Settings) -> str | None:
    """Where the shell finds Claude Code (`DEBUSSY_CLAUDE`, else `claude`, in the PATH of the environment Debussy runs in)."""
    name = settings.env.get("DEBUSSY_CLAUDE", "claude")
    return shutil.which(name, path=settings.env.get("PATH"))


def ensure(settings: Settings) -> None:
    """Refuse (1) to start while Claude Code is out of the shell's reach; say a former login that was migrated."""
    if claude_found(settings) is None:
        name = settings.env.get("DEBUSSY_CLAUDE", "claude")
        typer.echo(
            f"START: Claude Code ({name}) is not found by this shell, and no session can run without it.\n"
            "  Install it (https://docs.claude.com/en/docs/claude-code), make sure `claude` runs from this terminal"
            " (it must be in the PATH, or DEBUSSY_CLAUDE must name it), then `debussy start` again.",
            err=True,
        )
        raise typer.Exit(1)
    if (former := settings.directors.migrated()) is not None:
        typer.echo(
            f"The former login is now the login {former}. A password under 12 characters no longer opens the door: "
            f"`debussy director invite {former}` sets a new one."
        )


def first_login(settings: Settings, s: stack.Site, *, console: bool) -> None:
    """Ask the first login on a terminal (refuse, 1, without one) unless the console's door will found it: a local hub with a console."""
    if settings.directors.asks() == "found" and not (s.local and console):
        _ask_login(settings)


def _ask_login(settings: Settings) -> None:
    how = "start `debussy start` in a terminal: it asks the first login"
    if not wiring.interactive():
        typer.echo(f"START: no Director has a login, and the console does not open without one: {how}", err=True)
        raise typer.Exit(1)
    typer.echo("No Director has a login yet: the console's door asks one. Set the first now.")
    for _ in range(3):
        login = typer.prompt("Login")
        name = typer.prompt("Name", default=login)
        secret = typer.prompt("Password (12 characters at least)", hide_input=True, confirmation_prompt=True)
        try:
            settings.directors.found(login, name, secret)
        except DomainError as e:
            typer.echo(str(e), err=True)
            continue
        typer.echo(f"the login {login} is set")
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
    shown = ", ".join(x.login for x in settings.directors.logins() if x.state != "revoked")
    rows.append(("logins", f"{shown or '-'}  (to invite or reset one: debussy director invite <login>)"))
    founding = console and s.local and settings.directors.asks() == "found"
    rows.append(
        (
            "open",
            (f"{s.console_url}/login#{settings.directors.key()}" if founding else f"{s.console_url}/login") if console else s.gateway_url,
        )
    )
    width = max(len(k) for k, _ in rows)
    lines = ["", "  debussy is up", ""] + [f"  {k:<{width}}  {v}" for k, v in rows] + ["", "  Ctrl-C to stop (or `debussy stop`)", ""]
    return "\n".join(lines)
