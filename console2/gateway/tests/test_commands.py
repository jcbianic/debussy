"""POST /api/command (J3) : le verdict seul, par la fonction de la v1, sur l'état factice. Chaque test rend l'état tel qu'il l'a trouvé
(les autres fichiers de tests comptent les cartes) ; un refus n'écrit RIEN."""
import hashlib
import json
import re

import pytest
from conftest import DAY, HOME

from guildery_gateway import commands, v1
from guildery_gateway.state import SOURCE

A1, B1, C1, D1, E1 = (f"{DAY}-{x}1" for x in "abcde")
INBOX = HOME / "bridge/inbox"
JSON = {"content-type": "application/json"}


def tree() -> dict[str, str]:
    return {str(p.relative_to(HOME)): hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted(HOME.rglob("*")) if p.is_file()}


@pytest.fixture(autouse=True)
def restore():
    """L'état factice est partagé par toute la session : ce que le test ajoute est retiré ensuite."""
    before = tree()
    dirs = {p for p in HOME.rglob("*") if p.is_dir()}
    yield
    for rel in set(tree()) - set(before):
        (HOME / rel).unlink()
    for p in sorted((p for p in HOME.rglob("*") if p.is_dir() and p not in dirs), reverse=True):
        p.rmdir()
    assert tree() == before


@pytest.fixture()
def wakes(monkeypatch):
    """wake() lance guildery-tick.service : ici, il compte seulement."""
    calls = []
    monkeypatch.setattr(v1.load(), "wake", lambda: calls.append(1))
    return calls


def gw(peer="127.0.0.1", host="127.0.0.1:8910"):
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    SOURCE.ttl = 0
    return TestClient(app, base_url=f"http://{host}", client=(peer, 50000))


@pytest.fixture()
def client(wakes):
    return gw()


def post(c, body, headers=None, **kw):
    return c.post("/api/command", content=body if isinstance(body, (bytes, str)) else json.dumps(body), headers=headers or JSON, **kw)


def verdict(c, task, v, note=None, **kw):
    return post(c, {"kind": "verdict", "task": task, "verdict": v, **({"note": note} if note is not None else {})}, **kw)


def written() -> list:
    return sorted(INBOX.glob("*.md")) if INBOX.exists() else []


def meta(path) -> tuple[dict, str]:
    head, body = path.read_text().split("---\n", 2)[1:]
    return dict(line.split(": ", 1) for line in head.splitlines()), body


def card(c, task):
    return next(x for x in c.get("/api/state").json()["cards"] if x["task"] == task)


# ── le go ──
def test_go_writes_one_inbox_message_with_the_v1_meta(client, wakes):
    assert card(client, A1)["step"] == "awaiting-verdict"
    r = verdict(client, A1, "validate")
    assert r.status_code == 200
    (f,) = written()
    m, body = meta(f)
    assert m["proposal"] == A1 and m["answer"] == "go" and m["thread"] == f"proposal-{A1}"
    assert m["from"] == "director" and m["to"] == "governor" and m["via"] == "console" and m["channel"] == "console"
    assert A1 in body and "Go" in body
    assert r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    assert wakes == [1]
    assert card(client, A1)["step"] == "go-sent"   # la v1 la voit « Go en attente du maestro » : transmis, aucune session ne tourne


def test_go_twice_is_a_conflict_and_writes_once(client):
    assert verdict(client, A1, "validate").status_code == 200
    r = verdict(client, A1, "validate")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    assert len(written()) == 1


def test_reframe_needs_a_note_and_goes_to_ops(client):
    r = verdict(client, A1, "adjust")
    assert r.status_code == 400 and r.json() == {"ok": False, "error": {"code": "invalid", "message": "une note est requise pour recadrer", "field": "note"}}
    assert verdict(client, A1, "adjust", "   ").status_code == 400
    assert written() == []
    assert verdict(client, A1, "adjust", "plus petit").status_code == 200
    (f,) = written()
    m, body = meta(f)
    assert m["answer"] == "reframe" and m["to"] == "ops" and "Note : plus petit" in body


def test_reject_is_close(client):
    assert verdict(client, A1, "reject").status_code == 200
    (f,) = written()
    assert meta(f)[0]["answer"] == "close"
    assert card(client, A1)["step"] == "closed"


