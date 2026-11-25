"""instance_personas: the personas of the instance (ADR 0096; `debussy instance personas`): its migration to the distribution, and the
personas a plugged library offers (the kind `persona`, ADR 0093; `cast.toml` is never opened by these).

debussy instance personas list [--json]   each persona a plugged library offers and each the instance has: offered, pulled (its version) or
                                         own, with `update` when its library holds another file
debussy instance personas pull --persona W…   write `personas/W.toml` and the avatar its face names (kept when the instance has it) at the
                                         version the library's copy holds, with their lines `[[persona]]` and `[[avatar]]` (not committed). The
                                         Director's alone (3 from a session); 1 for a word no library offers, 2 for a face the same library
                                         does not offer, 3 when the file is there already: nothing is written over. Nothing is written
                                         unless every word passes
debussy instance personas upgrade --persona W…   write the library's file over the instance's, and move the version; `keep --persona W…`
                                         moves the version and leaves the file. The cast stays as it is. 3 when the library holds no other file

debussy instance personas migrate [--json]   each agent that still carries the former `[persona]` block: its persona written to
                                         `personas/<word>.toml`, its line to `cast.toml`, then its file without the block, `title` and
                                         `description` raised to the first level. One line per agent (`name → word`, or `to migrate by hand:`
                                         why, the file untouched), `nothing to migrate` when none is left; run again, it changes nothing
                                         and opens no file for writing. Nothing is committed. The Director's alone (3 from a session).
                                         Run it after Debussy is updated, never before"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.agent import Migrated
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded

app = typer.Typer(
    help="The personas of the instance: those a plugged library offers, and the migration of agents written before the distribution.",
    no_args_is_help=True,
)

Words = Annotated[list[str], typer.Option("--persona", help="A persona's word (farrenc); repeat it for several.")]


@app.command("list")
@guarded
def list_(as_json: Json = False) -> None:
    """Each persona the libraries offer and the instance has: offered, pulled or own."""
    personas = wiring.debussy().assignments.personas
    shown = {p.word: p for p in personas.offered()}
    shown.update({p.word: p for p in personas.list()})  # what the instance has, as it has it
    found = [shown[w] for w in sorted(shown)]
    if as_json:
        typer.echo("[" + ",".join(p.model_dump_json() for p in found) + "]")
    else:
        typer.echo(
            "\n".join(
                f"{p.word:<20} {p.state:<8} {p.version or '-':<8} {p.name}"
                + (f" [{p.source}]" if p.source else "")
                + (f" update {p.update}" if p.update else "")
                for p in found
            )
            or "no persona: plug a library in"
        )


@app.command()
@guarded
def pull(persona: Words) -> None:
    """Pull personas, each with its avatar, from the libraries that offer them. Refused when a file exists; the cast is not touched."""
    d = wiring.debussy()
    typer.echo("pulled: " + ", ".join(d.assignments.personas.pull(persona, caller_of(d))))


@app.command()
@guarded
def upgrade(persona: Words) -> None:
    """Write the library's file over the instance's, and move the version. Refused when the library holds no other file."""
    d = wiring.debussy()
    typer.echo("upgraded: " + ", ".join(d.assignments.personas.replace(w, caller_of(d)) for w in dict.fromkeys(persona)))


@app.command()
@guarded
def keep(persona: Words) -> None:
    """Keep the instance's file: move the version to the library's and write nothing else. The signal returns at its next change."""
    d = wiring.debussy()
    typer.echo("kept: " + ", ".join(d.assignments.personas.keep(w, caller_of(d)) for w in dict.fromkeys(persona)))


@app.command()
@guarded
def migrate(as_json: Json = False) -> None:
    """Move the former [persona] block of each agent to personas/ and cast.toml. Safe to run again; commits nothing."""
    d = wiring.debussy()
    done = d.assignments.personas.migrate(caller_of(d))
    if as_json:
        typer.echo("[" + ",".join(m.model_dump_json() for m in done) + "]")
        return
    typer.echo("\n".join(_line(m) for m in done) or "nothing to migrate")


def _line(m: Migrated) -> str:
    who = m.name or m.agent
    if m.did.startswith("manual: "):
        return f"{who}: to migrate by hand: {m.did.removeprefix('manual: ')}"
    return f"{who} → {m.word or '(no persona)'}  [{m.did}]"
