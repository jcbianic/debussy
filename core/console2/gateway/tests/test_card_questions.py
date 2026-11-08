"""Les questions à options d'un cadrage (memory/log/proposals/<id>.json, `questions[]`) servies dans le détail d'une carte orchestrée (proposition
2026-11-03-d11), et `answer` : la réponse d'un clic est une ligne `answer` du journal de la carte, jamais un message dans bridge/inbox ; une carte
archivée (sans journal) la refuse. Chaque test rend l'état tel qu'il l'a trouvé."""
import json

import pytest
from conftest import DAY, HOME, arm, put

from guildery_gateway import detail
from test_commands import gw, post, restore, signed_in, tree, wakes, written   # noqa: F401 (fixtures)

Q1 = f"{DAY}-q1"
A1, B1 = f"{DAY}-a1", f"{DAY}-b1"
QUESTIONS = [
    {"id": "portee", "text": "Le bouton vise-t-il toutes les cartes ou seulement celles en Cadrage ?", "context": "La fiche n'a qu'un bouton.",
     "options": [{"id": "toutes", "label": "Toutes les cartes"}, {"id": "cadrage", "label": "Seulement en Cadrage", "hint": "le plus petit"}],
     "recommendation": {"option": "cadrage", "why": "c'est là que la friction est mesurée"}},
    {"id": "ordre", "text": "Les questions avant ou après le cadrage ?",
     "options": [{"id": "avant", "label": "Avant"}, {"id": "apres", "label": "Après"}, {"id": "onglet", "label": "Dans un onglet"}],
     "recommendation": {"option": "onglet", "why": "la console a déjà l'onglet Questions"}},
]


def framing(questions):
    """Le cadrage de la carte."""
    put(f"memory/log/proposals/{Q1}.json", json.dumps({"framed_at": DAY, "source": "director", "proposals": [{
        "id": Q1, "kind": "ux", "title": "Carte à questions", "problem": "p", "evidence": ["e1", "e2"], "change": "c", "files": ["console2/x"],
        "expected_effect": "x", "size": "S", "risk": "r", "theme": "t1", **({"questions": questions} if questions else {})}]}))


@pytest.fixture()
def events_kept(orchestrated):
    """Le journal écrit son événement card.answer dans memory/log/events du jour : le fichier, partagé, est remis comme il était."""


@pytest.fixture()
def client(wakes, events_kept):   # noqa: F811
    """Q1 : une carte orchestrée armée et cadrée, avec ses deux questions ouvertes (son journal, le fichier de cadrage de QUESTIONS)."""
    framing(QUESTIONS)
    arm(Q1, questions=["portee", "ordre"])
    return gw()


def card_detail(c, task=Q1):
    r = c.get(f"/api/card/{task}")
    assert r.status_code == 200, r.text
    return r.json()


def answer(c, question="portee", **kw):
    return post(c, {"kind": "answer", "task": Q1, "question": question, **kw})


def test_the_framing_questions_are_served_open_with_their_options(client):
    s = client.get("/api/state").json()
    assert "card-questions" not in s["unavailable"] and "answer" in s["capabilities"] and "clarify" not in s["capabilities"]
    q = card_detail(client)["questions"]
    assert [x["id"] for x in q] == ["portee", "ordre"] and all(x["status"] == "open" and "answer" not in x for x in q)
    assert q[0]["options"] == [{"id": "toutes", "label": "Toutes les cartes"}, {"id": "cadrage", "label": "Seulement en Cadrage", "hint": "le plus petit"}]
    assert q[0]["recommendation"] == {"optionId": "cadrage", "why": "c'est là que la friction est mesurée"}
    assert q[0]["context"] == "La fiche n'a qu'un bouton." and "context" not in q[1] and q[0]["asAtVersion"] == 1


def journal_lines(task=Q1):
    return [json.loads(x) for x in (HOME / f"memory/log/cards/{task}.jsonl").read_text().splitlines()]


def test_one_click_is_a_journal_line_and_the_question_reads_answered(client, wakes):   # noqa: F811
    r = answer(client, optionId="cadrage")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == Q1, r.text
    a = journal_lines()[-1]
    assert (a["kind"], a["from"], a["question"], a["option"]) == ("answer", "director", "portee", "cadrage") and "text" not in a
    assert written() == [] and wakes == [1]   # le journal fait foi : rien dans bridge/inbox, le tick est réveillé
    q = {x["id"]: x for x in card_detail(client)["questions"]}
    assert q["portee"]["status"] == "answered" and q["portee"]["answer"]["optionId"] == "cadrage" and q["portee"]["answer"]["at"]
    assert q["ordre"]["status"] == "open"


def test_a_free_text_answer_is_read_back_from_the_journal(client):
    assert answer(client, "ordre", text="  ni l'un ni l'autre : en bas de la fiche  ").status_code == 200
    b = journal_lines()[-1]
    assert (b["question"], b["text"]) == ("ordre", "ni l'un ni l'autre : en bas de la fiche") and "option" not in b and written() == []
    a = next(x for x in card_detail(client)["questions"] if x["id"] == "ordre")["answer"]
    assert a["text"] == "ni l'un ni l'autre : en bas de la fiche" and "optionId" not in a


def test_an_answered_question_is_not_answered_twice(client):
    assert answer(client, optionId="toutes").status_code == 200
    n = len(journal_lines())
    r = answer(client, optionId="cadrage")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and len(journal_lines()) == n and written() == []