# ── ce que la passerelle ne sert pas ──
@pytest.mark.parametrize("command", [
    {"kind": "close", "task": A1}, {"kind": "problem", "description": "x"}, {"kind": "retry", "task": A1},
    {"kind": "answer", "task": A1, "question": "q", "text": "t"}, {"kind": "quota-refresh"}, {"kind": "nimportequoi"}, {},
])
def test_any_other_command_is_unsupported(client, command):
    r = post(client, command)
    assert r.status_code == 501 and r.json()["error"]["code"] == "unsupported"
    assert written() == []


def test_later_does_not_exist_in_the_contract(client):
    r = verdict(client, A1, "later")
    assert r.status_code == 501 and r.json()["error"]["code"] == "unsupported"
    assert written() == []


@pytest.mark.parametrize("command", [
    {"kind": "verdict", "task": A1, "verdict": "peut-etre"}, {"kind": "verdict", "task": A1}, {"kind": "verdict", "verdict": "validate"},
    {"kind": "verdict", "task": "../x", "verdict": "validate"}, {"kind": "verdict", "task": A1, "verdict": "validate", "extra": 1},
    {"kind": "verdict", "task": A1, "verdict": "adjust", "note": "x" * 2001}, {"kind": "verdict", "task": A1, "verdict": "adjust", "note": 3},
])
def test_malformed_verdicts_are_invalid(client, command):
    r = post(client, command)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid"
    assert written() == []


def test_unreadable_bodies_are_invalid(client):
    for body in ("pas du json", "[1]", "null", b"\xff\xfe"):
        r = post(client, body)
        assert r.status_code == 400 and r.json()["ok"] is False
    assert written() == []


# ── les refus de la v1 (act), sans copie de la règle ──
def test_unknown_card_is_refused(client):
    r = verdict(client, f"{DAY}-zz9", "validate")
    assert r.status_code == 400 and r.json()["error"] == {"code": "invalid", "message": "amélioration introuvable", "field": "task"}
    assert verdict(client, "x" * 64, "validate").status_code == 400   # plus long que l'id de la v1 : pas tronqué en une autre carte
    assert written() == []


@pytest.mark.parametrize("task,step", [(D1, "delivered"), (E1, "closed")])
def test_delivered_or_closed_cards_refuse_everything(client, task, step):
    assert card(client, task)["step"] == step
    for v in ("validate", "adjust", "reject"):
        r = verdict(client, task, v, "n")
        assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "déjà livrée ou fermée" in r.json()["error"]["message"]
    assert written() == []


def test_idea_not_framed_yet_only_accepts_close(client):
    assert card(client, B1)["step"] == "framing"
    r = verdict(client, B1, "validate")
    assert r.status_code == 409 and "pas encore cadrée" in r.json()["error"]["message"]
    assert verdict(client, B1, "adjust", "n").status_code == 409
    assert written() == []
    assert verdict(client, B1, "reject").status_code == 200 and len(written()) == 1


def test_a_building_card_cannot_be_gone_twice_but_can_be_closed(client):
    assert card(client, C1)["step"] == "building"
    r = verdict(client, C1, "validate")
    assert r.status_code == 409 and "déjà tranchée" in r.json()["error"]["message"]
    assert written() == []
    assert verdict(client, C1, "reject").status_code == 200


def test_no_improve_refuses_go_and_reframe_but_accepts_close(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("Director\n")
    r = verdict(client, A1, "validate")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and r.json()["error"]["message"] == v1.load().IMPROVE_OFF_MSG
    assert verdict(client, A1, "adjust", "n").status_code == 409
    assert written() == []
    assert verdict(client, A1, "reject").status_code == 200
    assert len(written()) == 1
    flag.unlink()


# ── accès ──
def test_capabilities_announce_the_verdict(client):
    assert client.get("/api/state").json()["capabilities"] == ["verdict"]


def test_lan_client_through_the_console_is_allowed(client):
    assert verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "192.168.1.42"}).status_code == 200


