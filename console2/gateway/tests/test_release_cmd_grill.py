"""A1 : `grill-answer` et `grill-visual` par les actes de la v1 (/api/grill/answer, /api/grill/visual), sur l'état factice. Un seul message dans
bridge/inbox, avec le frontmatter et le corps que la v1 écrit ; chaque refus de la v1 sans écriture ; 403 et 401 sans écriture ; doublon de 30 s."""
import json
import time

import pytest
from guildery.service.release_flow import KINDS as FLOW_KINDS
from conftest import HOME, put
from test_commands import JSON, gw, meta, post, restore, signed_in, tree, wakes, written  # noqa: F401

from guildery_gateway import releases as rel

V = "1.6.0"
QUESTIONS = {"questions": [
    {"id": "q1", "theme": "approche", "question": "On garde l'ancien écran ?", "context": "ctx", "approach": "Le remplacer", "owner": "design", "stakes": "high",
     "options": [{"key": "A", "label": "Oui", "effect": "rien ne change"}, {"key": "B", "label": "Non", "effect": "on le retire"}],
     "recommendation": {"key": "A", "text": "moins de risque"}},
    {"id": "q2", "theme": "portee", "question": "Sans option ?", "stakes": "common", "recommendation": {"text": "oui"}}]}


@pytest.fixture(autouse=True)
def grill():
    put(f"bridge/grills/{V}.json", json.dumps(QUESTIONS))
    put("departments/roster.json", json.dumps({"departments": [{"id": "product"}, {"id": "design"}, {"id": "governor"}]}))
    rel.reset()
    rel.forget()
    yield
    rel.reset()
    rel.forget()


def answer(c, key, q="q1", note=None, id=V, **kw):
    return post(c, {"kind": "grill-answer", "id": id, "question": q, "key": key, **({"note": note} if note is not None else {})}, **kw)


def test_the_grill_commands_are_served_and_announced():
    assert {"grill-answer", "grill-visual"} <= set(FLOW_KINDS)
    from guildery_gateway import release_commands as rc
    assert {"grill-answer", "grill-visual"} <= set(rc.HANDLERS)
    assert {"grill-answer", "grill-visual"} <= set(rel.listing().dump()["commands"])


@pytest.mark.parametrize("key,to,head", [("A", "product", "**A** — Oui"), ("agree", "product", "**D'accord**"), ("no", "product", "**Non**"),
                                         ("dig", "design", "**À creuser.**"), ("later", "product", "**Plus tard**")])
def test_an_answer_writes_exactly_the_message_the_v1_writes(key, to, head, wakes):
    r = answer(gw(), key, note="une note")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == V
    [f] = written()
    m, body = meta(f)
    assert m["to"] == to and m["from"] == "director" and m["via"] == "console" and m["channel"] == "console"
    assert m["grill"] == V and m["question"] == "q1" and m["answer"] == key and m["release"] == V and m["thread"] == f"grill-{V}"
    assert head in body and "Note : une note" in body and "On garde l'ancien écran ?" in body
    assert len(wakes) == 1


def test_the_message_is_identical_to_the_one_the_v1_endpoint_builds(wakes):
    answer(gw(), "other", note="autre chose")
    [f] = written()
    got_meta, got_body = meta(f)
    assert {k: got_meta[k] for k in ("from", "via", "to", "grill", "question", "answer", "release", "thread", "channel")} == {
        "from": "director", "via": "console", "to": "product", "grill": V, "question": "q1", "answer": "other", "release": V, "thread": f"grill-{V}", "channel": "console"}
    assert got_body == (f"Grill de la release {V} · question q1 (approche) : « On garde l'ancien écran ? »\n\nApproche de la Guildery : Le remplacer\n"
                        "Recommandation A : moins de risque\n\n**Autrement** : ma note remplace l'approche de la Guildery.\n\nNote : autre chose\n\n"
                        "Applique-la au plan de la release, puis dis-moi dans ce fil ce que tu as changé.\n\nPorteur de la question : design.\n")


