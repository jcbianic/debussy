"""A steward relieved by the Director (card 80, T4): its post passes the hand to a new one, told the data of what it keeps (the cards,
their state, since when, the try) and where to read them, never what to do; refused when it is at work, when its post is switched off,
and to anyone but the Director. Through the interface, on an in-memory ledger."""

import pytest

from conftest import World
from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Veille"

[[types]]
id = "idea"
handler = "card-handler"

[watch]
steward = "gardien"
stalled = "1m"
pool = 5
tries = 3

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def world(tmp_path):
    w = World(cap=40, folder=tmp_path / "boards")
    w.define("veille", BOARD)
    return w


def stall(w):
    """A new card whose handler rests, a minute ago: stalled."""
    c = str(w.cards.create(NewCard(title="Une carte", board="veille")).id)
    w.agent.finish(w.sessions.get(w.cards.get(c).handler.name).runs[-1].id)
    w.sessions.sweep()
    for _ in range(60):
        w.clock()
    return c


def rest(w, name):
    """The run of the steward `name` ends: it is at rest."""
    a = w.assignments.get(name).assignment
    w.agent.finish(w.sessions.get(a.current.id).runs[-1].id)
    w.sessions.sweep()


def kept(w):
    """The task steward at rest with a card stalled."""
    c = stall(w)
    w.sweep()
    rest(w, "task-veille-1")
    return c


def named(w, name):
    return [a for a in w.assignments.list(owner="board:veille", archived=None).assignments if a.name == name]


def refused_with(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_the_director_relieves_a_task_steward_and_its_relief_is_told_the_data_of_what_it_keeps(world):
    c = kept(world)
    world.boards.stewards.relieve("veille", "watch", "elle tourne en rond", "", DIRECTOR)
    both = named(world, "task-veille-1")
    assert [a.archived for a in both] == [False, True]
    prompt = world.agent.launches[-1][0].prompt
    assert f"La carte {c} « Une carte »" in prompt and "essai 1/3" in prompt and f"debussy card show --id {c}" in prompt


@pytest.mark.proves("661:C7")
def test_the_director_s_reason_is_in_the_first_message_of_the_relief_born_at_once(world):
    kept(world)
    former = world.assignments.get("task-veille-1").assignment.current.id
    born = len(world.agent.launches)
    world.boards.stewards.relieve("veille", "watch", "elle tourne en rond", "", DIRECTOR)
    assert len(world.agent.launches) == born + 1
    prompt = world.agent.launches[-1][0].prompt
    assert (
        "Tu prends la relève de task-veille-1, relevé par le Directeur. Son motif : « elle tourne en rond ». Fin de son dernier run :"
    ) in prompt
    assert world.sessions.get(former).session.archived_reason == "elle tourne en rond"


def test_a_relief_says_when_the_card_stands_still_and_in_which_state(world):
    c = kept(world)
    since = world.cards.get(c).activity.since
    world.boards.stewards.relieve("veille", "watch", "x", "", DIRECTOR)
    prompt = world.agent.launches[-1][0].prompt
    assert since in prompt and "`build`" in prompt


def test_the_relief_writes_the_handover_and_the_reason_in_the_boards_journal(world):
    kept(world)
    world.boards.stewards.relieve("veille", "watch", "elle tourne en rond", "", DIRECTOR)
    assert [x.kind for x in world.journal.page("board:veille").lines if x.kind == "handover"] == ["handover"]


def test_a_stage_steward_is_relieved_by_its_post(world):
    c = str(world.cards.create(NewCard(title="Une", board="veille")).id)
    world.cards.set(c, Change.to_state("landing"))
    world.sweep()
    rest(world, "stage-veille-landing")
    world.boards.stewards.relieve("veille", "stage:landing", "x", "", DIRECTOR)
    assert [a.archived for a in named(world, "stage-veille-landing")] == [False, True]
    assert f"La carte {c} « Une »" in world.agent.launches[-1][0].prompt


def test_the_name_picks_the_task_steward_among_several(world):
    kept(world)
    world.boards.stewards.relieve("veille", "watch", "x", "task-veille-1", DIRECTOR)
    assert len(named(world, "task-veille-1")) == 2
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x", "task-veille-9", DIRECTOR)) == (
        Kind.NOT_FOUND,
        "STEWARD",
    )


def test_a_steward_at_work_is_not_relieved_and_nothing_is_born(world):
    stall(world)
    world.sweep()
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x", "", DIRECTOR)) == (Kind.REFUSED, "WORKING")
    assert len(named(world, "task-veille-1")) == 1


def test_a_relief_is_refused_while_the_steward_works(world):
    stall(world)
    world.sweep()
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x", "task-veille-1", DIRECTOR)) == (
        Kind.REFUSED,
        "WORKING",
    )


def test_a_steward_switched_off_is_not_relieved(world):
    kept(world)
    world.boards.stewards.switch("veille", "watch", False)
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x", "", DIRECTOR)) == (Kind.REFUSED, "OFF")


def test_the_reason_is_required_and_bounded(world):
    kept(world)
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "  ", "", DIRECTOR)) == (Kind.INVALID, "WHY")
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x" * 100_000, "", DIRECTOR)) == (Kind.INVALID, "TEXT")


def test_only_the_director_relieves_a_steward(world):
    kept(world)
    with pytest.raises(DomainError) as e:
        world.boards.stewards.relieve("veille", "watch", "x", "", Caller("session", "id-0001"))
    assert e.value.kind == Kind.REFUSED


def test_a_steward_not_born_or_a_post_unknown_is_not_found(world):
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "watch", "x", "", DIRECTOR)) == (Kind.NOT_FOUND, "STEWARD")
    assert refused_with(lambda: world.boards.stewards.relieve("veille", "stage:nowhere", "x", "", DIRECTOR)) == (Kind.NOT_FOUND, "STEWARD")


@pytest.mark.proves("661:C7")
def test_under_a_closed_quota_the_director_s_relief_is_born_at_once_from_a_steward_that_leaves(world):
    stall(world)
    world.sweep()
    a = world.assignments.get("task-veille-1").assignment.current.id
    run = world.sessions.get(a).runs[-1].id
    world.agent.finish(run, result="La carte est gardée.")
    world.sessions.sweep()
    world.held = "quota atteint"
    world.sessions.leave(a, "Écris ta passation.")
    world.boards.stewards.relieve("veille", "watch", "elle tourne en rond", "", DIRECTOR)
    both = named(world, "task-veille-1")
    assert [x.archived for x in both] == [False, True]
    assert world.sessions.get(a).session.archived and world.sessions.get(both[0].current.id).session.pending == 1
