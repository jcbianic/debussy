"""lane: the noun of the Lane brick. Each verb parses its options, calls `Lanes`, prints the view.

debussy lane open --id I --board B --title T [--brief X] [--type T] [--destination D] [--message M] [--json]
    a new lane, the Director's act (exit 3 for a session): its id names its branch (`1.8.0`; not `1..8`, `1.8.` or `1.8.0.lock`), its
    board and lane type (default: the board's first) are fixed, it is born in the first state of its type's path and lands in the
    trunk, or in the lane D of its board that lands in none. With --message, its orchestrator is started on it (exit 1 if its type
    declares none, and no lane is opened). Prints `opened <id> « <title> »`
debussy lane show --id I [--json]
    a lane: its board, type, state, where it lands, its branch, its brief, where it may go (and why not) and its journal
debussy lane list [--board B] [-a] [--json]
    the lanes not archived, newest first (-a: the archived ones too)
debussy lane state --id I --to S [--json]
    the lane's state becomes S if its board admits it (exit 3 and its reason otherwise); the journal says who and when
debussy lane join --id I --card N [--card M …] [--move] [--json]
    the Director's act (exit 3 for a session): cards of the lane's board join it, all or none; one that is in another lane is refused
    (exit 3, IN_LANE) unless --move, which takes it out of there by the same act. Each card's orchestrator is told its branch; a card
    whose orchestrator could not be told is listed with why, and joined all the same. Prints `joined <id>: <cards>`
debussy lane leave --id I --card N [--card M …] [--json]
    the Director's act (exit 3 for a session): cards leave the lane (exit 1 if one is not there), their orchestrators are told to aim at
    the default branch again. Prints `left <id>: <cards>`
debussy lane progress --id I TEXT [--json]
    where the lane is, in a few words on one line, for its journal (exit 3 on an archived lane); the last one is what is shown of it
debussy lane tell [TEXT…] --id I [--prompt-file F] [--json]
    say something to the lane's orchestrator, an agent the lane owns; when it has none, the message makes it born and starts it on its
    board's words, the lane and its cards (exit 1 if the lane's type declares none). Nothing else starts it
debussy lane archive --id I [--reason R] [--json]
    the Director's act (exit 3 for a session): out of the default lists, its state no longer changes; the journal says who and why"""

from __future__ import annotations

from pathlib import Path
from typing import Annotated

import typer

from debussy.kernel.errors import invalid
from debussy.lane import LaneDetail, LaneListing, LaneRoster, LaneView, NewLane
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output, read_text

app = typer.Typer(
    help="Lanes: open one on a board, read it, list them, change its state, bring cards in and out, archive it.", no_args_is_help=True
)

Id = Annotated[str, typer.Option("--id", help="A lane: its id, which names its branch.")]
Board = Annotated[str, typer.Option("--board", help="The board it sits on, by id.")]


def lands(lane: LaneView) -> str:
    return f"the lane {lane.destination}" if lane.destination else "the trunk"


@app.command("open")
@guarded
def open_(
    id: Id = "",
    board: Board = "",
    title: Annotated[str, typer.Option(help="What it is, in a few words on one line.")] = "",
    brief: Annotated[str, typer.Option(help="What it covers, in free text.")] = "",
    type: Annotated[str, typer.Option("--type", help="Its lane type, one its board declares (default: the board's first).")] = "",
    destination: Annotated[
        str, typer.Option(help="The lane it lands in, one of its board's that lands in none (default: the trunk).")
    ] = "",
    message: Annotated[str, typer.Option(help="A first message for its orchestrator, which starts it.")] = "",
    as_json: Json = False,
) -> None:
    """Open a lane on a board (the Director's act)."""
    req = NewLane.model_validate(
        {"id": id, "board": board, "title": title, "brief": brief, "type": type, "destination": destination, "message": message}
    )
    debussy = wiring.debussy()
    output(debussy.lanes.open(req, caller_of(debussy)), as_json, lambda x: f"opened {x.id} « {x.title} »")


def line(lane: LaneView) -> str:
    return f"{lane.id:<14} {lane.type:<12} {lane.state:<12} {lane.board:<12} {lane.title}" + ("  archived" if lane.archived_at else "")