def test_other_without_a_note_is_refused_and_writes_nothing(wakes):
    before = tree()
    r = answer(gw(), "other")
    assert r.status_code == 400 and r.json()["error"]["field"] == "note" and "note est requise" in r.json()["error"]["message"]
    assert tree() == before and not wakes


@pytest.mark.parametrize("body,field", [({"key": "zzz"}, "key"), ({"q": "q9"}, "question"), ({"id": "zz"}, "id"), ({"id": "9.9.9"}, "question"), ({"id": "auto-2026-10-26"}, None)])
def test_v1_refusals_write_nothing(body, field, wakes):
    before = tree()
    args = {"id": V, "question": "q1", "key": "A"}
    args.update({"question": body["q"]} if "q" in body else body)
    r = post(gw(), {"kind": "grill-answer", **args})
    assert r.status_code in (400, 409) and r.json()["ok"] is False
    if field:
        assert r.status_code == 400 and r.json()["error"]["field"] == field
    else:
        assert r.status_code == 409 and "auto" in r.json()["error"]["message"]
    assert tree() == before and not wakes


@pytest.mark.parametrize("extra", [{"nope": 1}, {"note": 5}, {"note": "x" * 3001}, {"key": "a b"}, {"id": ""}])
def test_malformed_commands_are_400_without_writing(extra):
    before = tree()
    r = post(gw(), {"kind": "grill-answer", "id": V, "question": "q1", "key": "A", **extra})
    assert r.status_code == 400 and tree() == before


def test_a_duplicate_within_30_seconds_is_refused_once(wakes):
    assert answer(gw(), "A").status_code == 200
    again = answer(gw(), "A")
    assert again.status_code == 409 and "déjà envoyée" in again.json()["error"]["message"]
    assert len(written()) == 1 and len(wakes) == 1
    assert answer(gw(), "B").status_code == 200           # une autre réponse à la même question passe
    assert len(written()) == 2


def test_the_duplicate_guard_lets_go_after_30_seconds(monkeypatch, wakes):
    t = [1000.0]
    monkeypatch.setattr(time, "monotonic", lambda: t[0])
    assert answer(gw(), "A").status_code == 200
    t[0] += 31
    assert answer(gw(), "A").status_code == 200


def test_a_refused_answer_does_not_arm_the_duplicate_guard(wakes):
    assert answer(gw(), "other").status_code == 400
    assert answer(gw(), "other", note="ok").status_code == 200


def test_montre_moi_writes_one_message_to_design_and_registers_the_visual(wakes):
    r = post(gw(), {"kind": "grill-visual", "id": V, "question": "q1", "note": "sur téléphone"})
    assert r.status_code == 200 and r.json()["task"] == V
    [f] = written()
    m, body = meta(f)
    assert m["to"] == "design" and m["visual"] == "request" and m["grill"] == V and m["question"] == "q1" and "answer" not in m
    assert "Montre-moi" in body and "Note : sur téléphone" in body and "Option A — Oui" in body
    reg = json.loads((HOME / f"bridge/grills/{V}.visuals.json").read_text())
    assert reg["q1"]["by"] == "director" and reg["q1"]["message_id"] == m["message_id"]
    assert len(wakes) == 1
    assert post(gw(), {"kind": "grill-visual", "id": V, "question": "q1", "note": "sur téléphone"}).status_code == 409
    assert len(written()) == 1


def test_montre_moi_on_an_unknown_question_writes_nothing(wakes):
    before = tree()
    r = post(gw(), {"kind": "grill-visual", "id": V, "question": "q9"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "question" and tree() == before and not wakes


def test_no_access_and_no_session_write_nothing(wakes):
    before = tree()
    assert answer(gw("203.0.113.9"), "A").status_code == 403
    assert answer(gw(session=False), "A").status_code == 401
    assert post(gw(session=False), {"kind": "grill-visual", "id": V, "question": "q1"}).status_code == 401
    assert tree() == before and not wakes

