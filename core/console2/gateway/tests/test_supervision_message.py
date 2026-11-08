"""POST /api/supervision/message {to, text} (SUP-12) : un message du Directeur à un task-master ou au Board Master, déposé dans
runtime/supervision/inbox/<to>/ (`from: director`). Pour un task-master, la passerelle demande ensuite `bin/guildery supervise deliver <to>`
(au mieux : un échec ne change pas la réponse, le tick montrera le message) ; pour le Board Master, rien. Ce n'est pas une ligne du ledger.
Mêmes gardes que /api/command ; refusé sous NO_IMPROVE, comme le message à une carte."""
import json
from datetime import datetime, timezone

import pytest
from conftest import HOME, improve_off_msg
from supervision_fixture import seed
from test_commands import JSON, gw, restore, signed_in, tree, wakes  # noqa: F401

from guildery_gateway import supervision as sup

T0 = datetime(2026, 11, 5, 14, 0, tzinfo=timezone.utc)
INBOX = HOME / "runtime/supervision/inbox"
ACTIONS = HOME / "runtime/supervision/actions.jsonl"


@pytest.fixture(autouse=True)
def seeded(monkeypatch, restore):   # noqa: F811
    monkeypatch.setattr(sup, "_now", lambda: T0)
    logs = {p: p.read_bytes() for p in (HOME / "memory/log/events").glob("*.jsonl")}
    yield seed(HOME, T0)
    for p, data in logs.items():
        p.write_bytes(data)


def send(body, c=None, headers=None):
    return (c or gw()).post("/api/supervision/message", content=body if isinstance(body, str) else json.dumps(body), headers=headers or JSON)


def pending(role: str) -> list:
    return sorted((INBOX / role).glob("*.md")) if (INBOX / role).is_dir() else []


def test_a_message_to_a_task_master_is_one_inbox_file_from_the_director_and_wakes_nothing_itself(wakes):   # noqa: F811
    before = pending("tm-self-1")
    ledger = ACTIONS.read_text() if ACTIONS.exists() else ""   # un test d'avant (« Relancer ») a pu y écrire : seul ce que CE message ajoute compte
    r = send({"to": "tm-self-1", "text": "Laisse s1 tranquille jusqu'à demain."})
    assert r.status_code == 200, r.text
    body = r.json()
    new = [p for p in pending("tm-self-1") if p not in before]
    assert len(new) == 1
    assert body == {"ok": True, "to": "tm-self-1", "file": f"runtime/supervision/inbox/tm-self-1/{new[0].name}", "at": "2026-11-05T14:00:00Z"}
    text = new[0].read_text()
    assert "\nfrom: director\n" in text and text.rstrip().endswith("Laisse s1 tranquille jusqu'à demain.")
    assert wakes == [] and not (HOME / "runtime/supervision/wakes/tm-self-2.json").exists()
    assert (ACTIONS.read_text() if ACTIONS.exists() else "") == ledger   # pas une ligne du ledger


def test_a_message_to_the_board_master_while_absent_waits_in_its_inbox():
    r = send({"to": "boardmaster", "text": "Fais-moi un point ce soir."})
    assert r.status_code == 200 and len(pending("boardmaster")) == 1


def test_an_unknown_task_master_is_400_a_retired_one_409_and_nothing_written():
    before = tree()
    for to in ("tm-self-9", "governor", "tm-self-1/../x", ""):
        r = send({"to": to, "text": "x"})
        assert r.status_code == 400 and r.json()["error"]["field"] == "to", to
    doc = json.loads((HOME / "runtime/supervision/tm/tm-self-2.json").read_text())
    (HOME / "runtime/supervision/tm/tm-self-2.json").write_text(json.dumps({**doc, "retired_at": "2026-11-05T14:30:00+01:00"}))
    retired = tree()
    r = send({"to": "tm-self-2", "text": "x"})
    assert r.status_code == 409 and r.json()["ok"] is False
    assert tree() == retired
    (HOME / "runtime/supervision/tm/tm-self-2.json").write_text(json.dumps(doc))
    assert tree() == before


def test_under_no_improve_it_is_refused_and_nothing_written():
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("Director\n")
    try:
        before = tree()
        r = send({"to": "tm-self-1", "text": "x"})
        assert r.status_code == 409 and r.json()["error"]["message"].startswith(improve_off_msg().split(" : ")[0])
        assert tree() == before
    finally:
        flag.unlink()


@pytest.mark.parametrize("body", [
    {"to": "tm-self-1", "text": "x", "extra": 1},
    {"to": "tm-self-1"},
    {"to": "tm-self-1", "text": "   "},
    {"to": "tm-self-1", "text": "x" * 2001},
    {"to": 1, "text": "x"},
    ["tm-self-1", "x"],
    "pas du json",
])
def test_a_malformed_body_is_400_and_nothing_written(body):
    before = tree()
    assert send(body).status_code == 400
    assert tree() == before


def test_the_guards_of_every_write_apply():
    before = tree()
    assert send({"to": "tm-self-1", "text": "x"}, headers={**JSON, "origin": "http://evil"}).status_code == 403
    assert send({"to": "tm-self-1", "text": "x"}, c=gw(session=False)).status_code == 401
    assert send({"to": "tm-self-1", "text": "x"}, headers={"content-type": "text/plain"}).status_code == 415
    assert tree() == before


def spy(monkeypatch, fail=None):
    calls = []

    def run(argv, **kw):
        calls.append((list(argv), kw.get("cwd")))
        if fail:
            raise fail
        return None
    monkeypatch.setattr(sup.subprocess, "run", run)
    return calls


def test_a_message_to_a_task_master_is_then_delivered_into_its_session_now(monkeypatch):
    calls = spy(monkeypatch)
    r = send({"to": "tm-self-1", "text": "Où en est s1 ?"})
    assert r.status_code == 200, r.text
    assert calls == [([str(HOME.resolve() / "bin/guildery"), "supervise", "deliver", "tm-self-1"], str(HOME.resolve()))]   # the gateway resolves its home (/var is /private/var on macOS)


def test_a_failed_delivery_changes_nothing_for_the_director_the_tick_will_show_it(monkeypatch):
    for fail in (OSError("no bin/guildery"), sup.subprocess.TimeoutExpired("x", 20)):
        before = pending("tm-self-1")
        spy(monkeypatch, fail)
        r = send({"to": "tm-self-1", "text": "Encore ?"})
        assert r.status_code == 200, r.text
        assert len([p for p in pending("tm-self-1") if p not in before]) == 1


def test_nothing_is_delivered_for_the_board_master_nor_for_a_refused_message(monkeypatch):
    calls = spy(monkeypatch)
    assert send({"to": "boardmaster", "text": "Bonjour"}).status_code == 200
    assert send({"to": "tm-self-9", "text": "?"}).status_code == 400
    assert send({"to": "tm-self-1", "text": " "}).status_code == 400
    assert calls == []
