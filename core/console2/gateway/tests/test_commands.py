"""POST /api/command (J3) : le verdict seul, par la fonction de la v1, sur l'état factice. Chaque test rend l'état tel qu'il l'a trouvé
(les autres fichiers de tests comptent les cartes) ; un refus n'écrit RIEN."""
import hashlib
import hmac
import json
import re
import time

import pytest
from conftest import AUTH_FILE, DAY, HOME, arm, improve_off_msg, signed_cookie, write_credentials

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


@pytest.fixture()
def a1(orchestrated):
    """A1 (le cadrage de l'état factice) armée comme une carte orchestrée, cadrée, qui attend le verdict du Director ; les événements du jour remis ensuite."""
    arm(A1)


def journal_of(task):
    return [json.loads(x) for x in (HOME / f"memory/log/cards/{task}.jsonl").read_text().splitlines()]


# ── le go ──
def test_go_is_a_journal_line_and_writes_nothing_to_the_inbox(client, wakes, a1):
    assert card(client, A1)["step"] == "awaiting-verdict"
    r = verdict(client, A1, "validate")
    assert r.status_code == 200
    last = journal_of(A1)[-1]
    assert (last["kind"], last["from"], last["verdict"]) == ("answer", "director", "go") and "text" not in last
    assert r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    assert written() == [] and wakes == [1]
    assert card(client, A1)["step"] == "go-sent"   # le Go est donné, aucune session ne le reprend encore


def test_go_twice_is_a_conflict_and_writes_once(client, a1):
    assert verdict(client, A1, "validate").status_code == 200
    r = verdict(client, A1, "validate")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    assert [x.get("verdict") for x in journal_of(A1)].count("go") == 1


def test_reframe_needs_a_note_and_is_a_journal_line(client, a1):
    r = verdict(client, A1, "adjust")
    assert r.status_code == 400 and r.json() == {"ok": False, "error": {"code": "invalid", "message": "une note est requise pour recadrer", "field": "note"}}
    assert verdict(client, A1, "adjust", "   ").status_code == 400
    assert len(journal_of(A1)) == 2
    assert verdict(client, A1, "adjust", "plus petit").status_code == 200
    last = journal_of(A1)[-1]
    assert (last["verdict"], last["text"]) == ("reframe", "plus petit") and written() == []


def test_reject_is_close(client, a1):
    assert verdict(client, A1, "reject").status_code == 200
    assert journal_of(A1)[-1]["verdict"] == "close" and written() == []
    assert card(client, A1)["step"] == "closed"


def test_a_go_on_a_framed_proposal_without_a_journal_arms_one(client, wakes, orchestrated):
    assert card(client, A1)["step"] == "awaiting-verdict"   # un cadrage d'avant (rétro) encore à trancher : l'archive que le Go arme
    assert verdict(client, A1, "validate").status_code == 200
    assert [x["kind"] for x in journal_of(A1)] == ["armed"] and written() == [] and wakes == [1]


# ── ce que la passerelle ne sert pas ──
@pytest.mark.parametrize("command", [
    {"kind": "clarify", "task": A1, "question": "q", "text": "t"}, {"kind": "quota-refresh"}, {"kind": "nimportequoi"}, {},
])
def test_any_other_command_is_unsupported(client, command):
    r = post(client, command)
    assert r.status_code == 501 and r.json()["error"]["code"] == "unsupported"
    assert written() == []


def test_later_is_a_journal_line_with_an_optional_note(client, wakes, a1):
    r = verdict(client, A1, "later")
    assert r.status_code == 200 and r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    assert journal_of(A1)[-1]["verdict"] == "later" and written() == []
    assert wakes == [1] and card(client, A1)["step"] == "awaiting-verdict"   # la carte reste à décider : le contrat n'a pas de champ « reportée »
    assert verdict(client, A1, "later", "après la release").status_code == 200
    assert journal_of(A1)[-1]["text"] == "après la release"


def test_later_keeps_the_guards_of_the_other_verdicts(client, a1):
    for task, step in ((C1, "closed"), (D1, "delivered"), (E1, "closed"), (B1, "closed")):   # les cartes d'avant, sans journal : des archives
        assert card(client, task)["step"] == step
        r = verdict(client, task, "later")
        assert r.status_code == 409 and r.json()["error"]["code"] == "conflict", task
    assert verdict(client, f"{DAY}-zz9", "later").status_code == 400
    assert verdict(client, A1, "later", "x" * 2001).status_code == 400
    assert len(journal_of(A1)) == 2 and written() == []


