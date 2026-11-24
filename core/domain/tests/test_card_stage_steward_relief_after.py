"""A stage steward relieved after N cards (`steward_relieve_after`, ADR 0042 D5 amended): its session is counted in the cards that entered
its state since its birth; at the N-th, at rest, the pass relieves it as it does at its context threshold. Through the interface."""

import pytest

from debussy.board import grammar
from debussy.card import NewCard
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Tempo"

[[types]]
id = "work"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "promoter"
{extra}
[[states]]
id = "prod"
end = "success"
"""


def board(extra=""):
    return BOARD.format(extra=extra)


def landing(world, n):
    world.define("tempo", board(f"steward_relieve_after = {n}\n" if n else ""))
    return world


def land(w):
    """A new card entered in the state, the pass run."""
    c = w.cards.create(NewCard(title="Une carte", board="tempo")).id
    w.cards.set_state(str(c), "landing")
    return c


def finish(w, said="Fait."):
    """The steward's run over, its session at rest."""
    (a,) = [x for x in w.assignments.list(owner="board:tempo").assignments if x.role == "promoter"]
    run = w.sessions.get(a.current.id).runs[-1].id
    w.agent.finish(run, result=said)
    w.sessions.sweep()


def lives(w):
    found = w.assignments.list(owner="board:tempo", archived=None).assignments
    return [x.archived for x in found if x.role == "promoter"]


def test_a_steward_relieve_after_reads_as_a_whole_number_from_one():
    assert grammar.parse(board("steward_relieve_after = 5\n")).cards.states[1].steward_relieve_after == 5
    assert grammar.parse(board()).cards.states[1].steward_relieve_after == 0  # absent: no relief by the count


@pytest.mark.parametrize("value", ["0", "-1", '"5"', "true", "2.5"])
def test_a_steward_relieve_after_that_is_not_a_whole_number_from_one_does_not_read(world, value):
    with pytest.raises(DomainError) as e:
        world.boards.check(board(f"steward_relieve_after = {value}\n"))
    assert "states[1].steward_relieve_after" in e.value.why


def test_a_steward_relieve_after_without_a_steward_does_not_read(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(BOARD.format(extra="").replace('steward = "promoter"', "steward_relieve_after = 3"))
    assert "states[1].steward_relieve_after" in e.value.why and 'steward = "<agent>"' in e.value.why
