"""lane: the noun of the Lane brick. Each verb parses its options, calls `Lanes`, prints the view.

debussy lane open --id I --board B --title T [--brief X] [--type T] [--destination D] [--json]
    a new lane, the Director's act (exit 3 for a session): its id names its branch (`1.8.0`; not `1..8`, `1.8.` or `1.8.0.lock`), its
    board and lane type (default: the board's first) are fixed, it is born in the first state of its type's path and lands in the
    trunk, or in the lane D of its board that lands in none. Prints `opened <id> « <title> »`
debussy lane show --id I [--json]
    a lane: its board, type, state, where it lands, its branch, its brief and its journal
debussy lane list [--board B] [--json]
    the lanes, newest first"""

from __future__ import annotations

from typing import Annotated

import typer

from debussy.kernel.errors import invalid
from debussy.lane import LaneDetail, LaneListing, LaneView, NewLane
from debussy_cli import wiring
from debussy_cli.common import Json, caller_of, guarded, output

app = typer.Typer(help="Lanes: open one on a board, read it, list them.", no_args_is_help=True)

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
    as_json: Json = False,
) -> None:
    """Open a lane on a board (the Director's act)."""
    req = NewLane.model_validate({"id": id, "board": board, "title": title, "brief": brief, "type": type, "destination": destination})
    debussy = wiring.debussy()
    output(debussy.lanes.open(req, caller_of(debussy)), as_json, lambda x: f"opened {x.id} « {x.title} »")


def line(lane: LaneView) -> str:
    return f"{lane.id:<14} {lane.type:<12} {lane.state:<12} {lane.board:<12} {lane.title}"


@app.command()
@guarded
def show(id: Id = "", as_json: Json = False) -> None:
    """A lane: its board, type, state, where it lands, its branch, its brief and its journal."""

    def text(d: LaneDetail) -> str:
        x = d.lane
        lines = [
            f"{x.id}  « {x.title} »",
            f"board {x.board}  type {x.type}  state {x.state}  created {x.created_at}",
            f"lands in {lands(x)}  branch {x.branch}",
        ]
        lines += ["", x.brief.rstrip(), ""] if x.brief else []
        return "\n".join([*lines, *(f"{e.at}  {e.actor_name:<20} {e.kind:<8} {e.text}" for e in d.journal)])

    if not id:
        raise invalid("ID", "précisez --id")
    output(wiring.debussy().lanes.get(id), as_json, text)


@app.command("list")
@guarded
def list_(
    board: Annotated[str, typer.Option(help="Only this board.")] = "",
    as_json: Json = False,
) -> None:
    """The lanes, newest first."""

    def text(listing: LaneListing) -> str:
        return "\n".join([*(line(x) for x in listing.lanes), f"-- {len(listing.lanes)} lane(s)"])

    output(wiring.debussy().lanes.list(board=board), as_json, text)
