"""Le login de la console v2 côté passerelle (auth.py, POST /api/login, X-Guildery-Session sur /api/access), sur l'état factice.
Le fichier runtime/console.auth est écrit comme `passwd` (conftest.write_credentials), les cookies sont signés à la main (conftest.signed_cookie)."""
import dataclasses
import hashlib
import hmac
import json
import threading
import time

import pytest
from conftest import AUTH_FILE, HOME, signed_cookie, write_credentials

from guildery.api import access as rules_api

from guildery_gateway import access, auth

LAN = "192.168.1.42"
VPN = "192.168.27.99"
HOST = "127.0.0.1:3150"
PW = "correct horse battery"
NOTICES: list[str] = []


def write_auth(user="director", pw=PW, secret=None):
    return write_credentials(user, pw, secret)


class Channel:
    """Le canal du Directeur : garde ce qu'on lui envoie dans NOTICES."""
    def send(self, raw: str) -> bool:
        NOTICES.append(raw)
        return True


@pytest.fixture(autouse=True)
def clean(monkeypatch, capsys):
    monkeypatch.setattr(auth.time, "sleep", lambda s: None)
    monkeypatch.setattr(auth, "_bind", "0.0.0.0")
    monkeypatch.setattr(auth.session(), "_tries", {})   # chaque test son compteur
    monkeypatch.setattr(auth, "director_channel", Channel)           # Discord ne part jamais d'un test
    monkeypatch.setattr(auth, "_detach", lambda fn: fn())     # l'avis part dans le fil du login
    NOTICES.clear()
    AUTH_FILE.unlink(missing_ok=True)
    access.reset()   # un audit neuf
    files = {p: p.read_bytes() for p in HOME.rglob("*") if p.is_file()}
    yield
    for p in [p for p in HOME.rglob("*") if p.is_file() and p not in files]:   # l'audit remote.refused : rendu tel quel
        p.unlink()
    for p, data in files.items():
        p.write_bytes(data)
    AUTH_FILE.unlink(missing_ok=True)
    access.reset()


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    return TestClient(app, base_url="http://127.0.0.1:8910", client=("127.0.0.1", 50000))


def post(client, body, **kw):
    return client.post("/api/login", content=json.dumps(body), headers={"content-type": "application/json", **kw})


def level(client, ip, session=None, host=HOST):
    h = {"x-guildery-session": session} if session else {}
    return client.get("/api/access", params={"ip": ip, "host": host}, headers=h).json()


def test_login_ok_gives_a_cookie_the_session_accepts(client, capsys):
    write_auth()
    r = post(client, {"user": "director", "password": PW, "ip": LAN})
    j = r.json()
    assert r.status_code == 200 and j["ok"] is True and j["maxAge"] == 6 * 3600   # CONSOLE_SESSION_H
    assert abs(int(j["cookie"].split(".")[1]) - time.time() - 6 * 3600) < 5
    user, exp, sig = j["cookie"].split(".")
    assert sig == hmac.new(bytes.fromhex(json.loads(AUTH_FILE.read_text())["secret"]), f"{user}.{exp}".encode(), hashlib.sha256).hexdigest()
    assert auth.session_ok(j["cookie"])
    err = capsys.readouterr().err
    assert "login.ok" in err and PW not in err and j["cookie"] not in err


def test_login_wrong_password_or_user_is_401_and_waits(client, monkeypatch, capsys):
    write_auth()
    slept = []
    monkeypatch.setattr(auth.time, "sleep", slept.append)
    for body in ({"user": "director", "password": "nope-nope"}, {"user": "intrus", "password": PW}):
        r = post(client, body)
        assert r.status_code == 401 and r.json()["ok"] is False and "cookie" not in r.json()
    assert slept == [1, 1]
    err = capsys.readouterr().err
    assert "login.failed" in err and PW not in err and "nope-nope" not in err


def test_five_failures_lock_the_address_then_429_without_hash_nor_wait(client, monkeypatch, capsys):
    write_auth()
    slept, hashed, real = [], [], rules_api._pw_hash
    monkeypatch.setattr(auth.time, "sleep", slept.append)
    monkeypatch.setattr(rules_api, "_pw_hash", lambda pw, salt: hashed.append(1) or real(pw, salt))
    for i in range(5):
        r = post(client, {"user": "director", "password": "devine", "ip": VPN})
        assert r.status_code == 401
    assert "réessaie dans 15 min" in r.json()["error"]["message"]   # le 5e le dit
    assert len(hashed) == 5 and slept == [1] * 5
    for pw in ("devine", PW):   # bloquée : même le bon mot de passe, ni hash, ni attente, ni cookie
        r = post(client, {"user": "director", "password": pw, "ip": VPN})
        assert r.status_code == 429 and "cookie" not in r.json() and "Trop d'essais ratés" in r.json()["error"]["message"]
    assert len(hashed) == 5 and slept == [1] * 5
    assert post(client, {"user": "director", "password": PW, "ip": LAN}).status_code == 200   # compté par adresse
    err = capsys.readouterr().err
    assert err.count("login.locked") == 1 and f"ip={VPN}" in err and "devine" not in err
    assert len(NOTICES) == 1 and f"5 logins ratés en 15 min depuis {VPN}" in NOTICES[0]   # le LAN n'est pas distant : pas d'avis


