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
        board.boards.lot("p", SetLot(name="1.9.0", state="landed"), SESSION)
    assert (e.value.kind.name, e.value.code) == ("REFUSED", "DIRECTOR")
    with pytest.raises(DomainError):
        board.boards.lot("p", SetLot(name="1.9.0", state="open"), SESSION)
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", state="landed"), DIRECTOR).lots
    assert x.state == "landed"
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", state="open"), DIRECTOR).lots
    assert x.state == "open"


@pytest.mark.proves("568:C3")
def test_a_session_may_declare_a_lot_but_not_land_one_as_it_is_born(board):
    assert board.boards.lot("p", SetLot(name="1.9.0"), SESSION).lots[0].state == "open"
    with pytest.raises(DomainError):
        board.boards.lot("p", SetLot(name="2.0.0", state="landed"), SESSION)
    assert [x.name for x in board.boards.get("p").board.lots] == ["1.9.0"]


@pytest.mark.proves("647:C8", "647:C9")
def test_the_director_abandons_a_lot_and_reopens_it(board):
    board.boards.lot("p", SetLot(name="1.9.0", goal="Un"))
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", state="abandoned")).lots
    assert (x.state, x.goal) == ("abandoned", "Un")
    (x,) = board.boards.lot("p", SetLot(name="1.9.0", state="open")).lots
    assert (x.state, x.goal) == ("open", "Un")
    assert [note for _, _, note in lines(board)] == ["created", "abandoned", "opened"]


@pytest.mark.proves("647:C8")
def test_a_session_neither_abandons_reopens_nor_removes_an_abandoned_lot(board):
    with pytest.raises(DomainError):
        board.boards.lot("p", SetLot(name="2.0.0", state="abandoned"), SESSION)  # not even as it is born
    board.boards.lot("p", SetLot(name="1.9.0"))
    for state in ("abandoned", "open"):
        with pytest.raises(DomainError) as e:
            board.boards.lot("p", SetLot(name="1.9.0", state=state), SESSION)
        assert e.value.code == "DIRECTOR"
    board.boards.lot("p", SetLot(name="1.9.0", state="abandoned"))
    with pytest.raises(DomainError) as e:
        board.boards.unlot("p", "1.9.0", SESSION)
    assert e.value.code == "DIRECTOR"
    assert [(x.name, x.state) for x in board.boards.lots("p")] == [("1.9.0", "abandoned")]


def names(lots):
    return [x.name for x in lots]


def declare(board, *lots):
    for n in lots:
        board.boards.lot("p", SetLot(name=n))


@pytest.mark.proves("636:C1")
def test_the_lots_read_by_version_not_by_creation(board):
    declare(board, "1.9.0", "1.8.123", "1.8.1")
    answered = board.boards.lot("p", SetLot(name="1.8.2"))
    (listed,) = (b for b in board.boards.list().boards if b.id == "p")
    reads = (answered.lots, board.boards.get("p").board.lots, listed.lots, board.boards.lots("p"))
    assert [names(x) for x in reads] == [["1.8.1", "1.8.2", "1.8.123", "1.9.0"]] * 4


@pytest.mark.proves("636:C4")
def test_a_landed_lot_goes_after_the_open_ones_by_version_and_comes_back_once_reopened(board):
    declare(board, "1.9.0", "1.8.2", "1.8.1")
    board.boards.lot("p", SetLot(name="1.8.1", state="landed"))
    assert names(board.boards.get("p").board.lots) == ["1.8.2", "1.9.0", "1.8.1"]
    board.boards.lot("p", SetLot(name="1.8.2", state="landed"))
    assert names(board.boards.get("p").board.lots) == ["1.9.0", "1.8.1", "1.8.2"]
    board.boards.lot("p", SetLot(name="1.8.1", state="open"))
    assert names(board.boards.get("p").board.lots) == ["1.8.1", "1.9.0", "1.8.2"]


@pytest.mark.proves("647:C10")
def test_landed_and_abandoned_lots_read_mixed_by_version_after_the_open_ones(board):
    declare(board, "1.9.0", "1.8.3", "1.8.2", "1.8.1")
    board.boards.lot("p", SetLot(name="1.8.3", state="landed"))
    board.boards.lot("p", SetLot(name="1.8.2", state="abandoned"))
    board.boards.lot("p", SetLot(name="1.8.1", state="landed"))
    assert names(board.boards.lots("p")) == ["1.9.0", "1.8.1", "1.8.2", "1.8.3"]


@pytest.mark.proves("636:C5")
def test_versions_come_first_a_pre_release_before_its_release_then_the_free_names(board):
    declare(board, "Sprint 10", "1.10.0", "v1.9.1", "1.9.0", "Sprint 2", "1.9.0-nightly.10", "1.9", "1.9.0-nightly.2")
    assert names(board.boards.lots("p")) == [
        "1.9",
        "1.9.0-nightly.2",
        "1.9.0-nightly.10",
        "1.9.0",
        "v1.9.1",
        "1.10.0",
        "Sprint 2",
        "Sprint 10",
    ]


