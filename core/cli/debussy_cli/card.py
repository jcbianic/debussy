"""card: the noun of the Card brick. Each verb parses its options, calls `Cards`, prints the view.

    debussy card create --title T [--brief B | --brief-file F] [--board B [--type T]] [--state S] [--json]
        a new card: what is asked, the board it sits on (fixed), its type on that board (default: the board's first), its first state
        (a word; on a board, the first of its type's path). Prints `créée <id> « <title> »`
    debussy card show --id N [--json]
        a card: its board, type, state and where it stands, brief, journal, the sessions it owns, and the states and types it may take
    debussy card list [--board B [--type T]] [--state S] [-q TEXT] [-a] [--limit N] [--offset N] [--json]
        the cards not archived, newest first (-a: the archived ones too)
    debussy card types [--json]
        every board's card types, each with its cards not archived: in progress, succeeded, failed
    debussy card state --id N --to S [--json]
        the card's state becomes S, a word the core does not interpret; the journal says who and when
    debussy card type --id N --to T [--json]
        the card's type becomes T, one its board declares whose path holds the card's state (exit 3 otherwise); the journal says so
    debussy card archive --id N [--reason R] [--json]
        out of the default lists and off its board, kept with its journal, which says who and why; its state no longer changes

A card is its number (`--id 12`); the sessions it owns are those told with `--owner card:12`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.card import CardDetail, CardListing, CardTypes, CardView, NewCard
from debussy.kernel.errors import invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="Cartes : en créer une, lire, lister, changer son état ou son type, archiver.", no_args_is_help=True)

Id = Annotated[str, typer.Option("--id", help="Une carte : son numéro.")]


def line(c: CardView) -> str:
    return f"{c.id:>4}  {c.state or '-':<14} {c.board or '-':<12} {c.type or '-':<12} {c.title}" + ("  archivée" if c.archived_at else "")


@app.command()
@guarded
def create(
    title: Annotated[str, typer.Option(help="Ce qu'il faut faire, en quelques mots sur une ligne.")] = "",
    brief: Annotated[str, typer.Option(help="Ce qui est demandé, en texte libre.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Lire le brief dans ce fichier.")] = None,
    board: Annotated[str, typer.Option(help="Le board où elle est posée, par son nom (fixé à la création).")] = "",
    type: Annotated[str, typer.Option("--type", help="Son type, sur son board (par défaut : le premier du board).")] = "",
    state: Annotated[str, typer.Option(help="Son premier état, un mot.")] = "",
    as_json: Json = False,
) -> None:
    """Créer une carte."""
    if brief_file is not None:
        try:
            brief = brief_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{brief_file}: {e.strerror}") from None
    req = NewCard.model_validate({"title": title, "brief": brief, "board": board, "type": type, "state": state})
    debussy = wiring.debussy()
    output(debussy.cards.create(req, caller_of(debussy)), as_json, lambda c: f"créée {c.id} « {c.title} »")


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """Une carte : son board, son type, son état, son brief, son journal, les sessions qu'elle possède, et sur un board où elle peut
    aller et quels types elle peut prendre (et pourquoi pas)."""

    def text(d: CardDetail) -> str:
        c = d.card
        lines = [
            f"{c.id}  « {c.title} »",
            f"board {c.board or '-'}  type {c.type or '-'}  état {c.state or '-'}  par {c.requester}  créée {c.created_at}",
        ]
        if d.outcome:
            lines.append({"success": "finie : réussie", "failure": "finie : échouée"}[d.outcome])
        if c.archived_at:
            lines.append(f"archivée {c.archived_at}")
        lines += [f"ne peut pas aller à {m.state} : {m.refused}" if m.refused else f"peut aller à {m.state}" for m in d.moves]
        lines += [f"ne peut pas devenir {t.type} : {t.refused}" if t.refused else f"peut devenir {t.type}" for t in d.retypes]
        if c.brief:
            lines += ["", c.brief.rstrip(), ""]
        lines += [f"{e.at}  {e.actor:<20} {e.kind:<8} {e.text}".rstrip() for e in d.journal]
        lines += [f"session {s.name} {s.status}" + ("  archivée" if s.archived else "") for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().cards.get(_needed(id)), as_json, text)


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Seulement ce board.")] = "",
    type: Annotated[str, typer.Option("--type", help="Seulement ce type de carte (avec --board).")] = "",
    state: Annotated[str, typer.Option(help="Seulement cet état.")] = "",
    query: Annotated[str, typer.Option("--query", "-q", help="Seulement les cartes dont le titre ou le brief contient ce texte.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Les cartes archivées aussi.")] = False,
    limit: Annotated[int, typer.Option(min=0, help="Au plus N cartes (0 : toutes).")] = 0,
    offset: Annotated[int, typer.Option(min=0, help="Sauter les N premières cartes.")] = 0,
    as_json: Json = False,
) -> None:
    """Les cartes non archivées, les plus récentes d'abord."""

    def text(listing: CardListing) -> str:
        rows = [line(c) for c in listing.cards]
        return "\n".join([*rows, f"-- {len(listing.cards)} sur {listing.total} carte(s)"])

    listing = wiring.debussy().cards.list(
        board=board, type=type, state=state, query=query, archived=None if every else False, limit=limit, offset=offset
    )
    output(listing, as_json, text)


@app.command()
@guarded
def types(as_json: Json = False) -> None:
    """Les types de carte de chaque board, et leurs cartes non archivées : en cours, réussies, échouées."""

    def text(t: CardTypes) -> str:
        lines = []
        for b in t.boards:
            lines.append(f"{b.board}  « {b.name} »" + ("" if b.types else "  pas encore de type de carte"))
            lines += [
                f"  {c.type.id:<16} {c.in_progress:>4} en cours {c.success:>4} réussie(s) {c.failure:>4} échouée(s)  {' → '.join(c.type.states)}"
                for c in b.types
            ]
            if b.off_type:
                lines.append(f"  {'hors type':<16} {b.off_type:>4}")
        return "\n".join([*lines, f"sans board : {t.unboarded} carte(s)"])

    output(wiring.debussy().cards.types(), as_json, text)


@app.command()
@guarded
def state(id: Id = "", to: Annotated[str, typer.Option("--to", help="Le nouvel état, un mot.")] = "", as_json: Json = False) -> None:
    """Changer l'état d'une carte ; le journal dit qui et quand."""
    debussy = wiring.debussy()
    output(debussy.cards.set_state(_needed(id), to, caller_of(debussy)), as_json, lambda c: f"état {c.id} {c.state}")


@app.command("type")
@guarded
def type_(
    id: Id = "", to: Annotated[str, typer.Option("--to", help="Le nouveau type, un de ceux du board.")] = "", as_json: Json = False
) -> None:
    """Changer le type d'une carte : un type de son board dont le chemin passe par son état ; le journal dit qui et quand."""
    debussy = wiring.debussy()
    output(debussy.cards.set_type(_needed(id), to, caller_of(debussy)), as_json, lambda c: f"type {c.id} {c.type}")


@app.command()
@guarded
def archive(id: Id = "", reason: Annotated[str, typer.Option(help="Pourquoi, pour le journal.")] = "", as_json: Json = False) -> None:
    """Archiver une carte : hors des listes par défaut et de son board, gardée avec son journal, qui dit qui et pourquoi."""
    debussy = wiring.debussy()
    output(debussy.cards.archive(_needed(id), caller_of(debussy), reason), as_json, lambda c: f"archivée {c.id} « {c.title} »")


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "donnez --id")
    return id
