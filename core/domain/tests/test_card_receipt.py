"""The receipt of an answer (card 188): what the Director sees after answering a steward's question: the answer sent (`sent`), read when a run
of whoever it was told to starts (`read`), taken up when that one writes on the card (`resumed`), and lost when five minutes go by with
neither, the recipient being out of a run. The recipient is the holder of the post now, after a relief. A question of the handler has no
receipt. Through `Cards`, on an in-memory ledger."""

from debussy.agent import AssignmentTell, Birth
from debussy.card import Ask, Cards, Change, NewCard, Write
from debussy.journal import Entry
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
    world.sessions.sweep()
    (r,) = receipts(world, card)
    run = world.sessions.get(lander.ref).runs[-1]
    assert r.step == "read" and r.read_at == run.started_at and not r.resumed_at


def test_the_answer_is_read_when_the_first_run_since_starts_not_the_last(world):
    card, lander, line = asked(world)
    answer(world, card, line)
    world.sessions.sweep()
    first = world.sessions.get(lander.ref).runs[-1].started_at
    at_rest(world, lander)
    world.at = shifted(first, 60)
    world.sessions.tell(Tell(name=lander.ref, text="encore"))
    world.sessions.sweep()
    assert world.sessions.get(lander.ref).runs[-1].started_at > first
    (r,) = receipts(world, card)
    assert (r.step, r.read_at) == ("read", first)


def test_only_the_first_line_of_the_recipient_after_the_answer_takes_it_up(world):
    card, lander, line = asked(world)  # the question is a line of its own, before the answer
    answer(world, card, line)
    world.cards.write(card, Write(kind="note", text="Je continue."), Caller("session", world.cards.get(card).handler.id))
    assert [(r.resumed_at, r.said) for r in receipts(world, card)] == [("", "")]
    said = world.cards.write(card, Write(kind="note", text="Je reprends."), lander).entry
    world.at = shifted(said.at, 60)
    world.cards.write(card, Write(kind="note", text="J'ai fini."), lander)
    assert [(r.resumed_at, r.said) for r in receipts(world, card)] == [(said.at, "Je reprends.")]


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


def test_an_agent_of_another_owner_than_the_board_has_the_receipt_of_what_it_asked(world):
    world.define("ac", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="ac")).id)
    asking = []
    for name in ("aide-1", "aide-2"):
        aide = world.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role="aide", owner="director", cwd="/w")), DIRECTOR)
        line = world.cards.write(card, Write(kind="question", text="Une page ou deux ?"), Caller("session", aide.session)).entry.id
        answer(world, card, line)
        asking.append((line, aide.session))
    assert [(r.to, r.recipient) for r in receipts(world, card)] == asking


def test_an_answer_whose_author_is_no_longer_known_has_no_receipt(world):
    card, _, line = asked(world)
    with world.cards._store.transaction():
        gone = {"to": str(line), "for": "assignment:9999"}
        world.journal.write(Entry(f"card:{card}", world.clock(), DIRECTOR, "answer", "Une seule.", data=gone, state="landing"))
    assert receipts(world, card) == []


def test_a_demand_is_told_to_no_one_even_when_an_agent_has_the_name_of_its_step(world):
    asking = BOARD.replace('handler = "card-handler"\n', 'handler = "card-handler"\n[[types.artifacts]]\nid = "plan"\nlabel = "Le plan"\n')
    world.define("ac", asking.replace('steward = "lander"\n', 'demandable = ["plan"]\n'))
    world.assignments.tell(AssignmentTell(name="landing", text="x", birth=Birth(role="aide", owner="director", cwd="/w")), DIRECTOR)
    card = str(world.cards.create(NewCard(title="Une carte", board="ac", ask=Ask(required=["plan"]))).id)
    assert [e.data["for"] for e in world.journal.of(f"card:{card}") if e.kind == "demand"] == ["landing"]  # the step it is asked for
    assert receipts(world, card) == []


def test_the_receipts_are_read_in_as_many_statements_whatever_the_cards_and_their_answers(world):
    def statements(cards: int, answers: int) -> list[int]:
        w = type(world)()
        w.define("ac", BOARD)
        made = [str(w.cards.create(NewCard(title=f"Carte {i}", board="ac")).id) for i in range(cards)]
        for card in made:
            w.cards.set(card, Change.to_state("landing"))
        w.cards.sweep()
        lander = Caller("session", w.assignments.get(POST).assignment.current.id)
        for card in made * answers:
            answer(w, card, w.cards.write(card, Write(kind="question", text="Une page ou deux ?"), lander).entry.id)
        took = []
        for _ in ("its cards just moved", "nothing moved since"):
            with w.ledger.metered() as m:
                on = w.cards.reads.on_board("ac")
            took.append(int(m.statements))
        assert [len(p.answered) for col in on.columns for s in col.states for p in s.cards] == [answers] * cards
        w.close()
        return took

    assert statements(1, 1) == statements(4, 3)  # before: one more an answer, whatever had moved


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