def _needed(id: str) -> str:
    if not id:
        raise invalid("ID", "précisez --id")
    return id


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """A lane: its board, type, state, where it lands, its branch, its brief, where it may go (and why not) and its journal."""

    def text(d: LaneDetail) -> str:
        x = d.lane
        lines = [
            f"{x.id}  « {x.title} »",
            f"board {x.board}  type {x.type}  state {x.state}  created {x.created_at}",
            f"lands in {lands(x)}  branch {x.branch}",
        ]
        lines += [f"doing {d.activity.word}" + (f"  orchestrator {d.activity.orchestrator_name}" if d.activity.orchestrator else "")]
        lines += [f"progress {d.activity.progress}"] if d.activity.progress else []
        lines += [f"cards {' '.join(str(c) for c in d.cards)}"] if d.cards else []
        lines += [f"archived {x.archived_at}"] if x.archived_at else []
        lines += [f"may not move to {m.state}: {m.refused}" if m.refused else f"may move to {m.state}" for m in d.moves]
        lines += ["", x.brief.rstrip(), ""] if x.brief else []
        return "\n".join([*lines, *(f"{e.at}  {e.actor_name:<20} {e.kind:<8} {e.text}" for e in d.journal)])

    id = _needed(id)
    output(wiring.debussy().lanes.get(id), as_json, text)


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Only this board.")] = "",
    every: Annotated[bool, typer.Option("-a", "--all", help="Archived lanes too.")] = False,
    as_json: Json = False,
) -> None:
    """The lanes not archived, newest first."""

    def text(listing: LaneListing) -> str:
        return "\n".join([*(line(x) for x in listing.lanes), f"-- {len(listing.lanes)} lane(s)"])

    output(wiring.debussy().lanes.list(board=board, include_archived=every), as_json, text)


@app.command()
@guarded
def state(
    id: Id = "",
    to: Annotated[str, typer.Option("--to", help="The new state, one its board declares for its lanes.")] = "",
    as_json: Json = False,
) -> None:
    """Change a lane's state if its board admits it; the journal says who and when."""
    debussy = wiring.debussy()
    output(debussy.lanes.set_state(_needed(id), to, caller_of(debussy)), as_json, lambda x: f"state {x.id} {x.state}")


@app.command()
@guarded
def progress(
    text: Annotated[list[str] | None, typer.Argument(help="Where the lane is, in a few words on one line.")] = None,
    id: Id = "",
    as_json: Json = False,
) -> None:
    """Say where the lane is, in one line, for its journal; the Director reads it on the board."""
    debussy = wiring.debussy()
    output(debussy.lanes.progress(_needed(id), " ".join(text or []), caller_of(debussy)), as_json, lambda x: f"progress {id}: {x.text}")


@app.command()
@guarded
def tell(
    text: Annotated[list[str] | None, typer.Argument(help="What to say (words joined); or --prompt-file.")] = None,
    id: Id = "",
    prompt_file: Annotated[Path | None, typer.Option("--prompt-file", help="Read what to say from this file.")] = None,
    as_json: Json = False,
) -> None:
    """Say something to the lane's orchestrator; when it has none, the message makes it born, an agent the lane owns."""
    body = read_text(prompt_file) if prompt_file else " ".join(text or [])
    debussy = wiring.debussy()
    told = debussy.lanes.tell(_needed(id), body, caller_of(debussy))
    output(told, as_json, lambda t: f"{t.outcome} {t.name}" + (f" run {t.n}" if t.n else "") + (f" ({t.why})" if t.why else ""))


@app.command()
@guarded
def archive(id: Id = "", reason: Annotated[str, typer.Option(help="Why, for the journal.")] = "", as_json: Json = False) -> None:
    """Archive a lane (the Director's act): out of the default lists, its state no longer changes; the journal says who and why."""
    debussy = wiring.debussy()
    output(debussy.lanes.archive(_needed(id), caller_of(debussy), reason), as_json, lambda x: f"archived {x.id} « {x.title} »")


Cards = Annotated[list[int] | None, typer.Option("--card", help="A card of the lane's board, by its number; repeat it for several.")]


def said(verb: str, id: str, named: list[int], x: LaneRoster) -> str:
    """What `join` and `leave` print: the cards the act named, then each card whose orchestrator could not be told, with why."""
    return "\n".join([f"{verb} {id}: {' '.join(str(c) for c in named)}", *(f"card {t.card} not told: {t.why}" for t in x.told if t.why)])


@app.command()
@guarded
def join(
    id: Id = "",
    card: Cards = None,
    move: Annotated[bool, typer.Option("--move", help="Take a card out of the other lane it is in.")] = False,
    as_json: Json = False,
) -> None:
    """Make cards of the lane's board join it (the Director's act); their orchestrators are told their branch."""
    debussy = wiring.debussy()
    named = list(dict.fromkeys(card or []))
    output(debussy.lanes.join(_needed(id), named, caller_of(debussy), move), as_json, lambda x: said("joined", x.lane.id, named, x))


@app.command()
@guarded
def leave(id: Id = "", card: Cards = None, as_json: Json = False) -> None:
    """Make cards leave a lane (the Director's act); their orchestrators are told to aim at the default branch again."""
    debussy = wiring.debussy()
    named = list(dict.fromkeys(card or []))
    output(debussy.lanes.leave(_needed(id), named, caller_of(debussy)), as_json, lambda x: said("left", x.lane.id, named, x))
