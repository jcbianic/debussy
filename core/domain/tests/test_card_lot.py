"""A card's lot (card 568, T2): the release target of its board it is carried by, one name, one line of the journal (`lot`) that says who and from
what. The Director's lot is his alone to change; its board's open lots only; its handler is told. Through the interface, on an in-memory ledger."""

import json

import pytest

from debussy.board import SetLot
from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind


def refusal(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def session_of(w, card):
    return Caller("session", w.cards.get(str(card)).handler.id)


def written(w, card):
    """What the card's `lot` lines hold, raw: a view of the journal does not carry a line's data."""
    sql = "SELECT text, data FROM journal WHERE owner_kind='card' AND owner_ref=? AND kind='lot' ORDER BY id"
    return [(text, json.loads(data)["from"]) for text, data in w.ledger.db.execute(sql, (str(card),))]


@pytest.fixture
def lots(world):
    """Two cards on the board `lots` (handlers: sessions `card-1`, `card-2`), one on another board; the lot `1.9.0` open, `1.8.0` landed."""
    world.board("build", "lots")
    world.board("build", "other")
    for title in ("Une", "Deux"):
        world.cards.create(NewCard(title=title, board="lots"))
    world.cards.create(NewCard(title="Trois", board="other"))
    world.boards.lot("lots", SetLot(name="1.9.0", goal="Met en avant les exercices"))
    world.boards.lot("lots", SetLot(name="1.8.0"))
    world.boards.lot("lots", SetLot(name="1.8.0", state="landed"))
    world.boards.lot("other", SetLot(name="2.0.0"))
    return world


@pytest.mark.proves("568:C7")
def test_a_card_takes_an_open_lot_of_its_board(lots):
    assert lots.cards.get("1").card.lot == ""
    lots.cards.set("1", Change.lotted("1.9.0"))
    read = lots.cards.get("1")
    assert read.card.lot == "1.9.0"
    assert (read.lot.name, read.lot.goal, read.lot.state) == ("1.9.0", "Met en avant les exercices", "open")
    assert read.lots == ["1.9.0"]
    assert {c.id: c.lot for c in lots.cards.list(board="lots").cards} == {1: "1.9.0", 2: ""}
    assert lots.boards.get("lots").board.lots[0].cards == 1


@pytest.mark.proves("647:C6", "647:C8")
def test_an_abandoned_lot_keeps_its_cards_takes_no_other_and_gives_them_back(lots):
    for title in ("Livrée", "Archivée"):
        lots.cards.create(NewCard(title=title, board="lots"))
    for id in ("1", "4", "5"):
        lots.cards.set(id, Change.lotted("1.9.0"))
    lots.cards.set("4", Change.to_state("done"), DIRECTOR)
    lots.cards.set("5", Change.archived(), DIRECTOR)

    def carried():
        return {id: lots.cards.get(id).card.lot for id in ("1", "4", "5")}

    was = carried()
    lots.boards.lot("lots", SetLot(name="1.9.0", state="abandoned"))
    assert carried() == was == {"1": "1.9.0", "4": "1.9.0", "5": "1.9.0"}
    assert refusal(lambda: lots.cards.set("2", Change.lotted("1.9.0"))) == (Kind.REFUSED, "LOT_NOT_OPEN")
    lots.boards.lot("lots", SetLot(name="1.9.0", state="open"))
    assert carried() == was


@pytest.mark.proves("636:C2", "636:C6")
def test_the_lots_a_card_is_offered_read_by_version_and_the_others_keep_their_goal_and_cards(lots):
    lots.cards.set("1", Change.lotted("1.9.0"))
    lots.boards.lot("lots", SetLot(name="1.8.5"))
    assert lots.cards.get("1").lots == ["1.8.5", "1.9.0"]
    (_, was, _) = lots.boards.get("lots").board.lots
    assert (was.name, was.goal, was.cards) == ("1.9.0", "Met en avant les exercices", 1)


@pytest.mark.proves("568:C8")
def test_an_unknown_lot_another_board_s_or_a_landed_one_is_refused(lots):
    assert refusal(lambda: lots.cards.set("1", Change.lotted("1.7.0"))) == (Kind.INVALID, "LOT")
    assert refusal(lambda: lots.cards.set("1", Change.lotted("2.0.0"))) == (Kind.INVALID, "LOT")
    assert refusal(lambda: lots.cards.set("1", Change.lotted("1.8.0"))) == (Kind.REFUSED, "LOT_NOT_OPEN")
    assert refusal(lambda: lots.cards.set("1", Change.lotted("x" * 41)))[1] == "TEXT"
    assert lots.cards.get("1").card.lot == ""


@pytest.mark.proves("568:C9")
def test_the_director_s_lot_wakes_the_handler_and_the_journal_keeps_both(lots):
    told = len(lots.sessions.get("card-1").messages)
    lots.cards.set("1", Change.lotted("1.9.0"), session_of(lots, 1))  # its own handler: not told of what it did
    assert len(lots.sessions.get("card-1").messages) == told
    lots.boards.lot("lots", SetLot(name="1.9.1"))
    lots.cards.set("1", Change.lotted("1.9.1"))
    assert len(lots.sessions.get("card-1").messages) == told + 1
    assert written(lots, 1) == [("1.9.0", ""), ("1.9.1", "1.9.0")]
    assert d.interventions(lots.cards.get("1").journal) == 0


@pytest.mark.proves("568:C10")
def test_a_session_cannot_change_the_director_s_lot(lots):
    lots.cards.set("1", Change.lotted("1.9.0"), session_of(lots, 1))
    lots.boards.lot("lots", SetLot(name="1.9.1"))
    lots.cards.set("1", Change.lotted("1.9.1"))
    assert refusal(lambda: lots.cards.set("1", Change.lotted("1.9.0"), session_of(lots, 1))) == (Kind.REFUSED, "DIRECTOR_LOT")
    assert lots.cards.get("1").card.lot == "1.9.1"
    assert refusal(lambda: lots.cards.set("1", Change.lotted("1.9.0"), session_of(lots, 2))) == (Kind.REFUSED, "NOT_YOURS")


@pytest.mark.proves("568:C11")
def test_an_empty_to_detaches_the_card(lots):
    lots.cards.set("1", Change.lotted("1.9.0"))
    lots.cards.set("1", Change.lotted(" "))
    assert lots.cards.get("1").card.lot == ""
    assert lots.cards.get("1").lot is None
    assert written(lots, 1)[-1] == ("", "1.9.0")


def test_a_card_off_any_board_or_archived_takes_no_lot(lots):
    lots.cards.create(NewCard(title="Libre"))
    assert refusal(lambda: lots.cards.set("4", Change.lotted("1.9.0"))) == (Kind.INVALID, "NO_BOARD")
    lots.cards.set("2", Change.archived())
    assert refusal(lambda: lots.cards.set("2", Change.lotted("1.9.0")))[1] == "ARCHIVED"


def test_a_lot_with_a_card_is_not_removed_even_by_an_archived_one(lots):
    lots.cards.set("1", Change.lotted("1.9.0"))
    lots.cards.set("1", Change.archived())
    assert refusal(lambda: lots.boards.unlot("lots", "1.9.0")) == (Kind.REFUSED, "CARRIED")
    lots.cards.set("1", Change.archived(on=False))
    lots.cards.set("1", Change.lotted(""))
    assert lots.boards.unlot("lots", "1.9.0").lots[0].name == "1.8.0"


def test_a_ledger_from_before_lots_is_migrated_with_no_lot_on_any_card(tmp_path):
    from debussy import card as card_brick
    from debussy.kernel.sqlite import Ledger
    from debussy.schema import MIGRATIONS

    path = tmp_path / "l.sqlite"
    old = Ledger(path, MIGRATIONS[: MIGRATIONS.index(card_brick.SCHEMA_V32)], migrate=True)
    old.db.execute(
        "INSERT INTO cards (title, created_at, updated_at, requester_kind, requester_ref) VALUES ('Une', 't', 't', 'director', '')"
    )
    del old
    migrated = Ledger(path, MIGRATIONS, migrate=True)
    assert [r["lot"] for r in migrated.db.execute("SELECT lot FROM cards")] == [""]


def test_a_card_cannot_take_a_lot_while_it_is_being_counted_for_removal(lots, monkeypatch):
    """`unlot` counts the cards outside Board's lock: the lot is closed to new cards for the count, then removed, or opened again."""
    reads = lots.cards.reads
    count = reads.lotted
    seen: list[tuple[Kind, str]] = []

    def counting(board):
        if not seen:  # the first count only: the one that decides
            seen.append(refusal(lambda: lots.cards.set("1", Change.lotted("1.9.0"))))  # a card reaches for the lot in the window
        return count(board)

    monkeypatch.setattr(reads, "lotted", counting)
    assert lots.boards.unlot("lots", "1.9.0").lots[0].name == "1.8.0"
    assert seen == [(Kind.REFUSED, "LOT_NOT_OPEN")]
    assert lots.cards.get("1").card.lot == ""
    lots.boards.lot("lots", SetLot(name="2.1.0"))
    lots.cards.set("2", Change.lotted("2.1.0"))
    assert refusal(lambda: lots.boards.unlot("lots", "2.1.0")) == (Kind.REFUSED, "CARRIED")
    assert [(x.name, x.state) for x in lots.boards.lots("lots")] == [
        ("2.1.0", "open"),
        ("1.8.0", "landed"),
    ]


def test_a_session_cannot_remove_a_landed_lot_to_declare_it_open_again(lots):
    """Landed is the Director's (`DIRECTOR`): removing a landed lot, then declaring the name open, would be a way to reopen it."""
    session = Caller("session", "card-1")
    assert refusal(lambda: lots.boards.unlot("lots", "1.8.0", session)) == (Kind.REFUSED, "DIRECTOR")
    assert [x.name for x in lots.boards.lots("lots")] == ["1.9.0", "1.8.0"]
    assert [x.name for x in lots.boards.unlot("lots", "1.9.0", session).lots] == ["1.8.0"]


def test_a_goal_changed_while_a_lot_is_counted_for_removal_is_not_lost(lots, monkeypatch):
    """The lot a card carries is opened again after the count with the goal it holds then, not the one `unlot` read first."""
    lots.cards.set("1", Change.lotted("1.9.0"))
    reads = lots.cards.reads
    count = reads.lotted

    done: list[bool] = []

    def counting(board):
        if not done:
            done.append(True)
            lots.boards.lot("lots", SetLot(name="1.9.0", goal="Le nouvel objectif"))
        return count(board)

    monkeypatch.setattr(reads, "lotted", counting)
    assert refusal(lambda: lots.boards.unlot("lots", "1.9.0")) == (Kind.REFUSED, "CARRIED")
    (x,) = (x for x in lots.boards.lots("lots") if x.name == "1.9.0")
    assert (x.state, x.goal) == ("open", "Le nouvel objectif")


@pytest.fixture
def carried(lots):
    """Cards 1 and 2 on `lots`; the card 1 carries `1.9.0`."""
    lots.cards.set("1", Change.lotted("1.9.0"))
    return lots


def placed(on_board):
    return sorted(c.card.id for col in on_board.columns for s in col.states for c in s.cards)


@pytest.mark.proves("584:C4")
def test_a_board_read_by_lot_places_only_its_cards_and_counts_them(carried):
    whole = carried.cards.reads.on_board("lots")
    got = carried.cards.reads.on_board("lots", lot="1.9.0")
    assert placed(whole) == [1, 2]
    assert placed(got) == [1]
    assert got.total == 1


@pytest.mark.proves("584:C4")
def test_a_lot_read_meets_the_query_and_a_lot_without_a_card_places_none(carried):
    assert placed(carried.cards.reads.on_board("lots", query="Une", lot="1.9.0")) == [1]
    assert placed(carried.cards.reads.on_board("lots", query="Deux", lot="1.9.0")) == []
    assert placed(carried.cards.reads.on_board("lots", lot="1.8.0")) == []


@pytest.mark.proves("584:C4")
def test_a_list_by_lot_gives_the_same_reduction_and_asks_for_a_board(carried):
    assert [c.id for c in carried.cards.list(board="lots", lot="1.9.0").cards] == [1]
    assert refusal(lambda: carried.cards.list(lot="1.9.0")) == (Kind.INVALID, "BOARD")


ENDS = """
[board]
name = "Fins"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "build"
label = "En cours"

[[states]]
id = "done"
label = "Livrée"
end = "success"
"""


@pytest.fixture
def ended(world):
    """Board `ends`: more finished cards than a page draws (1.9.0: 7, none: 5, 1.8.0 landed: 1), one archived, one in progress."""
    from debussy.card import Cards

    world.define("ends", ENDS)
    world.boards.lot("ends", SetLot(name="1.9.0"))
    world.boards.lot("ends", SetLot(name="1.8.0"))
    n = Cards.ENDED_SHOWN
    assert n < 12
    for lot, count in (("1.9.0", 7), ("", 5), ("1.8.0", 1)):
        for i in range(count):
            c = world.cards.create(NewCard(title=f"{lot or 'none'} {i}", board="ends")).id
            if lot:
                world.cards.set(str(c), Change.lotted(lot))
            world.cards.set(str(c), Change.to_state("done"))
    gone = world.cards.create(NewCard(title="archived", board="ends")).id
    world.cards.set(str(gone), Change.lotted("1.9.0"))
    world.cards.set(str(gone), Change.to_state("done"))
    world.cards.set(str(gone), Change.archived())
    world.cards.create(NewCard(title="in progress", board="ends"))
    return world


def at_states(on_board):
    return {s.state: s for col in on_board.columns for s in col.states}


@pytest.mark.proves("597:C3")
def test_an_end_state_counts_its_cards_by_lot_under_the_same_filters_as_its_total(ended):
    done = at_states(ended.cards.reads.on_board("ends"))["done"]
    assert done.lots == {"1.9.0": 7, "": 5, "1.8.0": 1}  # beyond the cut, the archived one not counted
    assert sum(done.lots.values()) == done.total == 13
    one = at_states(ended.cards.reads.on_board("ends", lot="1.9.0"))["done"]
    assert one.lots == {"1.9.0": 7} and one.total == 7
    found = at_states(ended.cards.reads.on_board("ends", query="none"))["done"]
    assert found.lots == {"": 5} and found.total == 5


@pytest.mark.proves("657:C2")
def test_the_cards_not_at_an_end_are_counted_by_lot(ended):
    late = str(ended.cards.create(NewCard(title="late", board="ends")).id)
    ended.cards.set(late, Change.lotted("1.8.0"))
    ended.boards.lot("ends", SetLot(name="1.8.0", state="landed"))
    read = ended.cards.reads.on_board("ends")
    assert read.open_by_lot == {"1.8.0": 1, "": 1}  # 1.9.0 is all at an end, so left out
    assert sum(read.open_by_lot.values()) == read.open


@pytest.mark.proves("657:C5")
def test_the_count_by_lot_follows_no_filter(ended):
    for narrowed in ({"agent": "nobody"}, {"query": "none"}, {"lot": "1.9.0"}):
        assert ended.cards.reads.on_board("ends", **narrowed).open_by_lot == {"": 1}, narrowed


def test_an_archived_card_in_progress_is_not_counted_in_its_lot(ended):
    gone = str(ended.cards.create(NewCard(title="dropped", board="ends")).id)
    ended.cards.set(gone, Change.lotted("1.9.0"))
    ended.cards.set(gone, Change.archived())
    assert ended.cards.reads.on_board("ends").open_by_lot == {"": 1}


@pytest.mark.proves("597:C3")
def test_a_state_that_is_not_an_end_has_no_count_by_lot(ended):
    assert at_states(ended.cards.reads.on_board("ends"))["build"].lots == {}


@pytest.mark.proves("665:C3", "665:C4")
def test_a_renamed_lot_takes_its_open_and_archived_cards_and_writes_nothing_on_them(lots):
    for id in ("1", "2"):
        lots.cards.set(id, Change.lotted("1.9.0"))
    lots.cards.set("2", Change.archived(), DIRECTOR)

    def seen():
        return [(lots.cards.get(id).card.updated_at, written(lots, id)) for id in ("1", "2")]

    before = seen()
    lots.boards.lot("lots", SetLot(name="1.9.0", rename="1.10.0"))
    assert seen() == before
    assert {c.id for c in lots.cards.list(board="lots", lot="1.10.0", archived=None).cards} == {1, 2}
    assert {c.id for c in lots.cards.list(board="lots", lot="1.10.0").cards} == {1}
    assert [x.name for x in lots.boards.lots("lots")] == ["1.10.0", "1.8.0"]


@pytest.mark.proves("665:C5")
def test_after_a_rename_a_session_still_changes_the_lot_the_director_never_chose(lots):
    lots.cards.set("1", Change.lotted("1.9.0"), session_of(lots, 1))
    lots.boards.lot("lots", SetLot(name="1.9.0", rename="1.10.0"))
    lots.cards.set("1", Change.lotted(""), session_of(lots, 1))
    assert lots.cards.get("1").card.lot == ""


def test_a_rename_that_fails_half_way_leaves_the_lot_and_its_cards(lots, monkeypatch):
    lots.cards.set("1", Change.lotted("1.9.0"))

    def fail(*_):
        raise RuntimeError("no")

    monkeypatch.setattr(lots.assignments, "rethread", fail)
    with pytest.raises(RuntimeError):
        lots.boards.lot("lots", SetLot(name="1.9.0", rename="1.10.0"))
    assert lots.cards.get("1").card.lot == "1.9.0"
    assert [x.name for x in lots.boards.lots("lots")] == ["1.9.0", "1.8.0"]
