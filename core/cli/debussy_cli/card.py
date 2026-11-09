"""card: the noun of the Card brick. Each verb parses its options, calls `Cards`, prints the view.

    debussy card create --title T [--brief B | --brief-file F] [--board B] [--state S] [--json]
        a new card: what is asked, the board it sits on (fixed), its first state (a word). Prints `created <id> « <title> »`
    debussy card show --id N [--json]
        a card: its board, state, brief, journal, and the sessions it owns
    debussy card list [--board B] [--state S] [-q TEXT] [-a] [--limit N] [--offset N] [--json]
        the cards not archived, newest first (-a: the archived ones too)
    debussy card state --id N --to S [--json]
        the card's state becomes S, a word the core does not interpret; the journal says who and when
    debussy card archive --id N [--reason R] [--json]
        out of the default lists and off its board, kept with its journal, which says who and why; its state no longer changes
    debussy card unarchive --id N [--reason R] [--json]
        back in the lists and on its board, at its state, which may change again; the journal says who and why

A card is its number (`--id 12`); the sessions it owns are those told with `--owner card:12`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.card import CardDetail, CardListing, CardView, NewCard
from debussy.kernel.errors import invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="Cards: create one, read, list, change its state, archive, unarchive.", no_args_is_help=True)

Id = Annotated[str, typer.Option("--id", help="A card: its number.")]


def line(c: CardView) -> str:
    return f"{c.id:>4}  {c.state or '-':<14} {c.board or '-':<12} {c.title}" + ("  archived" if c.archived_at else "")


@app.command()
@guarded
def create(
    title: Annotated[str, typer.Option(help="What is to be done, in a few words on one line.")] = "",
    brief: Annotated[str, typer.Option(help="What is asked, in free text.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Read the brief from this file.")] = None,
    board: Annotated[str, typer.Option(help="The board it sits on, by name (fixed at creation).")] = "",
    state: Annotated[str, typer.Option(help="Its first state, a word.")] = "",
    as_json: Json = False,
) -> None:
    """Create a card."""
    if brief_file is not None:
        try:
            brief = brief_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{brief_file}: {e.strerror}") from None
    req = NewCard.model_validate({"title": title, "brief": brief, "board": board, "state": state})
    debussy = wiring.debussy()
    output(debussy.cards.create(req, caller_of(debussy)), as_json, lambda c: f"created {c.id} « {c.title} »")


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """A card: its board, state, brief, journal, the sessions it owns, and on a board where it may move (and why not)."""

    def text(d: CardDetail) -> str:
        c = d.card
        lines = [f"{c.id}  « {c.title} »", f"board {c.board or '-'}  state {c.state or '-'}  by {c.requester}  created {c.created_at}"]
        if c.archived_at:
            lines.append(f"archived {c.archived_at}")
        lines += [f"may not move to {m.state}: {m.refused}" if m.refused else f"may move to {m.state}" for m in d.moves]
        if c.brief:
            lines += ["", c.brief.rstrip(), ""]
        lines += [f"{e.at}  {e.actor:<20} {e.kind:<8} {e.text}".rstrip() for e in d.journal]
        lines += [f"session {s.name} {s.status}" + ("  archived" if s.archived else "") for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().cards.get(_needed(id)), as_json, text)


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Only this board.")] = "",
    state: Annotated[str, typer.Option(help="Only this state.")] = "",
    query: Annotated[str, typer.Option("--query", "-q", help="Only the cards whose title or brief contains this text.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived cards too.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="At most N cards (0: all).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Skip the first N cards.")] = 0,
    as_json: Json = False,
) -> None:
    """The cards not archived, newest first."""

    def text(listing: CardListing) -> str:
        rows = [line(c) for c in listing.cards]
        return "\n".join([*rows, f"-- {len(listing.cards)} of {listing.total} card(s)"])

    listing = wiring.debussy().cards.list(
        board=board, state=state, query=query, archived=None if every else False, limit=limit, offset=offset
    )
    output(listing, as_json, text)


@app.command()
@guarded
def state(id: Id = "", to: Annotated[str, typer.Option("--to", help="The new state, a word.")] = "", as_json: Json = False) -> None:
    """Change a card's state; the journal says who and when."""
    debussy = wiring.debussy()
    output(debussy.cards.set_state(_needed(id), to, caller_of(debussy)), as_json, lambda c: f"state {c.id} {c.state}")


@app.command()
@guarded
def archive(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Archive a card: out of the default lists and off its board, kept with its journal, which says who and why."""
    debussy = wiring.debussy()
    output(debussy.cards.archive(_needed(id), caller_of(debussy), reason), as_json, lambda c: f"archived {c.id} « {c.title} »")


@app.command()
@guarded
def unarchive(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Unarchive a card: back in the lists and on its board, at its state, which may change again; the journal says who and why."""
    debussy = wiring.debussy()
    output(debussy.cards.unarchive(_needed(id), caller_of(debussy), reason), as_json, lambda c: f"unarchived {c.id} « {c.title} »")


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "give --id")
    return id
