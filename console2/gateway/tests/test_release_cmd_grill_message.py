"""A8 : `grill-message` par l'acte de la v1 (/api/message), sur l'état factice : le message de la v1 dans bridge/inbox, la conversation choisie
comme la page la choisit, la lecture du fil dans le détail, les refus sans écriture, le doublon de 30 s."""
import json

import pytest
from conftest import HOME, put
from test_commands import gw, meta, post, restore, signed_in, tree, wakes, written  # noqa: F401

from guildery_gateway import release_cmd_grill_message as g
from guildery_gateway import releases as rel
from guildery_gateway import v1

V = "1.6.0"
W = "1.6.1"   # le détail lit un grill propre à ce test : celui de 1.6.0 est à d'autres


@pytest.fixture(autouse=True)
def grill():
    put("departments/roster.json", json.dumps({"departments": [{"id": "product"}, {"id": "design"}, {"id": "governor"}]}))
    g._recent.clear()
    rel.forget()
    yield
    g._recent.clear()
    rel.forget()


def say(c, text="Quel coût ?", id=V, **kw):
    return post(c, {"kind": "grill-message", "id": id, "text": text, **kw})


def test_the_command_is_served_and_announced():
    from guildery_gateway import release_commands as rc
    assert "grill-message" in rc.HANDLERS and "grill-message" in rel.listing().dump()["commands"]


def test_a_message_is_the_one_the_v1_writes_to_product_in_a_new_conversation(wakes):
    r = say(gw(), "  Quel coût ?  ")
    assert r.status_code == 200 and r.json()["ok"] is True and r.json()["task"] == V, r.json()
    [f] = written()
    m, body = meta(f)
    assert m["to"] == "product" and m["from"] == "director" and m["channel"] == "console" and m["release"] == V
    assert m["thread"].startswith(f"grill-{V}-") and body.strip() == "Quel coût ?"
    assert len(wakes) == 1


def test_it_joins_the_live_conversation_of_the_grill(wakes):
    t = f"grill-{V}-20261001-101500"
    assert say(gw()).status_code == 200
    first = meta(written()[0])[0]["thread"]
    assert say(gw(), "Et sinon ?").status_code == 200
    assert {meta(f)[0]["thread"] for f in written()} == {first}
    assert t != first


def test_the_thread_is_read_in_the_release_detail(wakes):
    from test_releases import gh_release
    put("runtime/console-gh.json", json.dumps({"gh": [gh_release(W)], "newrel": None, "roadmap": None, "deps": [], "gh_at": 1}))
    put(f"bridge/grills/{W}.json", json.dumps({"questions": [{"id": "q1", "question": "Q ?", "stakes": "high", "options": []}]}))
    try:
        assert say(gw(), "Quel coût ?", id=W).status_code == 200
        rel.forget()
        talk = rel.detail(W).grill.discussion
        assert [(t["from"], t["text"], t["me"]) for t in talk] == [("director", "Quel coût ?", True)]
    finally:
        (HOME / "runtime/console-gh.json").unlink(missing_ok=True)
        rel.forget()


def test_talk_groups_the_messages_of_the_grill_threads_by_release():
    m = v1.load()
    msgs = [{"thread": f"grill-{V}-20261001-101500", "who": "director", "body": "a", "at": "1", "to": "product"},
            {"thread": f"grill-{V}", "who": "guildery", "body": "b", "at": "2", "from": "product"},
            {"thread": "grill-9.9.9", "who": "director", "body": "c", "at": "3"}, {"thread": "dept-governor", "who": "director", "body": "d", "at": "4"},
            {"thread": f"grill-{V}", "who": "guildery", "body": "  ", "at": "5"}]
    assert rel._talk(msgs, {V}, m) == {V: [{"from": "director", "at": "1", "text": "a", "me": True}, {"from": "product", "at": "2", "text": "b", "me": False}]}


@pytest.mark.parametrize("raw,status,field", [({"id": "v9", "text": "x"}, 400, "id"), ({"id": "zz zz", "text": "x"}, 400, "id"), ({"id": V, "text": "  "}, 400, "text"),
                                              ({"id": V, "text": "x" * 4001}, 400, "text"), ({"id": V, "text": 5}, 400, "text"), ({"id": V, "text": "x", "nope": 1}, 400, "nope"),
                                              ({"id": "auto-2026-10-26", "text": "x"}, 409, None)])
def test_refusals_write_nothing(raw, status, field, wakes):
    before = tree()
    r = post(gw(), {"kind": "grill-message", **raw})
    assert r.status_code == status and r.json()["ok"] is False
    if field:
        assert r.json()["error"]["field"] == field
    assert tree() == before and not wakes


def test_a_duplicate_within_30_seconds_is_refused_once(monkeypatch, wakes):
    t = [1000.0]
    monkeypatch.setattr(g.time, "monotonic", lambda: t[0])
    assert say(gw()).status_code == 200
    again = say(gw())
    assert again.status_code == 409 and "vient d'être envoyé" in again.json()["error"]["message"]
    assert len(written()) == 1 and say(gw(), "autre").status_code == 200 and len(written()) == 2
    t[0] += 31
    assert say(gw()).status_code == 200


def test_no_access_and_no_session_write_nothing(wakes):
    before = tree()
    assert say(gw("203.0.113.9")).status_code == 403
    assert say(gw(session=False)).status_code == 401
    assert tree() == before and not wakes
