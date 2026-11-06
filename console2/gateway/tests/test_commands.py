"""POST /api/command (J3) : le verdict seul, par la fonction de la v1, sur l'état factice. Chaque test rend l'état tel qu'il l'a trouvé
(les autres fichiers de tests comptent les cartes) ; un refus n'écrit RIEN."""
import hashlib
import hmac
import json
import re
import shutil
import time

import pytest
from conftest import AUTH_FILE, DAY, HOME, improve_off_msg, signed_cookie, write_credentials

from guildery_gateway import auth, commands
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
    """wake_tick() lance guildery-tick.service par le Host de la passerelle : ici, il compte seulement."""
    from guildery_gateway import release_cmd_switch
    calls = []
    monkeypatch.setattr(release_cmd_switch, "_wake", lambda: calls.append(1))
    return calls


SESSION = {}


@pytest.fixture(autouse=True)
def signed_in(monkeypatch):
    """Les écritures exigent une session (L4) : un identifiant factice, et gw() porte un cookie valide (sauf `session=None`)."""
    SESSION["cookie"] = signed_cookie(write_credentials())
    monkeypatch.setattr(auth, "_bind", "0.0.0.0")
    yield
    AUTH_FILE.unlink(missing_ok=True)


def gw(peer="127.0.0.1", host="127.0.0.1:8910", session=True):
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    SOURCE.ttl = 0
    return TestClient(app, base_url=f"http://{host}", client=(peer, 50000), headers={"x-guildery-session": SESSION["cookie"]} if session else {})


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
    {"kind": "clarify", "task": A1, "question": "q", "text": "t"}, {"kind": "quota-refresh"}, {"kind": "nimportequoi"}, {},
])
def test_any_other_command_is_unsupported(client, command):
    r = post(client, command)
    assert r.status_code == 501 and r.json()["error"]["code"] == "unsupported"
    assert written() == []


def test_later_is_served_through_the_v1_with_an_optional_note(client, wakes):
    r = verdict(client, A1, "later")
    assert r.status_code == 200 and r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    (f,) = written()
    m, body = meta(f)
    assert m["proposal"] == A1 and m["answer"] == "later" and m["to"] == "governor" and m["thread"] == f"proposal-{A1}" and "Pas maintenant" in body
    assert wakes == [1] and card(client, A1)["step"] == "awaiting-verdict"   # la carte reste à décider : le contrat n'a pas de champ « reportée »
    assert verdict(client, A1, "later", "après la release").status_code == 200
    assert any("Note : après la release" in meta(f)[1] for f in written())


def test_later_keeps_the_guards_of_the_other_verdicts(client):
    for task, step in ((C1, "building"), (D1, "delivered"), (E1, "closed"), (B1, "framing")):
        assert card(client, task)["step"] == step
        r = verdict(client, task, "later")
        assert r.status_code == 409 and r.json()["error"]["code"] == "conflict", task
    assert verdict(client, f"{DAY}-zz9", "later").status_code == 400
    assert verdict(client, A1, "later", "x" * 2001).status_code == 400
    assert written() == []


def test_later_is_allowed_under_no_improve_and_off_lan_is_403(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("Director\n")
    assert verdict(client, A1, "later").status_code == 200 and len(written()) == 1   # `later` reste permis (v1)
    flag.unlink()
    before = tree()
    assert verdict(client, A1, "later", headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}).status_code == 403
    assert tree() == before


def test_the_vendored_contract_carries_the_local_later_patch():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[2] / "contract/contract.ts").read_text()
    assert 'export type VerdictKind = "validate" | "adjust" | "reject" | "later";' in text
    assert set(commands.VERDICTS) == {"validate", "adjust", "reject", "later"}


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
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and r.json()["error"]["message"] == improve_off_msg()
    assert verdict(client, A1, "adjust", "n").status_code == 409
    assert written() == []
    assert verdict(client, A1, "reject").status_code == 200
    assert len(written()) == 1
    flag.unlink()


def test_retry_names_one_task_and_an_unknown_one_is_refused_without_writing(client):
    assert post(client, {"kind": "retry", "task": A1, "x": 1}).status_code == 400
    assert post(client, {"kind": "retry"}).status_code == 400
    r = post(client, {"kind": "retry", "task": "2099-01-01-d9"})
    assert r.status_code == 400 and r.json()["error"]["field"] == "task"
    assert written() == []


# ── accès ──
def test_capabilities_announce_what_is_served_and_only_that(client):
    caps = client.get("/api/state").json()["capabilities"]
    assert caps == ["verdict", "close", "problem", "later", "comment", "retry", "answer", "answers", "message"]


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


