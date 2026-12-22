"""A card declares those that block it (card 641): a link posed and taken off, its refusals, and who may take it off. Through `Cards`,
on an in-memory ledger."""

import pytest

from debussy.card import Change, NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Suivi"
steward = "steward"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { children = "ended" }

[[states]]
id = "done"
end = "success"
"""


@pytest.fixture
def cards(world):
    world.define("suivi", BOARD)
    world.define("libre", BOARD.replace('name = "Suivi"', 'name = "Libre"'))
    return world


def new(w, board="suivi"):
    return w.cards.create(NewCard(title="Une carte", board=board)).id


def handler_of(w, card):
    return Caller("session", w.cards.get(str(card)).handler.id)


def block(w, card, by, caller=DIRECTOR, on=True):
    w.cards.set(str(card), Change.blocked(str(by), on=on), caller)


def lines(w, card):
    return [(e.actor, e.text) for e in w.cards.get(str(card)).journal if e.kind == "block"]


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_link_posed_and_taken_off_is_one_line_of_the_journal_each_that_says_who(cards):
    a, b = new(cards), new(cards)
    me = handler_of(cards, b)
    block(cards, b, a, me)
    block(cards, b, a, me, on=False)
    assert lines(cards, b) == [(me.ref, f"attend la carte {a}"), (me.ref, f"n'attend plus la carte {a}")]


@pytest.mark.proves("641:C2")
def test_a_link_posed_again_changes_nothing_and_so_does_one_that_is_not_there(cards):
    a, b = new(cards), new(cards)
    block(cards, b, a, on=False)
    block(cards, b, a)
    block(cards, b, a)
    block(cards, b, a, handler_of(cards, b))
    assert lines(cards, b) == [("director", f"attend la carte {a}")]


@pytest.mark.proves("641:C2")
def test_a_link_that_closes_a_loop_is_refused(cards):
    a, b, c = new(cards), new(cards), new(cards)
    block(cards, b, a)
    block(cards, c, b)
    assert refused(lambda: block(cards, a, c)) == (Kind.REFUSED, "BLOCK_LOOP")
    assert lines(cards, a) == []
    block(cards, b, a, on=False)
    block(cards, a, c)


@pytest.mark.proves("641:C2")
def test_a_loop_through_a_parent_card_is_refused_a_sub_card_does_not_wait_for_its_parent(cards):
    mother, other = new(cards), new(cards)
    one, two = [c.id for c in cards.cards.split(str(mother), Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))]
    assert refused(lambda: block(cards, one, mother)) == (Kind.REFUSED, "BLOCK_LOOP")
    block(cards, other, mother)
    assert refused(lambda: block(cards, two, other)) == (Kind.REFUSED, "BLOCK_LOOP")
    block(cards, two, one)


def test_a_card_waits_for_another_card_of_its_board_and_no_other(cards):
    a, far, bare = new(cards), new(cards, "libre"), new(cards, "")
    assert refused(lambda: block(cards, a, a)) == (Kind.INVALID, "SELF_BLOCK")
    assert refused(lambda: block(cards, a, 99)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert refused(lambda: block(cards, a, far)) == (Kind.INVALID, "OTHER_BOARD")
    assert refused(lambda: block(cards, a, bare)) == (Kind.INVALID, "OTHER_BOARD")
    assert refused(lambda: block(cards, bare, new(cards, ""))) == (Kind.INVALID, "NO_BOARD")
    assert lines(cards, a) == []


@pytest.mark.proves("641:C3")
@pytest.mark.parametrize("who", [DIRECTOR, director("alice")])
def test_a_link_the_director_posed_is_his_alone_to_take_off(cards, who):
    a, b = new(cards), new(cards)
    steward = Caller("session", cards.boards.tell("suivi", "Bonjour").session)
    block(cards, b, a, who)
    for agent in (handler_of(cards, b), steward):
        assert refused(lambda agent=agent: block(cards, b, a, agent, on=False)) == (Kind.REFUSED, "DIRECTOR_LINK")
    block(cards, b, a, DIRECTOR, on=False)
    assert [actor for actor, _ in lines(cards, b)][1:] == ["director"]


def test_a_link_an_agent_posed_is_taken_off_by_the_handler_the_steward_or_the_director(cards):
    a, b = new(cards), new(cards)
    steward = Caller("session", cards.boards.tell("suivi", "Bonjour").session)
    for poser, taker in ((handler_of(cards, b), steward), (steward, DIRECTOR), (steward, handler_of(cards, b))):
        block(cards, b, a, poser)
        block(cards, b, a, taker, on=False)
    assert len(lines(cards, b)) == 6


def test_the_handler_of_another_card_neither_poses_nor_takes_off_a_link(cards):
    a, b = new(cards), new(cards)
    other = handler_of(cards, a)
    assert refused(lambda: block(cards, b, a, other)) == (Kind.REFUSED, "NOT_YOURS")


def test_the_handler_is_told_a_link_that_another_than_it_poses_or_takes_off(cards):
    a, b = new(cards), new(cards)
    me = handler_of(cards, b)
    block(cards, b, a, me)
    block(cards, b, a, me, on=False)
    block(cards, b, a)
    block(cards, b, a, on=False)
    said = [m.body for m in cards.sessions.get(f"card-{b}").messages if m.body.startswith(f"Ta carte {b} ")]
    assert said == [
        f"Ta carte {b} « Une carte » attend désormais la carte {a} : `debussy card show --id {b}`.",
        f"Ta carte {b} « Une carte » n'attend plus la carte {a} : `debussy card show --id {b}`.",
    ]


def test_purging_a_board_takes_its_links_with_it(cards):
    a, b, c, d = new(cards), new(cards), new(cards, "libre"), new(cards, "libre")
    block(cards, b, a)
    block(cards, d, c)
    cards.cards.purge("suivi")
    assert [tuple(r) for r in cards.ledger.db.execute("SELECT card, blocker FROM card_block")] == [(d, c)]


@pytest.mark.proves("641:C3")
def test_a_link_an_agent_posed_becomes_the_directors_when_he_poses_it_again(cards):
    a, b = new(cards), new(cards)
    me = handler_of(cards, b)
    block(cards, b, a, me)
    block(cards, b, a)
    block(cards, b, a)
    block(cards, b, a, me)
    assert refused(lambda: block(cards, b, a, me, on=False)) == (Kind.REFUSED, "DIRECTOR_LINK")
    assert lines(cards, b) == [(me.ref, f"attend la carte {a}"), ("director", f"attend la carte {a} : le lien est désormais au Directeur")]
    assert [m.body for m in cards.sessions.get(f"card-{b}").messages if "Directeur" in m.body and m.body.startswith("Le lien ")] == [
        f"Le lien de ta carte {b} « Une carte » vers la carte {a} est désormais au Directeur : `debussy card show --id {b}`."
    ]