@pytest.mark.parametrize("body, field", [
    ({"question": "portee", "optionId": "avant"}, "optionId"),      # l'option d'une autre question
    ({"question": "portee"}, "optionId"),                            # ni option ni texte
    ({"question": "portee", "text": "   "}, "text"),
    ({"question": "portee", "optionId": "toutes", "x": 1}, "x"),
    ({"question": "pas une id !", "optionId": "toutes"}, "question"),
])
def test_a_wrong_answer_is_refused_and_writes_nothing(client, body, field):
    before = tree()
    r = post(client, {"kind": "answer", "task": Q1, **body})
    assert r.status_code == 400 and r.json()["error"]["field"] == field, r.text
    assert written() == [] and tree() == before


def test_an_unknown_question_is_refused_by_the_journal_and_writes_nothing(client):
    r = answer(client, "inconnue", optionId="toutes")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and written() == [] and len(journal_lines()) == 2


def test_an_archived_unknown_or_closed_card_refuses_the_answer(client):
    body = {"kind": "answer", "question": "portee", "optionId": "toutes"}
    assert post(client, {**body, "task": B1}).status_code == 409    # une idée d'avant, sans journal : une archive
    assert post(client, {**body, "task": A1}).status_code == 409    # un cadrage d'avant, sans journal
    assert post(client, {**body, "task": "2099-01-01-d9"}).status_code == 400
    assert post(client, {"kind": "verdict", "task": Q1, "verdict": "reject"}).status_code == 200
    n = len(journal_lines())
    assert answer(client, optionId="toutes").status_code == 409 and len(journal_lines()) == n and written() == []   # carte fermée


def test_paused_improvement_refuses_the_answer(client):
    put("operating/NO_IMPROVE", "en pause\n")
    r = answer(client, optionId="toutes")
    assert r.status_code == 409 and "NO_IMPROVE" in r.json()["error"]["message"] and written() == [] and len(journal_lines()) == 2


def in_context(context, task=Q1):
    """La carte armée par `client` passe dans le contexte `context` (arm() n'arme que celle du Guildery)."""
    f = HOME / f"memory/log/cards/{task}.jsonl"
    f.write_text(f.read_text().replace('"context": ""', f'"context": "{context}"', 1))


def test_an_inklyne_card_takes_the_answer_and_the_message_under_no_improve(client):
    in_context("inklyne")
    put("operating/NO_IMPROVE", "en pause\n")
    assert answer(client, optionId="cadrage").status_code == 200
    assert post(client, {"kind": "answers", "task": Q1, "answers": [{"question": "ordre", "text": "en bas"}]}).status_code == 200
    assert post(client, {"kind": "message", "task": Q1, "text": "bonjour"}).status_code == 200
    assert [x["kind"] for x in journal_lines()[-3:]] == ["answer"] * 3


def test_a_guildery_card_stays_held_under_no_improve(client):
    put("operating/NO_IMPROVE", "en pause\n")
    before = journal_lines()
    for body in ({"kind": "answer", "task": Q1, "question": "portee", "optionId": "cadrage"}, {"kind": "message", "task": Q1, "text": "bonjour"},
                 {"kind": "answers", "task": Q1, "answers": [{"question": "ordre", "text": "en bas"}]}):
        r = post(client, body)
        assert r.status_code == 409 and "NO_IMPROVE" in r.json()["error"]["message"], body
    assert journal_lines() == before


def test_malformed_questions_are_refused_by_framing_check_and_ignored_by_the_detail(client):
    bad = [{**QUESTIONS[0], "options": [{"id": "seule", "label": "Une seule option"}],
            "recommendation": {"option": "autre", "why": "w"}}]
    assert detail.FRAMING_CHECK.question_faults(bad) == ["questions[1].options: a list of 2 to 4 objects",
                                                        "questions[1].recommendation.option: not one of the options"]
    framing(bad)
    d = card_detail(client)
    assert "questions" not in d and d["task"] == Q1   # la fiche reste lisible


def test_framing_check_rules():
    f = detail.FRAMING_CHECK
    assert f.question_faults(QUESTIONS) == []
    assert f.question_faults([]) == ["questions: a list of 1 to 3 objects"]
    assert f.question_faults([QUESTIONS[0]] * 4) == ["questions: a list of 1 to 3 objects"]
    assert "questions[2].id: portee twice" in f.question_faults([QUESTIONS[0], QUESTIONS[0]])
    five = {**QUESTIONS[1], "options": [{"id": f"o{i}", "label": "l"} for i in range(5)], "recommendation": {"option": "o1", "why": "w"}}
    assert f.question_faults([five]) == ["questions[1].options: a list of 2 to 4 objects", "questions[1].recommendation.option: not one of the options"]
    long = {**QUESTIONS[1], "text": "t" * 301}
    assert f.question_faults([long]) == ["questions[1].text: 301 > 300"]
    # le fichier de cadrage entier : framing_check le refuse (code 1), une ligne par défaut
    p = {"id": Q1, "problem": "p", "evidence": ["e1", "e2"], "change": "c", "expected_effect": "x", "risk": "r", "questions": [long]}
    assert f.faults(p) == ["questions[1].text: 301 > 300"] and f.faults({**p, "questions": QUESTIONS}) == []
    assert HOME.is_dir()
