"""journal: the module Journal in the CLI, `debussy journal` (ADR 0070). It calls `Journal` and prints its page, a line per entry.

debussy journal --scope S [--actor A] [--state S] [--kind K]... [--day D | --before P | --after P] [--json]
    the lines at a scope, oldest first, a UTC day a page: `card:12`, `board:debussy` (its cards' lines and its own), `*` (the instance); `--kind`, repeatable: only the lines of these kinds
debussy journal --scope S --digest [--days N] [--json]
    what the scope did, a block a UTC day, the most recent first (the filters do not apply), then who awaits the Director now"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Annotated

import typer

from debussy.journal import Digest, Page
from debussy_cli import wiring
from debussy_cli.common import Json, guarded, output

app = typer.Typer(help="The lines at a scope: a card's, a board's, the instance's.", invoke_without_command=True)


@app.callback()
@guarded
def journal(
    scope: Annotated[str, typer.Option(help="card:N, board:ID or * (the instance).")] = "",
    actor: Annotated[str, typer.Option(help="Only the lines this party wrote: director, a session's id, engine:<entry>.")] = "",
    state: Annotated[str, typer.Option(help="Only the lines written while the owner was at this state.")] = "",
    kind: Annotated[
        list[str] | None, typer.Option(help="Only the lines of this kind (repeat for more): note, told, incident…; the digest ignores it.")
    ] = None,
    day: Annotated[str, typer.Option(help="A UTC day, YYYY-MM-DD; by default the last day that has lines.")] = "",
    before: Annotated[
        int, typer.Option(min=0, help="The lines before this place, back to the start of the day of the one that precedes it.")
    ] = 0,
    after: Annotated[int, typer.Option(min=0, help="The lines after this place, oldest first.")] = 0,
    digest: Annotated[bool, typer.Option("--digest", help="What the scope did over the last days, not its lines.")] = False,
    days: Annotated[int | None, typer.Option(min=1, max=31, help="With --digest: how many UTC days, today's included (7).")] = None,
    as_json: Json = False,
) -> None:
    """The lines at a scope as a person reads them, oldest first, a UTC day a page: a card's, a board's (its cards' and its own), or the instance's."""

    def text(page: Page) -> str:
        rows = [
            f"{x.id:>5}  {x.at}  {x.owner:<12} {x.state or '-':<12} {x.actor_name:<20} {x.kind:<10} {x.text}".rstrip()
            + (f": {x.note}" if x.note else "")
            + (f" ({x.about})" if x.about else "")
            + (f"  (answers line {x.to})" if x.to else "")
            for x in page.lines
        ]
        more = f"-- older lines: --before {page.lines[0].id}" if page.more and page.lines else f"-- {len(rows)} line(s)"
        return "\n".join([*rows, more])

    def summary(x: Digest) -> str:
        def names(owners: Iterable[str]) -> str:
            return ", ".join(owners) or "-"

        blocks = [
            "\n".join(
                [
                    f"{d.day}  {d.facts + d.traces} lignes ({d.facts} faits, {d.traces} traces)",
                    f"  ont bougé : {names(d.moved)}",
                    f"  verts : {names(d.green)}",
                    f"  renvoyés : {names(d.not_green)}",
                    f"  livrées / fermées : {names(e.owner for e in d.ended)}",
                    f"  attentes : {d.waits}" + (f", la plus longue : {_long(d.longest)}" if d.waits else ""),
                ]
            )
            for d in x.days
        ]
        now = ", ".join(f"{w.owner} depuis {w.since}" for w in x.waiting_now) or "-"
        return "\n".join([*blocks, f"vous attend maintenant : {now}"])

    if days is not None and not digest:
        raise typer.BadParameter("--days belongs to --digest", param_hint="--days")
    if digest:
        output(wiring.debussy().journal.digest(scope, days=days or 7), as_json, summary)
        return
    page = wiring.debussy().journal.page(scope, actor=actor, state=state, kinds=kind or (), day=day, before=before, after=after)
    output(page, as_json, text)


def _long(seconds: int) -> str:
    """A length of time as a person says it: `2 h 10`, `12 min`, `45 s`."""
    if seconds >= 3600:
        return f"{seconds // 3600} h {seconds % 3600 // 60:02d}"
    return f"{seconds // 60} min" if seconds >= 60 else f"{seconds} s"
