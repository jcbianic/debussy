"""A board's column and the engine's line read what works for its cards through `Assignments.reach`: the reads of the ledger do not
grow with the delegations below the cards, at equal cards. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.agent import AssignmentTell, Birth
from debussy.card import NewCard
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
    few = (len(queries(world, lambda: world.cards.on_board("col"))), len(queries(world, lambda: line(world))))
    for card in cards:
        delegate(world, card, depth=3, n=0)
        delegate(world, card, depth=2, n=1)
    many = (len(queries(world, lambda: world.cards.on_board("col"))), len(queries(world, lambda: line(world))))
    assert many == few
    assert world.assignments.reach([f"card:{cards[0]}"], 8)[f"card:{cards[0]}"].below()  # the delegations are there to be read


ACTS = (lambda w, c: w.cards._reach(c), lambda w, c: w.cards.tree(str(c)))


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
    few = len(queries(world, lambda: world.cards.stats("col")))
    for card in cards:
        delegate(world, card, depth=5, n=0)
        delegate(world, card, depth=3, n=1)
    many = len(queries(world, lambda: world.cards.stats("col")))
    assert many == few