def test_client_off_lan_and_off_devices_is_refused_and_nothing_is_written(client):
    before = tree()
    r = verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"})
    assert r.status_code == 403 and r.json()["ok"] is False and "non autorisé (203.0.113.9)" in r.json()["error"]["message"]
    assert tree() == before   # ni inbox, ni événement remote.refused, ni runtime/remote.json
    assert not (HOME / "runtime/remote.json").exists() and not list((HOME / "memory/log/events").glob("*remote*"))
    assert "remote.refused" not in "".join(p.read_text() for p in (HOME / "memory/log/events").glob("*.jsonl"))


def test_the_header_is_ignored_unless_the_peer_is_loopback(wakes):
    before = tree()
    for peer, hdr in (("203.0.113.9", "127.0.0.1"), ("203.0.113.9", "192.168.1.42"), ("2001:db8::1", "127.0.0.1")):
        r = verdict(gw(peer), A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: hdr})
        assert r.status_code == 403, (peer, hdr)
    assert tree() == before
    # un pair du LAN sans en-tête est lui-même le client ; son en-tête menteur ne change rien
    lan = gw("192.168.1.7")
    assert verdict(lan, B1, "reject", headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}).status_code == 200


def test_a_peer_off_lan_without_header_is_refused(wakes):
    assert verdict(gw("203.0.113.9"), A1, "validate").status_code == 403
    assert written() == []


def test_unreadable_client_header_is_refused(client):
    r = verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "pas-une-ip"})
    assert r.status_code == 403 and written() == []


def test_authorised_device_needs_remote_on(client):
    (HOME / "operating").mkdir(exist_ok=True)
    (HOME / "operating/remote-devices.json").write_text(json.dumps({"203.0.113.9": "telephone"}))
    h = {**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}
    r = verdict(client, A1, "validate", headers=h)
    assert r.status_code == 403 and "Accès distant fermé" in r.json()["error"]["message"] and written() == []
    (HOME / "operating/REMOTE_ON").write_text("console\n")
    assert verdict(client, A1, "validate", headers=h).status_code == 200
    assert len(written()) == 1


def test_access_checks_the_v1_functions_without_counting_use():
    m = v1.load()
    assert commands.access("127.0.0.1") == "" and commands.access("::1") == "" and commands.access("::ffff:192.168.1.5") == ""
    assert commands.access("10.9.9.9") != ""
    assert m.REMOTE.refused == {} and m.REMOTE.recent == []   # admit() aurait compté et journalisé


def test_client_ip_rules():
    assert commands.client_ip("127.0.0.1", None) == "127.0.0.1"
    assert commands.client_ip("127.0.0.1", " 192.168.1.9 ") == "192.168.1.9"
    assert commands.client_ip("::1", "::ffff:192.168.1.9") == "192.168.1.9"
    assert commands.client_ip("::ffff:127.0.0.1", "10.0.0.1") == "10.0.0.1"
    assert commands.client_ip("192.168.1.2", "10.0.0.1") == "192.168.1.2"
    assert commands.client_ip("203.0.113.9", "127.0.0.1") == "203.0.113.9"
    assert commands.client_ip(None, "127.0.0.1") == ""
    with pytest.raises(ValueError):
        commands.client_ip("127.0.0.1", "abc")


# ── protection des POST ──
def test_body_over_the_cap_is_refused_unread(client):
    r = post(client, json.dumps({"kind": "verdict", "task": A1, "verdict": "adjust", "note": "x" * 5000}))
    assert r.status_code == 413 and r.json()["ok"] is False
    r = client.post("/api/command", content=iter([b"{" + b" " * 3000, b" " * 3000, b"}"]), headers=JSON)   # sans Content-Length
    assert r.status_code == 413
    assert written() == []


def test_browser_requests_content_type_and_host_are_refused(client):
    ok = {"kind": "verdict", "task": A1, "verdict": "validate"}
    assert post(client, ok, headers={**JSON, "origin": "http://evil.example"}).status_code == 403
    assert post(client, ok, headers={"content-type": "text/plain"}).status_code == 415
    assert post(client, ok, headers={"x-autre": "1"}).status_code == 415
    assert post(gw(host="evil.example:8910"), ok).status_code == 403
    assert post(gw(host="localhost:8910"), json.dumps({"kind": "close"})).status_code == 501   # localhost est admis
    assert written() == []


def test_the_gateway_listens_on_loopback_only():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[3] / "bin/gateway").read_text()
    assert re.search(r'--host "\$\{GATEWAY_HOST:-127\.0\.0\.1\}"', text)
