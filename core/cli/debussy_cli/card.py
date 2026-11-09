"""card: the noun of the Card brick. Each verb parses its options, calls `Cards`, prints the view.

    debussy card create --title T [--brief B | --brief-file F] [--board B] [--state S] [--json]
        a new card: what is asked, the board it sits on (fixed), its first state (a word). Prints `créée <id> « <title> »`
    debussy card show --id N [--json]
        a card: its board, state, brief, where it may go, the decisions it awaits, its artifacts and decisions, its journal, and the
        sessions it owns (its orchestrator among them)
    debussy card list [--board B] [--state S] [-q TEXT] [-a] [--limit N] [--offset N] [--json]
        the cards not archived, newest first (-a: the archived ones too)
    debussy card state --id N --to S [--json]
        the card's state becomes S, a word the core does not interpret; the journal says who and when
    debussy card archive --id N [--reason R] [--json]
        out of the default lists and off its board, kept with its journal, which says who and why; its state no longer changes
    debussy card artifact --id N --type T --file F [--json]
        the file F deposited on the card as an artifact of type T (its board declares it): kept by Debussy, written in the journal
    debussy card decide --id N --decision D --option O [--note TEXT] [--json]
        a decision its board declares taken on the card; told to its orchestrator
    debussy card tell --id N TEXT… | --prompt-file F [--json]
        a message to its orchestrator (the first one starts it, if it has none)

A card is its number (`--id 12`); the sessions it owns are those told with `--owner card:12`."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.card import CardDetail, CardListing, CardView, Decide, Decided, NewCard
from debussy.kernel.errors import invalid, not_found
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(
    help="Cartes : en créer une, lire, lister, changer son état, archiver, y déposer un artefact, y prendre une décision, parler à son"
    " orchestrateur.",
    no_args_is_help=True,
)

Id = Annotated[str, typer.Option("--id", help="Une carte : son numéro.")]


def line(c: CardView) -> str:
    return f"{c.id:>4}  {c.state or '-':<14} {c.board or '-':<12} {c.title}" + ("  archivée" if c.archived_at else "")


@app.command()
@guarded
def create(
    title: Annotated[str, typer.Option(help="Ce qu'il faut faire, en quelques mots sur une ligne.")] = "",
    brief: Annotated[str, typer.Option(help="Ce qui est demandé, en texte libre.")] = "",
    brief_file: Annotated[Path | None, typer.Option("--brief-file", help="Lire le brief dans ce fichier.")] = None,
    board: Annotated[str, typer.Option(help="Le board où elle est posée, par son nom (fixé à la création).")] = "",
    state: Annotated[str, typer.Option(help="Son premier état, un mot.")] = "",
    as_json: Json = False,
) -> None:
    """Créer une carte."""
    if brief_file is not None:
        try:
            brief = brief_file.read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            raise not_found("FILE", f"{brief_file}: {e.strerror}") from None
    req = NewCard.model_validate({"title": title, "brief": brief, "board": board, "state": state})
    debussy = wiring.debussy()
    output(debussy.cards.create(req, caller_of(debussy)), as_json, lambda c: f"créée {c.id} « {c.title} »")


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """Une carte : son board, son état, son brief, son journal, les sessions qu'elle possède, et sur un board où elle peut aller (et
    pourquoi pas)."""

    def text(d: CardDetail) -> str:
        c = d.card
        lines = [f"{c.id}  « {c.title} »", f"board {c.board or '-'}  état {c.state or '-'}  par {c.requester}  créée {c.created_at}"]
        if c.archived_at:
            lines.append(f"archivée {c.archived_at}")
        lines += [f"ne peut pas aller à {m.state} : {m.refused}" if m.refused else f"peut aller à {m.state}" for m in d.moves]
        for x in d.awaited:
            options = ", ".join(f"{o.id} ({o.label})" + (" avec une note" if o.note else "") for o in x.options)
            lines.append(f"attend la décision {x.id} « {x.label} »" + (" du Directeur" if x.by else "") + f" : {options}")
        if d.orchestrator:
            lines.append(f"orchestrateur {d.orchestrator.name} {d.orchestrator.status}")
        if c.brief:
            lines += ["", c.brief.rstrip(), ""]
        lines += [f"artefact {a.id}  {a.label} : {a.name}  par {a.actor}" for a in d.artifacts]
        lines += [f"décision {x.text}" + (" (verte)" if x.green else "") + (f" : {x.note}" if x.note else "") for x in d.decisions]
        lines += [f"{e.at}  {e.actor:<20} {e.kind:<8} {e.text}".rstrip() for e in d.journal]
        lines += [f"session {s.name} {s.status}" + ("  archivée" if s.archived else "") for s in d.sessions]
        return "\n".join(lines)

    output(wiring.debussy().cards.get(_needed(id)), as_json, text)


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Seulement ce board.")] = "",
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
        board=board, state=state, query=query, archived=None if every else False, limit=limit, offset=offset
    )
    output(listing, as_json, text)


@app.command()
@guarded
def state(id: Id = "", to: Annotated[str, typer.Option("--to", help="Le nouvel état, un mot.")] = "", as_json: Json = False) -> None:
    """Changer l'état d'une carte ; le journal dit qui et quand."""
    debussy = wiring.debussy()
    output(debussy.cards.set_state(_needed(id), to, caller_of(debussy)), as_json, lambda c: f"état {c.id} {c.state}")


@app.command()
@guarded
def archive(id: Id = "", reason: Annotated[str, typer.Option(help="Pourquoi, pour le journal.")] = "", as_json: Json = False) -> None:
    """Archiver une carte : hors des listes par défaut et de son board, gardée avec son journal, qui dit qui et pourquoi."""
    debussy = wiring.debussy()
    output(debussy.cards.archive(_needed(id), caller_of(debussy), reason), as_json, lambda c: f"archivée {c.id} « {c.title} »")


@app.command()
@guarded
def artifact(
    id: Id = "",
    type: Annotated[str, typer.Option("--type", help="Son type, que le board de la carte déclare.")] = "",
    file: Annotated[Path | None, typer.Option("--file", help="Le fichier à déposer (Debussy en garde une copie).")] = None,
    as_json: Json = False,
) -> None:
    """Déposer un fichier sur une carte, comme artefact d'un type que son board déclare."""
    if not type or file is None:
        raise invalid("ARTIFACT", "donnez --type et --file")
    debussy = wiring.debussy()
    output(
        debussy.cards.deposit(_needed(id), type, file, caller_of(debussy)),
        as_json,
        lambda a: f"déposé {a.id} {a.type} « {a.name} »",
    )


