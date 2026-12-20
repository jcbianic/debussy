"""A board's lots (card 568, T1): the release targets a board declares, kept by the ledger with the issue groups. Through `Boards`, on an
in-memory ledger."""

import pytest

from debussy.board import SetLot
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Produit"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "framing"
"""

SESSION = Caller("session", "x1")


@pytest.fixture
def board(world):
    world.define("p", BOARD)
    return world


def lines(world):
    return [(x.kind, x.text, x.note) for x in world.journal.page("board:p").lines if x.kind == "lot"]


@pytest.mark.proves("568:C1")
def test_a_lot_is_born_open_with_its_goal(board):
    got = board.boards.lot("p", SetLot(name="1.9.0", goal="Met en avant les exercices quotidiens"))
    (x,) = got.lots
    assert (x.name, x.goal, x.state, x.cards) == ("1.9.0", "Met en avant les exercices quotidiens", "open", 0)
    assert board.boards.get("p").board.lots == got.lots


@pytest.mark.proves("568:C2")
def test_a_lot_set_again_changes_its_goal_never_twice(board):
    board.boards.lot("p", SetLot(name="1.9.0", goal="Un"))
    got = board.boards.lot("p", SetLot(name=" 1.9.0 ", goal="Deux"))
    assert [(x.name, x.goal) for x in got.lots] == [("1.9.0", "Deux")]
    board.boards.lot("p", SetLot(name="Été"))
    got = board.boards.lot("p", SetLot(name="ete", goal="but"))
    assert [(x.name, x.goal) for x in got.lots] == [("1.9.0", "Deux"), ("Été", "but")]


@pytest.mark.proves("568:C2")
def test_a_goal_left_out_is_kept(board):
    board.boards.lot("p", SetLot(name="1.9.0", goal="Un"))
    (x,) = board.boards.lot("p", SetLot(name="1.9.0")).lots
    assert x.goal == "Un"


@pytest.mark.proves("568:C2")
@pytest.mark.parametrize(
    "req",
    [
        SetLot(name="x" * 41),
        SetLot(name="a\nb"),
        SetLot(name="1/2"),
        SetLot(name="a\rb"),
        SetLot(name="  "),
        SetLot(name="ok", goal="x" * 601),
    ],
)
def test_a_name_over_40_or_a_goal_over_600_is_invalid(board, req):
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", req)
    assert e.value.kind.name == "INVALID"
    assert board.boards.get("p").board.lots == []


@pytest.mark.proves("568:C3")
def test_only_the_director_lands_a_lot(board):
    board.boards.lot("p", SetLot(name="1.9.0"))
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", SetLot(name="1.9.0", landed=True), SESSION)
    assert (e.value.kind.name, e.value.code) == ("REFUSED", "DIRECTOR")
    with pytest.raises(DomainError):
        board.boards.lot("p", SetLot(name="1.9.0", landed=False), SESSION)
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", landed=True), DIRECTOR).lots
    assert x.state == "landed"
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", landed=False), DIRECTOR).lots
    assert x.state == "open"


@pytest.mark.proves("568:C3")
def test_a_session_may_declare_a_lot_but_not_land_one_as_it_is_born(board):
    assert board.boards.lot("p", SetLot(name="1.9.0"), SESSION).lots[0].state == "open"
    with pytest.raises(DomainError):
        board.boards.lot("p", SetLot(name="2.0.0", landed=True), SESSION)
    assert [x.name for x in board.boards.get("p").board.lots] == ["1.9.0"]


def test_the_open_lots_come_first_then_by_creation(board):
    for n in ("a", "b", "c"):
        board.boards.lot("p", SetLot(name=n))
    board.boards.lot("p", SetLot(name="a", landed=True))
    assert [(x.name, x.state) for x in board.boards.get("p").board.lots] == [("b", "open"), ("c", "open"), ("a", "landed")]


@pytest.mark.proves("568:C4")
def test_an_empty_lot_is_removed_an_unknown_one_not_found(board):
    board.boards.lot("p", SetLot(name="1.9.0"))
    assert board.boards.unlot("p", " 1.9.0 ").lots == []
    with pytest.raises(DomainError) as e:
        board.boards.unlot("p", "1.9.0")
    assert e.value.kind.name == "NOT_FOUND"


@pytest.mark.proves("568:C5")
def test_each_gesture_on_a_lot_leaves_a_board_line(board):
    board.boards.lot("p", SetLot(name="1.9.0", goal="Un"))
    board.boards.lot("p", SetLot(name="1.9.0", goal="Deux"))
    board.boards.lot("p", SetLot(name="1.9.0", goal="Deux"))  # nothing changed: no line
    board.boards.lot("p", SetLot(name="1.9.0", landed=True))
    board.boards.lot("p", SetLot(name="1.9.0", landed=False))
    board.boards.unlot("p", "1.9.0")
    assert lines(board) == [
        ("lot", "1.9.0", "created"),
        ("lot", "1.9.0", "goal"),
        ("lot", "1.9.0", "landed"),
        ("lot", "1.9.0", "opened"),
        ("lot", "1.9.0", "removed"),
    ]


@pytest.mark.proves("568:C6")
def test_a_board_without_lots_is_read_as_before(board):
    assert board.boards.get("p").board.lots == []


def test_the_lots_leave_with_their_board(board):
    board.boards.lot("p", SetLot(name="1.9.0"))
    board.boards.delete("p", DIRECTOR)
    board.define("p", BOARD)
    assert board.boards.get("p").board.lots == []


@pytest.mark.proves("568:C2")
def test_a_name_is_written_as_a_card_names_it_whitespace_folded(board):
    """The rule of a lot's name is Card's, once: the blanks inside fold to one space, so the lot a card names is the one declared."""
    (x,) = board.boards.lot("p", SetLot(name="  1.9    0 ")).lots
    assert x.name == "1.9 0"
