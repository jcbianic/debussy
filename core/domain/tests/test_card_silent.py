"""A card that works without a word (ADR 0046, D2 bis): its board's `[watch] silent` is a second threshold; a card `running` whose
journal got no line, of anyone, for that long is told to a task steward, once per silence. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard, Progress
from debussy.kernel.caller import Caller

BOARD = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"
{silent}

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
"""

HANDLER = Caller("session", "id-0001")


@pytest.fixture
def silent(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", BOARD.format(silent='silent = "10m"'))
    return w


def new(w, title="Une carte"):
    return str(w.cards.create(NewCard(title=title, board="veille")).id)


def tick(w, minutes):
    for _ in range(minutes * 60):
        w.clock()


def told(w):
    """What the task stewards of the board were told, in order."""
    out = []
    for a in w.assignments.list(owner="board:veille").assignments:
        if a.current is not None:
            out += [m.body for m in w.sessions.get(a.current.id).messages if "La carte " in m.body]
    return out


def test_a_card_that_works_without_a_line_for_longer_than_silent_is_told_to_a_task_steward(silent):
    c = new(silent)
    tick(silent, 11)
    assert silent.cards.get(c).activity.word == "running"
    silent.sweep()
    (said,) = told(silent)
    assert f"La carte {c} « Une carte » travaille sans un mot depuis " in said
    assert said.endswith(f"Relis-la : `debussy card show --id {c}`. Essai 1/2.") and "arrêtée" not in said


def test_a_card_silent_for_less_than_the_threshold_is_not_told(silent):
    new(silent)
    tick(silent, 5)
    silent.sweep()
    assert told(silent) == []


def test_a_silence_is_told_once(silent):
    new(silent)
    tick(silent, 11)
    silent.sweep()
    silent.sweep()
    tick(silent, 5)
    silent.sweep()
    assert len(told(silent)) == 1


def test_a_line_from_anyone_resets_the_silence_and_a_new_silence_is_told_again(silent):
    c = new(silent)
    tick(silent, 11)
    silent.sweep()
    silent.cards.write(c, Progress(text="Je travaille."), HANDLER)
    tick(silent, 5)
    silent.sweep()
    assert len(told(silent)) == 1
    tick(silent, 6)
    silent.sweep()
    assert len(told(silent)) == 2


@pytest.mark.proves("660:C3")
def test_at_the_last_try_a_new_silence_asks_the_director(silent):
    asks = 'handler = "card-handler"\n\n[[types.journal]]\nid = "question"\nby = "session"\n\n'
    asks += '[[types.journal]]\nid = "answer"\nby = "director"\nanswers = "question"\n'
    silent.define("veille", BOARD.format(silent='silent = "10m"').replace('handler = "card-handler"\n', asks))
    c = new(silent)
    for asked in (0, 0, 1):
        tick(silent, 11)
        silent.sweep()
        assert len([x for x in silent.journal.of(f"card:{c}") if x.kind == "question"]) == asked
        silent.cards.write(c, Progress(text="Je travaille."), HANDLER)
    assert len(told(silent)) == 2


def test_a_board_without_silent_has_no_silence(silent):
    silent.define("veille", BOARD.format(silent=""))
    new(silent)
    tick(silent, 600)
    silent.sweep()
    assert told(silent) == []


def test_a_delegation_at_work_makes_its_card_running_and_so_silent(silent):
    c = new(silent)
    silent.agent.finish(silent.sessions.get("card-1").runs[-1].id)
    silent.sessions.sweep()
    key = silent.assignments.owned_by([f"card:{c}"])[f"card:{c}"].assignments[0].key
    silent.assignments.tell(AssignmentTell(name="relecture", text="x", birth=Birth(role="reviewer", owner=key)))
    tick(silent, 11)
    assert silent.cards.get(c).activity.word == "running"
    silent.sweep()
    assert len(told(silent)) == 1 and "travaille sans un mot" in told(silent)[0]


def test_a_card_put_aside_by_the_director_is_not_told(silent):
    c = new(silent)
    silent.cards.set(c, Change.aside(reason="un temps"))
    tick(silent, 30)
    silent.sweep()
    assert silent.cards.get(c).activity.word == "paused" and told(silent) == []


def test_a_card_whose_handler_stopped_is_told_as_stalled_alone(silent):
    c = new(silent)
    silent.agent.finish(silent.sessions.get("card-1").runs[-1].id)
    silent.sessions.sweep()
    tick(silent, 30)
    silent.sweep()
    silent.sweep()
    (said,) = told(silent)
    assert f"La carte {c} « Une carte » est arrêtée depuis " in said and "sans un mot" not in said