def test_later_is_allowed_under_no_improve_and_off_lan_is_403(client, a1):
    flag = HOME / "operating/NO_IMPROVE"
    flag.parent.mkdir(exist_ok=True)
    flag.write_text("Director\n")
    assert verdict(client, A1, "later").status_code == 200 and journal_of(A1)[-1]["verdict"] == "later"   # `later` reste permis (v1)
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


def test_idea_not_framed_yet_only_accepts_close(client, orchestrated):
    arm(B1, "armed")
    assert card(client, B1)["step"] == "framing"
    r = verdict(client, B1, "validate")
    assert r.status_code == 409 and "pas encore cadrée" in r.json()["error"]["message"]
    assert verdict(client, B1, "adjust", "n").status_code == 409
    assert len(journal_of(B1)) == 1
    assert verdict(client, B1, "reject").status_code == 200 and journal_of(B1)[-1]["verdict"] == "close"


def test_a_building_card_cannot_be_gone_twice_but_can_be_closed(client, orchestrated):
    arm(C1, "go")
    assert card(client, C1)["step"] == "go-sent"
    r = verdict(client, C1, "validate")
    assert r.status_code == 409 and "déjà tranchée" in r.json()["error"]["message"]
    assert len(journal_of(C1)) == 3
    assert verdict(client, C1, "reject").status_code == 200 and journal_of(C1)[-1]["verdict"] == "close"


def test_no_improve_refuses_go_and_reframe_but_accepts_close(client, a1):
    flag = HOME / "operating/NO_IMPROVE"
    flag.parent.mkdir(exist_ok=True)
    flag.write_text("Director\n")
    r = verdict(client, A1, "validate")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and r.json()["error"]["message"] == improve_off_msg()
    assert verdict(client, A1, "adjust", "n").status_code == 409
    assert len(journal_of(A1)) == 2
    assert verdict(client, A1, "reject").status_code == 200
    assert journal_of(A1)[-1]["verdict"] == "close"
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


def test_lan_client_through_the_console_is_allowed(client, a1):
    assert verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "192.168.1.42"}).status_code == 200


def test_client_off_lan_and_off_devices_is_refused_and_nothing_is_written(client):
    before = tree()
    r = verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"})
    assert r.status_code == 403 and r.json()["ok"] is False and "non autorisé (203.0.113.9)" in r.json()["error"]["message"]
    assert tree() == before   # ni inbox, ni événement remote.refused, ni runtime/remote.json
    assert not (HOME / "runtime/remote.json").exists() and not list((HOME / "memory/log/events").glob("*remote*"))
    assert "remote.refused" not in "".join(p.read_text() for p in (HOME / "memory/log/events").glob("*.jsonl"))


def test_the_header_is_ignored_unless_the_peer_is_loopback(wakes, a1):
    before = tree()
    for peer, hdr in (("203.0.113.9", "127.0.0.1"), ("203.0.113.9", "192.168.1.42"), ("2001:db8::1", "127.0.0.1")):
        r = verdict(gw(peer), A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: hdr})
        assert r.status_code == 403, (peer, hdr)
    assert tree() == before
    # un pair du LAN sans en-tête est lui-même le client ; son en-tête menteur ne change rien
    lan = gw("192.168.1.7")
    assert verdict(lan, A1, "reject", headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}).status_code == 200


def test_a_peer_off_lan_without_header_is_refused(wakes):
    assert verdict(gw("203.0.113.9"), A1, "validate").status_code == 403
    assert written() == []


def test_unreadable_client_header_is_refused(client):
    r = verdict(client, A1, "validate", headers={**JSON, commands.CLIENT_IP_HEADER: "pas-une-ip"})
    assert r.status_code == 403 and written() == []


def test_authorised_device_writes_unless_the_access_is_cut(client, a1):
    (HOME / "operating").mkdir(exist_ok=True); (HOME / "core/etc").mkdir(parents=True, exist_ok=True)
    (HOME / "operating/remote-devices.json").write_text(json.dumps({"203.0.113.9": "telephone"}))
    h = {**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"}
    (HOME / "operating/REMOTE_HOLD").write_text("remote off by Director via console\n")   # la coupure de la console
    r = verdict(client, A1, "validate", headers=h)
    assert r.status_code == 403 and "Accès distant coupé" in r.json()["error"]["message"] and written() == []
    (HOME / "operating/REMOTE_HOLD").unlink()   # REMOTE ON : aucune ouverture de plus
    assert verdict(client, A1, "validate", headers=h).status_code == 200
    assert journal_of(A1)[-1]["verdict"] == "go"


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
    text = (next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3]) / "bin/gateway").read_text()
    assert re.search(r'--host "\$\{GATEWAY_HOST:-127\.0\.0\.1\}"', text)


