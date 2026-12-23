"""Board's pass at rest (ADR 0087, D7, amended for card 653): it reads the ledger and the clock, so it runs again only once the
ledger's mark moved, after a refusal, or once 30 s passed since its last run. At rest it reads the mark and nothing else, however
many boards; what only the time says (a routine due, a stalled card) comes at the latest 30 s after it; a message refused with
nothing written is told by the next pass. Through the interface, on the World's ledger and a clock the test sets (`world.at`)."""

import pytest

from debussy.card import Change, NewCard
from debussy.kernel.errors import refused

BOARD = """
[board]
name = "{name}"

[[types]]
id = "work"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"

[[states]]
id = "todo"
steward = "promoter"

[[states]]
id = "done"
end = "success"

[targets]
cost = {{ work = 2.0 }}

[[routines]]
id = "ronde"
every = "1h"
title = "Ronde"
brief = "Fais le tour."
"""

ROUTINE = """
[board]
name = "Hygiène"

[[types]]
id = "work"

[[states]]
id = "todo"

[[states]]
id = "done"
end = "success"

[[routines]]
id = "ronde"
every = "1m"
title = "Ronde"
brief = "Fais le tour."
"""

WATCHED = """
[board]
name = "Veille"

[[types]]
id = "work"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

STAGED = """
[board]
name = "Tempo"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "staging"
steward = "promoter"
"""


def at(minute, second=0):
    return f"2026-11-10T10:{minute:02d}:{second:02d}Z"


def settled(w):
    """The pass run until it acts no more: the last run found nothing to do and wrote nothing."""
    for _ in range(3):
        w.boards.sweep()


def refusing(monkeypatch, of, verb):
    """`of.verb` refused as the pause refuses, but writing nothing: only the unsettled run brings the act back, not a moved mark."""

    def refuse(*args, **kwargs):
        raise refused("PAUSED", "Debussy est en pause.")

    monkeypatch.setattr(of, verb, refuse)


def stalled_card(w, board):
    """A card of `board` born at `at(0)`, whose handler rests."""
    w.at = at(0)
    n = w.cards.create(NewCard(title="Une carte", board=board)).id
    w.agent.finish(w.sessions.get(f"card-{n}").runs[-1].id)
    w.sessions.sweep()
    return n


def told(w, board, needle):
    """The messages holding `needle` that the assignments of `board` were told."""
    owned = w.assignments.owned_by([f"board:{board}"]).get(f"board:{board}")
    found = []
    for a in owned.assignments if owned else []:
        if a.current is not None:
            found += [m.body for m in w.sessions.get(a.current.id).messages if needle in m.body]
    return found


@pytest.mark.parametrize("n", [1, 10])
@pytest.mark.proves("653:C1")
def test_the_board_pass_at_rest_reads_the_ledger_s_mark_alone_for_one_board_as_for_ten(world, n):
    world.at = at(0)
    for i in range(n):
        world.define(f"b{i}", BOARD.format(name=f"Board {i}"))
    settled(world)
    with world.ledger.metered() as took:
        assert world.boards.sweep().opened == []
    assert took.statements <= 1


@pytest.mark.proves("653:C2")
def test_a_routine_due_with_nothing_written_opens_30_s_after_the_last_run(world):
    world.at = at(0)
    world.define("hyg", ROUTINE)
    (first,) = world.boards.sweep().opened
    world.cards.set(str(first), Change.to_state("done"))
    world.at = at(0, 50)  # 10 s before the routine is due
    settled(world)
    mark = world.ledger.mark()
    world.at = at(1)  # due, but the pass ran 10 s ago and nothing was written
    assert world.boards.sweep().opened == []
    world.at = at(1, 19)
    assert world.boards.sweep().opened == [] and world.ledger.mark() == mark
    world.at = at(1, 20)
    assert len(world.boards.sweep().opened) == 1


@pytest.mark.proves("653:C2")
def test_a_card_stalled_with_nothing_written_is_told_30_s_after_the_last_run(world):
    world.define("veille", WATCHED)
    n = stalled_card(world, "veille")
    world.at = at(0, 50)
    settled(world)
    mark = world.ledger.mark()
    world.at = at(1, 19)
    world.boards.sweep()
    assert told(world, "veille", f"La carte {n} ") == [] and world.ledger.mark() == mark
    world.at = at(1, 20)
    world.boards.sweep()
    assert len(told(world, "veille", f"La carte {n} ")) == 1


@pytest.mark.proves("653:C5")
def test_a_stage_steward_refused_with_nothing_written_is_told_by_the_next_pass(world, monkeypatch):
    world.at = at(0)
    world.define("tempo", STAGED)
    n = world.cards.create(NewCard(title="Une carte", board="tempo")).id
    settled(world)
    with monkeypatch.context() as m:
        refusing(m, world.assignments, "tell")
        world.cards.set(str(n), Change.to_state("staging"))
        mark = world.ledger.mark()
        world.boards.sweep()
        assert told(world, "tempo", f"carte {n}") == [] and world.ledger.mark() == mark
    world.boards.sweep()
    assert len(told(world, "tempo", f"carte {n}")) == 1


@pytest.mark.proves("653:C5")
def test_a_task_steward_refused_with_nothing_written_is_told_by_the_next_pass(world, monkeypatch):
    world.define("veille", WATCHED)
    n = stalled_card(world, "veille")
    with monkeypatch.context() as m:
        refusing(m, world.assignments, "tell")
        world.at = at(2)
        mark = world.ledger.mark()
        world.boards.sweep()
        assert told(world, "veille", f"La carte {n} ") == [] and world.ledger.mark() == mark
    world.boards.sweep()
    assert len(told(world, "veille", f"La carte {n} ")) == 1


@pytest.mark.proves("653:C5")
def test_the_board_steward_refused_with_nothing_written_is_told_by_the_next_pass(world, monkeypatch):
    world.at = at(0)
    world.board("build", "cibles", extra="\n[targets]\ncost = { work = 2.0 }\n")
    n = world.cards.create(NewCard(title="Une carte", board="cibles", type="work")).id
    world.agent.finish(world.sessions.get(f"card-{n}").runs[0].id, cost=3.0)
    world.sessions.sweep()
    with monkeypatch.context() as m:
        refusing(m, world.boards, "tell")
        mark = world.ledger.mark()
        world.boards.sweep()
        assert told(world, "cibles", "est hors cible") == [] and world.ledger.mark() == mark
    world.boards.sweep()
    assert len(told(world, "cibles", "est hors cible")) == 1


@pytest.mark.proves("653:C2")
def test_a_routine_whose_card_is_refused_with_nothing_written_opens_at_the_next_pass(world, monkeypatch):
    world.at = at(0)
    world.define("hyg", ROUTINE)
    with monkeypatch.context() as m:
        refusing(m, world.cards, "create")
        mark = world.ledger.mark()
        assert world.boards.sweep().opened == [] and world.ledger.mark() == mark
    assert len(world.boards.sweep().opened) == 1
