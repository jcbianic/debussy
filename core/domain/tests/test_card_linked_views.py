"""What the screens read of linked cards (card 641): a card's blockers with their tone, and what a verdict frees. Through `Cards`, on an
in-memory ledger."""

import pytest

from conftest import seen_of
from debussy.card import Change, Decide, NewCard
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

[[types.artifacts]]
id = "proof"
label = "La preuve"

[[types.decisions]]
id = "framing"
label = "Cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.decisions]]
id = "validation"
label = "Validation"
on = ["proof"]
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
when = { decision = "validation" }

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


def deposit(w, card, artifact):
    f = w.tmp / f"{artifact}-{card}.md"
    f.write_text(artifact)
    w.cards.deposits.deposit(str(card), artifact, [f], DIRECTOR)


def move(w, card, state):
    w.cards.set(str(card), Change.to_state(state), DIRECTOR)


def go(w, card):
    deposit(w, card, "framing")
    w.cards.write(str(card), Decide(decision="framing", option="go", note="", seen=seen_of(w.cards, card)), DIRECTOR)


def placed(w, card):
    on = w.cards.reads.on_board("attente")
    return next(p for c in on.columns for s in c.states for p in s.cards if p.card.id == card)


def tones(w, card):
    return [(b.id, b.state, b.tone) for b in placed(w, card).blockers]


@pytest.mark.proves("641:C9")
def test_a_card_on_its_board_names_the_cards_it_waits_for_each_with_its_tone(cards):
    to_judge, working = new(cards), new(cards)
    waiting = new(cards, working)
    closed, arrived = new(cards), new(cards)
    deposit(cards, to_judge, "framing")
    late = new(cards, to_judge, working, waiting, closed, arrived)
    go(cards, waiting)
    for _ in range(2):  # its run, then the one its Go wakes: the handler rests, nothing else to do but wait
        cards.agent.finish(cards.sessions.get(f"card-{waiting}").runs[-1].id)
        cards.sessions.sweep()
    move(cards, closed, "closed")
    move(cards, arrived, "done")
    assert tones(cards, late) == [
        (to_judge, "framing", "director"),
        (working, "framing", "working"),
        (waiting, "framing", "blocked"),
        (closed, "closed", "failed"),
    ]
    assert tones(cards, to_judge) == []
    assert placed(cards, late).arrived == 1


def rest(w, card):
    """Its runs end, and its handler's with them: nothing works on the card."""
    for _ in range(2):
        w.agent.finish(w.sessions.get(f"card-{card}").runs[-1].id)
        w.sessions.sweep()


@pytest.mark.proves("641:C9")
def test_a_blocker_nobody_works_on_is_said_idle(cards):
    stopped, frozen, failed = new(cards), new(cards), new(cards)
    late = new(cards, stopped, frozen, failed)
    rest(cards, stopped)
    cards.cards.set(str(frozen), Change.aside(), DIRECTOR)
    cards.agent.finish(cards.sessions.get(f"card-{failed}").runs[-1].id, rc=1, error=True)
    cards.sessions.sweep()
    words = [cards.cards.get(str(c)).activity.word for c in (stopped, frozen, failed)]
    assert words == ["idle", "paused", "failed"]
    idle = [(stopped, "idle"), (frozen, "idle"), (failed, "idle")]
    assert [(i, t) for i, _, t in tones(cards, late)] == idle
    assert [(o.id, o.tone) for o in cards.cards.get(str(late)).blocked_by] == idle


@pytest.mark.proves("641:C9")
def test_a_filtered_board_still_says_the_tone_of_a_blocker_it_does_not_show(cards):
    a = new(cards)
    late = new(cards, a)
    deposit(cards, a, "framing")
    on = cards.cards.reads.on_board("attente", only=[late])
    assert [(b.id, b.tone) for c in on.columns for s in c.states for p in s.cards for b in p.blockers] == [(a, "director")]


def validated(w, card):
    """The card built and its proof deposited: it awaits its validation."""
    move(w, card, "plan")
    deposit(w, card, "proof")


