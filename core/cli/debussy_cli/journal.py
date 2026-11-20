"""journal: the module Journal in the CLI, `debussy journal` (ADR 0070). It calls `Journal` and prints its page, a line per entry.

debussy journal --scope S [--actor A] [--state S] [--day D | --before P | --after P] [--json]
    the lines at a scope, oldest first, a UTC day a page: `card:12`, `board:debussy` (its cards' lines and its own), `*` (the instance)"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.journal import Page
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="The lines at a scope: a card's, a board's, the instance's.", invoke_without_command=True)


@app.callback()
@guarded
def journal(
    scope: Annotated[str, typer.Option(help="card:N, board:ID or * (the instance).")] = "",
    actor: Annotated[str, typer.Option(help="Only the lines this party wrote: director, a session's id, engine:<entry>.")] = "",
    state: Annotated[str, typer.Option(help="Only the lines written while the owner was at this state.")] = "",
    day: Annotated[str, typer.Option(help="A UTC day, YYYY-MM-DD; by default the last day that has lines.")] = "",
    before: Annotated[
        int, typer.Option(min=0, help="The lines before this place, back to the start of the day of the one that precedes it.")
    ] = 0,
    after: Annotated[int, typer.Option(min=0, help="The lines after this place, oldest first.")] = 0,
    as_json: Json = False,
) -> None:
    """The lines at a scope as a person reads them, oldest first, a UTC day a page: a card's, a board's (its cards' and its own), or the instance's."""

    def text(page: Page) -> str:
        rows = [
            f"{x.id:>5}  {x.at}  {x.owner:<12} {x.state or '-':<12} {x.actor_name:<20} {x.kind:<10} {x.text}".rstrip()
            + (f": {x.note}" if x.note else "")
            + (f"  (answers line {x.to})" if x.to else "")
            for x in page.lines
        ]
        more = f"-- older lines: --before {page.lines[0].id}" if page.more and page.lines else f"-- {len(rows)} line(s)"
        return "\n".join([*rows, more])

    page = wiring.debussy().journal.page(scope, actor=actor, state=state, day=day, before=before, after=after)
    output(page, as_json, text)