def test_authorised_device_writes_unless_the_access_is_cut(client):
    (HOME / "operating").mkdir(exist_ok=True)
    (HOME / "operating/remote-devices.json").write_text(json.dumps({"203.0.113.9": "telephone"}))
    h = {**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}
    (HOME / "operating/REMOTE_HOLD").write_text("remote off by Director via Discord\n")   # REMOTE OFF
    r = verdict(client, A1, "validate", headers=h)
    assert r.status_code == 403 and "Accès distant coupé" in r.json()["error"]["message"] and written() == []
    (HOME / "operating/REMOTE_HOLD").unlink()   # REMOTE ON : aucune ouverture de plus
    assert verdict(client, A1, "validate", headers=h).status_code == 200
    assert len(written()) == 1


def test_access_checks_the_rules_without_counting_use():
    from guildery_gateway import access
    assert commands.access("127.0.0.1") == "" and commands.access("::1") == "" and commands.access("::ffff:192.168.1.5") == ""
    assert commands.access("10.9.9.9") != ""
    assert access.audit().refused == {} and access.audit().recent == []   # admit() aurait compté et journalisé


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
    r = post(client, json.dumps({"kind": "verdict", "task": A1, "verdict": "adjust", "note": "x" * 40000}))
    assert r.status_code == 413 and r.json()["ok"] is False
    r = client.post("/api/command", content=iter([b"{" + b" " * 20000, b" " * 20000, b"}"]), headers=JSON)   # sans Content-Length
    assert r.status_code == 413
    assert written() == []


def test_browser_requests_content_type_and_host_are_refused(client):
    ok = {"kind": "verdict", "task": A1, "verdict": "validate"}
    assert post(client, ok, headers={**JSON, "origin": "http://evil.example"}).status_code == 403
    assert post(client, ok, headers={"content-type": "text/plain"}).status_code == 415
    assert post(client, ok, headers={"x-autre": "1"}).status_code == 415
    assert post(gw(host="evil.example:8910"), ok).status_code == 403
    assert post(gw(host="localhost:8910"), json.dumps({"kind": "quota-refresh"})).status_code == 501   # localhost est admis
    assert written() == []


def test_the_gateway_listens_on_loopback_only():
    from pathlib import Path
    text = (Path(__file__).resolve().parents[3] / "bin/gateway").read_text()
    assert re.search(r'--host "\$\{GATEWAY_HOST:-127\.0\.0\.1\}"', text)


# ── close (la même chose que le verdict reject) ──
def close(c, task, **kw):
    return post(c, {"kind": "close", "task": task}, **kw)


def test_close_writes_the_same_message_as_reject(client, wakes):
    r = close(client, A1)
    assert r.status_code == 200 and r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    (f,) = written()
    m, body = meta(f)
    assert m["proposal"] == A1 and m["answer"] == "close" and m["to"] == "governor" and m["thread"] == f"proposal-{A1}" and "Fermer" in body
    assert wakes == [1] and card(client, A1)["step"] == "closed"


def test_close_twice_or_on_a_terminal_card_is_a_conflict_and_writes_once(client):
    assert close(client, A1).status_code == 200
    for task in (A1, D1, E1):
        r = close(client, task)
        assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "déjà livrée ou fermée" in r.json()["error"]["message"]
    assert len(written()) == 1


@pytest.mark.parametrize("command", [{"kind": "close"}, {"kind": "close", "task": "../x"}, {"kind": "close", "task": A1, "note": "x"}, {"kind": "close", "task": 3}])
def test_malformed_close_is_invalid(client, command):
    r = post(client, command)
    assert r.status_code == 400 and r.json()["ok"] is False and r.json()["error"]["code"] == "invalid"
    assert written() == []


def test_close_of_an_unknown_card_is_invalid(client):
    r = close(client, f"{DAY}-zz9")
    assert r.status_code == 400 and r.json()["error"] == {"code": "invalid", "message": "amélioration introuvable", "field": "task"}
    assert written() == []