@pytest.mark.proves("641:C9")
def test_a_verdict_frees_the_cards_that_wait_for_it_alone_and_the_one_that_frees_the_most_comes_first(cards):
    one, two = new(cards), new(cards)
    for c in (one, two):
        go(cards, c)
        validated(cards, c)
    x, y, z = new(cards, one), new(cards, two), new(cards, two)
    both = new(cards, one, two)
    assert [(u.id, u.still) for u in placed(cards, two).unblocks] == [(y, []), (z, []), (both, [one])]
    assert [(u.id, u.still) for u in placed(cards, one).unblocks] == [(x, []), (both, [two])]
    awaiting = [a for a in cards.cards.reads.awaiting().cards if a.word == "awaits"]
    assert [(a.card.id, [u.id for u in a.unblocks]) for a in awaiting] == [(two, [y, z, both]), (one, [x, both])]
    assert cards.cards.reads.awaiting().boards["attente"].verdict == one


@pytest.mark.proves("641:C9")
def test_a_framing_s_go_frees_nothing(cards):
    a = new(cards)
    late = new(cards, a)
    deposit(cards, a, "framing")
    assert placed(cards, a).awaited and placed(cards, a).unblocks == []
    assert placed(cards, late).unblocks == []


def ends(w, card):
    d = w.cards.get(str(card))
    return [[(o.id, o.tone, o.label, o.still) for o in end] for end in (d.blocked_by, d.blocks)]


@pytest.mark.proves("641:C9")
def test_a_card_s_page_says_of_each_linked_card_where_it_is_and_what_it_still_waits_for(cards):
    to_judge, arrived, closed = new(cards), new(cards), new(cards)
    deposit(cards, to_judge, "framing")
    card = new(cards, to_judge, arrived, closed)
    other = new(cards)
    after, both = new(cards, card), new(cards, card, other)
    go(cards, arrived)
    validated(cards, arrived)
    cards.cards.write(str(arrived), Decide(decision="validation", option="go", note="", seen=seen_of(cards.cards, arrived)), DIRECTOR)
    move(cards, arrived, "integrated")
    move(cards, closed, "closed")
    # what is still waited for first, then what arrived; by number in each
    assert ends(cards, card) == [
        [(to_judge, "director", "framing", []), (closed, "failed", "closed", []), (arrived, "arrived", "Intégrée", [])],
        [(after, "idle", "framing", []), (both, "idle", "framing", [other])],
    ]


@pytest.mark.proves("641:C9")
def test_a_linked_card_delivered_then_archived_stays_arrived_at_both_ends(cards):
    a = new(cards)
    card = new(cards, a)
    after = new(cards, card)
    for c in (a, after):
        move(cards, c, "done")
        cards.cards.set(str(c), Change.archived(on=True, reason="rangée"), DIRECTOR)
    assert [[(o[0], o[1]) for o in end] for end in ends(cards, card)] == [[(a, "arrived")], [(after, "arrived")]]
    assert placed(cards, card).arrived == 1


@pytest.mark.proves("641:C9")
def test_a_board_that_waits_for_nothing_calls_arrived_only_what_reached_a_success_end(world):
    world.define("libre", BOARD.replace('{ blockers = "integrated" }', '{ decision = "framing" }'))
    a, b = (world.cards.create(NewCard(title="x", board="libre")).id for _ in range(2))
    card = world.cards.create(NewCard(title="x", board="libre", blocked_by=[a, b])).id
    world.cards.set(str(b), Change.to_state("done"), DIRECTOR)
    assert [(o.id, o.tone) for o in world.cards.get(str(card)).blocked_by] == [(a, "working"), (b, "arrived")]


@pytest.mark.proves("641:C9")
def test_a_card_s_page_says_it_waits_for_a_linked_card_only_while_its_path_holds_it(cards):
    a = new(cards)
    late = new(cards, a)

    def waited():
        return [o.id for o in cards.cards.get(str(late)).blocked_by if o.waited]

    assert waited() == [a]
    move(cards, late, "closed")
    assert waited() == []
