"""What an agent does on a board (`Cards.reads.agent_work`, card 171): the live cards it serves, the sessions it holds there, and the ones it
holds elsewhere. Through the interface, on an in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth, Conversation
from debussy.card import Change, NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Missions"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"
label = "Construction"

[[states]]
id = "staging"
steward = "promoter"

[[states]]
id = "done"
end = "success"
"""


def make(world, title="Une carte", board="ms"):
    if board not in {b.id for b in world.boards.list().boards}:
        world.define(board, BOARD)
    return world.cards.create(NewCard(title=title, board=board)).id


def delegate(world, owner, role, name):
    key = world.assignments.owned_by([owner])[owner].assignments[0].key if owner.startswith("card:") else owner
    world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=key, cwd="/w")), DIRECTOR)


def rest(world, name):
    world.agent.finish(world.sessions.get(name).runs[-1].id)
    world.sessions.sweep()


def test_an_agent_unknown_to_a_board_has_nothing_and_an_unknown_board_is_not_found(world):
    make(world)
    work = world.cards.reads.agent_work("ms", "nobody")
    assert (work.board, work.agent, work.cards, work.sessions, work.elsewhere) == ("ms", "nobody", [], [], 0)
    with pytest.raises(DomainError) as e:
        world.cards.reads.agent_work("absent", "card-handler")
    assert e.value.kind == "not_found"


def test_the_cards_come_working_first_with_their_titles_and_states_and_a_delegation_says_so(world):
    one, two = make(world, "Première"), make(world, "Seconde")
    delegate(world, f"card:{two}", "reviewer", "revue")
    rest(world, world.cards.get(str(two)).handler.name)
    delegate(world, f"card:{one}", "reviewer", "revue-1")
    rest(world, "revue-1")
    work = world.cards.reads.agent_work("ms", "reviewer")
    assert [(c.id, c.title, c.state, c.state_label) for c in work.cards] == [
        (two, "Seconde", "build", "Construction"),
        (one, "Première", "build", "Construction"),
    ]
    assert [(s.kind, s.card, s.what, s.delegated, s.working) for s in work.sessions] == [
        ("card", two, "Seconde", True, True),
        ("card", one, "Première", True, False),
    ]
    assert [s.session for s in work.sessions] == [world.sessions.get(n).session.id for n in ("revue", "revue-1")]
    assert work.sessions[0].since


def test_the_cards_are_those_of_served_and_an_end_state_an_archive_or_an_archived_session_are_left_out(world):
    a, b, c = make(world, "A"), make(world, "B"), make(world, "C")
    for n in (a, b, c):
        delegate(world, f"card:{n}", "reviewer", f"revue-{n}")
    world.cards.set(str(b), Change.to_state("done"))
    world.cards.set(str(c), Change.archived())
    work = world.cards.reads.agent_work("ms", "reviewer")
    assert [x.id for x in work.cards] == [a] == world.cards.reads.served("ms")["reviewer"][0]
    world.sessions.archive(f"revue-{a}")
    after = world.cards.reads.agent_work("ms", "reviewer")
    assert after.sessions == []
    assert [x.id for x in after.cards] == [a]  # the card is still served: only its session is gone from the lines


def test_a_stage_steward_is_a_post_line_and_a_conversation_comes_last(world):
    n = make(world)
    world.cards.set(str(n), Change.to_state("staging"))
    world.assignments.tell(
        Conversation(
            agent="promoter", text="Bonjour", at=Birth(role="promoter", owner="board:ms", cwd="/w", thread="talk"), director_only=False
        ),
        DIRECTOR,
    )
    work = world.cards.reads.agent_work("ms", "promoter")
    assert [(s.kind, s.card, s.what) for s in work.sessions] == [("post", 0, "stage:staging"), ("talk", 0, "")]
    assert work.cards == []


def test_a_delegation_below_a_post_takes_the_posts_label(world):
    n = make(world)
    world.cards.set(str(n), Change.to_state("staging"))
    key = world.assignments.owned_by(["board:ms"])["board:ms"].assignments[0].key
    delegate(world, key, "reviewer", "sous-releve")
    [line] = world.cards.reads.agent_work("ms", "reviewer").sessions
    assert (line.kind, line.what, line.delegated) == ("post", "stage:staging", True)


def test_what_it_said_and_that_it_awaits_are_carried(world):
    n = make(world)
    delegate(world, f"card:{n}", "reviewer", "revue")
    world.agent.finish(world.sessions.get("revue").runs[-1].id, result="Fini.")
    world.sessions.sweep()
    [line] = world.cards.reads.agent_work("ms", "reviewer").sessions
    assert (line.said, line.awaits, line.working) == ("Fini.", True, False)


def test_a_session_held_on_another_board_is_counted_elsewhere(world):
    n = make(world)
    delegate(world, f"card:{n}", "reviewer", "revue")
    other = make(world, "Ailleurs", board="other")
    delegate(world, f"card:{other}", "reviewer", "revue-ailleurs")
    work = world.cards.reads.agent_work("ms", "reviewer")
    assert (len(work.sessions), work.elsewhere) == (1, 1)
    assert world.cards.reads.agent_work("other", "reviewer").elsewhere == 1
