"""`Cards` and the lines of a journal that wait for an answer (ADR 0024, D13): a kind its type declares may answer another
(`answers`); a line of the answered kind waits until a line of an answering kind names it by its place in the journal (`to`). It counts
among what awaits the Director when he may write the answer, and makes the card `awaits`; the answer is told to the orchestrator like
any line. Distinct from a questionnaire's answers (`Cards.answer`, ADR 0025). Through the interface, on an in-memory ledger shared with
`Sessions` and `Boards`."""

import pytest
from pydantic import ValidationError

from debussy.card import Decide, NewCard, Write
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind
from debussy.session import Start, Tell

ASK = """
[board]
name = "Ask"

[[types]]
id = "idea"
label = "Idée"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
by = "director"
options = [{ id = "go", label = "Go", green = true }]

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
id = "phase"
label = "Phase"

[types.orchestrator]
instructions = "Fais avancer la carte."

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""

# the same, but a session answers (the Director may not): « Avis d'une session »
ADVICE = ASK.replace('label = "Réponse du Directeur"\nby = "director"', 'label = "Avis"\nby = "session"')

ORCHESTRATOR = Caller("session", "id-0001")  # the first session of the world: the orchestrator of the first card
BOB = Caller("session", "id-0002")  # another session (`helper`)


@pytest.fixture
def ask(world):
    world.define("ask", ASK)
    world.define("advice", ADVICE)
    world.define("late", ASK + "\n[activity]\nlate = 1\n")
    return world


def new(w, board="ask", title="Un tableau"):
    return str(w.cards.create(NewCard(title=title, board=board)).id)


def put(w, c, text="Une page ou deux ?", kind="question", caller=ORCHESTRATOR, to=0):
    return w.cards.write(c, Write(kind=kind, text=text, to=to), caller)


def placed(w, c, board="ask"):
    """The card as its board shows it."""
    on = w.cards.on_board(board)
    return next(p for col in on.columns for s in col.states for p in s.cards if str(p.card.id) == c)


def kind_of(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def tick(w, minutes):
    """The world's clock moves on: one second a reading."""
    for _ in range(minutes * 60):
        w.clock()


def deposit(w, c, tmp_path):
    f = tmp_path / "cadrage.md"
    f.write_text("le cadrage")
    return w.cards.deposit(c, "framing", f, ORCHESTRATOR)


# ---- what waits


def test_a_line_the_director_may_answer_makes_the_card_await_him_until_it_is_answered(ask):
    c = new(ask)
    assert ask.cards.get(c).activity.word == "running" and ask.cards.get(c).waiting == []
    q = put(ask, c, "  Une page ou deux ?  ").entry
    d = ask.cards.get(c)
    [line] = d.waiting
    assert (line.id, line.kind, line.label, line.text, line.at, line.actor, line.actor_name) == (
        q.id,
        "question",
        "Question au Directeur",
        "Une page ou deux ?",
        q.at,
        "id-0001",
        "card-1",
    )
    assert (line.by, [(k.id, k.label, k.by, k.answers) for k in line.answerable]) == (
        "director",
        [("answer", "Réponse du Directeur", "director", "question")],
    )
    assert [k.id for k in d.writable] == ["phase"]  # an answer is written through the line it answers, not on its own
    assert (d.activity.word, d.activity.since) == ("awaits", q.at)  # its orchestrator runs: the Director comes first
    assert (placed(ask, c).activity.word, placed(ask, c).activity.since) == ("awaits", q.at)  # the board draws the same word
    answered = put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert (answered.entry.kind, answered.entry.to, answered.entry.text) == ("answer", q.id, "Une seule.")
    assert ask.cards.get(c).waiting == [] and ask.cards.get(c).activity.word == "running"
    assert placed(ask, c).activity.word == "running"


def test_the_answer_is_told_to_the_orchestrator_like_any_line_written_by_another(ask):
    c = new(ask)
    q = put(ask, c).entry
    answered = put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert answered.told == "queued"
    body = ask.sessions.get("card-1").messages[-1].body
    assert body.startswith(f"Au journal de ta carte 1 « Un tableau », Réponse du Directeur (à la ligne {q.id}) :\nUne seule.")
    assert "Relis-la : `debussy card show --id 1`." in body
    again = put(ask, c, "Un autre.", kind="question")
    assert again.told == ""  # written by the orchestrator itself: not told to it


def test_a_line_the_director_may_not_answer_does_not_await_him(ask):
    c = new(ask, "advice")
    q = put(ask, c).entry
    d = ask.cards.get(c)
    [line] = d.waiting
    assert (line.id, line.by, line.answerable) == (q.id, "session", [])  # the card says it waits, and for whom
    assert d.activity.word == "running" and placed(ask, c, "advice").activity.word == "running"
    helper = ask.sessions.tell(Tell(name="helper", text="x", start=Start(cwd="/w")))
    assert helper.name == "helper"
    advised = put(ask, c, "Une seule.", kind="answer", caller=BOB, to=q.id)  # a session answers: told to the orchestrator
    assert advised.told == "queued" and ask.cards.get(c).waiting == []
    q2 = put(ask, c, "Et la suite ?").entry
    assert put(ask, c, "La suite.", kind="answer", caller=ORCHESTRATOR, to=q2.id).told == ""  # not told to the one who wrote it


