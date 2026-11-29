"""The Director's door (ADR 0027): every route but /health and /director answers the Director's session alone, a cookie of a day
the gateway signs with the key; the key opens it until the Director sets their login, then the login alone."""

import time

import pytest
from test_card_gateway import AUTO

from debussy.card import NewCard
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.caller import director as named
from debussy.kernel.director import Credentials
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy_gateway import director


@pytest.fixture
def credentials(tmp_path):
    """The Director's credentials in `tmp_path/director`, the key `la-cle`, no login set."""
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    return Credentials(tmp_path / "director")


@pytest.fixture
def door(gateway, credentials, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)  # no pause after a wrong try, but in the test of the pause
    return gateway(credentials=credentials)


def test_without_a_session_every_route_but_health_and_director_answers_401(door):
    for method, path in (
        ("get", "/sessions"),
        ("post", "/sessions"),
        ("get", "/sessions/ceilings"),
        ("put", "/sessions/ceilings"),
        ("post", "/cards/1/pause"),
        ("post", "/cards/1/resume"),
        ("get", "/queue/jobs"),
        ("get", "/queue/jobs/1/output"),
        ("post", "/queue/jobs/1/cancel"),
        ("put", "/queue/ceilings"),
        ("get", "/boards/alpha/queue-share"),
        ("get", "/instance"),
        ("get", "/changes"),
        ("get", "/director/persona"),
        ("get", "/director/avatar"),
        ("put", "/director/avatar"),
        ("delete", "/director/avatar"),
        ("get", "/nowhere"),
        ("get", "/docs"),
    ):
        r = door.request(method, path, json={"name": "a", "text": "x"})
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHENTICATED" and r.json()["detail"], path
    assert door.get("/health").json() == {"ok": True}
    assert door.get("/director").json() == {"director": False, "asks": "key", "instance": "", "language": "fr"}
    assert door.get("/sessions", headers={"cookie": f"{director.cookie('la-cle')}=une-autre"}).status_code == 401


def test_the_key_given_sets_the_cookie_of_a_session_that_opens_every_route(door):
    wrong = door.post("/director", json={"key": "une autre"})
    assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_KEY" and not wrong.cookies
    r = door.post("/director", json={"key": "la-cle"})
    assert r.status_code == 204
    set_cookie = r.headers["set-cookie"]
    assert set_cookie.startswith(director.cookie("la-cle") + "=") and "HttpOnly" in set_cookie and "samesite=lax" in set_cookie.lower()
    assert "Max-Age=86400" in set_cookie and "la-cle" not in set_cookie  # a day's session, not the key
    assert door.get("/director").json() == {
        "director": True,
        "asks": "key",
        "instance": "",
        "language": "fr",
    }  # the client keeps the cookie, as a browser does
    assert door.post("/sessions", json={"name": "alpha", "text": "salut", "start": {"cwd": "/w"}}).status_code == 201


def test_a_session_lasts_a_day_and_the_gateway_holds_its_end(door):
    name = director.cookie("la-cle")
    over = director.session("la-cle", now=time.time() - director.AGE - 1)  # given a day ago and a second
    assert door.get("/sessions", headers={"cookie": f"{name}={over}"}).status_code == 401  # whatever the browser keeps
    fresh = director.session("la-cle", now=time.time())
    assert door.get("/sessions", headers={"cookie": f"{name}={fresh}"}).status_code == 200
    end, _, signature = fresh.partition(".")
    later = f"{int(end) + director.AGE}.{signature}"  # an end pushed back, without the key to sign it
    assert door.get("/director", headers={"cookie": f"{name}={later}"}).json()["director"] is False
    assert door.get("/director", headers={"cookie": f"{name}=la-cle"}).json()["director"] is False  # the key itself is no session


