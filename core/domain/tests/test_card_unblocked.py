"""A card is woken once when its last blocker opens its gate (card 641). Through `Cards`, on an in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard, Split, SubCard
from debussy.kernel.caller import DIRECTOR

BOARD = """
[board]
name = "Attente"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[states]]
id = "framing"

[[states]]
id = "plan"
label = "Plan"
when = [{ decision = "framing" }, { blockers = "integrated" }]

[[states]]
id = "integrated"
label = "Intégrée"

[[states]]
id = "delivered"

[[states]]
id = "done"
end = "success"

[[states]]
id = "closed"
end = "failure"
"""


@pytest.fixture
def cards(world, tmp_path):
    world.define("attente", BOARD)
    world.tmp = tmp_path
    return world


def new(w, *blocked_by):
    return w.cards.create(NewCard(title="Une carte", board="attente", blocked_by=list(blocked_by))).id


def go(w, card):
    """The card's framing deposited and the Director's Go on it."""
    f = w.tmp / f"framing-{card}.md"
    f.write_text("cadrage")
    w.cards.deposits.deposit(str(card), "framing", [f], DIRECTOR)
    w.cards.write(str(card), Decide(decision="framing", option="go", note="", seen=seen_of(w.cards, card)), DIRECTOR)


def move(w, card, state):
    w.cards.set(str(card), Change.to_state(state), DIRECTOR)


def woke(w, card):
    return [m.body for m in w.sessions.get(f"card-{card}").messages if "est ouverte" in m.body]


@pytest.mark.proves("641:C5")
def test_with_two_blockers_the_handler_is_told_once_when_the_second_arrives(cards):
    a, b = new(cards), new(cards)
    late = new(cards, a, b)
    go(cards, late)
    move(cards, a, "integrated")
    assert woke(cards, late) == []
    move(cards, b, "integrated")
    assert woke(cards, late) == [
        f"La gate « Plan » de ta carte {late} « Une carte » est ouverte : les cartes qui la bloquent à « Intégrée ». "
        f"Relis-la : `debussy card show --id {late}`."
    ]
    move(cards, a, "delivered")
    move(cards, b, "done")
    cards.cards.sweep()
    assert len(woke(cards, late)) == 1


@pytest.mark.proves("641:C5")
def test_a_blocker_that_ends_in_success_without_passing_by_the_named_state_opens_the_gate(cards):
    a = new(cards)
    late = new(cards, a)
    go(cards, late)
    move(cards, a, "done")
    assert len(woke(cards, late)) == 1


@pytest.mark.proves("641:C5")
def test_a_go_given_after_the_blocker_arrived_is_not_followed_by_a_message(cards):
    a = new(cards)
    late = new(cards, a)
    move(cards, a, "integrated")
    go(cards, late)
    move(cards, a, "delivered")
    cards.cards.sweep()
    assert woke(cards, late) == []


def test_a_blocker_added_after_the_wake_wakes_the_card_again_when_it_arrives(cards):
    a, b = new(cards), new(cards)
    late = new(cards, a)
    go(cards, late)
    move(cards, a, "integrated")
    cards.cards.set(str(late), Change.blocked(str(b)), DIRECTOR)
    cards.cards.sweep()
    assert len(woke(cards, late)) == 1
    move(cards, b, "integrated")
    cards.cards.sweep()
    assert len(woke(cards, late)) == 2


def test_taking_off_the_link_that_held_the_gate_tells_nothing_of_the_gate(cards):
    a, b = new(cards), new(cards)
    late = new(cards, a, b)
    go(cards, late)
    move(cards, a, "integrated")
    cards.cards.set(str(late), Change.blocked(str(b), on=False), DIRECTOR)
    cards.cards.sweep()
    assert woke(cards, late) == []


@pytest.mark.proves("641:C10")
def test_a_board_that_does_not_read_blockers_tells_nothing(world, tmp_path):
    world.tmp = tmp_path
    world.define("attente", BOARD.replace(', { blockers = "integrated" }', ""))
    a = new(world)
    late = new(world, a)
    go(world, late)
    move(world, a, "integrated")
    world.cards.sweep()
    assert woke(world, late) == []


def lost(w, card):
    return [m.body for m in w.sessions.get(f"card-{card}").messages if "n'arrivera" in m.body]


def archive(w, card, on=True):
    w.cards.set(str(card), Change.archived(on=on, reason="abandon"), DIRECTOR)


@pytest.mark.proves("641:C6")
@pytest.mark.parametrize("end", [lambda w, a: move(w, a, "closed"), archive], ids=["closed", "archived"])
def test_a_blocker_closed_or_archived_is_told_once(cards, end):
    a, other = new(cards), new(cards)
    late = new(cards, a, other)
    end(cards, a)
    cards.cards.sweep()
    assert lost(cards, late) == [
        f"Carte {late} « Une carte » : la carte {a} qui la bloque est fermée ou archivée, elle n'arrivera pas. "
        f"Relis-la : `debussy card show --id {late}`."
    ]


@pytest.mark.proves("641:C6")
def test_a_second_blocker_lost_is_told_alone_and_the_first_is_never_told_again(cards):
    a, b = new(cards), new(cards)
    late = new(cards, a, b)
    archive(cards, a)
    move(cards, b, "closed")
    assert [f"la carte {n} " in body for n, body in zip((a, b), lost(cards, late), strict=True)] == [True, True]
    archive(cards, a, on=False)
    archive(cards, a)
    cards.cards.set(str(late), Change.blocked(str(b), on=False), DIRECTOR)
    cards.cards.sweep()
    assert len(lost(cards, late)) == 2


@pytest.mark.proves("641:C6")
def test_a_blocker_archived_once_arrived_is_not_lost(cards):
    a = new(cards)
    late = new(cards, a)
    move(cards, a, "integrated")
    archive(cards, a)
    cards.cards.sweep()
    assert lost(cards, late) == []


@pytest.mark.proves("641:C10")
def test_a_board_that_does_not_read_blockers_says_nothing_of_a_lost_one(world, tmp_path):
    world.tmp = tmp_path
    world.define("attente", BOARD.replace(', { blockers = "integrated" }', ""))
    a = new(world)
    late = new(world, a)
    archive(world, a)
    world.cards.sweep()
    assert lost(world, late) == []


BUILD = '[[states]]\nid = "build"\nlabel = "Build"\nwhen = { children = "ended" }\n\n'
BOTH = BOARD.replace('[[states]]\nid = "integrated"', BUILD + '[[states]]\nid = "integrated"')


@pytest.fixture
def both(world, tmp_path):
    """A parent card of one sub-card, blocked by a card: a gate reads its sub-cards, another its blocker."""
    world.define("attente", BOTH)
    world.tmp = tmp_path
    world.blocker = new(world)
    world.mother = new(world, world.blocker)
    go(world, world.mother)
    world.kid = world.cards.split(str(world.mother), Split(cards=[SubCard(title="Un"), SubCard(title="Deux")]))
    return world


def end_the_sub_cards(w):
    for k in w.kid:
        move(w, k.id, "done")


def told_of(w, gate):
    said = (m.body for m in w.sessions.get(f"card-{w.mother}").messages)
    return [b for b in said if "ouverte" in b and f"« {gate} »" in b]


def test_the_gate_of_the_sub_cards_is_told_once_when_the_blockers_gate_opens_after_it(both):
    end_the_sub_cards(both)
    move(both, both.blocker, "integrated")
    both.cards.sweep()
    assert (len(told_of(both, "Build")), len(told_of(both, "Plan"))) == (1, 1)


def test_the_gate_of_the_sub_cards_is_not_told_again_when_the_blockers_gate_is_no_longer_news(both):
    move(both, both.blocker, "integrated")
    end_the_sub_cards(both)
    f = both.tmp / "again.md"
    f.write_text("cadrage, repris")
    both.cards.deposits.deposit(str(both.mother), "framing", [f], DIRECTOR)
    both.cards.sweep()
    assert len(told_of(both, "Build")) == 1