# ── close (la même chose que le verdict reject) ──
def close(c, task, **kw):
    return post(c, {"kind": "close", "task": task}, **kw)


def test_close_writes_the_same_line_as_reject(client, wakes, a1):
    r = close(client, A1)
    assert r.status_code == 200 and r.json() == {"ok": True, "task": A1, "rev": client.get("/api/state").json()["rev"]}
    last = journal_of(A1)[-1]
    assert (last["kind"], last["from"], last["verdict"]) == ("answer", "director", "close") and written() == []
    assert wakes == [1] and card(client, A1)["step"] == "closed"


def test_close_twice_or_on_a_terminal_card_is_a_conflict_and_writes_once(client, a1):
    assert close(client, A1).status_code == 200
    for task in (A1, D1, E1):   # la carte fermée, une archive livrée, une archive fermée
        r = close(client, task)
        assert r.status_code == 409 and r.json()["error"]["code"] == "conflict", task
    assert [x.get("verdict") for x in journal_of(A1)].count("close") == 1


@pytest.mark.parametrize("command", [{"kind": "close"}, {"kind": "close", "task": "../x"}, {"kind": "close", "task": A1, "note": "x"}, {"kind": "close", "task": 3}])
def test_malformed_close_is_invalid(client, command):
    r = post(client, command)
    assert r.status_code == 400 and r.json()["ok"] is False and r.json()["error"]["code"] == "invalid"
    assert written() == []


def test_close_of_an_unknown_card_is_invalid(client):
    r = close(client, f"{DAY}-zz9")
    assert r.status_code == 400 and r.json()["error"] == {"code": "invalid", "message": "amélioration introuvable", "field": "task"}
    assert written() == []


def test_close_is_allowed_under_no_improve(client, a1):
    flag = HOME / "operating/NO_IMPROVE"
    flag.parent.mkdir(exist_ok=True)
    flag.write_text("Director\n")
    assert close(client, A1).status_code == 200 and journal_of(A1)[-1]["verdict"] == "close"   # `later` et `close` restent permis (v1)
    flag.unlink()


def test_close_off_lan_is_403_and_writes_nothing(client):
    before = tree()
    r = close(client, A1, headers={**JSON, commands.CLIENT_IP_HEADER: "203.0.113.9"})
    assert r.status_code == 403 and r.json()["ok"] is False
    assert tree() == before


def armed() -> list:
    """Les journaux de carte écrits par le test (aucun n'existe dans l'état factice au départ)."""
    d = HOME / "memory/log/cards"
    return sorted(d.glob("*.jsonl")) if d.exists() else []


def seed_idea(pid: str, text: str, **meta):
    """Une idée d'avant : le message que l'ancien flux déposait (une carte archivée, lue en lecture seule)."""
    from conftest import message, stamp
    message(f"{pid}-idea", {"from": "director", "idea": pid, "thread": f"proposal-{pid}", "at": stamp(50), **meta}, text)


# ── problem (le dépôt d'une idée, /api/idea de la v1) ──
def problem(c, description="Le bouton Go est trop petit sur téléphone", **kw):
    return post(c, {"kind": "problem", "description": description, **kw.pop("extra", {})}, **kw)


def test_problem_arms_a_card_and_writes_nothing_to_the_inbox(client, wakes, orchestrated):
    r = problem(client, "Une idée à cadrer par une session", extra={"screen": "/board/self"})
    assert r.status_code == 200 and r.json()["rev"] == client.get("/api/state").json()["rev"]
    pid = r.json()["task"]
    assert re.fullmatch(rf"{DAY}-d\d+", pid)
    assert written() == [] and wakes == [1]
    line = json.loads((HOME / f"memory/log/cards/{pid}.jsonl").read_text().splitlines()[0])
    assert (line["kind"], line["mode"], line["screen"]) == ("armed", "orchestrated", "/board/self")
    assert card(client, pid)["title"] == "Une idée à cadrer par une session"


