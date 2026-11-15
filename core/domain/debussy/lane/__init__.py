"""lane: the Lane brick. A lane is a body of work on one board that lands as one: a release, or a big feature that coordinates several
cards (ADR 0024). The core keeps its id (which names its branch), its board and type (fixed when it is opened), where it lands (the trunk,
or another lane of its board), its state (a word its board declares for its lanes) and an append-only journal. The Director opens it.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.lane import Lanes, NewLane
    lanes.open(NewLane(id="1.8.0", board="self", title="La release 1.8.0", type="release"), caller)    # LaneView: id, state, branch…
    lanes.open(NewLane(id="tableau", board="self", title="Le tableau", destination="1.8.0"), caller)  # it lands in a lane of its board
    lanes.get("1.8.0"); lanes.list(board="self")    # a lane with its journal, its type and where it can go; the lanes not archived, newest first
                                                    # (of a board: with its lane types; `include_archived=True`: the archived ones too)
    lanes.set_state("1.8.0", "building", caller)    # its board judges (`cycle_for(board).lanes`) and says why it refuses; the journal signs it
    lanes.join("1.8.0", [12, 13], DIRECTOR)         # cards of its board join it, all or none; their orchestrators are told their branch
    lanes.join("1.9.0", [12], DIRECTOR, move=True)  # a card of another lane joins only moved: it leaves the other by the same act
    lanes.leave("1.8.0", [13], DIRECTOR)            # the Director's acts too; LaneRoster: the cards it holds now, who was told
    lanes.cards("1.8.0")                            # its cards in the columns of its board (`Cards.on_board(board, only=…)`)
    lanes.archive("1.8.0", DIRECTOR, "livrée")      # the Director's act: out of the default lists, its state no longer changes

    lanes.tell("1.8.0", "Prépare le scope", caller)  # a message to its orchestrator, which it is born with when it has none: the first starts it
    lanes.progress("1.8.0", "Le scope est posé", caller)  # one line of where it is: the last is shown with its activity
    lanes.sweep()                                   # Woken: the lanes whose orchestrator was told what its cards and landing lanes did

    wire(ledger, settings, sessions, boards, cards, agents)  the brick on the ledger, above the Card brick (it reads and tells its cards), the
                                        Board brick (its board says which states a lane may be born in, which it may go to, and which types it
                                        has), the Agent brick (a lane's orchestrator is an assignment it owns) and the Session brick (it shows
                                        the names of the sessions it names)
    SCHEMA_V1…SCHEMA_V4                 its tables, the day a lane is archived, which cards it holds, what its pass settled: entries of the one
                                        ledger's migrations (`debussy.schema`)"""

from __future__ import annotations

from collections.abc import Callable

from debussy.agent import Assignments
from debussy.board import Boards
from debussy.card import Cards
from debussy.cycle import Cycles
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.lane.service import Lanes
from debussy.lane.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4
from debussy.lane.views import LaneDetail, LaneLine, LaneListing, LaneRoster, LaneView, NewLane, Woken
from debussy.session import Sessions


def wire(
    ledger: Ledger,
    settings: Settings,
    sessions: Sessions,
    boards: Boards,
    cards: Cards,
    agents: Assignments,
    *,
    cycle_for: Callable[[str], Cycles],
) -> Lanes:
    """The brick on the ledger, its boards read through the Board brick and their cycles through `cycle_for` (the composition root hands
    `Boards.cycles`: ADR 0065, D10), the names of the sessions it shows through the Session brick, its cards read and told through the
    Card brick, its orchestrators agents of the Agent brick. Its pass reads PAUSE."""
    return Lanes(ledger, sessions, boards, cards, agents, cycle_for=cycle_for, paused=settings.paused)


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "LaneDetail",
    "LaneLine",
    "LaneListing",
    "LaneRoster",
    "LaneView",
    "Lanes",
    "NewLane",
    "Woken",
    "wire",
]
