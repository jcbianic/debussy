"""An answer to a questionnaire stands on its next version while its question keeps its print (id, text, options, `after`): the dag's
rule (`answers_kept`), read for the simple questionnaire. Nothing is copied into the journal: a deposit shows the answers that stand on it.
Through `Cards`, on an in-memory ledger (card 546)."""

import pytest

from debussy.card import Answer, Answers, NewCard
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError

BOARD = """
[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"

[[states]]
id = "framing"
"""

HANDLER = Caller("session", "id-0001")

MOBILE = """
[[questions]]
id = "mobile"
text = "Garder la colonne ?"
context = "Ce qui change."
background = "Le fond."
options = [{ id = "keep", label = "La garder" }, { id = "drop", label = "La retirer" }]
recommend = "keep"
why = "Elle sert."
"""
SORT = """
[[questions]]
id = "sort"
text = "Quel tri ?"
context = "Le tri."
options = [{ id = "activity", label = "Activité" }, { id = "created", label = "Création" }]
"""
WHY = """
[[questions]]
id = "why"
text = "Pourquoi la retirer ?"
context = "La raison."
options = [{ id = "wide", label = "Trop large" }, { id = "ugly", label = "Peu lisible" }]
after = { question = "mobile", option = "keep" }
"""
OPTION = {"mobile": "keep", "sort": "activity", "why": "wide"}


@pytest.fixture
def card(world):
    world.define("self", BOARD)
    world.cards.create(NewCard(title="Le tri", board="self"))
    return world


def put(w, tmp_path, body, name="q.toml"):
    f = tmp_path / name
    f.write_text(body)
    return w.cards.deposits.deposit("1", "questions", [f], HANDLER)[0]


def reply(w, place, *questions):
    w.cards.write("1", Answers(answers=[Answer(artifact=place, question=q, option=OPTION[q]) for q in questions]), DIRECTOR)


def shown(w, place):
    a = next(a for a in w.cards.get("1").artifacts if a.id == place)
    return {q.id: q.answer for q in a.questions}


def open_ids(w, place):
    a = next(a for a in w.cards.get("1").artifacts if a.id == place)
    return [q.id for q in a.questions if q.answer is None and q.asked]


def replies(w):
    return [e for e in w.journal.of("card:1") if e.kind == "reply"]


def test_an_identical_questionnaire_deposited_again_keeps_every_answer_and_asks_nothing(card, tmp_path):
    q1 = put(card, tmp_path, MOBILE + SORT)
    reply(card, q1.id, "mobile", "sort")
    before = shown(card, q1.id)
    written = len(replies(card))
    q2 = put(card, tmp_path, MOBILE + SORT, "q2.toml")
    assert q2.id != q1.id
    assert card.cards.get("1").activity.word != "asks"
    assert card.cards.reads.counts().awaiting == {}
    assert shown(card, q2.id) == before and all(before.values())
    assert len(replies(card)) == written


def test_a_question_added_is_the_only_one_open_and_its_answer_alone_ends_the_wait(card, tmp_path):
    q1 = put(card, tmp_path, MOBILE)
    reply(card, q1.id, "mobile")
    q2 = put(card, tmp_path, MOBILE + SORT, "q2.toml")
    assert open_ids(card, q2.id) == ["sort"]
    assert card.cards.get("1").activity.word == "asks"
    reply(card, q2.id, "sort")
    assert card.cards.get("1").activity.word != "asks"


def test_a_question_added_after_a_kept_answer_is_asked_and_answered_alone(card, tmp_path):
    q1 = put(card, tmp_path, MOBILE)
    reply(card, q1.id, "mobile")
    q2 = put(card, tmp_path, MOBILE + WHY, "q2.toml")
    assert open_ids(card, q2.id) == ["why"]
    try:
        reply(card, q2.id, "why")  # the send carries it alone: `mobile` stands, so `why` is asked
    except DomainError as e:
        pytest.fail(f"refused: {e.code}")
    assert open_ids(card, q2.id) == []


CHANGES = {
    "text": lambda s: s.replace("Garder la colonne ?", "Garder la colonne mobile ?"),
    "option added": lambda s: s.replace(
        '{ id = "drop", label = "La retirer" }', '{ id = "drop", label = "La retirer" }, { id = "x", label = "X" }'
    ),
    "option label": lambda s: s.replace("La retirer", "L'enlever"),
    "after": lambda s: s.replace('option = "keep" }', 'option = "drop" }'),
}


@pytest.mark.parametrize("change", CHANGES)
def test_a_question_whose_print_changed_is_open_again_and_the_others_keep_their_answer(card, tmp_path, change):
    q1 = put(card, tmp_path, MOBILE + SORT + WHY)
    reply(card, q1.id, "mobile", "sort", "why")
    target = "why" if change == "after" else "mobile"
    q2 = put(card, tmp_path, CHANGES[change](MOBILE + SORT + WHY), "q2.toml")
    got = shown(card, q2.id)
    assert [i for i, a in got.items() if a is None] == [target]


HELPS = {
    "context": lambda s: s.replace("Ce qui change.", "Autre."),
    "background": lambda s: s.replace("Le fond.", "Autre fond."),
    "recommend": lambda s: s.replace('recommend = "keep"', 'recommend = "drop"'),
    "why": lambda s: s.replace("Elle sert.", "Autre."),
}


@pytest.mark.parametrize("change", [*HELPS, "order"])
def test_a_change_of_its_helps_or_its_order_keeps_every_answer(card, tmp_path, change):
    q1 = put(card, tmp_path, MOBILE + SORT)
    reply(card, q1.id, "mobile", "sort")
    body = SORT + MOBILE if change == "order" else HELPS[change](MOBILE + SORT)
    q2 = put(card, tmp_path, body, "q2.toml")
    assert all(shown(card, q2.id).values()) and card.cards.get("1").activity.word != "asks"


def test_an_older_version_shows_the_answers_given_on_it_or_before_never_after(card, tmp_path):
    q1 = put(card, tmp_path, MOBILE + SORT)
    reply(card, q1.id, "mobile")
    q2 = put(card, tmp_path, MOBILE + SORT, "q2.toml")
    reply(card, q2.id, "sort")
    assert {i: a is not None for i, a in shown(card, q1.id).items()} == {"mobile": True, "sort": False}
    assert all(shown(card, q2.id).values())