def test_once_the_director_s_login_is_set_it_opens_the_door_and_the_key_no_more(door, credentials):
    credentials.set_login("jc", "un mot de passe")
    assert door.get("/director").json() == {"director": False, "asks": "login", "instance": "", "language": "fr"}
    for given in ({"key": "la-cle"}, {"login": "jc", "password": "un autre"}, {"login": "quelqu'un", "password": "un mot de passe"}):
        wrong = door.post("/director", json=given)
        assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_LOGIN" and not wrong.cookies, given
    r = door.post("/director", json={"login": "jc", "password": "un mot de passe"})
    assert r.status_code == 204 and r.headers["set-cookie"].startswith(director.cookie("la-cle") + "=")  # signed by the key
    assert (
        door.get("/director").json() == {"director": True, "asks": "login", "instance": "", "language": "fr"}
        and door.get("/sessions").status_code == 200
    )


def deposited(world, tmp_path):
    """A card of the board `auto` with its demo deposited: the decision `validation` may be taken."""
    world.define("auto", AUTO)
    world.cards.create(NewCard(title="T", board="auto"), DIRECTOR)
    demo = tmp_path / "demo.gif"
    demo.write_bytes(b"GIF89a")
    world.cards.deposit("1", "demo", [demo])


def test_a_decision_taken_behind_the_login_s_door_is_signed_with_it_and_one_behind_the_key_is_not(door, credentials, world, tmp_path):
    deposited(world, tmp_path)
    assert door.post("/director", json={"key": "la-cle"}).status_code == 204
    kept = door.cookies.get(director.cookie("la-cle"))
    assert kept.split(".")[1] == ""  # the key's session names no one

    def seen() -> int:
        return int(door.get("/cards/1").json()["seen"])

    door.post("/cards/1/decisions", json={"decision": "validation", "option": "fix", "note": "à revoir", "seen": seen()})
    credentials.set_login("alice", "un mot de passe", "Alice D.")
    assert door.post("/director", json={"login": "alice", "password": "un mot de passe"}).status_code == 204
    assert door.cookies.get(director.cookie("la-cle")).split(".")[1] == "alice"
    assert (
        door.post("/cards/1/decisions", json={"decision": "validation", "option": "ok", "seen": seen()}).json()["taken"]["actor"]
        == "director:alice"
    )
    lines = door.get("/cards/1").json()["journal"]
    assert [(x["actor"], x["actor_name"]) for x in lines if x["kind"] == "decision"] == [
        ("director", "director"),
        ("director:alice", "alice"),
    ]
    assert door.get("/director/persona").json() == {"login": "alice", "name": "Alice D.", "has_avatar": False}


def test_what_awaits_the_director_is_read_for_the_login_the_cookie_signs(door, credentials, world, tmp_path):
    world.define("auto", AUTO.replace('on = ["demo"]\n', 'on = ["demo"]\nby = "director"\n'))
    for who in (named("alice"), named("bob"), DIRECTOR):  # cards 1, 2 and 3: alice's, bob's and a shared one
        world.cards.create(NewCard(title="T", board="auto"), who)
    demo = tmp_path / "demo.gif"
    demo.write_bytes(b"GIF89a")
    for n in "123":
        world.cards.deposit(n, "demo", [demo])

    def waits(login):
        credentials.set_login(login, "un mot de passe")
        assert door.post("/director", json={"login": login, "password": "un mot de passe"}).status_code == 204
        found = [a["card"]["id"] for a in door.get("/cards/awaiting").json()["cards"]]
        assert door.get("/cards/counts").json()["awaiting"] == {"auto": len(found)}
        return sorted(found)

    assert (waits("alice"), waits("bob")) == ([1, 3], [2, 3])
    assert door.get("/cards/2").json()["card"]["director"] == "bob"


