"""instance_avatars: the avatars a library offers, which the instance pulls (ADR 0088; `debussy instance avatars`). The library is plugged in
by `debussy library source add`; an avatar is a file of its `avatars/`, pulled at the same path of the instance.

debussy instance avatars list [--collection C] [--json]   each avatar a plugged library offers, and those pulled: offered or pulled (its
                                         version), with its collection (a sub-folder of the library's `avatars/`; none outside one);
                                         `--collection C` keeps those of `C`
debussy instance avatars show --avatar W    where `W` is pulled: its source, its version and the library's now, and the weight of the instance's
                                         image and of the library's (the console shows them side by side); 1 for a name not pulled
debussy instance avatars upgrade --avatar W…   write the library's image over the instance's and move the version to the library's;
                                         `keep --avatar W…` moves the version and leaves the file (the signal goes out, and returns at the
                                         library's next change). The Director's alone (3 from a session); 3 too when the library holds no
                                         other image than the instance's
debussy instance avatars pull [--avatar W…] [--collection C]   write `avatars/W` at the version the library's copy holds, and its line `[[avatar]]` in
                                         `library.toml` (not committed). The Director's alone (3 from a session); 1 for a name no library
                                         offers, 2 for a file that is no raster image (an .svg is refused) or over 2 MiB, 3 when the file
                                         is there already: nothing is written over. Nothing is written unless every name passes.
                                         `--collection C` also pulls each avatar of `C` the instance lacks and skips those it has; 1 for a
                                         collection no library offers, 3 when a name to write is offered at two paths (nothing is written)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.kernel.errors import invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded

app = typer.Typer(help="The avatars a plugged library offers, which the instance pulls into its avatars/.", no_args_is_help=True)

Names = Annotated[list[str], typer.Option("--avatar", help="An avatar's file name (bach.png); repeat it for several.")]
Collection = Annotated[str | None, typer.Option("--collection", help="A collection: a sub-folder of the library's avatars/.")]


@app.command("list")
@guarded
def list_(collection: Collection = None, as_json: Json = False) -> None:
    """Each avatar the libraries offer, with its collection, and whether the instance has pulled it."""
    found = wiring.debussy().assignments.avatars.list(collection)
    if as_json:
        typer.echo("[" + ",".join(a.model_dump_json() for a in found) + "]")
    else:
        typer.echo(
            "\n".join(
                f"{a.name:<24} {a.collection or '-':<12} {a.state:<8} {a.version or '-':<8} [{a.source}]"
                + (f" update {a.update}" if a.update else "")
                for a in found
            )
            or "no avatar: plug a library in"
        )


@app.command()
@guarded
def pull(avatar: Names = [], collection: Collection = None) -> None:  # noqa: B006
    """Pull avatars, or a whole collection (those missing), into avatars/. Refused when a named file exists, is no raster image or is over 2 MiB."""
    if not avatar and not collection:
        raise invalid("NOTHING_TO_PULL", "donnez au moins un --avatar ou une --collection")
    d = wiring.debussy()
    done = d.assignments.avatars.pull(avatar, caller_of(d), collection=collection or "")
    typer.echo("pulled: " + ", ".join(done) if done else "nothing to pull: the instance has them all")


@app.command()
@guarded
def show(avatar: Annotated[str, typer.Option("--avatar", help="An avatar's file name (bach.png).")]) -> None:
    """An avatar pulled, and what its library holds now: the version and the weight of each image."""
    avatars = wiring.debussy().assignments.avatars
    one = next((a for a in avatars.list() if a.name == avatar and a.state == "pulled"), None)
    if one is None:
        raise not_found("NO_AVATAR", f"{avatar} n'est pas un avatar tiré d'une bibliothèque")
    typer.echo(f"{one.name} [{one.source}] pulled at {one.version}")
    typer.echo(f"instance: {len(avatars.image(avatar))} bytes")
    typer.echo(f"library:  {len(avatars.upstream(avatar))} bytes" + (f" at {one.update}" if one.update else ", the same image"))


@app.command()
@guarded
def upgrade(avatar: Names) -> None:
    """Write the library's image over the instance's, and move the version. Refused when the library holds no other image."""
    d = wiring.debussy()
    typer.echo("upgraded: " + ", ".join(d.assignments.avatars.replace(a, caller_of(d)) for a in dict.fromkeys(avatar)))


@app.command()
@guarded
def keep(avatar: Names) -> None:
    """Keep the instance's image: move the version to the library's and write no file. The signal returns at its next change."""
    d = wiring.debussy()
    typer.echo("kept: " + ", ".join(d.assignments.avatars.keep(a, caller_of(d)) for a in dict.fromkeys(avatar)))
