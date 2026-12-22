"""A card is made a sub-card of another, moved to another parent card, or detached, at any state (card 642). Through `Cards`, on an
in-memory ledger."""

import json

import pytest

from debussy.card import Change, NewCard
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

[[states]]
id = "validation"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }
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


def attach(w, card, mother, caller=DIRECTOR):
    w.cards.set(str(card), Change.parented(str(mother)), caller)


def detach(w, card, caller=DIRECTOR):
    w.cards.set(str(card), Change.parented(on=False), caller)


def parent(w, card):
    split = w.cards.get(str(card)).split
    return split.parent if split and split.parent != card else 0


def subs(w, card):
    split = w.cards.get(str(card)).split
    return [x.id for x in split.cards] if split and split.parent == card else []


def lines(w, card):
    sql = "SELECT text, data FROM journal WHERE owner_kind='card' AND owner_ref=? AND kind='parent' ORDER BY id"
    return [(text, json.loads(data)) for text, data in w.ledger.db.execute(sql, (str(card),))]


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


@pytest.mark.proves("642:C3")
def test_cards_at_work_are_attached_moved_and_detached_and_the_journal_says_it(cards):
    a, b, c = new(cards), new(cards), new(cards)
    for n in (a, c):
        cards.cards.set(str(n), Change.to_state("build"))
    attach(cards, c, a)
    assert parent(cards, c) == a and subs(cards, a) == [c]
    attach(cards, c, b)
    assert parent(cards, c) == b and not subs(cards, a)
    detach(cards, c)
    assert not parent(cards, c) and not subs(cards, b)
    assert lines(cards, c) == [
        (f"sous-carte de la carte {a}", {"card": str(a), "from": ""}),
        (f"sous-carte de la carte {b}, et non plus de la carte {a}", {"card": str(b), "from": str(a)}),
        (f"n'est plus sous-carte de la carte {b}", {"card": "", "from": str(b)}),
    ]


def held(w, card):
    """A refused gesture leaves the card where it was, and no line."""
    return parent(w, card), lines(w, card)