def test_a_cookie_whose_login_was_changed_or_that_predates_the_signed_login_answers_401(door, credentials):
    credentials.set_login("alice", "un mot de passe")
    name = director.cookie("la-cle")
    signed = director.session("la-cle", time.time(), "alice")
    assert door.get("/sessions", headers={"cookie": f"{name}={signed}"}).status_code == 200
    end, _, rest = signed.partition(".")
    _, _, signature = rest.partition(".")
    for forged in (f"{end}.bob.{signature}", f"{end}..{signature}"):  # another login, or none, under alice's signature
        assert door.get("/sessions", headers={"cookie": f"{name}={forged}"}).status_code == 401
    before = f"{end}.{signature}"  # the cookie as it was before T2: `<end>.<signature of end>`
    assert door.get("/sessions", headers={"cookie": f"{name}={before}"}).status_code == 401


def test_a_gateway_with_no_credentials_acts_as_the_anonymous_director(client):
    assert client.post("/cards", json={"title": "T"}).status_code == 201
    assert client.get("/cards/1").json()["journal"][0]["actor"] == "director"


def test_a_wrong_try_waits_before_it_is_answered(door, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0.2)
    began = time.monotonic()
    assert door.post("/director", json={"key": "une autre"}).status_code == 401
    assert time.monotonic() - began >= 0.2


def test_the_open_door_says_the_instance_s_id_and_language_read_at_each_ask(world, gateway, credentials, tmp_path):
    folder = tmp_path / "inst"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nlanguage = "en"\n')
    held = read(folder)
    bare = gateway(credentials=credentials)
    assert bare.get("/director").json() == {"director": False, "asks": "key", "instance": "", "language": "fr"}  # none held: French
    shown = gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=held)), credentials=credentials)
    assert shown.get("/director").json() == {"director": False, "asks": "key", "instance": "acme", "language": "en"}  # no session
    held.language = "fr"  # what a reload does: the next ask reads it
    assert shown.get("/director").json()["language"] == "fr"


def test_two_instances_keep_their_cookies_apart():
    assert director.cookie("une") != director.cookie("autre") and director.cookie("une").startswith("debussy-")


def test_without_credentials_everyone_is_the_director(client):
    assert client.get("/director").json() == {"director": True, "asks": "key", "instance": "", "language": "fr"}
    r = client.post("/director", json={"key": "n'importe"})
    assert r.status_code == 204 and "set-cookie" not in r.headers


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def test_the_director_is_named_by_their_login_and_keeps_an_image_behind_the_door(door, credentials):
    door.post("/director", json={"key": "la-cle"})
    assert door.get("/director/persona").json() == {"login": "", "name": "Directeur", "has_avatar": False}
    assert door.get("/director/avatar").status_code == 404
    credentials.set_login("jc", "un mot de passe")
    put = door.put("/director/avatar", content=PNG, headers={"content-type": "image/png"})
    assert put.status_code == 200 and put.json() == {"login": "jc", "name": "jc", "has_avatar": True}
    got = door.get("/director/avatar")
    assert got.content == PNG and got.headers["content-type"] == "image/png"
    assert door.get("/director/persona").json() == {"login": "jc", "name": "jc", "has_avatar": True}
    gone = door.delete("/director/avatar")
    assert gone.json() == {"login": "jc", "name": "jc", "has_avatar": False} and door.get("/director/avatar").status_code == 404


def test_an_image_that_will_not_do_is_422(door):
    door.post("/director", json={"key": "la-cle"})
    for content, kind in ((PNG, "image/gif"), (b"", "image/png"), (b"pas une image", "image/png")):
        r = door.put("/director/avatar", content=content, headers={"content-type": kind})
        assert r.status_code == 422 and r.json()["code"] == "AVATAR", kind


def test_without_credentials_the_director_has_no_image_to_change(client):
    assert client.get("/director/persona").json() == {"login": "", "name": "Directeur", "has_avatar": False}
    assert client.get("/director/avatar").status_code == 404
    for r in (client.put("/director/avatar", content=PNG, headers={"content-type": "image/png"}), client.delete("/director/avatar")):
        assert r.status_code == 409 and r.json()["code"] == "NO_CREDENTIALS"
