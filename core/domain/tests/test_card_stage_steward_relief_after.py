"""A stage steward relieved after N cards (`steward_relieve_after`, ADR 0042 D5 amended): its session is counted in the cards that entered
its state since its birth; at the N-th, at rest, the pass relieves it as it does at its context threshold. Through the interface."""

import pytest

from debussy.agent import AssignmentTell
from debussy.board import grammar
from debussy.card import Change, NewCard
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
    w.cards.set(str(c), Change.to_state("landing"))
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
    assert grammar.parse(board()).cards.states[1].steward_relieve_after == 0


@pytest.mark.parametrize("value", ["0", "-1", '"5"', "true", "2.5"])
def test_a_steward_relieve_after_that_is_not_a_whole_number_from_one_does_not_read(world, value):
    with pytest.raises(DomainError) as e:
        world.boards.check(board(f"steward_relieve_after = {value}\n"))
    assert "states[1].steward_relieve_after" in e.value.why


def test_a_steward_relieve_after_without_a_steward_does_not_read(world):
    with pytest.raises(DomainError) as e:
        world.boards.check(BOARD.format(extra="").replace('steward = "promoter"', "steward_relieve_after = 3"))
    assert "states[1].steward_relieve_after" in e.value.why and 'steward = "<agent>"' in e.value.why


def tick(w):
    """Time moves on: what enters later is counted against whoever was born before."""
    w.at = f"2026-11-{w.day:02d}T10:00:00Z"
    w.day += 1


@pytest.fixture
def two(world):
    world.day = 1
    return landing(world, 2)


def serve(w, said="Fait."):
    """One more card enters the state, and its steward works it to the end."""
    tick(w)
    land(w)
    finish(w, said)


def test_a_steward_is_relieved_at_the_nth_card_that_entered_its_state(two):
    serve(two)
    two.debussy.sweep()
    assert lives(two) == [False]
    serve(two, "La carte deux est posée.")
    two.debussy.sweep()
    assert lives(two) == [False, True]
    assert "La carte deux est posée." in two.agent.launches[-1][0].prompt
    lines = [x.text for x in two.journal.page("board:tempo").lines if x.kind == "handover"]
    assert lines == ["stage-tempo-landing, fin de son dernier run : La carte deux est posée."]


def test_the_relief_starts_again_from_zero(two):
    serve(two)
    serve(two)
    tick(two)  # the pass comes after the cards entered
    two.debussy.sweep()
    assert lives(two) == [False, True]
    finish(two)
    tick(two)
    land(two)
    finish(two)
    two.debussy.sweep()
    assert lives(two) == [False, True]
    serve(two)
    two.debussy.sweep()
    assert lives(two) == [False, True, True]


def test_a_steward_working_is_not_relieved_before_it_rests(two):
    serve(two)
    tick(two)
    land(two)
    two.debussy.sweep()
    assert lives(two) == [False]


def test_a_state_without_relieve_after_keeps_its_steward_whatever_the_cards(world):
    world.day = 1
    landing(world, 0)
    for _ in range(4):
        serve(world)
    world.debussy.sweep()
    assert lives(world) == [False]


@pytest.mark.proves("661:C8")
def test_a_card_that_enters_under_the_pass_s_feet_does_not_get_a_steward_at_work_relieved(two, monkeypatch):
    serve(two)
    owners = [f"board:{b.id}" for b in two.boards.list().boards]
    stale = two.assignments.owned_by(owners, archived=False)  # read by the pass while the steward rests
    tick(two)
    land(two)  # the second card: the count is reached, and its steward starts again

    with monkeypatch.context() as m:
        m.setattr(two.assignments, "owned_by", lambda *a, **k: stale)
        assert two.boards.sync().relieved == []
    assert lives(two) == [False]
    assert not [x for x in two.journal.page("board:tempo").lines if x.kind == "handover"]

    finish(two)
    assert two.boards.sync().relieved == ["stage-tempo-landing"]


@pytest.mark.proves("661:C6")
@pytest.mark.parametrize(("n", "counted"), [(1, "1 carte entrée"), (2, "2 cartes entrées")])
def test_a_relief_at_the_count_says_the_cards_that_entered_and_never_a_full_context(world, n, counted):
    world.day = 1
    w = landing(world, n)
    for _ in range(n - 1):
        serve(w)
    tick(w)
    land(w)
    (a,) = [x for x in w.assignments.list(owner="board:tempo").assignments if x.role == "promoter"]
    run = w.sessions.get(a.current.id).runs[-1].id
    w.agent.usage(run, used=160_000, window=200_000)  # its threshold is reached too
    w.agent.finish(run, result="La 12 reste en conflit.")
    w.sessions.sweep()
    w.assignments.tell(AssignmentTell(name="stage-tempo-landing", text="Et la 12 ?"))  # held for the relief of its full session
    w.debussy.sweep()

    assert lives(w) == [False, True]
    prompt = w.agent.launches[-1][0].prompt
    assert (
        f"Tu prends la relève de stage-tempo-landing, relevé après {counted} dans `landing`. "
        "Il n'a pas écrit de passation. Fin de son dernier run :\n\nLa 12 reste en conflit."
    ) in prompt
    assert "contexte" not in prompt and "seuil" not in prompt
    why = w.sessions.get(a.current.id).session.archived_reason
    assert why == f"relevée après {n} carte{'s' if n > 1 else ''} : stage-tempo-landing passe la main à sa relève"
