"""Proposition 2026-11-03-d11 : les questions à options d'un cadrage (memory/log/proposals/<id>.json, `questions[]`) servies dans le détail
de la carte, et `answer` : la réponse d'un clic part à AIOps dans le fil proposal-<id>, qui recadre. Proposition 2026-11-04-d6 : une réponse
plus récente que le cadrage le met « en ajustement » jusqu'au recadrage, et la question tranchée, retirée par lui, reste dans l'onglet,
lue du fil. Proposition 2026-11-04-d12 : pendant ce recadrage (réponse ou Ajuster), la carte est en « Cadrage », plus « À trancher ».
Chaque test rend l'état tel qu'il l'a trouvé."""
import json
import os
import time

import pytest
from conftest import DAY, HOME, message, put, stamp

from guildery_gateway import detail
from test_commands import JSON, gw, meta, post, restore, signed_in, tree, wakes, written   # noqa: F401 (fixtures)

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


def framing(questions, ahead_s=0):
    """Le cadrage de la carte ; `ahead_s` : sa date (mtime, le framed_at de la v1) poussée de tant de secondes, un recadrage venu après."""
    f = put(f"memory/log/proposals/{Q1}.json", json.dumps({"framed_at": DAY, "source": "director", "proposals": [{
        "id": Q1, "kind": "ux", "title": "Carte à questions", "problem": "p", "evidence": ["e1", "e2"], "change": "c", "files": ["console2/x"],
        "expected_effect": "x", "size": "S", "risk": "r", "theme": "t1", **({"questions": questions} if questions else {})}]}))
    if ahead_s:
        t = time.time() + ahead_s
        os.utime(f, (t, t))


@pytest.fixture()
def client(wakes):   # noqa: F811
    message("q-idea", {"from": "director", "idea": Q1, "thread": f"proposal-{Q1}", "to": "ops", "at": stamp(30)}, "Idée Q, floue.")
    framing(QUESTIONS)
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


def test_one_click_sends_the_answer_to_aiops_in_the_card_thread_and_the_question_reads_answered(client, wakes):   # noqa: F811
    r = answer(client, optionId="cadrage")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == Q1
    (f,) = written()
    m, body = meta(f)
    assert m["to"] == "ops" and m["thread"] == f"proposal-{Q1}" and m["question"] == "portee" and m["answer"] == "cadrage"
    assert m["from"] == "director" and "proposal" not in m   # pas un verdict : la carte attend toujours le sien
    assert "Seulement en Cadrage" in body and "Le bouton vise-t-il" in body and "Recadre la carte" in body
    assert wakes == [1]
    d = card_detail(client)
    q = {x["id"]: x for x in d["questions"]}
    assert q["portee"]["status"] == "answered" and q["portee"]["answer"]["optionId"] == "cadrage" and q["portee"]["answer"]["at"]
    assert q["ordre"]["status"] == "open"
    c = next(x for x in client.get("/api/state").json()["cards"] if x["task"] == Q1)
    # la réponse est plus récente que le cadrage : AIOps recadre (proposition 2026-11-04-d6), la carte est en « Cadrage » depuis la réponse (d12)
    assert c["step"] == "framing" and c["framing"]["version"] == 1 and c["framing"]["status"] == "adjusting"
    assert c["since"] == q["portee"]["answer"]["at"]
    st = {x["id"]: x for x in d["steps"]}   # l'attente du verdict close à la réponse, le cadrage rouvert
    assert st["framing"]["status"] == "now" and "leftAt" not in st["framing"]["passes"][-1]
    assert st["awaiting-verdict"]["status"] == "done" and st["awaiting-verdict"]["passes"][-1]["leftAt"] == st["framing"]["passes"][-1]["enteredAt"]


def test_a_free_text_answer_is_read_back_from_the_thread(client):
    assert answer(client, "ordre", text="  ni l'un ni l'autre : en bas de la fiche  ").status_code == 200
    (f,) = written()
    assert meta(f)[0]["answer"] == "text"
    a = next(x for x in card_detail(client)["questions"] if x["id"] == "ordre")["answer"]
    assert a["text"] == "ni l'un ni l'autre : en bas de la fiche" and "optionId" not in a


