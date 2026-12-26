"""To whom the Director's answer goes (card 188, ADR 0040 amended): to whoever asked, not to the card's handler by default. A stage steward
that asked is told by its post (the holder now, after a relief), another agent by its assignment; a question the handler or its delegations
asked, or one whose author is unknown, is told to the handler as before. The line keeps its decision (`for`). Through `Cards`, on an
in-memory ledger."""

import pytest

from debussy.agent import AssignmentTell, Birth
from debussy.card import Change, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller

BOARD = """
[board]
name = "Réponse"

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
POST = "stage-re-landing"


@pytest.fixture
def card(world):
    world.define("re", BOARD)
    return str(world.cards.create(NewCard(title="Une carte", board="re")).id)


def play(w, role, owner, name):
    """An assignment of `role` owned by `owner`, and its session as the caller it is."""
    told = w.assignments.tell(AssignmentTell(name=name, text="x", birth=Birth(role=role, owner=owner, cwd="/w")), DIRECTOR)
    return Caller("session", told.session)


def steward(w, card):
    """The stage steward of landing, born by the card's entering it, as the caller its session is."""
    w.cards.set(card, Change.to_state("landing"))
    w.cards.sweep()
    return Caller("session", w.assignments.get(POST).assignment.current.id)


def bodies(w, session):
    return [m.body for m in w.sessions.get(session).messages]


def ask(w, card, who):
    return w.cards.write(card, Write(kind="question", text="Une page ou deux ?"), who).entry.id


def reply(w, card, line):
    return w.cards.write(card, Write(kind="answer", text="Une seule.", to=line))


def handler(w, card):
    return w.cards.get(card).handler.name


def test_the_answer_goes_to_the_stage_steward_that_asked_and_not_to_the_handler(world, card):
    lander = steward(world, card)
    line = ask(world, card, lander)
    before = bodies(world, handler(world, card))  # the question itself still reaches it: another card's matter
    done = reply(world, card, line)
    assert done.told == "queued" and "Une seule." in bodies(world, lander.ref)[-1]
    assert bodies(world, handler(world, card)) == before


def test_after_a_relief_of_the_post_the_new_holder_is_told_the_answer(world, card):
    lander = steward(world, card)
    line = ask(world, card, lander)
    world.agent.finish(world.sessions.get(lander.ref).runs[-1].id)
    world.sessions.sweep()
    world.boards.stewards.relieve("re", "stage:landing", "x", "", DIRECTOR)
    new = world.assignments.get(POST).assignment.current.id
    assert new != lander.ref
    reply(world, card, line)
    assert "Une seule." in bodies(world, new)[-1] and "Une seule." not in " ".join(bodies(world, lander.ref))


def test_an_agent_that_holds_no_stage_post_is_told_by_its_assignment(world, card):
    recruit = play(world, "recruit", "board:re", "recrue-1")
    line = ask(world, card, recruit)
    before = bodies(world, handler(world, card))
    reply(world, card, line)
    assert "Une seule." in bodies(world, recruit.ref)[-1]
    assert bodies(world, handler(world, card)) == before


def test_a_question_of_a_delegation_of_the_handler_is_told_to_the_handler(world, card):
    key = world.assignments.list(owner=f"card:{card}").assignments[0].id
    helper = play(world, "reviewer", f"assignment:{key}", "revue")
    done = reply(world, card, ask(world, card, helper))
    assert done.told == "queued" and "Une seule." in bodies(world, handler(world, card))[-1]
    assert "Une seule." not in " ".join(bodies(world, helper.ref))


def test_a_question_whose_author_is_unknown_is_told_to_the_handler(world, card):
    done = reply(world, card, ask(world, card, Caller("session", "id-9999")))
    assert done.told == "queued" and "Une seule." in bodies(world, handler(world, card))[-1]


def test_a_stage_steward_switched_off_is_told_all_the_same(world, card):
    lander = steward(world, card)
    line = ask(world, card, lander)
    world.boards.stewards.switch("re", "stage:landing", False)
    reply(world, card, line)
    assert "Une seule." in bodies(world, lander.ref)[-1]


def test_the_answer_line_keeps_whom_it_was_sent_to(world, card):
    lander = steward(world, card)
    line = reply(world, card, ask(world, card, lander)).entry.id
    handled = reply(world, card, ask(world, card, Caller("session", "id-9999"))).entry.id
    data = {e.id: e.data for e in world.journal.of(f"card:{card}")}
    assert data[line]["for"] == world.assignments.get(POST).assignment.key and "for" not in data[handled]
