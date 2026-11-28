"""director: the Director's login in the CLI, `debussy director` (ADR 0027, `kernel.director`): the login and the password the console's
door asks, once they are set, in place of the key `debussy start` prints. The password is typed on a terminal, never passed: a session,
which has none, is refused (3).

debussy director password --login L [--name N]   set the login (the identifier that signs the Director's acts) and the name shown, the login by
                                          default: the password asked twice, hidden; the former login replaced
debussy director avatar --file IMAGE      set the Director's image (PNG, JPEG or WebP, 512 KB at most), shown by the console
debussy director avatar --clear           remove it"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found, refused
from debussy_cli import wiring
from debussy_cli.common import guarded

app = typer.Typer(help="The Director's login: the identifier and the password the console's door asks.", no_args_is_help=True)


@app.command()
@guarded
def password(
    login: Annotated[str, typer.Option("--login", help="The login: the identifier that signs the Director's acts (a-z, 0-9, dashes).")],
    name: Annotated[str, typer.Option("--name", help="The name shown in place of the login.")] = "",
) -> None:
    """Set the Director's login, their name (the login by default) and a password asked twice, hidden. On a terminal only (3 otherwise)."""
    if not wiring.interactive():
        raise refused("NOT_A_TERMINAL", "le mot de passe du Directeur se tape dans un terminal, il ne se passe pas")
    secret = typer.prompt("Password", hide_input=True, confirmation_prompt=True)
    made = wiring.settings().director.set_login(login, secret, name)
    shown = made.login if made.name == made.login else f"{made.login} ({made.name})"
    typer.echo(f"the Director's login is set: {shown}; the console's door asks it from now on")


TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


@app.command()
@guarded
def avatar(
    file: Annotated[Path | None, typer.Option("--file", help="The image: a PNG, a JPEG or a WebP, 512 KB at most.")] = None,
    clear: Annotated[bool, typer.Option("--clear", help="Remove the image.")] = False,
) -> None:
    """Set the Director's image from a file, or remove it with --clear (one of the two)."""
    credentials = wiring.settings().director
    if clear == (file is not None):
        raise invalid("AVATAR", "il faut --file IMAGE, ou --clear, l'un des deux")
    if file is None:
        credentials.clear_avatar()
        typer.echo("the Director's image is removed")
        return
    try:
        data = file.read_bytes()
    except OSError as e:
        raise not_found("FILE", f"le fichier {file} ne se lit pas : {e.strerror}") from e
    credentials.set_avatar(data, TYPES.get(file.suffix.lower(), "application/octet-stream"))
    typer.echo(f"the Director's image is set: {file.name}")
