"""The missions of an agent on a board (`BoardReads.served`, card 42): the live cards it serves, as the handler of the card or by a
delegation at any depth, and whether a session of them runs. Through the interface, on an in-memory ledger; the pure rule alone first."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard
from debussy.card import model as d
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import DomainError


def test_an_agent_serves_each_card_once_and_works_when_any_of_its_links_does():
    links = [(2, "bach", False), (1, "bach", True), (2, "bach", False), (3, "satie", False)]
    assert d.served(links) == {"bach": ([1, 2], True), "satie": ([3], False)}
    assert d.served([]) == {}


def delegate(world, owner, role, name):
    key = world.assignments.owned_by([owner])[owner].assignments[0].key if owner.startswith("card:") else owner
    told = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=key, cwd="/w")), DIRECTOR)
    return told, next(a.key for a in world.assignments.owned_by([key])[key].assignments if a.name == name)


def make(world, title="Une carte"):
    world.board("build", "ms")
    return world.cards.create(NewCard(title=title, board="ms")).id


def test_the_handler_serves_its_card_and_works_while_its_session_runs(world):
    n = make(world)
    assert world.cards.reads.served("ms") == {"card-handler": ([n], True)}


def test_a_delegation_two_levels_down_serves_the_card_too(world):
    n = make(world)
    _, key = delegate(world, f"card:{n}", "reviewer", "revue")
    delegate(world, key, "satie", "sous-revue")
    got = world.cards.reads.served("ms")
    assert got["reviewer"] == ([n], True) and got["satie"] == ([n], True)


def test_a_board_that_was_just_read_says_whom_its_cards_are_served_by_and_the_registry_is_not_walked_again(world):
    """A board's page reads its cards, then its team: the first walked the registry already, of the same cards at the same mark."""
    n = make(world)
    _, key = delegate(world, f"card:{n}", "reviewer", "revue")
    delegate(world, key, "satie", "sous-revue")
    world.cards.set(str(make(world, "Finie")), Change.to_state("done"))
    walked = world.cards.reads.served("ms")
    world.cards.reads.on_board("ms")
    with world.ledger.metered() as took:
        assert world.cards.reads.served("ms") == walked == {a: ([n], True) for a in ("card-handler", "reviewer", "satie")}
    assert took.statements == 1  # the mark of a ledger in memory


def test_a_card_at_an_end_state_or_archived_serves_nobody_even_with_a_delegation_open(world):
    n = make(world)
    m = world.cards.create(NewCard(title="Autre", board="ms")).id
    delegate(world, f"card:{n}", "reviewer", "revue")
    delegate(world, f"card:{m}", "satie", "relecture")
    world.cards.set(str(n), Change.to_state("done"))
    world.cards.set(str(m), Change.archived())
    assert world.cards.reads.served("ms") == {}


def test_an_agent_serving_a_card_twice_counts_it_once_and_another_board_is_not_read(world):
    n = make(world)
    _, key = delegate(world, f"card:{n}", "reviewer", "revue")
    delegate(world, key, "reviewer", "encore")
    assert world.cards.reads.served("ms")["reviewer"][0] == [n]
    world.board("build", "other")
    assert world.cards.reads.served("other") == {}


def test_the_cards_of_an_agent_are_what_it_serves_and_the_total_follows_the_page(world):
    a, b, c = (make(world, t) for t in "ABC")
    _, key = delegate(world, f"card:{b}", "reviewer", "revue")
    assert [x.id for x in world.cards.list(board="ms", agent="card-handler").cards] == [c, b, a]
    assert [x.id for x in world.cards.list(board="ms", agent="reviewer").cards] == [b]
    page = world.cards.list(board="ms", agent="card-handler", limit=2, offset=1)
    assert ([x.id for x in page.cards], page.total) == ([b, a], 3)
    assert world.cards.list(board="ms", agent="nobody").total == 0
    assert [x.id for x in world.cards.list(board="ms", agent="card-handler", query="B").cards] == [b]
    assert [x.id for x in world.cards.list(board="ms", agent="card-handler", ids=[a, c]).cards] == [c, a]
    assert key


def test_an_agent_asks_for_a_board(world):
    make(world)
    with pytest.raises(DomainError) as e:
        world.cards.list(agent="card-handler")
    assert e.value.code == "BOARD"


def titles(world, **kw):
    on = world.cards.reads.on_board("ms", **kw)
    return sorted(x.card.title for col in on.columns for s in col.states for x in s.cards), on.total


def test_the_board_narrows_to_the_cards_of_an_agent_and_to_a_search_within_them(world):
    a, b = make(world, "Alpha"), make(world, "Beta")
    delegate(world, f"card:{b}", "reviewer", "revue")
    assert titles(world, agent="reviewer") == (["Beta"], 1)
    assert titles(world, agent="card-handler") == (["Alpha", "Beta"], 2)
    assert titles(world, agent="reviewer", query="Alpha") == ([], 0)
    assert titles(world, agent="nobody") == ([], 0)
    assert titles(world) == (["Alpha", "Beta"], 2)
    assert a
