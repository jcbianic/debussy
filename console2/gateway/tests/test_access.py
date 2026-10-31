"""GET /api/access : la décision d'accès de la console v2 (access.py), sur l'état factice. Règles de la v1, aucune copiée."""
import hashlib
import json

import pytest
from conftest import HOME

from guildery_gateway import v1

VPN = "192.168.27.99"
LAN = "192.168.1.42"
OK_HOST = "127.0.0.1:3150"


def tree() -> dict[str, str]:
    return {str(p.relative_to(HOME)): hashlib.sha1(p.read_bytes()).hexdigest() for p in sorted(HOME.rglob("*")) if p.is_file()}


@pytest.fixture(autouse=True)
def clean():
    m = v1.load()
    before = tree()
    contents = {p: p.read_bytes() for p in HOME.rglob("*") if p.is_file()}
    saved = (dict(m.REMOTE.last), list(m.REMOTE.recent), dict(m.REMOTE.refused), dict(m.REMOTE.pending))
    yield
    for rel in set(tree()) - set(before):
        (HOME / rel).unlink()
    for p, data in contents.items():   # le journal du jour reçoit `remote.refused` (l'audit de la v1) : rendu tel quel
        p.write_bytes(data)
    m.REMOTE.last, m.REMOTE.recent, m.REMOTE.refused, m.REMOTE.pending = saved


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    return TestClient(app, client=("127.0.0.1", 50000))   # la console Nuxt, sur cette machine


def ask(client, ip, host=OK_HOST):
    return client.get("/api/access", params={"ip": ip, "host": host})


def authorise(name="telephone", ip=VPN):
    (HOME / "operating").mkdir(exist_ok=True)
    f = HOME / "operating/remote-devices.json"
    f.write_text(json.dumps({ip: name}))
    return f


def events() -> str:
    return "".join(p.read_text() for p in (HOME / "memory/log/events").glob("*.jsonl")) if (HOME / "memory/log/events").exists() else ""


def test_loopback_and_lan_are_allowed_without_any_write(client):
    before = tree()
    m = v1.load()
    for ip in ("127.0.0.1", "::1", "::ffff:127.0.0.1", LAN):
        r = ask(client, ip)
        assert r.status_code == 200 and r.json()["allow"] is True and r.json()["remote"] is False, ip
    assert tree() == before and m.REMOTE.last == {} and m.REMOTE.recent == []   # ni audit ni usage pour le LAN


def test_vpn_client_not_listed_is_refused_and_audited(client):
    r = ask(client, VPN)
    j = r.json()
    assert r.status_code == 200 and j["allow"] is False and j["status"] == 403 and j["reason"] == "unknown"
    assert f"Appareil non autorisé ({VPN})" in j["message"]
    assert "remote.refused" in events()   # l'audit normal de la v1 (admit)


def test_vpn_client_listed_but_remote_off_is_refused_closed(client):
    authorise()
    j = ask(client, VPN).json()
    assert j["allow"] is False and j["reason"] == "closed" and "Accès distant fermé" in j["message"]


def test_vpn_client_listed_and_remote_on_is_allowed_and_counted(client):
    authorise()
    (HOME / "operating/REMOTE_ON").write_text("console\n")
    j = ask(client, VPN).json()
    assert j["allow"] is True and j["remote"] is True
    assert "telephone" in v1.load().REMOTE.last   # l'usage de l'appareil est compté, comme dans la v1


def test_remote_hold_does_not_open_by_itself(client):
    authorise()
    (HOME / "operating/REMOTE_HOLD").write_text("remote off by Director\n")
    assert ask(client, VPN).json()["reason"] == "closed"   # REMOTE_HOLD suspend la plage horaire, il n'ouvre rien
    (HOME / "operating/REMOTE_ON").write_text("console\n")
    assert ask(client, VPN).json()["allow"] is True


@pytest.mark.parametrize("host", ["evil.example:3150", "127.0.0.1:9999", "127.0.0.1", "", "localhost:3150evil", ":3150"])
def test_foreign_host_is_refused_for_everyone(client, host):
    for ip in ("127.0.0.1", LAN):
        j = ask(client, ip, host).json()
        assert j["allow"] is False and j["reason"] == "host" and "CONSOLE_HOSTS" in j["message"]


@pytest.mark.parametrize("host", ["127.0.0.1:3150", "localhost:3150", "[::1]:3150", "LOCALHOST:3150"])
def test_the_hosts_of_the_v1_are_allowed_with_the_v2_port(client, host):
    assert ask(client, "127.0.0.1", host).json()["allow"] is True


def test_the_test_port_can_be_added(client, monkeypatch):
    assert ask(client, "127.0.0.1", "localhost:3151").json()["allow"] is False
    monkeypatch.setenv("GATEWAY_CONSOLE_PORTS", "3150 3151")
    assert ask(client, "127.0.0.1", "localhost:3151").json()["allow"] is True


def test_only_the_console_on_this_machine_may_ask(wakes=None):
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    r = TestClient(app, client=("203.0.113.9", 5000)).get("/api/access", params={"ip": "127.0.0.1", "host": OK_HOST})
    assert r.status_code == 403 and r.json()["allow"] is False
    assert TestClient(app, client=("127.0.0.1", 5000)).get("/api/access", params={"ip": LAN, "host": OK_HOST}).json()["allow"] is True


def test_an_unreadable_address_is_treated_as_remote(client):
    assert ask(client, "pas-une-ip").json()["allow"] is False
