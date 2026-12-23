"""A board's column and the engine's line read what works for its cards through `Assignments.reach`: the reads of the ledger do not
grow with the delegations below the cards, at equal cards. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.agent import AssignmentTell, Birth
from debussy.board import SetCapacity
from debussy.card import NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR

BOARD = """
[board]
name = "Colonne"

[[types]]
id = "idea"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
"""


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.at = "2026-11-19T10:00:00Z"
    w.define("col", BOARD)
    return w


def queries(world, act) -> list[str]:
    sent: list[str] = []
    world.ledger.db.set_trace_callback(sent.append)
    try:
        act()
    finally:
        world.ledger.db.set_trace_callback(None)
    return [s for s in sent if s.lstrip().upper().startswith(("SELECT", "WITH"))]


def delegate(world, card: int, depth: int, n: int) -> None:
    """`n` delegations, each a level below the last, under the handler of `card`: `depth` levels, one session each."""
    owner = world.cards.get(str(card)).handler.owner
    for level in range(depth):
        told = world.assignments.tell(
            AssignmentTell(name=f"d{card}-{level}-{n}", text="x", birth=Birth(role="helper", owner=owner)), DIRECTOR
        )
        owner = f"assignment:{world.assignments.get(told.name).assignment.id}"


def line(world):
    return world.cards._pass.line("col", world.cards._cycle_for("col"))


def test_the_reads_of_the_board_and_of_the_line_do_not_depend_on_the_delegations_below_the_cards(world):
    cards = [world.cards.create(NewCard(title=f"Carte {n}", board="col")).id for n in range(3)]
    world.cards.reads.on_board("col")  # what is judged of its cards is kept: read once before both
    few = (len(queries(world, lambda: world.cards.reads.on_board("col"))), len(queries(world, lambda: line(world))))
    for card in cards:
        delegate(world, card, depth=3, n=0)
        delegate(world, card, depth=2, n=1)
    many = (len(queries(world, lambda: world.cards.reads.on_board("col"))), len(queries(world, lambda: line(world))))
    assert many == few
    assert world.assignments.reach([f"card:{cards[0]}"], 8)[f"card:{cards[0]}"].below()


ACTS = (lambda w, c: w.cards._reading.reach(c), lambda w, c: w.cards.tree(str(c)))


def test_the_reads_of_a_card_s_reach_and_tree_do_not_depend_on_the_depth_of_its_delegations(world):
    shallow = world.cards.create(NewCard(title="Peu profonde", board="col")).id
    deep = world.cards.create(NewCard(title="Profonde", board="col")).id
    delegate(world, shallow, depth=1, n=0)
    few = [len(queries(world, lambda a=act: a(world, shallow))) for act in ACTS]
    delegate(world, deep, depth=7, n=0)
    many = [len(queries(world, lambda a=act: a(world, deep))) for act in ACTS]
    assert many == few


def test_the_reads_of_the_board_s_stats_depend_on_neither_the_missions_nor_the_sessions(world):
    cards = [world.cards.create(NewCard(title=f"Carte {n}", board="col")).id for n in range(3)]
    few = len(queries(world, lambda: world.cards.reads.stats("col")))
    for card in cards:
        delegate(world, card, depth=5, n=0)
        delegate(world, card, depth=3, n=1)
    many = len(queries(world, lambda: world.cards.reads.stats("col")))
    assert many == few


# Counted on `next` before the reads were batched (the same fixtures, `queries`): the board 43 whole, 38 by search, 53 by agent; a card's page 46 when it
# waits, and one more since, the board's lots, that the rail offers. A reach is what one `Assignments.reach` costs, measured here.
BOARD_WHOLE, BOARD_BY_SEARCH, BOARD_BY_AGENT, PAGE_IN_LINE = 43, 38, 53, 47
PAGE_AT_WORK = 66  # counted since its reach is read once, for what works and for who intervened, and the trees of its sessions together
RE_READ = 3  # what the page reads of a card's own journal twice: the weighed lines, its deposits and where it says it is
LISTING = 1  # the board's line, listed once more under a filter


def one_reach(world, card: int) -> int:
    return len(queries(world, lambda: world.assignments.reach([f"card:{card}"], 8)))


@pytest.mark.parametrize("n", [1, 10])
def test_the_reads_of_the_board_whole_are_a_constant_no_higher_than_before_card_234(world, n):
    for i in range(n):
        world.cards.create(NewCard(title=f"Carte {i}", board="col"))
    assert len(queries(world, lambda: world.cards.reads.on_board("col"))) <= BOARD_WHOLE


def test_a_filtered_board_reads_the_whole_line_for_the_price_of_one_reach_even_with_a_split_drawn(world):
    world.boards.set_capacity("col", SetCapacity(value=1))
    for i in range(4):
        world.cards.create(NewCard(title=f"Carte {i}", board="col"))
    reach = one_reach(world, 1)  # the work of one card, read from the line: a constant, whatever the cards
    assert len(queries(world, lambda: world.cards.reads.on_board("col", query="Carte 3"))) <= BOARD_BY_SEARCH + reach + LISTING
    assert len(queries(world, lambda: world.cards.reads.on_board("col", agent="card-handler"))) <= BOARD_BY_AGENT + reach + LISTING
    plain = len(queries(world, lambda: world.cards.reads.on_board("col")))
    world.cards.split("1", Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))
    with_split = len(queries(world, lambda: world.cards.reads.on_board("col")))
    assert with_split - plain <= one_reach(world, 1)  # a split drawn reads nothing the line does not
    assert len(queries(world, lambda: world.cards.reads.on_board("col", query="Deux"))) <= with_split + reach + LISTING


def test_the_page_of_a_card_in_line_reads_one_reach_more_than_before_card_234(world):
    world.boards.set_capacity("col", SetCapacity(value=1))
    working = world.cards.create(NewCard(title="Au travail", board="col")).id
    waiting = world.cards.create(NewCard(title="En file", board="col")).id
    assert len(queries(world, lambda: world.cards.get(str(waiting)))) <= PAGE_IN_LINE + one_reach(world, working) + RE_READ


def test_the_page_of_a_card_at_work_reads_its_reach_once_and_one_line_more_for_each_delegation(world):
    card = world.cards.create(NewCard(title="Au travail", board="col")).id

    def page() -> int:
        return len(queries(world, lambda: world.cards.get(str(card))))

    assert page() <= PAGE_AT_WORK
    delegate(world, card, depth=1, n=0)
    one = page()
    for n in range(1, 4):
        delegate(world, card, depth=1, n=n)
    assert page() == one + 3  # whose agent it is; its session's tree comes with the others'


def asked_labels(world, monkeypatch) -> list[str]:
    """The owners whose sessions' labels `Assignments.labels` is asked from now on, in the order asked."""
    asked: list[str] = []
    labels = world.assignments.labels

    def spy(owners):
        asked.extend(owners)
        return labels(owners)

    monkeypatch.setattr(world.assignments, "labels", spy)
    return asked


def test_the_line_reads_who_works_without_the_labels_of_their_sessions(world, monkeypatch):
    world.boards.set_capacity("col", SetCapacity(value=1))
    working = world.cards.create(NewCard(title="Au travail", board="col")).id
    waiting = world.cards.create(NewCard(title="En file", board="col")).id
    world.cards.sweep()
    handler = world.assignments.reach([f"card:{working}"], 8)[f"card:{working}"].assignment().key
    asked = asked_labels(world, monkeypatch)
    world.cards.create(NewCard(title="En file aussi", board="col"))  # the ledger moved: the pass runs
    assert world.cards.sweep().started == [] and asked == []  # who works and who waits: no label is shown
    assert world.cards.get(str(waiting)).activity.word != "working"
    assert handler not in asked  # the rest of the line, read for the rank of a card in line, shows no label either
