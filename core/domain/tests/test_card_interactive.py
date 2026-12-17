"""An interactive deposit suspends the verdict (card 20): a questionnaire always, a prototype when it is deposited with the flag. The
decision on a framing is not awaited while an interactive deposit waits for its answer, nor until the pieces were deposited again after
it. Through `Cards`, on an in-memory ledger; the grammar's `interactive` is read through `Boards`."""

import pytest

from conftest import seen_of
from debussy.card import Answer, Decide, NewCard, Write
from debussy.cycle import Facts
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, Kind

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "framing"
label = "Le cadrage"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[types.artifacts]]
id = "maquette"
label = "La maquette"
form = "prototype"
interactive = "optional"

[[types.artifacts]]
id = "notes"
label = "Les notes"

[[types.decisions]]
id = "framing"
label = "Verdict de cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }]

[[types.journal]]
id = "prototype-answer"
label = "Retour sur le prototype"
by = "director"

[[states]]
id = "framing"

[[states]]
id = "build"
when = { decision = "framing" }
"""

QUESTIONS = """
[[questions]]
id = "mobile"
text = "Garder la colonne ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]

[[questions]]
id = "sort"
text = "Quel tri ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "activity", label = "Activité" }, { id = "created", label = "Création" }]
"""

PAGE = "<!doctype html><title>Trois variantes</title>"
HANDLER = Caller("session", "id-0001")


@pytest.fixture
def card(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def put(w, type, tmp_path, name, body="x", **kw):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposits.deposit("1", type, [f], HANDLER, **kw)[0]


def awaited(w):
    return [x.id for x in w.cards.get("1").awaited]


def answer(w, artifact, question):
    w.cards.write("1", Answer(artifact=artifact, question=question, option="keep" if question == "mobile" else "activity"), DIRECTOR)


def refused(fn):
    with pytest.raises(DomainError) as e:
        fn()
    return e.value.kind, e.value.code


def test_a_questionnaire_with_no_answer_suspends_the_verdict(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    assert awaited(card) == ["framing"]
    put(card, "questions", tmp_path, "q.toml", QUESTIONS)  # implicitly interactive: the type is
    assert awaited(card) == []


def test_answered_and_the_framing_deposited_again_the_verdict_is_awaited(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    assert awaited(card) == []  # one question left
    answer(card, q.id, "sort")
    assert awaited(card) == []  # the answer opens nothing: the framing was deposited before the questionnaire
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]


THIRD = """
[[questions]]
id = "density"
text = "Quelle densité ?"
context = "Ce qui est demandé, et ce qui change selon l option."
options = [{ id = "tight", label = "Serrée" }, { id = "loose", label = "Aérée" }]
"""


def test_a_new_questionnaire_that_opens_a_question_suspends_the_verdict_again_until_the_framing_is_deposited_after_it(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]
    q2 = put(card, "questions", tmp_path, "q2.toml", QUESTIONS + THIRD)  # one more question: it waits for its answer
    assert awaited(card) == []
    card.cards.write("1", Answer(artifact=q2.id, question="density", option="tight"), DIRECTOR)
    assert awaited(card) == []  # answered, but the framing predates the answer
    put(card, "framing", tmp_path, "cadrage-v3.md")
    assert awaited(card) == ["framing"]


def test_a_questionnaire_deposited_again_with_nothing_open_leaves_the_framing_awaited(card, tmp_path):
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    put(card, "framing", tmp_path, "cadrage.md")
    assert awaited(card) == ["framing"]
    put(card, "questions", tmp_path, "q2.toml", QUESTIONS)  # identical: every answer stands, nothing is asked
    assert awaited(card) == ["framing"]
    assert card.cards.get("1").activity.word == "awaits"


@pytest.mark.parametrize(
    ("first", "body", "questions"),
    [("questions", QUESTIONS, ("mobile", "sort")), ("framing", QUESTIONS + THIRD, ("mobile", "sort", "density"))],
    ids=["questionnaire then framing (two questions)", "framing then questionnaire (three questions)"],
)
def test_a_handler_that_deposits_its_questionnaire_and_framing_again_after_each_send_gets_the_verdict_after_the_first_send(
    card, tmp_path, first, body, questions
):
    def deposit_both(n):
        order = (("questions", body, f"q{n}.toml"), ("framing", "x", f"cadrage{n}.md"))
        return [put(card, t, tmp_path, name, b) for t, b, name in (order if first == "questions" else order[::-1])]

    placed = deposit_both(1)
    q = next(p for p in placed if p.type == "questions")
    assert awaited(card) == []
    for name in questions:
        card.cards.write(
            "1", Answer(artifact=q.id, question=name, option={"mobile": "keep", "sort": "activity", "density": "tight"}[name]), DIRECTOR
        )
    deposit_both(2)  # the handler's answer to the send: the same pieces, deposited again
    assert awaited(card) == ["framing"]
    assert card.cards.get("1").activity.word == "awaits"


def test_a_prototype_with_the_flag_suspends_the_verdict_until_a_choice_or_a_note(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    assert awaited(card) == []
    card.cards.write("1", Write(kind="prototype-answer", text="Garde la variante B."), DIRECTOR)
    assert awaited(card) == []  # the framing predates the prototype
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]


def test_a_choice_on_a_questionnaire_is_a_prototype_s_answer_too(card, tmp_path):
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    put(card, "framing", tmp_path, "cadrage.md")
    assert awaited(card) == []  # the prototype waits
    answer(card, q.id, "mobile")  # a choice, after the prototype
    assert awaited(card) == []  # the choice makes the framing stale
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]


def test_a_prototype_with_no_flag_suspends_nothing(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    put(card, "maquette", tmp_path, "m.html", PAGE)
    assert awaited(card) == ["framing"]


def test_the_flag_is_refused_on_a_type_that_is_never_interactive_and_accepted_on_the_others(card, tmp_path):
    assert refused(lambda: put(card, "notes", tmp_path, "n.md", interactive=True)) == (Kind.INVALID, "INTERACTIVE")
    assert refused(lambda: put(card, "framing", tmp_path, "c.md", interactive=True)) == (Kind.INVALID, "INTERACTIVE")
    assert card.cards.get("1").artifacts == []  # nothing was kept
    assert put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True).id
    assert put(card, "questions", tmp_path, "q.toml", QUESTIONS, interactive=True).id  # redundant, not refused


@pytest.mark.parametrize("line", ['interactive = "sometimes"', "interactive = true"])
def test_an_invalid_interactive_is_refused_by_the_grammar(world, line):
    with pytest.raises(DomainError, match="never, optional ou always") as e:
        world.boards.check(BOARD.replace('interactive = "optional"', line))
    assert e.value.code == "DEFINITION"


def test_the_grammar_says_what_each_type_does(world):
    world.define("self", BOARD)
    cards = world.boards.cycles("self").cards
    shown = {a: cards.artifact(Facts(type="work"), a).interactive for a in ("framing", "questions", "maquette", "notes")}
    assert shown == {"framing": "never", "questions": "always", "maquette": "optional", "notes": "never"}


def test_a_framing_deposited_after_the_questionnaire_is_not_awaited_once_it_is_answered(card, tmp_path):
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    put(card, "framing", tmp_path, "cadrage.md")
    assert awaited(card) == []  # suspended: the questionnaire waits
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    assert awaited(card) == []  # the answers make the framing stale: no verdict until it is deposited again
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]


def test_a_framing_deposited_after_a_prototype_is_not_awaited_once_it_is_answered(card, tmp_path):
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    put(card, "framing", tmp_path, "cadrage.md")
    assert awaited(card) == []
    card.cards.write("1", Write(kind="prototype-answer", text="Plutôt la variante B."), DIRECTOR)
    assert awaited(card) == []
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(card) == ["framing"]


def rest(w):
    """The handler ends its run (and the one an answer started) without depositing anything more."""
    while (run := w.sessions.get("card-1").runs[-1]).status != "done":
        w.agent.finish(run.id)
        w.sessions.sweep()


def waits(w):
    a = w.cards.get("1").activity
    return a.word, a.waits_for, a.waits_on


def listed(w):
    return [x.card.id for x in w.cards.reads.awaiting().cards]


def test_answered_and_the_handler_stopped_without_the_framing_the_card_is_idle_and_says_what_is_due(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    rest(card)
    assert waits(card) == ("idle", "handler", "redéposer « Le cadrage » (antérieur aux réponses)")
    assert listed(card) == []  # the Director is not the one who waits
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert listed(card) == [1]
    assert waits(card)[:2] == ("awaits", "director")
    assert [m.refused != "" for m in card.cards.get("1").moves if m.state == "build"] == [True]
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go"), DIRECTOR)
    assert [m.refused for m in card.cards.get("1").moves if m.state == "build"] == [""]  # the Go opens `build`


def test_the_same_with_a_prototype_and_its_answer(card, tmp_path):
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    put(card, "framing", tmp_path, "cadrage.md")
    card.cards.write("1", Write(kind="prototype-answer", text="Plutôt la variante B."), DIRECTOR)
    rest(card)
    assert waits(card) == ("idle", "handler", "redéposer « Le cadrage » (antérieur aux réponses)")
    assert listed(card) == []
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert listed(card) == [1]
    assert [m.refused != "" for m in card.cards.get("1").moves if m.state == "build"] == [True]
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go"), DIRECTOR)
    assert [m.refused for m in card.cards.get("1").moves if m.state == "build"] == [""]  # the Go opens `build`


def told(w):
    return w.sessions.get("card-1").messages[-1].body


LINE = "Le « Verdict de cadrage » se prendra sur « Le cadrage » déposé après ces réponses."


def test_the_answers_message_ends_with_what_the_verdict_will_be_taken_on(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    assert LINE not in told(card)  # a question is still open: nothing is due yet
    answer(card, q.id, "sort")
    assert LINE in told(card)
    assert told(card).endswith(LINE)


def test_a_prototype_answer_says_it_too(card, tmp_path):
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    put(card, "framing", tmp_path, "cadrage.md")
    card.cards.write("1", Write(kind="prototype-answer", text="Plutôt la variante B."), DIRECTOR)
    assert told(card) == f"Retour sur le prototype : Plutôt la variante B.\n{LINE}"  # the words first, then the line


def test_an_answer_on_a_card_with_no_decision_on_pieces_says_nothing_more(card, tmp_path):
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)  # the framing was never deposited: nothing was made stale
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    assert "se prendra" not in told(card)


def test_a_plan_deposited_before_the_questionnaire_must_be_deposited_again_to_be_covered(world, tmp_path):
    world.define(
        "self",
        BOARD.replace('on = ["framing"]', 'on = ["framing", "notes"]').replace(
            'id = "notes"\nlabel = "Les notes"', 'id = "notes"\nlabel = "Les notes"\noptional = true'
        ),
    )
    world.cards.create(NewCard(title="Le tri", board="self"))
    put(world, "framing", tmp_path, "cadrage.md")
    put(world, "notes", tmp_path, "notes.md")
    q = put(world, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(world, q.id, "mobile")
    answer(world, q.id, "sort")
    put(world, "framing", tmp_path, "cadrage-v2.md")
    assert awaited(world) == []  # the notes predate the questionnaire: the verdict waits for them again
    put(world, "notes", tmp_path, "notes-v2.md")
    assert awaited(world) == ["framing"]


def held(w):
    return [(x.id, [r.kind for r in x.reasons]) for x in w.cards.get("1").held]


def decide(w):
    w.cards.write("1", Decide(seen=seen_of(w.cards, "1"), decision="framing", option="go"), DIRECTOR)


@pytest.mark.proves("544:C5")
@pytest.mark.proves("544:C8")
def test_while_the_verdict_is_suspended_it_is_refused_until_the_pieces_are_there(card, tmp_path):
    put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    assert held(card) == [("framing", ["missing", "question"])]  # no framing deposited, a questionnaire waits
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q2.toml", QUESTIONS)
    assert (awaited(card), held(card)) == ([], [("framing", ["stale", "question"])])
    with pytest.raises(DomainError) as e:
        decide(card)
    assert (e.value.kind, e.value.code) == (Kind.REFUSED, "NOT_RECEIVABLE")
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    assert (awaited(card), held(card)) == ([], [("framing", ["stale"])])  # answered, the framing older than the answers
    put(card, "framing", tmp_path, "cadrage-v2.md")
    assert (awaited(card), held(card)) == (["framing"], [])  # the last piece falls: receivable, no other gesture


def test_a_verdict_receivable_opens_the_state_it_guards(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    put(card, "framing", tmp_path, "cadrage-v2.md")
    decide(card)
    assert held(card) == []  # taken: not asked any more
    assert {m.state: m.refused for m in card.cards.get("1").moves}.get("build") == ""  # the green verdict, fresh, admits it


# ---- the handler at rest is told once what the verdict awaits (card 461, T2)


def nudges(w):
    return [m.body for m in w.sessions.get("card-1").messages if "est au repos" in m.body]


@pytest.mark.proves("461:C5")
def test_answered_and_the_handler_resting_without_the_framing_is_told_once_what_the_verdict_awaits(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    q = put(card, "questions", tmp_path, "q.toml", QUESTIONS)
    answer(card, q.id, "mobile")
    answer(card, q.id, "sort")
    rest(card)
    card.cards.sweep()
    (text,) = nudges(card)
    assert "« Verdict de cadrage » attend « Le cadrage » déposé après la ligne" in text and "debussy card show --id 1" in text


@pytest.mark.proves("461:C6")
def test_the_same_key_tells_nothing_again_and_a_new_answer_tells_again(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    put(card, "maquette", tmp_path, "m.html", PAGE, interactive=True)
    card.cards.write("1", Write(kind="prototype-answer", text="Plutôt B."), DIRECTOR)
    rest(card)
    card.cards.sweep()
    assert len(nudges(card)) == 1
    rest(card)
    card.cards.sweep()
    assert len(nudges(card)) == 1  # same key
    card.cards.write("1", Write(kind="prototype-answer", text="Finalement A."), DIRECTOR)
    rest(card)
    card.cards.sweep()
    assert len(nudges(card)) == 2


def test_a_card_that_awaits_the_director_or_works_is_told_nothing(card, tmp_path):
    put(card, "framing", tmp_path, "cadrage.md")
    card.cards.sweep()
    assert nudges(card) == []  # fresh framing: the Director's turn
    rest(card)
    card.cards.sweep()
    assert nudges(card) == []