def test_a_waiting_line_counts_next_to_the_decisions_since_the_earliest_of_them(ask, tmp_path):
    c = new(ask)
    q = put(ask, c).entry
    first = deposit(ask, c, tmp_path)
    assert q.at < first.at
    assert (ask.cards.get(c).activity.word, ask.cards.get(c).activity.since) == ("awaits", q.at)
    ask.cards.decide(c, Decide(decision="framing", option="go"))  # the decision is taken: the question still waits
    a = placed(ask, c).activity
    assert (a.word, a.since) == ("awaits", q.at)
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert ask.cards.get(c).activity.word == "running"
    later = put(ask, c, "Et ensuite ?").entry
    deposit(ask, c, tmp_path)  # a decision awaits again, after the question: the question dates the wait
    assert ask.cards.get(c).activity.since == later.at


def test_the_boards_threshold_makes_a_waiting_line_late(ask):
    c, quiet = new(ask, "late"), new(ask)
    q = put(ask, c).entry
    put(ask, quiet)
    assert not ask.cards.get(c).activity.late
    tick(ask, 1)
    assert ask.cards.get(c).activity.late and placed(ask, c, "late").activity.late
    assert not ask.cards.get(quiet).activity.late  # its board sets no threshold
    put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, to=q.id)
    assert not ask.cards.get(c).activity.late  # it no longer awaits


def test_an_archived_card_awaits_nothing(ask):
    c = new(ask)
    put(ask, c)
    ask.cards.archive(c)
    assert ask.cards.get(c).waiting == [] and ask.cards.get(c).activity.word != "awaits"
    assert kind_of(lambda: put(ask, c, "x", kind="answer", caller=DIRECTOR, to=1)) == (Kind.REFUSED, "ARCHIVED")


def test_a_card_whose_type_declares_no_answer_waits_for_none(ask):
    ask.add_board("plain", "todo")
    c = new(ask, "plain")
    assert ask.cards.get(c).waiting == [] and ask.cards.get(new(ask, "")).waiting == []  # nor does a card on no board


# ---- the refusals


def test_an_answer_names_a_line_of_the_kind_it_answers_that_waits(ask):
    c = new(ask)
    q = put(ask, c).entry
    note = put(ask, c, "Je lis.", kind="phase").entry
    answer = lambda **kw: put(ask, c, "Une seule.", kind="answer", caller=DIRECTOR, **kw)  # noqa: E731
    assert kind_of(lambda: answer()) == (Kind.INVALID, "TO")  # it names nothing
    assert kind_of(lambda: answer(to=note.id)) == (Kind.NOT_FOUND, "TO")  # a line, but not of the kind it answers
    assert kind_of(lambda: answer(to=999)) == (Kind.NOT_FOUND, "TO")  # no line
    answer(to=q.id)
    assert kind_of(lambda: answer(to=q.id)) == (Kind.REFUSED, "ANSWERED")  # one answer to a line
    assert [w.id for w in ask.cards.get(c).waiting] == []
    assert len([e for e in ask.cards.get(c).journal if e.kind == "answer"]) == 1  # the refusals wrote nothing


def test_the_refusal_says_which_lines_wait(ask):
    c = new(ask)
    first, second = put(ask, c, "Une ?").entry, put(ask, c, "Deux ?").entry
    put(ask, c, "Une.", kind="answer", caller=DIRECTOR, to=first.id)
    with pytest.raises(DomainError) as e:
        put(ask, c, "Encore.", kind="answer", caller=DIRECTOR, to=first.id)
    assert e.value.why == f"la ligne {first.id} « Question au Directeur » a déjà sa réponse (celles qui attendent : {second.id})"


def test_a_line_that_answers_nothing_takes_no_place_to_name(ask):
    c = new(ask)
    q = put(ask, c).entry
    assert kind_of(lambda: put(ask, c, "Je lis.", kind="phase", to=q.id)) == (Kind.INVALID, "TO")
    assert kind_of(lambda: put(ask, c, "Encore ?", kind="question", to=q.id)) == (Kind.INVALID, "TO")
    assert [e.kind for e in ask.cards.get(c).journal][-1] == "question"  # only the first question was written


def test_an_answer_keeps_the_rules_of_a_line_who_writes_it_and_what_it_says(ask):
    c = new(ask)
    q = put(ask, c).entry
    assert kind_of(lambda: put(ask, c, "x", kind="answer", caller=ORCHESTRATOR, to=q.id)) == (Kind.REFUSED, "NOT_YOURS")
    assert kind_of(lambda: put(ask, c, " ", kind="answer", caller=DIRECTOR, to=q.id)) == (Kind.INVALID, "TEXT")
    with pytest.raises(ValidationError):
        Write(kind="answer", text="x", to=-1)


def test_the_orchestrator_is_told_how_to_name_the_line_it_answers(ask):
    c = new(ask)
    [first] = ask.sessions.get(f"card-{c}").messages
    assert (
        "- `answer` Réponse du Directeur, écrit par le Directeur seul : répond à `question` (`--to` : la place de la ligne)" in first.body
    )
    assert "- `question` Question au Directeur, écrit par une session seule : attend une réponse (`answer`)" in first.body
    assert "[--to <n>]" in first.body