@pytest.mark.proves("642:C4")
def test_a_card_is_the_sub_card_of_another_card_of_its_board_and_no_other(cards):
    a, far, bare = new(cards), new(cards, "libre"), new(cards, "")
    assert refused(lambda: attach(cards, a, a)) == (Kind.INVALID, "SELF_PARENT")
    assert refused(lambda: attach(cards, a, 99)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert refused(lambda: attach(cards, a, far)) == (Kind.INVALID, "OTHER_BOARD")
    assert refused(lambda: attach(cards, a, bare)) == (Kind.INVALID, "OTHER_BOARD")
    assert refused(lambda: attach(cards, bare, new(cards, ""))) == (Kind.INVALID, "NO_BOARD")
    assert held(cards, a) == (0, [])


@pytest.mark.proves("642:C4")
def test_there_is_one_level_of_sub_cards_and_an_archived_sub_card_counts(cards):
    mother, child, other, lone = new(cards), new(cards), new(cards), new(cards)
    attach(cards, child, mother)
    assert refused(lambda: attach(cards, other, child)) == (Kind.REFUSED, "ONE_LEVEL")
    assert refused(lambda: attach(cards, mother, lone)) == (Kind.REFUSED, "ONE_LEVEL")
    cards.cards.set(str(child), Change.archived())
    assert refused(lambda: attach(cards, mother, lone)) == (Kind.REFUSED, "ONE_LEVEL")
    assert held(cards, mother) == held(cards, other) == (0, [])


@pytest.mark.proves("642:C4")
def test_a_link_that_closes_a_loop_with_a_block_is_refused(cards):
    mother, child, between = new(cards), new(cards), new(cards)
    cards.cards.set(str(child), Change.blocked(str(between)))
    cards.cards.set(str(between), Change.blocked(str(mother)))
    assert refused(lambda: attach(cards, child, mother)) == (Kind.REFUSED, "PARENT_LOOP")
    assert held(cards, child) == (0, [])


def test_an_archived_card_takes_no_link_neither_as_sub_card_nor_as_parent(cards):
    a, b = new(cards), new(cards)
    cards.cards.set(str(b), Change.archived())
    assert refused(lambda: attach(cards, a, b)) == (Kind.REFUSED, "ARCHIVED")
    assert refused(lambda: attach(cards, b, a)) == (Kind.REFUSED, "ARCHIVED")


@pytest.mark.proves("642:C4")
def test_the_link_the_director_posed_is_his_alone_to_change(cards):
    a, b, child = new(cards), new(cards), new(cards)
    attach(cards, child, a, director("alice"))
    steward = Caller("session", cards.boards.tell("suivi", "Bonjour").session)
    for agent in (handler_of(cards, child), handler_of(cards, a), steward):
        assert refused(lambda who=agent: attach(cards, child, b, who)) == (Kind.REFUSED, "DIRECTOR_LINK")
        assert refused(lambda who=agent: detach(cards, child, who)) == (Kind.REFUSED, "DIRECTOR_LINK")
        attach(cards, child, a, agent)  # the same link again writes nothing
    assert parent(cards, child) == a and len(lines(cards, child)) == 1
    attach(cards, child, b)


def test_an_agents_link_posed_again_by_the_director_becomes_his(cards):
    mother, child = new(cards), new(cards)
    me = handler_of(cards, child)
    attach(cards, child, mother, me)
    attach(cards, child, mother, me)
    attach(cards, child, mother)
    attach(cards, child, mother)
    assert lines(cards, child)[1:] == [
        (f"sous-carte de la carte {mother} : le lien est désormais au Directeur", {"card": str(mother), "from": str(mother)})
    ]
    assert refused(lambda: detach(cards, child, me)) == (Kind.REFUSED, "DIRECTOR_LINK")


def test_a_detach_of_a_card_with_no_parent_writes_nothing_and_once_detached_it_is_free(cards):
    mother, child = new(cards), new(cards)
    detach(cards, child)
    assert held(cards, child) == (0, [])
    attach(cards, child, mother)
    detach(cards, child)
    attach(cards, child, mother, handler_of(cards, child))
    assert parent(cards, child) == mother


@pytest.mark.proves("642:C5")
def test_a_card_at_validation_attached_to_a_parent_card_in_framing_does_not_move_it(cards):
    mother, child = new(cards), new(cards)
    cards.cards.set(str(child), Change.to_state("validation"))
    attach(cards, child, mother)
    cards.cards.sweep()
    assert cards.cards.get(str(mother)).card.state == "framing"


def test_the_handlers_of_the_sub_card_of_its_parent_and_of_the_one_aimed_at_pose_the_link_and_no_other(cards):
    old, to, child, stranger = new(cards), new(cards), new(cards), new(cards)
    attach(cards, child, old, handler_of(cards, old))  # the parent card aimed at
    assert refused(lambda: attach(cards, child, to, handler_of(cards, stranger))) == (Kind.REFUSED, "NOT_YOURS")
    assert refused(lambda: detach(cards, child, handler_of(cards, stranger))) == (Kind.REFUSED, "NOT_YOURS")
    attach(cards, child, to, handler_of(cards, old))  # the parent card it has
    detach(cards, child, handler_of(cards, to))
    attach(cards, child, to, handler_of(cards, child))
    assert parent(cards, child) == to


def heard(w, card):
    """What the card's handler was told of a parent link."""
    return [m.body for m in w.sessions.get(f"card-{card}").messages if "sous-carte de " in m.body]


def test_the_handlers_of_the_sub_card_and_of_both_parent_cards_are_told(cards):
    old, to, child = new(cards), new(cards), new(cards)
    attach(cards, child, old)
    attach(cards, child, to)
    detach(cards, child)
    show = "`debussy card show --id {}`."
    assert heard(cards, child) == [
        f"Ta carte {child} « Une carte » est désormais une sous-carte de la carte {old} « Une carte » : {show.format(child)}",
        f"Ta carte {child} « Une carte » est désormais une sous-carte de la carte {to} « Une carte » : {show.format(child)}",
        f"Ta carte {child} « Une carte » n'est plus une sous-carte de la carte {to} : {show.format(child)}",
    ]
    for mother in (old, to):
        assert heard(cards, mother) == [
            f"La carte {child} « Une carte » est désormais une sous-carte de ta carte {mother} « Une carte » : {show.format(mother)}",
            f"La carte {child} « Une carte » n'est plus une sous-carte de ta carte {mother} « Une carte » : {show.format(mother)}",
        ]


def test_the_author_is_told_nothing_and_a_link_the_director_takes_as_his_tells_nobody(cards):
    mother, child = new(cards), new(cards)
    attach(cards, child, mother, handler_of(cards, child))
    assert not heard(cards, child) and len(heard(cards, mother)) == 1
    attach(cards, child, mother)
    assert not heard(cards, child) and len(heard(cards, mother)) == 1


def woken(w, card):
    """The gates the card's handler was told had opened."""
    return [m.body for m in w.sessions.get(f"card-{card}").messages if m.body.startswith(("La gate ", "Les gates "))]


def end(w, card):
    w.cards.set(str(card), Change.to_state("done"))


@pytest.mark.proves("642:C6")
def test_a_sub_card_attached_after_the_first_ended_wakes_the_parent_card_when_it_ends_in_turn(cards):
    mother, first, second = new(cards), new(cards), new(cards)
    attach(cards, first, mother)
    end(cards, first)
    assert len(woken(cards, mother)) == 1
    attach(cards, second, mother)
    assert len(woken(cards, mother)) == 1
    end(cards, second)
    assert len(woken(cards, mother)) == 2


def test_detaching_the_last_sub_card_at_work_wakes_the_parent_card(cards):
    mother, first, second = new(cards), new(cards), new(cards)
    attach(cards, first, mother)
    attach(cards, second, mother)
    end(cards, first)
    assert not woken(cards, mother)
    detach(cards, second)
    assert len(woken(cards, mother)) == 1


@pytest.mark.proves("642:C6")
def test_a_new_sub_card_does_not_make_the_gate_of_the_blockers_news_again(cards):
    cards.define("amont", BOARD.replace('id = "build"', 'id = "build"\nwhen = { blockers = "validation" }'))
    mother, blocker, child = new(cards, "amont"), new(cards, "amont"), new(cards, "amont")
    cards.cards.set(str(mother), Change.blocked(str(blocker)))
    cards.cards.set(str(blocker), Change.to_state("validation"))
    assert len(woken(cards, mother)) == 1
    attach(cards, child, mother)
    assert len(woken(cards, mother)) == 1
    end(cards, child)
    assert [("« done »" in m, "« build »" in m) for m in woken(cards, mother)] == [(True, True), (True, False)]


@pytest.mark.proves("642:C6")
def test_a_sub_card_attached_while_the_gate_is_being_told_still_wakes_the_parent_card_when_it_ends(cards, monkeypatch):
    mother, first, second = new(cards), new(cards), new(cards)
    attach(cards, first, mother)
    tell, late = cards.assignments.tell, [second]

    def tell_while_attaching(req, caller):
        if req.text.startswith("La gate ") and late:
            attach(cards, late.pop(), mother)
        return tell(req, caller)

    monkeypatch.setattr(cards.assignments, "tell", tell_while_attaching)
    end(cards, first)
    assert len(woken(cards, mother)) == 1
    end(cards, second)
    assert len(woken(cards, mother)) == 2


def born(w, mother, caller=DIRECTOR, board="suivi", **asked):
    return w.cards.create(NewCard(title="Une fille", board=board, parent=mother, **asked), caller).id


@pytest.mark.proves("642:C3")
def test_a_card_is_born_a_sub_card_with_the_director_of_its_parent_card_and_the_journal_says_it(cards):
    mother = cards.cards.create(NewCard(title="Une carte", board="suivi"), director("alice")).id
    child = born(cards, mother)
    detail = cards.cards.get(str(child))
    assert parent(cards, child) == mother and subs(cards, mother) == [child]
    assert detail.card.director == "alice"
    assert lines(cards, child) == [(f"sous-carte de la carte {mother}", {"card": str(mother), "from": ""})]
    assert [x.kind for x in detail.journal][:3] == ["created", "state", "parent"]


def count(w):
    return w.ledger.db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]