def test_an_answered_question_is_not_answered_twice(client):
    assert answer(client, optionId="toutes").status_code == 200
    r = answer(client, optionId="cadrage")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and len(written()) == 1


@pytest.mark.parametrize("body, field", [
    ({"question": "inconnue", "optionId": "toutes"}, "question"),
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


def test_a_card_that_no_longer_waits_or_is_not_framed_refuses_the_answer(client):
    assert post(client, {"kind": "answer", "task": B1, "question": "portee", "optionId": "toutes"}).status_code == 409   # idée pas cadrée
    assert post(client, {"kind": "answer", "task": A1, "question": "portee", "optionId": "toutes"}).status_code == 400   # cadrage sans questions
    assert post(client, {"kind": "verdict", "task": Q1, "verdict": "validate"}).status_code == 200
    n = len(written())
    assert answer(client, optionId="toutes").status_code == 409 and len(written()) == n   # le Go est donné
    assert post(client, {"kind": "answer", "task": "2099-01-01-d9", "question": "portee", "optionId": "toutes"}).status_code == 400


def test_paused_improvement_refuses_the_answer(client):
    put("operating/NO_IMPROVE", "en pause\n")
    r = answer(client, optionId="toutes")
    assert r.status_code == 409 and "NO_IMPROVE" in r.json()["error"]["message"] and written() == []


def test_malformed_questions_are_refused_by_framing_check_and_ignored_by_the_detail(client):
    bad = [{**QUESTIONS[0], "options": [{"id": "seule", "label": "Une seule option"}],
            "recommendation": {"option": "autre", "why": "w"}}]
    assert detail.FRAMING_CHECK.question_faults(bad) == ["questions[1].options: a list of 2 to 4 objects",
                                                        "questions[1].recommendation.option: not one of the options"]
    framing(bad)
    d = card_detail(client)
    assert "questions" not in d and d["task"] == Q1   # la fiche reste lisible
    assert answer(client, optionId="seule").status_code == 400 and written() == []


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


def state_card(c):
    return next(x for x in c.get("/api/state").json()["cards"] if x["task"] == Q1)


def test_after_the_answer_the_card_waits_for_the_reframe_then_keeps_the_answered_question(client):
    assert state_card(client)["framing"]["status"] == "awaiting-verdict"   # questions ouvertes : à trancher (Go reste possible)
    assert answer(client, optionId="cadrage").status_code == 200
    assert answer(client, "ordre", text="en bas de la fiche").status_code == 200
    c = state_card(client)
    assert c["step"] == "framing" and c["framing"]["status"] == "adjusting" and "note" not in c["framing"]   # attends le recadrage, en « Cadrage »
    # AIOps recadre : la question tranchée est retirée du cadrage, plus récent que les réponses
    framing([QUESTIONS[1]], ahead_s=5)
    c = state_card(client)
    assert c["step"] == "awaiting-verdict" and c["framing"]["status"] == "awaiting-verdict"   # recadrée : Go ou Ajuster
    q = {x["id"]: x for x in card_detail(client)["questions"]}
    assert list(q) == ["ordre", "portee"] and all(x["status"] == "answered" for x in q.values())
    kept = q["portee"]   # gardée, lue du fil : son texte et l'option choisie, avec la réponse
    assert kept["text"] == QUESTIONS[0]["text"] and kept["options"] == [{"id": "cadrage", "label": "Seulement en Cadrage"}]
    assert kept["answer"]["optionId"] == "cadrage" and kept["answer"]["at"] and kept["recommendation"]["optionId"] == "cadrage"
    framing(None, ahead_s=10)   # recadrée encore, plus aucune question au cadrage : les deux restent, avec leur réponse
    q = {x["id"]: x for x in card_detail(client)["questions"]}
    assert set(q) == {"portee", "ordre"} and q["ordre"]["answer"]["text"] == "en bas de la fiche"
    assert q["ordre"]["text"] == QUESTIONS[1]["text"] and q["ordre"]["options"][0]["id"] == "text"


def test_an_adjust_already_reframed_keeps_its_note_and_a_later_answer_drops_it(client):
    assert post(client, {"kind": "verdict", "task": Q1, "verdict": "adjust", "note": "plus court"}).status_code == 200
    c = state_card(client)
    assert c["step"] == "framing" and c["framing"]["status"] == "adjusting" and c["framing"]["note"] == "plus court"
    framing(QUESTIONS, ahead_s=5)   # recadré après l'Ajuster : à trancher de nouveau
    c = state_card(client)
    assert c["step"] == "awaiting-verdict" and c["framing"]["status"] == "awaiting-verdict" and c["framing"]["note"] == "plus court"
    assert answer(client, optionId="cadrage").status_code == 200   # l'ajustement en cours est maintenant celui de la réponse : sans la note d'avant
    t = time.time() - 60   # le cadrage, recadré avant la réponse
    os.utime(HOME / f"memory/log/proposals/{Q1}.json", (t, t))
    c = state_card(client)
    assert c["step"] == "framing" and c["framing"]["status"] == "adjusting" and "note" not in c["framing"]


# ── une carte orchestrée : la réponse va dans son journal, pas dans bridge/inbox ──
QO = f"{DAY}-q7"


@pytest.fixture()
def events_kept():
    """Le journal écrit son événement card.answer dans memory/log/events du jour : le fichier, partagé, est remis comme il était."""
    f = next(iter((HOME / "memory/log/events").glob("*.jsonl")), None) if (HOME / "memory/log/events").is_dir() else None
    before = f.read_bytes() if f else None
    yield
    for g in (HOME / "memory/log/events").glob("*.jsonl") if (HOME / "memory/log/events").is_dir() else ():
        if g == f:
            g.write_bytes(before)
        elif f is None:
            g.unlink()


def orchestrated_card():
    """Une carte armée, cadrée avec deux questions, qui attend le Director : memory/log/cards/<id>.jsonl, le cadrage de QUESTIONS."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("Europe/Paris")).replace(microsecond=0)
    f = put(f"memory/log/proposals/{QO}.json", json.dumps({"framed_at": DAY, "source": "director", "proposals": [{
        "id": QO, "kind": "process", "title": "Carte orchestrée", "problem": "p", "evidence": ["e1", "e2"], "change": "c", "files": ["x"],
        "expected_effect": "x", "size": "S", "risk": "r", "theme": "t1", "questions": QUESTIONS}]}))
    os.utime(f, (time.time() - 600, time.time() - 600))
    lines = [{"at": (now.replace(second=0)).isoformat(), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "Idée orchestrée", "context": ""},
             {"at": now.isoformat(), "from": "orchestrator", "kind": "frame", "file": f"memory/log/proposals/{QO}.json", "title": "Carte orchestrée",
              "questions": ["portee", "ordre"]}]
    put(f"memory/log/cards/{QO}.jsonl", "".join(json.dumps(x) + "\n" for x in lines))


def orchestrated_answer(c, question="portee", **kw):
    return post(c, {"kind": "answer", "task": QO, "question": question, **kw})


def journal_lines():
    return [json.loads(x) for x in (HOME / f"memory/log/cards/{QO}.jsonl").read_text().splitlines()]


def test_an_orchestrated_cards_answer_is_a_journal_line_and_nothing_goes_to_the_inbox(client, wakes, events_kept):   # noqa: F811
    orchestrated_card()
    r = orchestrated_answer(client, optionId="cadrage")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == QO, r.text
    a = journal_lines()[-1]
    assert (a["kind"], a["from"], a["question"], a["option"]) == ("answer", "director", "portee", "cadrage") and "text" not in a
    assert written() == [] and wakes == [1]
    assert orchestrated_answer(client, "ordre", text="en bas de la fiche").status_code == 200
    b = journal_lines()[-1]
    assert (b["question"], b["text"]) == ("ordre", "en bas de la fiche") and "option" not in b and written() == []


def test_an_orchestrated_question_already_answered_in_the_journal_is_a_conflict(client, wakes, events_kept):   # noqa: F811
    orchestrated_card()
    assert orchestrated_answer(client, optionId="cadrage").status_code == 200
    before = journal_lines()
    r = orchestrated_answer(client, optionId="toutes")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and journal_lines() == before and wakes == [1]


def test_a_classic_card_still_answers_through_a_message_to_aiops(client):
    orchestrated_card()
    assert answer(client, optionId="cadrage").status_code == 200
    (f,) = written()
    assert meta(f)[0]["to"] == "ops" and not (HOME / f"memory/log/cards/{Q1}.jsonl").exists()
