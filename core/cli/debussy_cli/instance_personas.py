"""instance_personas: the migration of an instance to the distribution (ADR 0096; `debussy instance personas`).

debussy instance personas migrate [--json]   each agent that still carries the former `[persona]` block: its persona written to
                                         `personas/<word>.toml`, its line to `cast.toml`, then its file without the block, `title` and
                                         `description` raised to the first level. One line per agent (`name → word`, or `to migrate by hand:`
                                         why, the file untouched), `nothing to migrate` when none is left; run again, it changes nothing
                                         and opens no file for writing. Nothing is committed. The Director's alone (3 from a session).
                                         Run it after Debussy is updated, never before"""

from __future__ import annotations

import typer

from debussy.agent import Migrated
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded

app = typer.Typer(help="The personas of the instance: migrate the agents written before the distribution.", no_args_is_help=True)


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