@pytest.mark.proves("642:C4")
def test_a_birth_whose_link_is_refused_gives_no_card(cards):
    mother, child, far, gone, between = new(cards), new(cards), new(cards, "libre"), new(cards), new(cards)
    attach(cards, child, mother)
    cards.cards.set(str(gone), Change.archived())
    cards.cards.set(str(between), Change.blocked(str(mother)))
    before = count(cards)
    assert refused(lambda: born(cards, 99)) == (Kind.NOT_FOUND, "UNKNOWN")
    assert refused(lambda: born(cards, far)) == (Kind.INVALID, "OTHER_BOARD")
    assert refused(lambda: born(cards, mother, board="")) == (Kind.INVALID, "NO_BOARD")
    assert refused(lambda: born(cards, child)) == (Kind.REFUSED, "ONE_LEVEL")
    assert refused(lambda: born(cards, gone)) == (Kind.REFUSED, "ARCHIVED")
    assert refused(lambda: born(cards, mother, blocked_by=[between])) == (Kind.REFUSED, "PARENT_LOOP")
    assert count(cards) == before


@pytest.mark.proves("642:C4")
def test_the_parent_cards_handler_the_steward_and_the_director_give_birth_to_a_sub_card_and_no_other(cards):
    mother, stranger = new(cards), new(cards)
    steward = Caller("session", cards.boards.tell("suivi", "Bonjour").session)
    other = handler_of(cards, stranger)
    before = count(cards)
    assert refused(lambda: born(cards, mother, other)) == (Kind.REFUSED, "NOT_YOURS")
    assert count(cards) == before
    for caller in (handler_of(cards, mother), steward, DIRECTOR):
        assert parent(cards, born(cards, mother, caller))


