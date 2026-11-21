"""instance_avatars: the avatars a library offers, which the instance pulls (ADR 0083; `debussy instance avatars`). The library is plugged in
by `debussy skills source add`; an avatar is a file of its `avatars/`, pulled at the same path of the instance.

debussy instance avatars list [--json]   each avatar a plugged library offers, and those pulled: offered or pulled (its version)
debussy instance avatars pull --avatar W…   write `avatars/W` at the version the library's copy holds, and its line `[[avatar]]` in
                                         `library.toml` (not committed). The Director's alone (3 from a session); 1 for a name no library
                                         offers, 2 for a file that is no raster image (an .svg is refused) or over 2 MiB, 3 when the file
                                         is there already: nothing is written over. Nothing is written unless every name passes"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded

app = typer.Typer(help="The avatars a plugged library offers, which the instance pulls into its avatars/.", no_args_is_help=True)

Names = Annotated[list[str], typer.Option("--avatar", help="An avatar's file name (bach.png); repeat it for several.")]


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """Each avatar the libraries offer, and whether the instance has pulled it."""
    found = wiring.debussy().assignments.avatars.list()
    if as_json:
        typer.echo("[" + ",".join(a.model_dump_json() for a in found) + "]")
    else:
        typer.echo(
            "\n".join(f"{a.name:<24} {a.state:<8} {a.version or '-':<8} [{a.source}]" for a in found) or "no avatar: plug a library in"
        )


@app.command()
@guarded
def pull(avatar: Names) -> None:
    """Pull avatars from the libraries that offer them into avatars/. Refused when a file exists, is no raster image or is over 2 MiB."""
    d = wiring.debussy()
    typer.echo("pulled: " + ", ".join(d.assignments.avatars.pull(avatar, caller_of(d))))
