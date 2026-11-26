"""The outcome of a steward's notice (card 80, T3): the `watch` line carries its keeper, its try and the stop it says; `Cards.stewards`
lists, for each steward, the cards it handled, bounded, with how each ended: a task steward's notice is lifted (the stop it said is no
more the card's), raised (the Director was asked) or ongoing; a stage steward's, left (to which state) or still there. Through the
interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.card import NewCard
from debussy.card import journal as j
from debussy.kernel.caller import Caller

BOARD = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[[types.journal]]
id = "question"
by = "session"

[[types.journal]]
id = "answer"
by = "director"
answers = "question"

[watch]
steward = "gardien"
stalled = "1m"
pool = 5

[activity]
late = 60

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
steward_after = "1m"

[[states]]
id = "done"
end = "success"
"""
HANDLER = Caller("session", "id-0001")
T0 = "2026-11-19T10:00:00Z"


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", BOARD)
    return w


def tick(w, minutes):
    for _ in range(minutes * 60):
        w.clock()


def stall(w, n=1):
    cards = [str(w.cards.create(NewCard(title=f"Carte {i}", board="veille")).id) for i in range(n)]
    for c in cards:
        w.agent.finish(w.sessions.get(w.cards.get(c).handler.name).runs[-1].id)
    w.sessions.sweep()
    tick(w, 1)
    return cards


def post(w, key):
    return next(m for m in w.cards.stewards("veille").stewards if m.id == key)


def watch_lines(w, c):
    return [x for x in w.journal.lines(owners=[f"card:{c}"], limit=50)[0] if x.kind == "watch"]


def test_a_watch_line_carries_its_keeper_its_try_and_the_stop_it_says(world):
    (c,) = stall(world)
    since = world.cards.get(c).activity.since
    world.cards.sweep()
    (line,) = watch_lines(world, c)
    assert {k: v for k, v in line.data.items() if k != "assignment"} == {"keeper": "task-veille-1", "try": "1", "since": since}
    assert line.data["assignment"].startswith("assignment:")


def test_a_stop_told_and_still_the_cards_is_ongoing(world):
    (c,) = stall(world)
    world.cards.sweep()
    (h,) = post(world, "watch").handled
    since = world.cards.get(c).activity.since
    assert (h.card, h.title, h.keeper, h.n, h.since, h.outcome) == (int(c), "Carte 0", "task-veille-1", 1, since, "ongoing")
    assert h.at == watch_lines(world, c)[0].at


def test_a_stop_that_is_no_more_the_cards_is_lifted(world):
    (c,) = stall(world)
    world.cards.sweep()
    world.cards.progress(c, "Je reprends.", HANDLER)
    (h,) = post(world, "watch").handled
    assert h.outcome == "lifted"


def test_a_card_that_ended_has_its_notice_lifted(world):
    (c,) = stall(world)
    world.cards.sweep()
    world.cards.set_state(c, "done")
    assert [h.outcome for h in post(world, "watch").handled] == ["lifted"]


def test_a_director_asked_makes_the_notice_raised(world):
    (c,) = stall(world)
    world.cards.sweep()
    world.cards.relaunch(c)
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    tick(world, 1)
    world.cards.sweep()  # the last try: the core asks the Director
    (h,) = post(world, "watch").handled
    assert (h.n, h.outcome) == (2, "raised")


def test_an_old_line_without_data_shows_without_a_keeper(world):
    c = world.cards.create(NewCard(title="Ancienne", board="veille")).id
    with world.cards._store.transaction():  # a line written before it carried its data
        world.journal.write(j.written(c, T0, Caller("engine", "sweep"), "watch", "signalée à task-veille-1, essai 1/2", 0, "build"))
    (h,) = post(world, "watch").handled
    assert (h.card, h.keeper, h.n, h.since) == (c, "", 0, "")
    assert h.outcome in ("lifted", "ongoing")


def test_the_handled_are_the_latest_first_and_bounded(world):
    stall(world, 25)
    world.cards.sweep()
    handled = post(world, "watch").handled
    assert len(handled) == 20
    assert [h.at for h in handled] == sorted((h.at for h in handled), reverse=True)


def test_a_stage_steward_that_the_card_left_says_where_it_went_and_one_that_stays_is_still_there(world):
    a, b = (str(world.cards.create(NewCard(title=t, board="veille")).id) for t in ("A", "B"))
    for c in (a, b):
        world.cards.set_state(c, "landing")
    tick(world, 2)
    world.cards.sweep()
    assert [h.outcome for h in post(world, "stage:landing").handled] == ["still", "still"]
    world.cards.set_state(a, "done")
    by_card = {h.card: h for h in post(world, "stage:landing").handled}
    assert (by_card[int(a)].outcome, by_card[int(a)].to) == ("left", "done")
    assert (by_card[int(b)].outcome, by_card[int(b)].to) == ("still", "")
    assert by_card[int(b)].title == "B"