@app.command()
@guarded
def decide(
    id: Id = "",
    decision: Annotated[str, typer.Option("--decision", help="La décision, que le board de la carte déclare.")] = "",
    option: Annotated[str, typer.Option("--option", help="L'option choisie.")] = "",
    note: Annotated[str, typer.Option("--note", help="Une note, pour l'orchestrateur (certaines options en demandent une).")] = "",
    as_json: Json = False,
) -> None:
    """Prendre une décision sur une carte ; elle est dite à son orchestrateur."""
    req = Decide.model_validate({"decision": decision, "option": option, "note": note})
    debussy = wiring.debussy()

    def text(x: Decided) -> str:
        told = f"dite à l'orchestrateur ({x.told})" if x.told else (f"non dite : {x.why}" if x.why else "")
        return f"décidé {x.taken.text}" + (" (verte)" if x.taken.green else "") + (f"  {told}" if told else "")

    output(debussy.cards.decide(_needed(id), req, caller_of(debussy)), as_json, text)


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="Ce qu'il faut dire (mots joints) ; ou --prompt-file.")] = None,
    id: Id = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Lire ce qu'il faut dire dans ce fichier.")] = None,
    as_json: Json = False,
) -> None:
    """Dire quelque chose à l'orchestrateur de la carte ; s'il n'y en a pas, le message le démarre."""
    body = _read(prompt_file) if prompt_file else " ".join(text or [])
    if not body.strip():
        raise invalid("TEXT", "dites quelque chose : TEXT… ou --prompt-file")
    debussy = wiring.debussy()
    told = debussy.cards.tell(_needed(id), body, caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


def _read(file: Path) -> str:
    try:
        return file.read_text(encoding="utf-8")
    except OSError as e:
        raise not_found("FILE", f"{file}: {e.strerror}") from None


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "donnez --id")
    return id
