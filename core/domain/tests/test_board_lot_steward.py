"""The steward of a lot (card 598, T2; ADR 0123, D7): a post of the board that holds one conversation per lot, thread `lot:<name>`.
Through `Boards`, on an in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.board import SetLot
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"
"""


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value


@pytest.fixture
def board(world):
    world.define("p", BOARD)
    world.boards.lot("p", SetLot(name="1.9.0", goal="Les exercices"))
    return world


def steward_of(world, lot="1.9.0"):
    """The session of a conversation born with the thread of `lot`, as the caller it is when it runs the CLI."""
    told = world.assignments.tell(AssignmentTell(name=f"lot-{lot}", text="x", birth=Birth(role="lead", owner="board:p", thread=f"lot:{lot}", cwd="/w")))
    return Caller("session", told.session)


@pytest.mark.proves("598:C12")
def test_a_lots_steward_neither_changes_the_goal_nor_removes_a_lot_nor_lands_it(board):
    steward = steward_of(board)
    before = board.journal.page("board:p").model_dump()
    for ask in (
        lambda: board.boards.lot("p", SetLot(name="1.9.0", goal="Autre but"), steward),
        lambda: board.boards.lot("p", SetLot(name="2.0.0"), steward),
        lambda: board.boards.lot("p", SetLot(name="1.9.0", landed=True), steward),
        lambda: board.boards.unlot("p", "1.9.0", steward),
    ):
        e = refusal(ask)
        assert (e.kind, e.code) == (Kind.REFUSED, "DIRECTOR")
    assert board.journal.page("board:p").model_dump() == before
    (x,) = board.boards.get("p").board.lots
    assert (x.goal, x.state) == ("Les exercices", "open")


def test_a_session_of_another_thread_still_sets_a_goal(board):
    other = Caller("session", board.assignments.tell(AssignmentTell(name="talk", text="x", birth=Birth(role="lead", owner="board:p", thread="talk", cwd="/w"))).session)
    assert board.boards.lot("p", SetLot(name="1.9.0", goal="Autre but"), other).lots[0].goal == "Autre but"


LOTS = BOARD + '\n[lots]\nsteward = "gestionnaire"\n'


def test_a_board_file_declares_the_post_of_its_lot_steward_and_none_by_default():
    from debussy.board import grammar

    assert grammar.parse(BOARD).lots is None
    x = grammar.parse(LOTS)
    assert x.lots is not None and x.lots.agent == "gestionnaire"
    assert ("Lot Steward", x.lots) in x.posts() and "gestionnaire" in x.team()
    assert ("lots.steward", "gestionnaire") in grammar.named(x)
    with pytest.raises(DomainError) as e:
        grammar.parse(BOARD + "\n[lots]\n")
    assert "lots.steward" in e.value.why
    with pytest.raises(DomainError):
        grammar.parse(BOARD + '\n[lots]\nsteward = "a"\nautre = 1\n')
