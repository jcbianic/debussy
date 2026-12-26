"""« Lui redire » (card 188): the answer a steward did not receive is told again to whoever holds the post now, with the body `write` composed
and no new line in the journal. Only an answer told to whom asked (its line keeps `for`) can be told again. Through `Cards`, on an
in-memory ledger."""

import pytest

from debussy.card import Change, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Redire"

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

[[states]]
id = "build"

[[states]]
id = "landing"
steward = "lander"
"""
POST = "stage-rd-landing"


def bodies(w, session):
    return [m.body for m in w.sessions.get(session).messages]


@pytest.fixture
def answered(world):
    """A card in landing whose steward asked, was answered, and is at rest: the card, the steward, the question and the answer."""
    world.define("rd", BOARD)
    card = str(world.cards.create(NewCard(title="Une carte", board="rd")).id)
    world.cards.set(card, Change.to_state("landing"))
    world.cards.sweep()
    lander = Caller("session", world.assignments.get(POST).assignment.current.id)
    question = world.cards.write(card, Write(kind="question", text="Une page ou deux ?"), lander).entry.id
    reply = world.cards.write(card, Write(kind="answer", text="Une seule.", to=question)).entry.id
    world.agent.finish(world.sessions.get(lander.ref).runs[-1].id)
    world.sessions.sweep()
    return card, lander, question, reply


def test_a_lost_answer_told_again_reaches_the_steward_with_the_same_body_and_the_journal_does_not_change(world, answered):
    card, lander, _, reply = answered
    before, lines = bodies(world, lander.ref), world.journal.of(f"card:{card}")
    told = world.cards.tell(card, "", DIRECTOR, None, reply)
    sent = bodies(world, lander.ref)
    assert told.session == lander.ref and len(sent) == len(before) + 1
    assert sent[-1] == before[-1] and "Une seule." in sent[-1]
    assert world.journal.of(f"card:{card}") == lines


def test_a_word_of_the_director_goes_with_the_answer_told_again(world, answered):
    card, lander, _, reply = answered
    world.cards.tell(card, "Tu as bien reçu ?", DIRECTOR, None, reply)
    assert bodies(world, lander.ref)[-1].endswith("\nTu as bien reçu ?")


def test_after_a_relief_the_answer_is_told_again_to_the_new_holder(world, answered):
    card, lander, _, reply = answered
    world.agent.finish(world.sessions.get(lander.ref).runs[-1].id)
    world.sessions.sweep()
    world.boards.stewards.relieve("rd", "stage:landing", "x", "", DIRECTOR)
    new = world.assignments.get(POST).assignment.current.id
    assert new != lander.ref
    told = world.cards.tell(card, "", DIRECTOR, None, reply)
    assert told.session == new and "Une seule." in bodies(world, new)[-1]


def test_a_line_that_is_not_an_answer_told_to_whom_asked_cannot_be_told_again(world, answered):
    card, _, question, _ = answered
    with pytest.raises(DomainError) as refused:
        world.cards.tell(card, "", DIRECTOR, None, question)
    assert refused.value.code == "LINE"
    handler = Caller("session", world.cards.get(card).handler.id)
    line = world.cards.write(card, Write(kind="question", text="Et le reste ?"), handler).entry.id
    handled = world.cards.write(card, Write(kind="answer", text="Rien.", to=line)).entry.id
    with pytest.raises(DomainError) as refused:  # an answer to the handler is the handler's: told as it was
        world.cards.tell(card, "", DIRECTOR, None, handled)
    assert refused.value.code == "LINE"