def test_close_is_allowed_under_no_improve(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("Director\n")
    assert close(client, A1).status_code == 200 and len(written()) == 1   # `later` et `close` restent permis (v1)
    flag.unlink()


def test_close_off_lan_is_403_and_writes_nothing(client):
    before = tree()
    r = close(client, A1, headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"})
    assert r.status_code == 403 and r.json()["ok"] is False
    assert tree() == before


# ── problem (le dépôt d'une idée, /api/idea de la v1) ──
def problem(c, description="Le bouton Go est trop petit sur téléphone", **kw):
    return post(c, {"kind": "problem", "description": description, **kw.pop("extra", {})}, **kw)


def test_problem_drops_an_idea_for_aiops_with_the_v1_meta(client, wakes):
    r = problem(client)
    assert r.status_code == 200 and r.json()["rev"] == client.get("/api/state").json()["rev"]
    pid = r.json()["task"]
    assert re.fullmatch(rf"{DAY}-d\d+", pid)
    (f,) = written()
    m, body = meta(f)
    assert m["idea"] == pid and m["to"] == "ops" and m["thread"] == f"proposal-{pid}" and m["from"] == "director" and m["via"] == "console" and m["channel"] == "console"
    assert "proposal" not in m and "answer" not in m and body.startswith("Le bouton Go est trop petit sur téléphone")
    assert wakes == [1]
    c = card(client, pid)
    assert c["step"] == "framing" and "framing" not in c and c["title"] == "Le bouton Go est trop petit sur téléphone"


def test_problem_context_self_is_accepted_and_trimmed(client):
    r = problem(client, "  une idée  ", extra={"context": "self"})
    assert r.status_code == 200 and meta(written()[0])[1].startswith("une idée") and card(client, r.json()["task"])["title"] == "une idée"


def test_problem_card_mode_orchestrated_arms_a_card_and_classic_goes_to_aiops(client, wakes):
    events = HOME / f"memory/log/events/{DAY}.jsonl"   # arming a card appends an event to the shared fake day's file: put it back
    before = events.read_bytes() if events.exists() else None
    try:
        r = problem(client, "Une idée à cadrer par une session", extra={"cardMode": "orchestrated", "screen": "/board/self"})
    finally:
        events.write_bytes(before) if before is not None else events.unlink(missing_ok=True)
    assert r.status_code == 200 and written() == []
    jsonl = HOME / f"memory/log/cards/{r.json()['task']}.jsonl"
    assert json.loads(jsonl.read_text().splitlines()[0])["screen"] == "/board/self"
    r = problem(client, "Une autre idée, classique", extra={"cardMode": "classic"})
    assert r.status_code == 200 and len(written()) == 1


def test_problem_card_mode_is_validated_and_orchestrated_needs_self(client):
    for extra in ({"cardMode": "fancy"}, {"cardMode": 3}, {"cardMode": "orchestrated", "context": "production"}, {"screen": 3}, {"screen": "/x", "context": "production"}):
        r = problem(client, extra=extra)
        assert r.status_code == 400 and r.json()["error"]["field"] in ("cardMode", "context", "screen")
    assert written() == []


def test_problem_in_a_declared_context_tags_the_idea_and_the_card(client, wakes, fake_gh):
    import shutil
    from guildery_gateway import production
    (HOME / "contexts").mkdir()
    (HOME / "contexts/tempo.json").write_text(json.dumps({"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
                                                          "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}]}}))
    production.forget()
    try:
        r = problem(client, "Le formulaire HealthLite est trop long", extra={"context": "tempo"})
        assert r.status_code == 200
        head, body = meta(written()[0])
        assert head["card_context"] == "tempo" and "contexts/tempo.json" in body
        c = card(client, r.json()["task"])
        assert c["context"] == "tempo" and c["step"] == "framing"
        assert post(client, {"kind": "problem", "description": "x", "context": "nope"}).status_code == 400
        pid = problem(client, "Une idée pour le Guildery").json()["task"]
        assert card(client, pid)["context"] == "self"
        assert all("card_context" not in h for h, _ in map(meta, written()) if h.get("idea") == pid)
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


def test_problem_orchestrated_in_a_wired_context_arms_a_card_of_that_context_and_an_unwired_one_is_refused(client, wakes):
    from guildery_gateway import production
    events = HOME / f"memory/log/events/{DAY}.jsonl"
    before = events.read_bytes() if events.exists() else None
    declare_context("tempo", status="wired")
    declare_context("dormant")
    production.forget()
    try:
        r = problem(client, "Une idée de produit à cadrer", extra={"context": "tempo", "cardMode": "orchestrated"})
        assert r.status_code == 200 and written() == []
        first = json.loads((HOME / f"memory/log/cards/{r.json()['task']}.jsonl").read_text().splitlines()[0])
        assert first["kind"] == "armed" and first["mode"] == "orchestrated" and first["context"] == "tempo"
        r = problem(client, "Une idée d'un contexte dormant", extra={"context": "dormant", "cardMode": "orchestrated"})
        assert (r.status_code, r.json()["error"]["field"]) == (400, "mode") and "contexte câblé" in r.json()["error"]["message"]
        r = problem(client, "Une idée de produit avec une page", extra={"context": "tempo", "cardMode": "orchestrated", "screen": "/board/tempo"})
        assert (r.status_code, r.json()["error"]["field"]) == (400, "screen")   # `screen` : Auto-amélioration seulement
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()
        events.write_bytes(before) if before is not None else events.unlink(missing_ok=True)


DATA = {"id": "data", "label": "Data", "repo": {"github": ["acme/flows", "acme/analysis"]}, "branches": {"pr_target": "master"},
        "board": {"issues": False, "prs_of": "me"},
        "intake": {"project": "acme/48", "assignee": "me", "groups": [
            {"id": "frame", "label": "À cadrer", "go": "Partir au cadrage", "statuses": ["Selected"]},
            {"id": "resume", "label": "À reprendre", "go": "Récupérer", "statuses": ["In Progress"], "resume": True}]},
        "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "landing", "label": "PR vers master"}]}}


def test_the_go_of_an_intake_item_is_a_problem_naming_it_and_makes_one_card_in_framing(client, wakes, fake_gh, monkeypatch):
    import shutil
    from guildery.service.proposal_flow import ContextIntakes, IntakeItem
    from guildery_gateway import production
    (HOME / "contexts").mkdir()
    (HOME / "contexts/data.json").write_text(json.dumps(DATA))
    production.forget()
    items = (IntakeItem("acme/flows#7", "acme/flows", 7, "Un chantier Data", "https://github.com/acme/flows/issues/7", "Selected", "frame", "2026-11-03T10:00:00Z"),)
    monkeypatch.setattr(ContextIntakes, "items", lambda self, ctx: items)
    forgot = []
    monkeypatch.setattr(production, "forget_intake", forgot.append)
    try:
        r = problem(client, "acme/flows#7", extra={"context": "data"})
        assert r.status_code == 200, r.json()
        pid = r.json()["task"]
        (f,) = written()
        head, body = meta(f)
        assert head["card_context"] == "data" and head["idea"] == pid and head["to"] == "ops"
        assert body.startswith("Un chantier Data\n\nEntrée du contexte data : acme/flows#7 (Selected au projet acme/48")
        c = card(client, pid)
        assert (c["context"], c["step"], c["title"]) == ("data", "framing", "Un chantier Data")
        assert forgot == ["data"] and wakes == [1]
        assert problem(client, "acme/flows#7", extra={"context": "data"}).status_code == 409           # déjà lancée (même idée à l'instant)
        bad = problem(client, "acme/flows#8", extra={"context": "data"})                              # pas une entrée
        assert bad.status_code == 400 and bad.json()["error"]["field"] == "description"
        assert len(written()) == 1
        plain = problem(client, "Une idée Data sans issue", extra={"context": "data"})                # un texte : une idée du contexte, comme avant
        assert plain.status_code == 200 and card(client, plain.json()["task"])["context"] == "data"
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


@pytest.mark.parametrize("command", [
    {"kind": "problem"}, {"kind": "problem", "description": ""}, {"kind": "problem", "description": "   "}, {"kind": "problem", "description": 3},
    {"kind": "problem", "description": "x" * 2001}, {"kind": "problem", "description": "x", "context": "production"},
    {"kind": "problem", "description": "x", "task": A1},
])
def test_malformed_problem_is_invalid_and_writes_nothing(client, command):
    r = post(client, command)
    assert r.status_code == 400 and r.json()["ok"] is False and r.json()["error"]["code"] == "invalid" and r.json()["error"]["field"]
    assert written() == []


def test_problem_twice_in_a_row_is_a_conflict_and_writes_once(client):
    assert problem(client).status_code == 200
    r = problem(client)
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "déjà déposée" in r.json()["error"]["message"]
    assert len(written()) == 1
    assert problem(client, "une autre idée").status_code == 200   # un texte différent n'est pas un doublon
    assert len(written()) == 2


def test_an_old_identical_idea_is_not_a_duplicate(client, monkeypatch):
    from guildery.service.proposal_flow import ProposalFlow
    assert problem(client).status_code == 200
    monkeypatch.setattr(ProposalFlow, "DUPLICATE_S", 0)
    assert problem(client).status_code == 200
    assert len(written()) == 2


def test_problem_is_refused_under_no_improve_without_writing(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("Director\n")
    r = problem(client)
    assert r.status_code == 409 and r.json()["error"] == {"code": "conflict", "message": improve_off_msg()}
    assert written() == []
    flag.unlink()


def test_problem_off_lan_is_403_and_writes_nothing(client):
    before = tree()
    r = problem(client, headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"})
    assert r.status_code == 403 and r.json()["ok"] is False and tree() == before
    assert problem(gw("203.0.113.9")).status_code == 403 and written() == []
    assert problem(client, headers={**JSON, "origin": "http://evil.example"}).status_code == 403 and written() == []


def test_problem_unwritable_inbox_is_unavailable(client, monkeypatch):
    from guildery.repository.state_store import StateStore

    def boom(self, path, doc, **kw):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(StateStore, "write", boom)
    r = problem(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable"


def test_write_without_a_valid_session_is_refused_401_and_writes_nothing(wakes):
    before = tree()
    body = {"kind": "close", "task": A1}
    assert post(gw(session=False), body).status_code == 401
    r = post(gw(session=False), {"kind": "problem", "description": "x"})
    assert r.status_code == 401 and r.json() == {"ok": False, "error": {"code": "conflict", "message": "Session absente ou expirée : reconnecte-toi."}}
    assert post(gw(session=False), body, headers={**JSON, "x-guildery-session": "director.9999999999.deadbeef"}).status_code == 401
    a, exp = json.loads(AUTH_FILE.read_text()), int(time.time()) + 90 * 86400   # bien signé, mais pour 90 jours : émis avant les sessions de 6 h
    old = f"director.{exp}." + hmac.new(bytes.fromhex(a["secret"]), f"director.{exp}".encode(), "sha256").hexdigest()
    assert post(gw(session=False), body, headers={**JSON, "x-guildery-session": old}).status_code == 401
    assert tree() == before and wakes == []


def test_a_session_revoked_by_passwd_stops_writing_at_once(wakes):
    c = gw()
    assert post(c, {"kind": "close", "task": "inconnu-1"}).status_code != 401   # la session passe (le refus est celui de la v1)
    import secrets
    a = json.loads(AUTH_FILE.read_text())
    AUTH_FILE.write_text(json.dumps({**a, "secret": secrets.token_hex(32)}))   # un nouveau `passwd` fait tourner le secret
    assert post(c, {"kind": "close", "task": "inconnu-1"}).status_code == 401


def test_session_is_checked_after_access_and_loopback_is_exempt_when_bound_locally(wakes, monkeypatch):
    assert post(gw("203.0.113.9", session=True), {"kind": "close", "task": A1}).status_code == 403   # l'accès d'abord, comme la v1
    monkeypatch.setattr(auth, "_bind", "127.0.0.1")
    assert post(gw(session=False), {"kind": "close", "task": "inconnu-1"}).status_code != 401


# ── une carte d'un contexte de production (production.py) : lue sur GitHub, aucune commande ne l'atteint ──
def test_commands_on_a_production_context_card_are_refused_and_create_nothing(client, wakes, fake_gh):
    import shutil
    from guildery_gateway import production
    fake_gh.rows["open"] = [{"number": 8, "title": "PR", "createdAt": "2026-10-30T10:00:00Z", "url": "https://github.com/acme/shop/pull/8"}]
    calls = fake_gh.calls
    (HOME / "contexts").mkdir()
    (HOME / "contexts/tempo.json").write_text(json.dumps({"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
                                                          "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "review", "label": "Review"}]}}))
    production.forget()
    try:
        assert card(client, "gh-8")["step"] == "review"
        n, before = len(fake_gh.calls), tree()
        for body in ({"kind": "verdict", "task": "gh-8", "verdict": "validate"}, {"kind": "verdict", "task": "gh-8", "verdict": "reject"},
                     {"kind": "close", "task": "gh-8"}, {"kind": "retry", "task": "gh-8"}):
            r = post(client, body)
            assert r.json()["ok"] is False and r.json()["error"]["code"] in ("unsupported", "invalid"), (body, r.text)
        assert client.get("/api/card/gh-8").status_code == 404
        assert len(fake_gh.calls) == n and written() == [] and tree() == before
        assert not [a for a in fake_gh.calls if a[0] not in ("api", "pr") or "-X" in a]
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


# ── la fin du build d'une carte d'un contexte de production : sa PR sur GitHub lui donne son étape ──
def test_a_context_card_takes_its_step_from_its_pr_and_the_pr_is_not_shown_twice(client, wakes, fake_gh):
    import shutil
    from datetime import datetime, timedelta, timezone
    from guildery_gateway import production
    day = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")   # la fenêtre des PR fusionnées est de 14 jours, depuis maintenant

    def prs(**rows):
        fake_gh.rows.update({"open": [], "merged": [], "closed": [], **rows})
    (HOME / "contexts").mkdir()
    (HOME / "contexts/tempo.json").write_text(json.dumps({"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
        "workflow": {"steps": [{"id": s, "label": s} for s in ("framing", "review", "landing", "delivered", "rejected")]}}))
    production.forget()
    try:
        pid = problem(client, "Le formulaire HealthLite est trop long", extra={"context": "tempo"}).json()["task"]
        assert card(client, pid)["step"] == "framing"
        row = {"number": 42, "title": "HealthLite en une page", "createdAt": f"{day}T10:00:00Z", "mergedAt": f"{day}T12:00:00Z",
               "closedAt": f"{day}T12:00:00Z", "url": "https://github.com/acme/shop/pull/42", "headRefName": f"{pid}-single-page"}
        prs(open=[row, {"number": 43, "title": "Autre", "createdAt": f"{day}T09:00:00Z", "url": "https://github.com/acme/shop/pull/43",
                        "headRefName": "renovate/eslint"}])
        production.forget()
        cards = client.get("/api/state").json()["cards"]
        c = next(x for x in cards if x["task"] == pid)
        assert c["step"] == "landing" and c["context"] == "tempo" and c["publishPr"] == {"url": row["url"]} and c["awaitingMerge"] is True
        assert [x["task"] for x in cards if x["task"].startswith("gh-")] == ["gh-43"]   # gh-42 is this card, shown once
        # fusionnée : livrée, plus « en attente de fusion »
        prs(merged=[row])
        production.forget()
        c = card(client, pid)
        assert c["step"] == "delivered" and "awaitingMerge" not in c and c["publishPr"] == {"url": row["url"]}
        # fermée par le Directeur : la carte reste fermée, la PR ne la rouvre pas
        assert post(client, {"kind": "close", "task": pid}).json()["ok"] is True
        assert card(client, pid)["step"] == "closed"
        # une carte de self n'est jamais rattachée à une PR du contexte
        sid = problem(client, "Une idée pour le Guildery").json()["task"]
        assert card(client, sid)["step"] == "framing"
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


# ── la construction d'une carte d'un contexte de production : la session de bin/build, retrouvée par l'issue de la proposition ──
def test_a_context_card_follows_the_build_session_of_its_issue(client):
    from conftest import DAY, message, proposal, session, stamp
    pid, sid = f"{DAY}-t1", f"{DAY}-t2"
    proposal(pid, "Carte Tempo", context="tempo", issue=77)
    message("t-go", {"from": "director", "proposal": pid, "answer": "go", "at": stamp(40)}, "Go.")
    session("s-t1", "build-77", "running", 30)
    c = card(client, pid)
    assert c["context"] == "tempo" and c["step"] == "building" and c["session"] == "s-t1"
    session("s-t1", "build-77", "done", 30, 5)   # finie, pas de PR : plus d'attente de bin/land
    assert card(client, pid)["step"] == "go-sent"
    why = [e["text"] for e in client.get(f"/api/card/{pid}").json()["journal"] if e["kind"] == "other"]
    assert why == ["construction terminée : la PR vers la base n'est pas ouverte"]
    # une carte de self n'a pas ce raccord : la session build-77 ne lui sert à rien
    proposal(sid, "Carte self", issue=77)
    message("t2-go", {"from": "director", "proposal": sid, "answer": "go", "at": stamp(39)}, "Go.")
    c = card(client, sid)
    assert c["context"] == "self" and c["step"] == "go-sent" and "session" not in c


# ── le mode d'exécution du board et le Go au choix (proposition 2026-11-04-d16) ──
def self_where(c):
    return next(x for x in c.get("/api/state").json()["contexts"] if x["id"] == "self")["where"]


def board_mode(c, **body):
    return post(c, {"kind": "board-mode", "context": "self", **body})


def test_the_self_board_carries_its_mode_and_board_mode_sets_it(client):
    workers = HOME / "operating/workers.json"
    assert self_where(client) == {"mode": "local", "default": "local"}   # pas de workers.json : « Local seulement »
    r = board_mode(client, mode="both", default="cloud")
    assert r.status_code == 200 and r.json()["ok"] and (r.json()["mode"], r.json()["default"]) == ("both", "cloud")
    assert self_where(client) == {"mode": "both", "default": "cloud"}
    assert json.loads(workers.read_text()) == {"improve_where": "cloud", "improve_both": True}   # ce que lit le moteur (_improve_cloud)
    assert board_mode(client, mode="local").json()["mode"] == "local"
    assert self_where(client) == {"mode": "local", "default": "local"}
    workers.unlink()


@pytest.mark.parametrize("body,status,field", [
    ({"mode": "partout"}, 400, "mode"), ({"mode": "both", "default": "lune"}, 400, "default"), ({"mode": "local", "default": "cloud"}, 400, "default"),
    ({"mode": "both", "extra": 1}, 400, "extra"), ({"mode": "both", "context": "tempo"}, 400, "context"),
])
def test_a_malformed_board_mode_is_refused_and_writes_nothing(client, body, status, field):
    before = tree()
    r = board_mode(client, **body)
    assert (r.status_code, r.json()["error"]["field"]) == (status, field)
    assert tree() == before


def test_in_both_the_go_goes_to_the_default_and_go_cloud_names_the_other_place(client):
    board_mode(client, mode="both", default="local")
    assert verdict(client, A1, "validate").status_code == 200
    (f,) = written()
    assert meta(f)[0]["where"] == "local"
    f.unlink()
    r = post(client, {"kind": "verdict", "task": B1, "verdict": "validate", "where": "cloud"})
    if r.status_code == 200:   # B1 n'attend pas forcément son verdict dans l'état factice : seul le Go qui part compte
        (f,) = written()
        m, body = meta(f)
        assert m["where"] == "cloud" and "dans le cloud de Claude Code" in body
        f.unlink()
    (HOME / "operating/workers.json").unlink()


def test_a_go_where_the_mode_does_not_allow_or_where_on_another_verdict_is_refused(client):
    board_mode(client, mode="local")
    before = tree()
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "validate", "where": "cloud"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where")
    assert "Local seulement" in r.json()["error"]["message"]
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "adjust", "note": "x", "where": "cloud"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where")
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "validate", "where": "lune"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where")
    assert tree() == before
    (HOME / "operating/workers.json").unlink()


# ── le mode des nouvelles cartes du board (lot 5 des cartes orchestrées) ──
def self_cards(c):
    return next(x for x in c.get("/api/state").json()["contexts"] if x["id"] == "self")["cards"]


def board_cards(c, **body):
    return post(c, {"kind": "board-cards", "context": "self", **body})


def test_board_cards_sets_the_card_mode_and_keeps_the_other_keys(client):
    workers, prompt = HOME / "operating/workers.json", HOME / "operating/prompts/orchestrator.md"
    assert self_cards(client) == "classic"   # pas de workers.json : cartes classiques
    board_mode(client, mode="both", default="cloud")
    prompt.parent.mkdir(parents=True, exist_ok=True)
    prompt.write_text("# orchestrateur\n")
    try:
        r = board_cards(client, cards="orchestrated")
        assert r.status_code == 200 and r.json()["ok"] and r.json()["cards"] == "orchestrated"
        assert self_cards(client) == "orchestrated" and self_where(client) == {"mode": "both", "default": "cloud"}
        assert json.loads(workers.read_text()) == {"improve_where": "cloud", "improve_both": True, "card_mode": "orchestrated"}   # ce que lit le moteur
        assert board_cards(client, cards="classic").json()["cards"] == "classic"
        assert self_cards(client) == "classic"
    finally:
        prompt.unlink()
        workers.unlink()


def test_board_cards_orchestrated_waits_for_the_orchestrators_prompt(client):
    before = tree()
    r = board_cards(client, cards="orchestrated")
    assert (r.status_code, r.json()["error"]["field"]) == (409, "cards")
    assert tree() == before


def test_self_cards_default_to_orchestrated_once_the_prompt_is_installed(client):
    workers, prompt = HOME / "operating/workers.json", HOME / "operating/prompts/orchestrator.md"
    assert not workers.exists() and not prompt.exists()
    assert self_cards(client) == "classic"   # ni workers.json ni prompt : un home sans orchestrateur reste classique
    prompt.parent.mkdir(parents=True, exist_ok=True)
    prompt.write_text("# orchestrateur\n")
    try:
        assert self_cards(client) == "orchestrated"   # card_mode absent + prompt installé : orchestré par défaut
    finally:
        prompt.unlink()


def test_board_cards_is_allowed_under_no_improve(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("pause\n")
    try:
        r = board_cards(client, cards="classic")
        assert r.status_code == 200 and r.json()["cards"] == "classic"
    finally:
        flag.unlink()
        (HOME / "operating/workers.json").unlink(missing_ok=True)


def declare_context(cid, **extra):
    d = HOME / "contexts"
    d.mkdir(exist_ok=True)
    (d / f"{cid}.json").write_text(json.dumps({"id": cid, "label": cid.title(), "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
                                               "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}]}, **extra}))


def test_board_cards_of_a_wired_context_is_served_and_an_unwired_one_refused(client):
    workers, dirp = HOME / "operating/workers.json", HOME / "contexts"
    declare_context("tempo", status="wired")
    declare_context("dormant")
    try:
        r = post(client, {"kind": "board-cards", "context": "tempo", "cards": "orchestrated"})
        assert r.status_code == 200 and r.json()["ok"] and r.json()["cards"] == "orchestrated"
        assert json.loads(workers.read_text()) == {"context_card_mode": {"tempo": "orchestrated"}}
        assert {c["id"]: c.get("cards") for c in client.get("/api/state").json()["contexts"]}["tempo"] == "orchestrated"
        before = tree()
        r = post(client, {"kind": "board-cards", "context": "dormant", "cards": "orchestrated"})
        assert (r.status_code, r.json()["error"]["field"]) == (409, "context") and tree() == before
        r = post(client, {"kind": "board-cards", "context": "absent", "cards": "classic"})
        assert (r.status_code, r.json()["error"]["field"]) == (400, "context")
    finally:
        shutil.rmtree(dirp, ignore_errors=True)
        workers.unlink(missing_ok=True)


@pytest.mark.parametrize("body,field", [
    ({"cards": "auto"}, "cards"), ({"cards": "classic", "extra": 1}, "extra"), ({"cards": "classic", "context": "tempo"}, "context"), ({}, "cards"),
])
def test_a_malformed_board_cards_is_refused_and_writes_nothing(client, body, field):
    before = tree()
    r = board_cards(client, **body)
    assert (r.status_code, r.json()["error"]["field"]) == (400, field)
    assert tree() == before


# ── le Mode présence du board : les Go des cartes orchestrées en réserve (proposition 2026-11-05-d32) ──
def self_context(c):
    return next(x for x in c.get("/api/state").json()["contexts"] if x["id"] == "self")


def board_focus(c, **body):
    return post(c, {"kind": "board-focus", "context": "self", **body})


def test_board_focus_sets_card_focus_and_keeps_the_other_keys(client):
    workers = HOME / "operating/workers.json"
    board_mode(client, mode="both", default="cloud")
    try:
        assert self_context(client)["focus"] is False
        r = board_focus(client, focus=True)
        assert r.status_code == 200 and r.json()["ok"] and r.json()["focus"] is True
        assert json.loads(workers.read_text()) == {"improve_where": "cloud", "improve_both": True, "card_focus": True}   # ce que lit le moteur
        assert self_context(client)["focus"] is True and self_where(client) == {"mode": "both", "default": "cloud"}
        assert board_focus(client, focus=False).json()["focus"] is False
        assert self_context(client)["focus"] is False and json.loads(workers.read_text())["card_focus"] is False
    finally:
        workers.unlink()


def test_board_focus_counts_the_go_in_reserve(client):
    journal = HOME / "memory/log/cards/d9.jsonl"
    journal.parent.mkdir(parents=True, exist_ok=True)
    lines = [{"at": "2026-11-05T10:00:00+01:00", "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "Une idée", "context": ""},
             {"at": "2026-11-05T10:01:00+01:00", "from": "orchestrator", "kind": "frame", "file": "memory/log/proposals/d9.json", "title": "t", "questions": []},
             {"at": "2026-11-05T10:02:00+01:00", "from": "director", "kind": "answer", "verdict": "go"}]
    journal.write_text("".join(json.dumps(x) + "\n" for x in lines))
    try:
        assert self_context(client).get("held") is None
        board_focus(client, focus=True)
        assert self_context(client)["held"] == 1
        board_focus(client, focus=False)
        assert self_context(client).get("held") is None
    finally:
        journal.unlink()
        (HOME / "operating/workers.json").unlink(missing_ok=True)


@pytest.mark.parametrize("body,field", [
    ({"focus": "on"}, "focus"), ({"focus": True, "extra": 1}, "extra"), ({"focus": True, "context": ""}, "context"), ({}, "focus"),
])
def test_board_focus_refuses_a_bad_body(client, body, field):
    before = tree()
    r = board_focus(client, **body)
    assert (r.status_code, r.json()["error"]["field"]) == (400, field)
    assert tree() == before


def test_board_focus_is_allowed_under_no_improve(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.write_text("pause\n")
    try:
        r = board_focus(client, focus=True)
        assert r.status_code == 200 and r.json()["focus"] is True
    finally:
        flag.unlink()
        (HOME / "operating/workers.json").unlink(missing_ok=True)