@pytest.mark.proves("636:C5")
@pytest.mark.parametrize(
    ("created", "read"),
    [
        (["v1.9.0", "1.9.0"], ["v1.9.0", "1.9.0"]),  # equal ranks: the first set stays first
        (["1.9.0", "v1.9.0"], ["1.9.0", "v1.9.0"]),
        (["Zoé", "Été"], ["Été", "Zoé"]),
        (["Sprint 2-bis", "Sprint 2"], ["Sprint 2", "Sprint 2-bis"]),  # a dash in a free name is no pre-release
        (["1.9.0-2", "1.9.0"], ["1.9.0", "1.9.0-2"]),  # a dash before a number neither
        (["❷", "2"], ["2", "❷"]),  # a digit that is no number is a letter like another
    ],
)
def test_the_limits_of_the_order(board, created, read):
    declare(board, *created)
    assert names(board.boards.lots("p")) == read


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
    board.boards.lot("p", SetLot(name="1.9.0", goal="Deux"))
    board.boards.lot("p", SetLot(name="1.9.0", state="landed"))
    board.boards.lot("p", SetLot(name="1.9.0", state="open"))
    board.boards.unlot("p", "1.9.0")
    assert lines(board) == [
        ("lot", "1.9.0", "created"),
        ("lot", "1.9.0 : « Un » → « Deux »", "goal"),
        ("lot", "1.9.0", "landed"),
        ("lot", "1.9.0", "opened"),
        ("lot", "1.9.0", "removed"),
    ]


@pytest.mark.proves("635:C10")
def test_a_goals_line_says_who_changed_it_the_former_and_the_new(board):
    board.boards.lot("p", SetLot(name="1.9.0", goal="Un"))
    board.boards.lot("p", SetLot(name="1.9.0", goal="Deux"), SESSION)
    board.boards.lot("p", SetLot(name="1.9.0", goal="Trois"))
    goals = [(x.text, x.actor) for x in board.journal.page("board:p").lines if x.note == "goal"]
    assert goals == [("1.9.0 : « Un » → « Deux »", "x1"), ("1.9.0 : « Deux » → « Trois »", "director")]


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


def lot_names(world):
    return [x.name for x in world.boards.lots("p")]


@pytest.mark.proves("665:C2", "665:C4")
def test_a_renamed_lot_keeps_its_goal_and_the_journal_says_both_names(board):
    board.boards.lot("p", SetLot(name="1.9.1", goal="Les exercices"))
    got = board.boards.lot("p", SetLot(name="1.9.1", rename=" 1.10.0 "))
    assert [(x.name, x.goal, x.state) for x in got.lots] == [("1.10.0", "Les exercices", "open")]
    assert lines(board)[-1][:2] == ("lot", "1.9.1 → 1.10.0")
    assert [x.actor for x in board.journal.page("board:p").lines if x.kind == "lot"][-1] == "director"


@pytest.mark.proves("665:C6")
@pytest.mark.parametrize("state", ["open", "landed", "abandoned"])
def test_a_name_another_lot_holds_is_taken_whatever_its_state(board, state):
    board.boards.lot("p", SetLot(name="1.9.1"))
    board.boards.lot("p", SetLot(name="Été"))
    if state != "open":
        board.boards.lot("p", SetLot(name="Été", state=state))
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", SetLot(name="1.9.1", rename="ete"))
    assert (e.value.kind.name, e.value.code) == ("REFUSED", "LOT_TAKEN")
    assert sorted(lot_names(board)) == ["1.9.1", "Été"]


@pytest.mark.proves("665:C6")
def test_the_case_or_the_accents_alone_are_corrected(board):
    board.boards.lot("p", SetLot(name="ete", goal="but"))
    (x,) = board.boards.lot("p", SetLot(name="ete", rename="Été")).lots
    assert (x.name, x.goal) == ("Été", "but")
    assert lines(board)[-1][1] == "ete → Été"


@pytest.mark.proves("665:C7")
@pytest.mark.parametrize(
    "req",
    [
        SetLot(name="1.9.1", rename=""),
        SetLot(name="1.9.1", rename="  "),
        SetLot(name="1.9.1", rename="x" * 41),
        SetLot(name="1.9.1", rename="a/b"),
        SetLot(name="1.9.1", rename="2.0.0", goal="x"),
        SetLot(name="1.9.1", rename="2.0.0", state="landed"),
    ],
)
def test_a_new_name_that_is_none_or_comes_with_something_else_is_invalid(board, req):
    board.boards.lot("p", SetLot(name="1.9.1"))
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", req)
    assert e.value.kind.name == "INVALID"
    assert lot_names(board) == ["1.9.1"]


@pytest.mark.proves("665:C7")
def test_the_same_name_writes_nothing_and_an_unknown_lot_is_never_created(board):
    board.boards.lot("p", SetLot(name="1.9.1"))
    before = board.journal.page("board:p").model_dump()
    board.boards.lot("p", SetLot(name="1.9.1", rename=" 1.9.1"))
    assert board.journal.page("board:p").model_dump() == before
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", SetLot(name="9.9.9", rename="9.9.10"))
    assert (e.value.kind.name, e.value.code) == ("NOT_FOUND", "LOT")
    assert lot_names(board) == ["1.9.1"]


@pytest.mark.proves("665:C1")
@pytest.mark.parametrize("state", ["landed", "abandoned"])
def test_a_lot_that_is_not_open_is_renamed_once_reopened(board, state):
    board.boards.lot("p", SetLot(name="1.9.1"))
    board.boards.lot("p", SetLot(name="1.9.1", state=state))
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", SetLot(name="1.9.1", rename="1.10.0"))
    assert (e.value.kind.name, e.value.code) == ("REFUSED", "LOT_NOT_OPEN")
    board.boards.lot("p", SetLot(name="1.9.1", state="open"))
    board.boards.lot("p", SetLot(name="1.9.1", rename="1.10.0"))
    assert lot_names(board) == ["1.10.0"]


@pytest.mark.proves("665:C9")
def test_a_session_renames_no_lot(board):
    board.boards.lot("p", SetLot(name="1.9.1"))
    with pytest.raises(DomainError) as e:
        board.boards.lot("p", SetLot(name="1.9.1", rename="1.10.0"), SESSION)
    assert (e.value.kind.name, e.value.code) == ("REFUSED", "DIRECTOR")
    assert lot_names(board) == ["1.9.1"]
