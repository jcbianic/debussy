"""Card's pass at rest (ADR 0087, D7): its decisions read the ledger alone, refusals aside, so it runs again only once the ledger's
mark moved since its last run that nothing refused. At rest it reads the mark and nothing else, however many boards and cards; a
commit by anyone (this process, the CLI's) moves the mark and the next pass acts on it; a start, a summons to the handler or a wake
refused is tried again by the next pass though the refusal wrote nothing (the pause records its refusal, which moves the mark: its
own tests would stay green without the rule). Through the interface, on the World's ledger."""

import sqlite3

import pytest

from debussy.board import SetCapacity
from debussy.card import Change, NewCard
from debussy.kernel.errors import DomainError, refused

WORK = """
[board]
name = "{name}"

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"
"""


def boards(w, n):
    """`n` boards whose cards have a handler, each with two cards at work."""
    for i in range(n):
        w.define(f"b{i}", WORK.format(name=f"Board {i}"))
        for _ in range(2):
            w.cards.create(NewCard(title="Une carte", board=f"b{i}"))


def settled(w):
    """The pass run until it acts no more: the last run found nothing to do and wrote nothing."""
    for _ in range(3):
        w.cards.sweep()


@pytest.mark.parametrize("n", [1, 10])
def test_the_card_pass_at_rest_reads_the_ledger_s_mark_alone_for_one_board_as_for_ten(world, n):
    boards(world, n)
    settled(world)
    with world.ledger.metered() as took:
        assert world.cards.sweep().started == []
    assert took.statements <= 1  # the mark; before, every live card of every board was read again: 36 statements, 342 for ten


def test_the_card_pass_acts_on_the_next_pass_after_a_commit_by_another_connection(file_world):
    file_world.define("b", WORK.format(name="B"))
    file_world.boards.pace.set_capacity("b", SetCapacity(value=1))
    first, second = (file_world.cards.create(NewCard(title="Une carte", board="b")).id for _ in range(2))
    settled(file_world)
    assert file_world.cards.sweep().started == []  # the board is full: the second waits
    other = sqlite3.connect(file_world.ledger.path)  # the CLI's process, raising the capacity on its own connection
    with other:
        other.execute("UPDATE board_capacity SET capacity = 2 WHERE board = 'b'")
    other.close()
    assert file_world.cards.sweep().started == [second] and first != second


def refusing(monkeypatch, of, verb):
    """`of.verb` refused as the pause refuses (ADR 0087, D7), but writing nothing, as a file the ledger does not say would: only the
    unsettled run brings the act back, not a mark moved by the refusal."""

    def refuse(*args, **kwargs):
        raise refused("PAUSED", "Debussy est en pause.")

    monkeypatch.setattr(of, verb, refuse)


def test_a_start_refused_with_nothing_written_is_tried_again_by_the_next_pass(world, monkeypatch):
    world.define("b", WORK.format(name="B"))
    world.boards.pace.set_capacity("b", SetCapacity(value=1))
    first, second = (world.cards.create(NewCard(title="Une carte", board="b")).id for _ in range(2))
    settled(world)
    with monkeypatch.context() as m:
        refusing(m, world.assignments, "tell")
        world.boards.pace.set_capacity("b", SetCapacity(value=2))  # a place for the second
        mark = world.ledger.mark()
        assert world.cards.sweep().started == [] and world.ledger.mark() == mark  # refused, and nothing written
    assert world.cards.sweep().started == [second] and first != second  # the mark did not move: the refusal alone brings it back


LANDING = """
[board]
name = "Livraison"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "landing"
"""


def test_a_summons_to_the_handler_refused_with_nothing_written_is_told_by_the_next_pass(world, monkeypatch):
    world.define("land", LANDING)
    world.boards.pace.set_capacity("land", SetCapacity(value=1, state="landing"))
    a, b = (world.cards.create(NewCard(title="Une carte", board="land")).id for _ in range(2))
    world.cards.set(str(a), Change.to_state("landing"))
    settled(world)

    def ranks():
        return [m.body for m in world.sessions.get(f"card-{b}").messages if "n°" in m.body]

    with monkeypatch.context() as m:
        refusing(m, world.assignments, "tell")
        world.cards.set(str(b), Change.to_state("landing"))  # in line: its rank is owed to its handler
        mark = world.ledger.mark()
        world.cards.sweep()
        assert ranks() == [] and world.ledger.mark() == mark
    world.cards.sweep()
    assert len(ranks()) == 1 and "n° 1" in ranks()[0]


POST = '[board]\nname = "Livraison"\n[[types]]\nid = "carte"\n[[states]]\nid = "todo"\n'


def test_a_wake_refused_with_nothing_written_is_told_by_the_next_pass(world, monkeypatch):
    world.define("livraison", POST)
    settled(world)

    def said():
        try:
            return [m.body for m in world.sessions.get("steward-livraison").messages if "t'attend" in m.body]
        except DomainError:  # the steward is born with its first message
            return []

    with monkeypatch.context() as m:
        refusing(m, world.boards, "tell")
        n = world.cards.create(NewCard(title="Un état des lieux", board=world.post_of("livraison"))).id  # a request: wakes the post
        mark = world.ledger.mark()
        world.cards.sweep()
        assert said() == [] and world.ledger.mark() == mark
    world.cards.sweep()
    assert [f"La requête {n}" in s for s in said()] == [True]
