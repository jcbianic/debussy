"""A decision is taken on a reading (ADR 0102): `Decide.seen` is the last place of the journal the Director read, and a line that changes
the gate since (`journal.GATE`: a decision, a state, a deposit, a demand, a reply, a line that answers another) refuses it, `STALE`,
before the board is asked. What does not change the gate (a progress, a comment, a message, a question) lets it through. Through
the interface, on an in-memory ledger."""

import pytest
from pydantic import ValidationError

from conftest import seen_of
from debussy.card import Answer, Ask, Change, Decide, NewCard, Progress, Write
from debussy.card.model import owner
from debussy.kernel.caller import DIRECTOR, Caller, director
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Stale"

[[types]]
id = "idea"
handler = "card-handler"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.artifacts]]
id = "shots"
label = "Les captures"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]

[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"

[[types.journal]]
id = "answer"
label = "Réponse du Directeur"
by = "director"
answers = "question"

[[types.journal]]
id = "gloss"
label = "Glose"
answers = "question"

[[types.journal]]
id = "phase"
label = "Phase"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
demandable = ["shots"]

[[states]]
id = "review"
from = ["build"]
"""

QUESTIONS = '[[questions]]\nid = "mobile"\ntext = "Garder la colonne ?"\ncontext = "Pourquoi."\noptions = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]\n'
HANDLER = Caller("session", "id-0001")
ALICE, BOB = director("alice"), director("bob")


@pytest.fixture
def stale(world, tmp_path):
    world.define("stale", BOARD)
    world.cards.create(NewCard(title="Une carte", board="stale"))
    put(world, tmp_path, "framing", "c.md")
    return world


def put(w, tmp_path, type, name, body="x"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposits.deposit("1", type, [f], HANDLER)[0]


def code(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def go(w, seen, caller=DIRECTOR, option="go", **kw):
    return w.cards.write("1", Decide(decision="framing", option=option, seen=seen, **kw), caller)


def test_a_decision_without_seen_is_not_a_decision():
    with pytest.raises(ValidationError):
        Decide(decision="framing", option="go")  # type: ignore[call-arg]
    with pytest.raises(ValidationError):
        Decide(decision="framing", option="go", seen=0)


def test_the_card_says_what_was_seen_and_where_the_gate_stands(stale):
    d = stale.cards.get("1")
    assert d.seen == d.journal[-1].id and d.gate <= d.seen
    assert d.gate == next(x.id for x in reversed(d.journal) if x.kind == "artifact")  # the deposit changed the gate


def test_a_decision_on_a_fresh_reading_is_taken_and_keeps_what_it_saw(stale):
    seen = seen_of(stale.cards, 1)
    go(stale, seen, ALICE)
    [line] = [x for x in stale.journal.of(owner(1)) if x.kind == "decision"]
    assert line.data["seen"] == str(seen) and line.actor == ALICE


def test_two_decisions_on_the_same_reading_the_second_is_stale_and_the_journal_does_not_move(stale):
    seen = seen_of(stale.cards, 1)
    go(stale, seen, ALICE)
    before = stale.cards.get("1").journal
    assert code(lambda: go(stale, seen, BOB, option="revise", note="Non.")) == (Kind.REFUSED, "STALE")
    assert stale.cards.get("1").journal == before


def test_a_stale_refusal_names_the_line_that_passed_and_who_wrote_it(stale):
    seen = seen_of(stale.cards, 1)
    go(stale, seen, ALICE)
    with pytest.raises(DomainError) as e:
        go(stale, seen, BOB)
    why = e.value.why
    assert "alice" in why and "Go" in why and f"ligne {seen_of(stale.cards, 1)}" in why and f"ligne {seen}" in why


def test_a_decision_already_taken_by_a_peer_answers_stale_before_the_board_is_asked(stale):
    seen = seen_of(stale.cards, 1)
    go(stale, seen)
    assert code(lambda: go(stale, seen, option="inconnue"))[1] == "STALE"  # the board alone would say the option is unknown


def test_the_decision_after_a_fresh_reading_goes_on_being_judged_by_the_board(stale):
    assert code(lambda: go(stale, seen_of(stale.cards, 1), option="inconnue")) == (Kind.INVALID, "OPTION")


def passed_state(w, tmp_path):
    w.cards.set("1", Change.to_state("build"), HANDLER)


def passed_artifact(w, tmp_path):
    put(w, tmp_path, "shots", "s.png")


def passed_demand(w, tmp_path):
    w.cards.write("1", Ask(required=["shots"], to="build"))


def passed_reply(w, tmp_path):
    q = put(w, tmp_path, "questions", "q.toml", QUESTIONS)
    w.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)


def passed_answer(w, tmp_path):
    q = w.cards.write("1", Write(kind="question", text="Une page ?"), HANDLER).entry
    w.cards.write("1", Write(kind="answer", text="Une.", to=q.id), DIRECTOR)


@pytest.mark.parametrize("passed", [passed_artifact, passed_demand, passed_reply, passed_answer])
def test_a_line_that_changes_the_gate_after_seen_refuses_the_decision(stale, tmp_path, passed):
    seen = seen_of(stale.cards, 1)
    passed(stale, tmp_path)
    assert code(lambda: go(stale, seen)) == (Kind.REFUSED, "STALE")


def test_a_state_line_alone_after_seen_refuses_the_decision(stale):
    go(stale, seen_of(stale.cards, 1))  # the green verdict lets the card enter build; the reading below is taken after it
    seen = seen_of(stale.cards, 1)
    stale.cards.set("1", Change.to_state("build"), HANDLER)
    assert [x.kind for x in stale.cards.get("1").journal if x.id > seen] == ["state"]  # the state is the only line that passed
    assert code(lambda: go(stale, seen)) == (Kind.REFUSED, "STALE")


def test_an_answer_a_handler_writes_to_a_line_changes_no_gate(stale):
    q = stale.cards.write("1", Write(kind="question", text="Une page ?"), HANDLER).entry
    seen = seen_of(stale.cards, 1)
    stale.cards.write("1", Write(kind="gloss", text="Une.", to=q.id), HANDLER)
    assert stale.cards.get("1").gate < seen + 1 and go(stale, seen).taken


def test_a_decision_read_beyond_the_journal_is_invalid(stale):
    assert code(lambda: go(stale, seen_of(stale.cards, 1) + 1)) == (Kind.INVALID, "SEEN")


def said_progress(w, tmp_path):
    w.cards.write("1", Progress(text="Je lis le cadrage."), HANDLER)


def said_question(w, tmp_path):
    w.cards.write("1", Write(kind="question", text="Une page ?"), HANDLER)


def said_phase(w, tmp_path):
    w.cards.write("1", Write(kind="phase", text="Début."), HANDLER)


def said_message(w, tmp_path):
    w.cards.tell("1", "Où en es-tu ?")


def said_free(w, tmp_path):
    put(w, tmp_path, "free:note", "n.md")  # a free deposit belongs to no gate (card 340)


@pytest.mark.parametrize(
    "said", [pytest.param(said_free, marks=pytest.mark.proves("340:C7")), said_progress, said_phase, said_message]  # a question that waits shuts the gate (544): not a line that changes none
)
def test_a_line_that_does_not_change_the_gate_lets_the_decision_through(stale, tmp_path, said):
    seen = seen_of(stale.cards, 1)
    said(stale, tmp_path)
    assert go(stale, seen).taken.green