def first(w, card):
    return w.sessions.get(f"card-{card}").messages[0].body


def test_the_first_message_of_a_sub_card_gives_its_parent_card(cards):
    mother = new(cards)
    said = first(cards, born(cards, mother))
    assert f"## Ta carte mère : {mother} « Une carte »\nTa carte est une sous-carte de cette carte mère." in said


def test_the_parent_card_is_told_of_a_sub_card_born_unless_it_is_its_author(cards):
    mother = new(cards)
    born(cards, mother, handler_of(cards, mother))
    assert not heard(cards, mother)
    child = born(cards, mother)
    show = f"`debussy card show --id {mother}`."
    assert heard(cards, mother) == [
        f"La carte {child} « Une fille » est désormais une sous-carte de ta carte {mother} « Une carte » : {show}"
    ]
    assert not any("désormais" in m for m in heard(cards, child))  # its first message alone


@pytest.mark.proves("642:C6")
def test_a_sub_card_born_after_the_first_ended_wakes_the_parent_card_when_it_ends_in_turn(cards):
    mother = new(cards)
    end(cards, born(cards, mother))
    assert len(woken(cards, mother)) == 1
    second = born(cards, mother)
    assert len(woken(cards, mother)) == 1
    end(cards, second)
    assert len(woken(cards, mother)) == 2


def test_a_card_says_when_the_link_to_its_parent_card_is_the_directors(cards):
    mother = new(cards)
    his, agents = born(cards, mother), born(cards, mother, handler_of(cards, mother))
    said = [cards.cards.get(str(n)).parent_by_director for n in (his, agents, mother)]
    assert said == [True, False, False]