def test_problem_context_self_is_accepted_and_trimmed(client, orchestrated):
    r = problem(client, "  une idée  ", extra={"context": "self"})
    assert r.status_code == 200 and card(client, r.json()["task"])["title"] == "une idée" and written() == []


def test_problem_without_the_orchestrator_prompt_is_a_conflict_and_writes_nothing(client, wakes):
    before = tree()
    r = problem(client)
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "core/prompts/orchestrator.md" in r.json()["error"]["message"]
    assert tree() == before and wakes == []


def test_problem_with_a_card_mode_is_refused_on_that_field(client, orchestrated):
    for mode in ("classic", "orchestrated", "fancy", 3):
        r = problem(client, "Une idée avec un mode", extra={"cardMode": mode})
        assert r.status_code == 400 and r.json()["error"]["field"] == "cardMode"
    assert written() == [] and armed() == []


def test_problem_screen_is_validated_and_needs_self(client):
    for extra in ({"screen": 3}, {"screen": "/x", "context": "production"}):
        r = problem(client, extra=extra)
        assert r.status_code == 400 and r.json()["error"]["field"] in ("context", "screen")
    assert written() == []


def test_problem_in_a_declared_context_is_refused_and_writes_nothing(client, wakes, fake_gh, orchestrated):
    import shutil
    from guildery_gateway import production
    (HOME / "contexts").mkdir()
    (HOME / "contexts/tempo.json").write_text(json.dumps({"id": "tempo", "label": "Tempo", "repo": {"github": "acme/shop"}, "branches": {"pr_target": "staging"},
                                                          "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}]}}))
    production.forget()
    try:
        r = problem(client, "Le formulaire HealthLite est trop long", extra={"context": "tempo"})
        assert r.status_code == 409 and r.json()["error"] == {"code": "conflict", "message": "ce board n'a pas encore de chemin orchestré"}
        assert written() == [] and armed() == [] and wakes == []
        assert post(client, {"kind": "problem", "description": "x", "context": "nope"}).status_code == 400
        pid = problem(client, "Une idée pour le Guildery").json()["task"]
        assert card(client, pid)["context"] == "self"
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


DATA = {"id": "data", "label": "Data", "repo": {"github": ["acme/flows", "acme/analysis"]}, "branches": {"pr_target": "master"},
        "board": {"issues": False, "prs_of": "me"},
        "intake": {"project": "acme/48", "assignee": "me", "groups": [
            {"id": "frame", "label": "À cadrer", "go": "Partir au cadrage", "statuses": ["Selected"]},
            {"id": "resume", "label": "À reprendre", "go": "Récupérer", "statuses": ["In Progress"], "resume": True}]},
        "workflow": {"steps": [{"id": "framing", "label": "Cadrage"}, {"id": "landing", "label": "PR vers master"}]}}


def test_the_go_of_an_intake_item_is_refused_like_any_idea_of_a_context(client, wakes, fake_gh, monkeypatch, orchestrated):
    import shutil
    from guildery.service.proposal_flow import ContextIntakes, IntakeItem
    from guildery_gateway import production
    (HOME / "contexts").mkdir()
    (HOME / "contexts/data.json").write_text(json.dumps(DATA))
    production.forget()
    items = (IntakeItem("acme/flows#7", "acme/flows", 7, "Un chantier Data", "https://github.com/acme/flows/issues/7", "Selected", "frame", "2026-11-03T10:00:00Z"),)
    monkeypatch.setattr(ContextIntakes, "items", lambda self, ctx: items)
    try:
        r = problem(client, "acme/flows#7", extra={"context": "data"})
        assert r.status_code == 409 and r.json()["error"] == {"code": "conflict", "message": "ce board n'a pas encore de chemin orchestré"}
        bad = problem(client, "acme/flows#8", extra={"context": "data"})                              # pas une entrée
        assert bad.status_code == 400 and bad.json()["error"]["field"] == "description"
        plain = problem(client, "Une idée Data sans issue", extra={"context": "data"})                # un texte : refusé de même
        assert plain.status_code == 409 and plain.json()["error"]["message"] == "ce board n'a pas encore de chemin orchestré"
        assert written() == [] and armed() == [] and wakes == []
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


def test_problem_twice_in_a_row_is_a_conflict_and_writes_once(client, orchestrated):
    assert problem(client).status_code == 200
    r = problem(client)
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict" and "déjà déposée" in r.json()["error"]["message"]
    assert len(armed()) == 1
    assert problem(client, "une autre idée").status_code == 200   # un texte différent n'est pas un doublon
    assert len(armed()) == 2


def test_an_old_identical_idea_is_not_a_duplicate(client, monkeypatch, orchestrated):
    from guildery.service.proposal_flow import ProposalFlow
    assert problem(client).status_code == 200
    monkeypatch.setattr(ProposalFlow, "DUPLICATE_S", 0)
    assert problem(client).status_code == 200
    assert len(armed()) == 2


def test_problem_is_refused_under_no_improve_without_writing(client):
    flag = HOME / "operating/NO_IMPROVE"
    flag.parent.mkdir(exist_ok=True)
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


def test_problem_unwritable_state_is_unavailable(client, monkeypatch, orchestrated):
    from guildery.repository.state_store import StateStore

    def boom(self, path, text, **kw):
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(StateStore, "append", boom)
    r = problem(client)
    assert r.status_code == 503 and r.json()["error"]["code"] == "unavailable" and written() == []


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
def test_an_old_context_card_is_delivered_by_its_merged_pr_and_the_pr_is_not_shown_twice(client, wakes, fake_gh):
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
        pid = f"{DAY}-t9"
        seed_idea(pid, "Le formulaire HealthLite est trop long", card_context="tempo")   # une carte d'avant : on ne peut plus en déposer
        assert card(client, pid)["step"] == "closed"   # une archive sans PR : fermée
        row = {"number": 42, "title": "HealthLite en une page", "createdAt": f"{day}T10:00:00Z", "mergedAt": f"{day}T12:00:00Z",
               "closedAt": f"{day}T12:00:00Z", "url": "https://github.com/acme/shop/pull/42", "headRefName": f"{pid}-single-page"}
        prs(open=[row, {"number": 43, "title": "Autre", "createdAt": f"{day}T09:00:00Z", "url": "https://github.com/acme/shop/pull/43",
                        "headRefName": "renovate/eslint"}])
        production.forget()
        cards = client.get("/api/state").json()["cards"]
        c = next(x for x in cards if x["task"] == pid)
        assert [x["task"] for x in cards if x["task"].startswith("gh-")] == ["gh-43"]   # gh-42 is this card, shown once
        # fusionnée : livrée, plus « en attente de fusion »
        prs(merged=[row])
        production.forget()
        client.get("/api/state")   # la carte lit les PR du contexte tels que le calcul d'avant les a lus : un second calcul la voit fusionnée
        c = card(client, pid)
        assert c["step"] == "delivered" and "awaitingMerge" not in c and c["publishPr"] == {"url": row["url"]}
        # une archive ne reçoit plus de verdict
        assert post(client, {"kind": "close", "task": pid}).status_code == 409
    finally:
        shutil.rmtree(HOME / "contexts", ignore_errors=True)
        production.forget()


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


def test_a_go_where_is_local_only_whatever_the_board_mode(client, a1):
    board_mode(client, mode="both", default="local")
    before = tree()
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "validate", "where": "cloud"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where") and "la session tourne en local" in r.json()["error"]["message"]
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "adjust", "note": "x", "where": "cloud"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where")
    r = post(client, {"kind": "verdict", "task": A1, "verdict": "validate", "where": "lune"})
    assert (r.status_code, r.json()["error"]["field"]) == (400, "where")
    assert tree() == before
    assert post(client, {"kind": "verdict", "task": A1, "verdict": "validate", "where": "local"}).status_code == 200
    assert journal_of(A1)[-1]["verdict"] == "go" and written() == []
    (HOME / "operating/workers.json").unlink()


# ── le mode des nouvelles cartes du board : retiré (Director, 2026-11-06), toute carte est orchestrée ──
def test_board_cards_is_unsupported_and_writes_nothing(client):
    before = tree()
    r = post(client, {"kind": "board-cards", "context": "self", "cards": "orchestrated"})
    assert (r.status_code, r.json()["error"]["code"]) == (501, "unsupported")
    assert tree() == before
    assert "cards" not in next(x for x in client.get("/api/state").json()["contexts"] if x["id"] == "self")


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
    flag.parent.mkdir(exist_ok=True)
    flag.write_text("pause\n")
    try:
        r = board_focus(client, focus=True)
        assert r.status_code == 200 and r.json()["focus"] is True
    finally:
        flag.unlink()
        (HOME / "operating/workers.json").unlink(missing_ok=True)