def test_a_login_ok_clears_the_tries_and_a_remote_one_is_a_quiet_notice(client, monkeypatch):
    write_auth()
    base = auth.rules()
    monkeypatch.setattr(auth, "rules", lambda: dataclasses.replace(base, file_devices=lambda: {VPN: "tel"}))   # l'appareil autorisé, nommé « tel »
    for _ in range(4):
        assert post(client, {"user": "director", "password": "devine", "ip": VPN}).status_code == 401
    assert post(client, {"user": "director", "password": PW, "ip": VPN}).status_code == 200
    for _ in range(4):   # effacé au login.ok : quatre essais de plus sans blocage
        assert post(client, {"user": "director", "password": "devine", "ip": VPN}).status_code == 401
    assert NOTICES == [f"---\nping: false\n---\nConsole : connexion distante depuis {VPN} (tel)."]


def test_parallel_logins_from_one_address_get_five_tries():
    write_auth()
    codes: list[int] = []
    threads = [threading.Thread(target=lambda: codes.append(auth_code("devine", VPN))) for _ in range(12)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [401] * 5 + [429] * 7


def auth_code(password: str, ip: str) -> int:
    try:
        auth.login("director", password, ip)
        return 200
    except auth.Refused as r:
        return r.status


def test_login_without_auth_file_is_409(client):
    r = post(client, {"user": "director", "password": PW})
    assert r.status_code == 409 and "passwd" in r.json()["error"]["message"]


def test_login_refuses_bad_shapes(client):
    write_auth()
    assert post(client, {"user": "director"}).status_code == 400
    assert post(client, {"user": 1, "password": 2}).status_code == 400
    assert client.post("/api/login", content="user=a", headers={"content-type": "application/x-www-form-urlencoded"}).status_code == 415
    assert post(client, {"user": "director", "password": PW}, origin="http://evil.example").status_code == 403
    assert post(client, {"user": "director", "password": PW}, host="evil.example").status_code == 403


def test_login_from_a_non_loopback_peer_is_403():
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    write_auth()
    c = TestClient(app, base_url="http://127.0.0.1:8910", client=(LAN, 50000))
    r = post(c, {"user": "director", "password": PW})
    assert r.status_code == 403 and "cookie" not in r.json()


def test_access_reports_login_required_then_ok(client):
    write_auth()
    assert level(client, LAN)["login"] == "required"
    cookie = post(client, {"user": "director", "password": PW}).json()["cookie"]
    j = level(client, LAN, cookie)
    assert j["allow"] is True and j["login"] == "ok"


def test_forged_tampered_expired_or_too_long_cookie_is_required(client):
    write_auth()
    a = json.loads(AUTH_FILE.read_text())
    good = signed_cookie(a)
    user, exp, sig = good.split(".")
    signed = lambda e: f"{user}.{e}." + __import__("hmac").new(bytes.fromhex(a["secret"]), f"{user}.{e}".encode(), "sha256").hexdigest()  # noqa: E731
    expired = signed(int(time.time()) - 10)
    before = signed(int(time.time()) + 90 * 86400)   # un cookie émis avant les sessions de 6 h (90 jours) : une reconnexion
    for bad in (f"{user}.{exp}.{'0' * 64}", f"{user}.{int(exp) + 1}.{sig}", f"autre.{exp}.{sig}", expired, before, "n.importe.quoi", "", "x"):
        assert level(client, LAN, bad)["login"] == "required", bad
    assert level(client, LAN, good)["login"] == "ok"


def test_password_change_invalidates_the_session(client):
    write_auth()
    cookie = post(client, {"user": "director", "password": PW}).json()["cookie"]
    assert level(client, LAN, cookie)["login"] == "ok"
    write_auth(pw="un autre mot de passe")   # passwd : nouveau sel, nouveau secret
    assert level(client, LAN, cookie)["login"] == "required"


def test_missing_auth_file_never_validates(client):
    write_auth()
    cookie = post(client, {"user": "director", "password": PW}).json()["cookie"]
    AUTH_FILE.unlink()
    assert level(client, LAN, cookie)["login"] == "required"


def test_loopback_is_exempt_only_when_bound_to_loopback(client, monkeypatch):
    write_auth()
    assert level(client, "127.0.0.1")["login"] == "required"   # écoute 0.0.0.0 : le loopback aussi se connecte
    monkeypatch.setattr(auth, "_bind", "127.0.0.1")
    assert level(client, "127.0.0.1")["login"] == "ok" and level(client, "::ffff:127.0.0.1")["login"] == "ok"
    assert level(client, LAN)["login"] == "required"   # le LAN n'est jamais exempté


def test_login_comes_after_host_and_device_checks(client):
    write_auth()
    j = level(client, LAN, host="evil.example:3150")
    assert j["allow"] is False and j["reason"] == "host" and "login" not in j
    j = level(client, VPN)   # appareil inconnu : refusé avant le login
    assert j["allow"] is False and j["reason"] == "unknown" and "login" not in j


def test_session_header_is_not_believed_from_a_non_loopback_peer():
    from fastapi.testclient import TestClient

    from guildery_gateway.app import app
    write_auth()
    cookie = signed_cookie(json.loads(AUTH_FILE.read_text()))
    c = TestClient(app, base_url="http://127.0.0.1:8910", client=(LAN, 50000))
    r = c.get("/api/access", params={"ip": LAN, "host": HOST}, headers={"x-guildery-session": cookie})
    assert r.status_code == 403 and r.json()["allow"] is False and "login" not in r.json()


def test_no_secret_in_responses(client):
    write_auth()
    a = json.loads(AUTH_FILE.read_text())
    texts = [post(client, {"user": "director", "password": "mauvais-mdp"}).text, level(client, LAN) and json.dumps(level(client, LAN))]
    for t in texts:
        assert a["secret"] not in t and a["hash"] not in t and a["salt"] not in t
