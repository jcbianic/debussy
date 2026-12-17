"""`journal.awaits` replays a card's journal once; it must give, line by line, the facts `journal.facts` gives on each prefix (card 151).
The reference is the former algorithm, written here; the cards are made through `Cards`, interactive deposits and answers included."""

import pytest

from conftest import seen_of
from debussy.card import Answer, Answers, Comment, Decide, NewCard, Write
from debussy.card import journal as j
from debussy.cycle import Facts
from debussy.journal import Entry
from debussy.kernel.caller import DIRECTOR, Caller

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
id = "plan"
label = "Le DAG"
form = "dag"
interactive = "always"

[[types.artifacts]]
id = "maquette"
label = "La maquette"
form = "prototype"
interactive = "optional"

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

[[states]]
id = "validation"
when = { tested = true }
"""

QUESTIONS = """
[[questions]]
id = "mobile"
text = "Garder la colonne ?"
context = "Ce qui est demandé."
options = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]

[[questions]]
id = "why"
text = "Pourquoi la retirer ?"
context = "Ce qui est demandé."
options = [{ id = "x", label = "X" }, { id = "y", label = "Y" }]
after = { question = "mobile", option = "drop" }
"""
EXTRA = """
[[questions]]
id = "extra"
text = "Autre chose ?"
context = "Ce qui est demandé."
options = [{ id = "p", label = "P" }, { id = "q", label = "Q" }]
"""
DAG = (
    "[[nodes]]\nid = 'a'\nlabel = 'Périmètre'\nneeds = []\n"
    "[[nodes.questions]]\nid = 'q1'\ntext = 'Quelle cible ?'\ncontext = 'Ce qui est demandé.'\noptions = [{id='x',label='X'},{id='y',label='Y'}]\n"
    "[[nodes]]\nid = 'b'\nlabel = 'Données'\nneeds = ['a']\ncontext = 'À préciser.'\n"
)
HANDLER = Caller("session", "id-0001")


@pytest.fixture
def card(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def put(w, type, tmp_path, body="x", **kw):
    ext = "html" if type == "maquette" else "toml" if type in ("questions", "plan") else "md"
    f = tmp_path / f"{type}-{len(list(tmp_path.iterdir()))}.{ext}"
    f.write_text(body)
    return w.cards.deposits.deposit("1", type, [f], HANDLER, **kw)[0]


def same(w):
    """The old algorithm (facts on each prefix, judged at a state, artifact or decision line) against `awaits`: the facts it judges, and
    what each line is left with."""
    journal, held = w.journal.of("card:1"), w.cards._artifacts.of("card:1")
    cycles = w.boards.cycles("self").cards
    old: list[tuple[str, ...]] = []
    judged: list[Facts] = []
    now: tuple[str, ...] = ()
    state = ""
    for i, e in enumerate(journal):
        state = e.text if e.kind == "state" else state
        f = j.facts(state, journal[: i + 1], held, "work")
        if e.kind in ("state", "artifact", "decision", "measured") or (
            e.kind == "comment" and f.feedback != (judged[-1].feedback if judged else {})
        ):
            judged.append(f)
            now = tuple(x.label for x in cycles.awaited(f))
        old.append(now)
    seen = []

    def judge(f: Facts) -> tuple[str, ...]:
        seen.append(f)
        return tuple(x.label for x in cycles.awaited(f))

    new = j.awaits(journal, held, "work", judge)
    assert seen == judged
    assert new == old
    return new


def test_a_questionnaire_answered_in_part_then_whole_with_a_conditional_question(card, tmp_path):
    put(card, "framing", tmp_path)
    q = put(card, "questions", tmp_path, QUESTIONS)
    same(card)
    card.cards.write("1", Answer(artifact=q.id, question="mobile", option="drop"), DIRECTOR)
    same(card)
    card.cards.write("1", Answer(artifact=q.id, question="why", option="x"), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)


def test_a_questionnaire_deposited_again_identical_after_its_answers(card, tmp_path):
    put(card, "framing", tmp_path)
    q = put(card, "questions", tmp_path, QUESTIONS)
    card.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)
    put(card, "questions", tmp_path, QUESTIONS)
    assert same(card)[-1] == ("Verdict de cadrage",)


def test_a_questionnaire_deposited_again_with_a_question_added_then_answered(card, tmp_path):
    q = put(card, "questions", tmp_path, QUESTIONS)
    card.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    put(card, "framing", tmp_path)
    q2 = put(card, "questions", tmp_path, QUESTIONS + EXTRA)
    same(card)
    card.cards.write("1", Answer(artifact=q2.id, question="extra", option="p"), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)


def test_an_answer_changed_after_an_identical_deposit_opens_its_conditional_question(card, tmp_path):
    q = put(card, "questions", tmp_path, QUESTIONS)
    card.cards.write("1", Answer(artifact=q.id, question="mobile", option="keep"), DIRECTOR)
    put(card, "framing", tmp_path)
    q2 = put(card, "questions", tmp_path, QUESTIONS)
    same(card)
    card.cards.write("1", Answer(artifact=q2.id, question="mobile", option="drop"), DIRECTOR)  # « why » is now asked
    same(card)
    put(card, "framing", tmp_path)
    same(card)


def test_a_dag_with_a_box_undone_then_done(card, tmp_path):
    put(card, "framing", tmp_path)
    p = put(card, "plan", tmp_path, DAG)
    same(card)
    card.cards.write("1", Answers(answers=[Answer(artifact=p.id, question="q1", option="x")]), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)


def test_a_prototype_followed_by_its_answer(card, tmp_path):
    put(card, "framing", tmp_path)
    put(card, "maquette", tmp_path, "<title>x</title>", interactive=True)
    card.cards.write("1", Write(kind="prototype-answer", text="B."), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)


def test_an_answer_line_with_no_interactive_deposit_held_still_makes_the_framing_stale(card, tmp_path):
    put(card, "framing", tmp_path)
    card.cards.write("1", Write(kind="prototype-answer", text="Rien à voir."), DIRECTOR)
    put(card, "framing", tmp_path)
    same(card)


def test_a_decision_followed_by_its_pieces_deposited_again(card, tmp_path):
    put(card, "framing", tmp_path)
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go"))
    put(card, "framing", tmp_path)
    same(card)


def test_a_card_with_no_board_awaits_nothing_at_any_line(world):
    world.cards.create(NewCard(title="Libre"))
    assert not [r for p in world.cards.timeline("1").phases for r in p.rows if r.kind == "wait"]


def test_a_clean_measure_is_judged_where_it_falls_and_a_dirty_one_is_not_counted(card, tmp_path):
    put(card, "framing", tmp_path)
    for dirty in ("1", "", "1"):
        with card.cards._store.transaction():
            card.journal.write(Entry("card:1", "2026-11-26T10:00:00Z", HANDLER, "measured", "m", data={"dirty": dirty}, state="framing"))
        same(card)


def test_a_green_verdict_stays_taken_after_a_state_line_and_the_replay_agrees(card, tmp_path):
    put(card, "framing", tmp_path)
    card.cards.write("1", Decide(seen=seen_of(card.cards, "1"), decision="framing", option="go"))
    same(card)
    with card.cards._store.transaction():
        card.journal.write(Entry("card:1", "2026-11-26T10:00:00Z", HANDLER, "state", "framing", state="framing"))
    assert same(card)[-1] == ()  # a green verdict stays taken


def comment(w, artifact, text="À revoir.", **kw):
    w.cards.write("1", Comment(artifact=artifact, text=text, **kw), DIRECTOR)


@pytest.mark.proves("544:C6")
def test_the_replay_judges_on_a_feedback_as_the_facts_do_on_each_prefix(card, tmp_path):
    first = put(card, "framing", tmp_path)
    comment(card, first.id)  # feedback on the last deposit: the verdict is not receivable
    comment(card, first.id, "Encore.")
    assert same(card)[-1] == ()
    again = put(card, "framing", tmp_path)  # deposited again: the feedback is answered
    assert same(card)[-1] == ("Verdict de cadrage",)
    comment(card, first.id)  # on a version that is no longer the last: it asks nothing
    assert same(card)[-1] == ("Verdict de cadrage",)
    comment(card, again.id, "", line=1, mark="conform")  # a bare conform: nothing
    assert same(card)[-1] == ("Verdict de cadrage",)
    comment(card, again.id, "Mais ceci.")
    assert same(card)[-1] == ()


@pytest.mark.proves("544:C3")
def test_a_bare_conform_a_session_s_comment_and_a_comment_on_an_older_deposit_ask_nothing(card, tmp_path):
    old = put(card, "framing", tmp_path)
    new = put(card, "framing", tmp_path)
    held = card.cards._artifacts.of("card:1")
    feedback = lambda: j.facts("framing", card.journal.of("card:1"), held, "work").feedback  # noqa: E731
    comment(card, old.id)
    assert feedback() == {}  # an older version
    comment(card, new.id, "", line=1, mark="conform")
    assert feedback() == {}  # a conform with no word
    card.cards.write("1", Comment(artifact=new.id, text="Un mot."), HANDLER)
    assert feedback() == {}  # an agent's
    comment(card, new.id, "", line=1, mark="adjust")
    comment(card, new.id, "Un mot.", line=1, mark="conform")
    assert [len(v) for v in feedback().values()] == [2]  # a bare adjust asks something, a conform with words too
