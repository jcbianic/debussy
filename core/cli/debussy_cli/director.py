"""director: the Director's login in the CLI, `debussy director` (ADR 0023, `kernel.director`): the name and the password the console's
door asks, once they are set, in place of the key `debussy start` prints. The password is typed on a terminal, never passed: a session,
which has none, is refused (3).

debussy director password --name NAME     set the login: the password asked twice, hidden; the former login replaced"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.kernel.errors import refused
from debussy_cli import wiring
from debussy_cli.common import guarded

app = typer.Typer(help="The Director's login: the name and the password the console's door asks.", no_args_is_help=True)


@app.command()
@guarded
def password(name: Annotated[str, typer.Option("--name", help="The Director's name: the login's identifier.")]) -> None:
    """Set the Director's login: their name, and a password asked twice, hidden. On a terminal only (3 otherwise)."""
    if not wiring.interactive():
        raise refused("NOT_A_TERMINAL", "le mot de passe du Directeur se tape dans un terminal, il ne se passe pas")
    secret = typer.prompt("Password", hide_input=True, confirmation_prompt=True)
    login = wiring.settings().director.set_login(name, secret)
    typer.echo(f"the Director's login is set: {login.name}; the console's door asks it from now on")
