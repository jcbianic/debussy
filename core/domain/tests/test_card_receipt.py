"""The receipt of an answer (card 188): what the Director sees after answering a steward's question: the answer sent (`sent`), read when a run
of whoever it was told to starts (`read`), taken up when that one writes on the card (`resumed`), and lost when five minutes go by with
neither, the recipient being out of a run. The recipient is the holder of the post now, after a relief. A question of the handler has no
receipt. Through `Cards`, on an in-memory ledger."""

from debussy.card import Cards, Change, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import shifted
from debussy.session import Start, Tell

BOARD = """
[board]
name = "Accusé"

[[types]]
id = "work"
handler = "card-handler"

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
answers = "question"

[[types.journal]]
id = "note"
label = "Note"
by = "session"

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
"""
POST = "stage-ac-landing"


def at_rest(w, who):
    """The steward's run is over: it waits for what it is told."""
    w.agent.finish(w.sessions.get(who.ref).runs[-1].id)
    w.sessions.sweep()


def asked(world):
    """A card in landing, its steward at rest after a question; returns the card, the steward as a caller, the question's place."""
    world.define("ac", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="ac")).id)
    world.cards.set(card, Change.to_state("landing"))
    world.cards.sweep()
    lander = Caller("session", world.assignments.get(POST).assignment.current.id)
    line = world.cards.write(card, Write(kind="question", text="Une page ou deux ?"), lander).entry.id
    at_rest(world, lander)
    return card, lander, line


def full(world):
    """Session's capacity is full: no run starts, a message waits for its place."""
    for name in "abcd":
        world.sessions.tell(Tell(name=name, text="x", start=Start(cwd="/w")))


def answer(world, card, line):
    return world.cards.write(card, Write(kind="answer", text="Une seule.", to=line))


def receipts(world, card):
    on = world.cards.reads.on_board("ac")
    (placed,) = (p for col in on.columns for s in col.states for p in s.cards if p.card.id == int(card))
    return placed.answered


def test_an_answer_just_given_is_sent_and_lost_five_minutes_later(world):
    card, lander, line = asked(world)
    full(world)
    given = answer(world, card, line).entry
    (r,) = receipts(world, card)
    assert (r.step, r.line, r.to, r.recipient, r.at) == ("sent", given.id, line, lander.ref, given.at)
    assert r.lost_at == shifted(given.at, 300) and not r.read_at and not r.resumed_at and not r.until


def test_the_recipient_starting_a_run_has_read_it(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()  # the message is taken: a run starts
    (r,) = receipts(world, card)
    run = world.sessions.get(lander.ref).runs[-1]
    assert r.step == "read" and r.read_at == run.started_at and not r.resumed_at


def test_the_recipient_writing_on_the_card_has_resumed_and_the_receipt_ends_five_minutes_after(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()
    said = world.cards.write(card, Write(kind="note", text="Une seule page, je reprends."), lander).entry
    (r,) = receipts(world, card)
    assert (r.step, r.resumed_at, r.said) == ("resumed", said.at, "Une seule page, je reprends.")
    assert r.until == shifted(said.at, 300) and not r.lost_at


def test_five_minutes_later_with_the_recipient_at_rest_the_answer_is_lost(world):
    card, _, line = asked(world)
    full(world)
    given = answer(world, card, line).entry
    world.at = shifted(given.at, 360)
    (r,) = receipts(world, card)
    assert r.step == "sent" and r.lost_at and r.lost_at <= world.at


def test_a_recipient_in_a_run_loses_nothing(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()
    (r,) = receipts(world, card)
    assert world.sessions.states([lander.ref])[lander.ref].live and r.lost_at == ""


def test_the_answer_to_the_handler_s_question_has_no_receipt(world):
    world.define("ac", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="ac")).id)
    handler = Caller("session", world.cards.get(card).handler.id)
    line = world.cards.write(card, Write(kind="question", text="Et le reste ?"), handler).entry.id
    answer(world, card, line)
    assert receipts(world, card) == []


def test_after_a_relief_the_receipt_follows_the_new_holder(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()
    at_rest(world, lander)
    world.boards.relieve_steward("ac", "stage:landing", "x", "", DIRECTOR)
    new = world.assignments.get(POST).assignment.current.id
    assert new != lander.ref
    world.sessions.sweep()
    (r,) = receipts(world, card)
    assert r.recipient == new
    world.cards.write(card, Write(kind="note", text="Repris."), Caller("session", new))
    assert [x.step for x in receipts(world, card)] == ["resumed"]


def test_what_awaits_the_director_lists_the_receipt_until_it_ends_or_its_card_is_archived(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()
    resumed = world.cards.write(card, Write(kind="note", text="Repris."), lander).entry
    (listed,) = world.cards.reads.awaiting("ac").answered
    assert listed.card.id == int(card) and listed.receipt.step == "resumed"
    world.at = shifted(resumed.at, 301)
    assert world.cards.reads.awaiting("ac").answered == [] and receipts(world, card) == []
    world.at = shifted(resumed.at, 10)
    assert len(world.cards.reads.awaiting("ac").answered) == 1
    world.cards.set(card, Change.archived())
    assert world.cards.reads.awaiting("ac").answered == []


def test_awaiting_says_again_what_it_said_while_the_ledger_has_not_moved_and_the_clock_is_near(world):
    card, _, line = asked(world)
    world.at = "2026-11-08T10:00:00Z"
    first = world.cards.reads.awaiting("ac")
    assert world.cards.reads.awaiting("ac") is first
    world.at = shifted(world.at, Cards.AWAITING_AGE_S + 1)
    assert world.cards.reads.awaiting("ac") is not first
    again = world.cards.reads.awaiting("ac")
    answer(world, card, line)
    assert world.cards.reads.awaiting("ac") is not again
