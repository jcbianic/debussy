"""director: the Directors' logins in the CLI, `debussy director` (ADR 0027, 0107, `kernel.director`): who may enter the console and
under which name. The accounts are managed by whoever holds the hub's terminal, without an administrator: a session, which has none,
is refused (3), and so is a command with no terminal (3). The first login is typed at the first `debussy start`; the others are
invited, and the invited Director chooses their password in their own browser. The console, on the hub's machine, invites too (card 449),
but never resets an active login: that stays here. It revokes too, and the last active login is revoked by no one.

debussy director invite LOGIN [--name NAME]   print the link `/welcome#<secret>`, good once and for a day; on an existing login it
                                              resets it at once (password gone, badges closed); a revoked login is refused (3)
debussy director revoke LOGIN                 close the login's badges at once; the login stays, revoked, and is never given again; the last
                                              active login is refused (3, `LAST_LOGIN`): `invite` resets it, which closes its badges
debussy director list                         the logins, their name and state (no secret)
debussy director avatar --login L --file IMAGE   a login's image (PNG, JPEG or WebP, 512 KB at most), shown by the console
debussy director avatar --login L --clear        remove it"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found, refused
from debussy_cli import wiring
from debussy_cli.common import guarded

app = typer.Typer(help="The Directors' logins: who enters the console, and under which name.", no_args_is_help=True)


def _at_the_terminal() -> None:
    if not wiring.interactive():
        raise refused("NOT_A_TERMINAL", "les logins se gèrent dans un terminal du siège, hors de toute session")


@app.command()
@guarded
def invite(
    login: Annotated[str, typer.Argument(help="The Director's login: a letter, then letters, digits and dashes.")],
    name: Annotated[str, typer.Option("--name", help="The name shown for them (default: the login).")] = "",
    listen: Annotated[
        str | None,
        typer.Option("--listen", help="The address the hub listens on, as `debussy start --listen` says it: the link's address."),
    ] = None,
) -> None:
    """Invite a Director, or reset a login: print the link where they choose their password. On a terminal only (3 otherwise)."""
    from debussy_cli import stack

    _at_the_terminal()
    settings = wiring.settings()
    site = stack.Site.of(settings)
    if listen is not None:
        site = replace(site, listen=stack.option_listen(listen), listen_from="option")
    secret = settings.directors.invite(login, name)
    typer.echo(f"{site.console_url}/welcome#{secret}")
    typer.echo("Good once and for a day; whoever holds it can set the password, so hand it over by a channel you hold.", err=True)


@app.command()
@guarded
def revoke(login: Annotated[str, typer.Argument(help="The login to close.")]) -> None:
    """Revoke a login: its badges close at once, and the login is never given again. The last active login is refused (3): reset it with
    `debussy director invite LOGIN`. On a terminal only (3 otherwise)."""
    _at_the_terminal()
    wiring.settings().directors.revoke(login)
    typer.echo(f"the login {login} is revoked")


@app.command("list")
@guarded
def list_() -> None:
    """The logins, with their name and state: invited, active or revoked."""
    rows = wiring.settings().directors.logins()
    width = max((len(x.login) for x in rows), default=0)
    for x in rows:
        typer.echo(f"{x.login:<{width}}  {x.state:<8}  {x.name}" + ("  (image)" if x.has_avatar else ""))
    if not rows:
        typer.echo("no login yet")


TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


@app.command()
@guarded
def avatar(
    login: Annotated[str, typer.Option("--login", help="The login whose image it is.")],
    file: Annotated[Path | None, typer.Option("--file", help="The image: a PNG, a JPEG or a WebP, 512 KB at most.")] = None,
    clear: Annotated[bool, typer.Option("--clear", help="Remove the image.")] = False,
) -> None:
    """Set a login's image from a file, or remove it with --clear (one of the two)."""
    directors = wiring.settings().directors
    if clear == (file is not None):
        raise invalid("AVATAR", "il faut --file IMAGE, ou --clear, l'un des deux")
    if file is None:
        directors.clear_avatar(login)
        typer.echo(f"the image of {login} is removed")
        return
    try:
        data = file.read_bytes()
    except OSError as e:
        raise not_found("FILE", f"le fichier {file} ne se lit pas : {e.strerror}") from e
    directors.set_avatar(login, data, TYPES.get(file.suffix.lower(), "application/octet-stream"))
    typer.echo(f"the image of {login} is set: {file.name}")
