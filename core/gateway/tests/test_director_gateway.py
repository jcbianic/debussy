"""The Directors' door (ADR 0027, 0107): every route but /health, /director and /director/welcome answers a badge alone, a cookie of a
day the gateway signs with the key and which a reset or a revocation closes; the key founds the first login, and opens nothing."""

import threading
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_card_gateway import AUTO

from debussy.card import NewCard
from debussy.kernel import director as kernel
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.caller import director as named
from debussy.kernel.director import Directors
from debussy.kernel.instance import FILE, read
from debussy.kernel.settings import Settings
from debussy_gateway import director

PASSWORD = "un mot de passe assez long"


@pytest.fixture(autouse=True)
def cheap_scrypt(monkeypatch):
    monkeypatch.setattr(kernel, "SCRYPT", (2**4, 8, 1))


@pytest.fixture
def directors(tmp_path):
    """The Directors in `tmp_path/director`, the key `la-cle`, no login yet."""
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    return Directors(tmp_path / "director")


@pytest.fixture
def door(gateway, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    return gateway(directors=directors)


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
        ("get", "/instance/curtain"),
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
    assert door.get("/director").json() == {"director": False, "login": "", "asks": "found", "instance": "", "language": "fr"}
    assert door.get("/sessions", headers={"cookie": f"{director.cookie('la-cle')}=une-autre"}).status_code == 401


@pytest.mark.proves("413:C4")
def test_the_key_founds_the_first_login_and_sets_its_badge(door, directors):
    r = door.post("/director/found", json={"key": "la-cle", "login": "jc", "name": "Jean-Claude", "password": PASSWORD})
    assert r.status_code == 204
    set_cookie = r.headers["set-cookie"]
    assert directors.key() != "la-cle"
    assert set_cookie.startswith(director.cookie(directors.key()) + "=") and not set_cookie.startswith(director.cookie("la-cle") + "=")
    assert (
        "HttpOnly" in set_cookie and "samesite=lax" in set_cookie.lower() and "Max-Age=86400" in set_cookie and "la-cle" not in set_cookie
    )
    assert door.get("/director").json() == {"director": True, "login": "jc", "asks": "login", "instance": "", "language": "fr"}
    assert door.get("/sessions").status_code == 200


@pytest.mark.proves("413:C6")
def test_a_wrong_key_founds_nothing_after_the_pause(door, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0.2)
    began = time.monotonic()
    wrong = door.post("/director/found", json={"key": "une autre", "login": "jc", "password": PASSWORD})
    assert time.monotonic() - began >= 0.2
    assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_KEY" and not wrong.cookies
    assert directors.logins() == [] and directors.key() == "la-cle"
    assert door.post("/director/found", json={"login": "jc", "password": PASSWORD}).status_code == 422
    assert directors.logins() == []


@pytest.mark.proves("413:C5")
def test_a_login_or_a_password_that_will_not_do_founds_nothing(door, directors):
    for given, code in (
        ({"login": "Pas Bon"}, "LOGIN"),
        ({"login": "jc", "name": "x" * 61}, "NAME"),
        ({"login": "jc", "password": "court"}, "PASSWORD"),
    ):
        r = door.post("/director/found", json={"key": "la-cle", "password": PASSWORD} | given)
        assert r.status_code == 422 and r.json()["code"] == code and not r.cookies, given
    assert directors.logins() == [] and directors.key() == "la-cle"


@pytest.mark.proves("413:C7")
def test_once_a_login_exists_found_is_409_without_comparing_the_key(door, directors, monkeypatch):
    def boom(*_):
        raise AssertionError("the key was compared")

    monkeypatch.setattr(director, "same", boom)
    directors.found("jc", "JC", PASSWORD)
    for key in (directors.key(), "une autre"):
        r = door.post("/director/found", json={"key": key, "login": "bob", "password": PASSWORD})
        assert r.status_code == 409 and r.json()["code"] == "EXISTS" and not r.cookies
    directors.invite("jc")
    directors.revoke("jc")
    assert [x.state for x in directors.logins()] == ["revoked"]
    assert door.post("/director/found", json={"key": directors.key(), "login": "bob", "password": PASSWORD}).status_code == 409


@pytest.mark.proves("413:C7")
def test_the_key_opens_no_session(door, directors):
    assert door.post("/director", json={"key": "la-cle"}).status_code == 422
    assert door.get("/sessions").status_code == 401
    door.post("/director/found", json={"key": "la-cle", "login": "jc", "password": PASSWORD})
    door.cookies.clear()
    assert door.post("/director", json={"key": directors.key()}).status_code == 422 and door.get("/sessions").status_code == 401


@pytest.mark.proves("413:C8")
def test_two_founds_at_once_make_one_login_and_the_second_is_409_not_a_wrong_key(door, directors, monkeypatch):
    """The first founding is held under the lock, its key renewed and its login not yet written: the second one, which reads the old key
    as a wrong one, must still be told that a login now exists."""
    inside, release = threading.Event(), threading.Event()
    real = kernel.hashed

    def held(password):
        inside.set()
        release.wait(5)
        return real(password)

    monkeypatch.setattr(kernel, "hashed", held)
    send = lambda n: door.post("/director/found", json={"key": "la-cle", "login": f"jc{n}", "password": PASSWORD}).status_code  # noqa: E731
    with door, ThreadPoolExecutor(2) as pool:
        first = pool.submit(send, 0)
        assert inside.wait(5)
        assert directors.asks() == "found" and directors.key() != "la-cle"
        second = pool.submit(send, 1)
        threading.Timer(0.5, release.set).start()  # the second has reached the lock by then, or sees the login: 409 either way
        codes = [first.result(10), second.result(10)]
    assert codes == [204, 409] and len(directors.logins()) == 1


def test_once_a_login_exists_it_opens_the_door_and_the_key_no_more(door, directors):
    directors.found("jc", "Jean-Claude", PASSWORD)
    assert door.get("/director").json() == {"director": False, "login": "", "asks": "login", "instance": "", "language": "fr"}
    for given in ({"login": "jc", "password": "un autre"}, {"login": "quelqu-un", "password": PASSWORD}):
        wrong = door.post("/director", json=given)
        assert wrong.status_code == 401 and wrong.json()["code"] == "WRONG_LOGIN" and not wrong.cookies, given
    r = door.post("/director", json={"login": "jc", "password": PASSWORD})
    assert r.status_code == 204 and r.headers["set-cookie"].startswith(director.cookie(directors.key()) + "=")
    assert (
        door.get("/director").json() == {"director": True, "login": "jc", "asks": "login", "instance": "", "language": "fr"}
        and door.get("/sessions").status_code == 200
    )


def test_the_door_reads_the_key_and_the_logins_once_a_request(door, directors, monkeypatch):
    directors.found("jc", "JC", PASSWORD)
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    read: list[str] = []

    def counted(verb: str) -> None:
        f = getattr(Directors, verb)

        def call(self: Directors) -> object:
            read.append(verb)
            return f(self)

        monkeypatch.setattr(Directors, verb, call)

    counted("key")
    counted("_read")
    assert door.get("/sessions/ceilings").status_code == 200 and read == ["key", "_read"]
    read.clear()
    assert door.get("/director").json()["login"] == "jc" and read == ["key", "_read"] * 2 + ["_read"]  # the door's, the route's, `asks`


def test_a_revoked_login_s_badge_is_refused_at_the_next_request(door, directors):
    directors.found("jc", "JC", PASSWORD)
    directors.welcome(directors.invite("bob"), PASSWORD)
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    assert door.get("/sessions").status_code == 200
    directors.revoke("jc")
    assert door.get("/sessions").status_code == 401
    assert door.post("/director", json={"login": "jc", "password": PASSWORD}).status_code == 401


def test_a_right_password_under_twelve_says_to_reset(door, directors):
    import json

    (directors.runtime / "directors.json").write_text(
        json.dumps({"logins": {"jc": {"name": "JC", "password": kernel.hashed("court"), "generation": 1, "state": "active"}}})
    )
    r = door.post("/director", json={"login": "jc", "password": "court"})
    assert r.status_code == 401 and r.json()["code"] == "PASSWORD_SHORT" and "invite jc" in r.json()["detail"]


def test_the_welcome_sets_the_password_and_opens_the_door(door, directors):
    secret = directors.invite("bob", "Bob")
    assert door.post("/director/welcome", json={"secret": secret, "password": "court"}).status_code == 422
    r = door.post("/director/welcome", json={"secret": secret, "password": PASSWORD})
    assert r.status_code == 204 and r.headers["set-cookie"].startswith(director.cookie("la-cle") + "=")
    assert door.get("/sessions").status_code == 200 and door.get("/director/persona").json()["key"] == "director:bob"
    again = door.post("/director/welcome", json={"secret": secret, "password": PASSWORD})
    assert again.status_code == 401 and again.json()["code"] == "INVITATION" and not again.cookies


def test_a_wrong_try_waits_before_it_is_answered(door, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0.2)
    began = time.monotonic()
    assert door.post("/director", json={"login": "inconnu", "password": "faux"}).status_code == 401
    assert time.monotonic() - began >= 0.2


def test_the_open_door_says_the_instance_s_id_and_language_read_at_each_ask(world, gateway, directors, tmp_path):
    folder = tmp_path / "inst"
    folder.mkdir()
    (folder / FILE).write_text('[instance]\nid = "acme"\nname = "Acme"\nversion = "0.1.0"\nlanguage = "en"\n')
    held = read(folder)
    bare = gateway(directors=directors)
    assert bare.get("/director").json() == {
        "director": False,
        "login": "",
        "asks": "found",
        "instance": "",
        "language": "fr",
    }
    shown = gateway(world.debussy_for(Settings(home=None, runtime=tmp_path / "state", instance=held)), directors=directors)
    assert shown.get("/director").json() == {
        "director": False,
        "login": "",
        "asks": "found",
        "instance": "acme",
        "language": "en",
    }
    held.language = "fr"
    assert shown.get("/director").json()["language"] == "fr"


def test_two_instances_keep_their_cookies_apart():
    assert director.cookie("une") != director.cookie("autre") and director.cookie("une").startswith("debussy-")


def test_without_directors_everyone_is_the_director(client):
    assert client.get("/director").json() == {"director": True, "login": "", "asks": "login", "instance": "", "language": "fr"}
    r = client.post("/director", json={"login": "n'importe", "password": "quoi"})
    assert r.status_code == 204 and "set-cookie" not in r.headers
    assert client.post("/director/found", json={"key": "k", "login": "jc", "password": PASSWORD}).json()["code"] == "NO_DIRECTORS"
    r = client.post("/director", json={"login": "n'importe", "password": "quoi"})
    assert r.status_code == 204 and "set-cookie" not in r.headers


PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def test_the_persona_is_the_badge_s(door, directors):
    directors.found("jc", "Jean-Claude", PASSWORD)
    directors.invite("bob", "Bob")
    secret = directors.invite("bob")
    directors.set_avatar("jc", PNG, "image/png")
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    assert door.get("/director/persona").json() == {"key": "director:jc", "name": "Jean-Claude", "avatar": directors.avatar("jc")[2]}
    assert door.get("/director/avatar").content == PNG
    door.cookies.clear()
    door.post("/director/welcome", json={"secret": secret, "password": PASSWORD})
    assert door.get("/director/persona").json() == {"key": "director:bob", "name": "Bob", "avatar": ""}
    assert door.get("/director/avatar").status_code == 404


def test_the_director_keeps_an_image_behind_the_door(door, directors):
    directors.found("jc", "jc", PASSWORD)
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    put = door.put("/director/avatar", content=PNG, headers={"content-type": "image/png"})
    assert put.status_code == 200 and put.json() == {"key": "director:jc", "name": "jc", "avatar": directors.avatar("jc")[2]}
    got = door.get("/director/avatar")
    assert got.content == PNG and got.headers["content-type"] == "image/png"
    gone = door.delete("/director/avatar")
    assert gone.json() == {"key": "director:jc", "name": "jc", "avatar": ""} and door.get("/director/avatar").status_code == 404


def test_a_browser_keeps_an_image_at_its_own_address_alone(door, directors):
    """An image's address is its version's: at a former one's, at another Director's who signed in from the same browser, at none, the image
    there is now is given, and not kept."""
    directors.found("jc", "jc", PASSWORD)
    secret = directors.invite("bob", "Bob")
    directors.set_avatar("bob", b"\xff\xd8\xff\xe0", "image/jpeg")

    def asked(version):
        r = door.get("/director/avatar", params={"v": version})
        return r.content, r.headers["cache-control"]

    door.post("/director", json={"login": "jc", "password": PASSWORD})
    png = {"headers": {"content-type": "image/png"}}
    former = door.put("/director/avatar", content=PNG, **png).json()["avatar"]
    assert asked(former) == (PNG, director.FOR_GOOD) and "private" in director.FOR_GOOD  # a badge's: no proxy's to share
    now = door.put("/director/avatar", content=PNG + b"0", **png).json()["avatar"]
    assert asked(now) == (PNG + b"0", director.FOR_GOOD)
    assert asked(former) == asked("") == (PNG + b"0", "no-store")
    door.post("/director/welcome", json={"secret": secret, "password": PASSWORD})
    assert asked(now) == (b"\xff\xd8\xff\xe0", "no-store")
    assert asked(door.get("/director/persona").json()["avatar"]) == (b"\xff\xd8\xff\xe0", director.FOR_GOOD)


def test_an_image_that_will_not_do_is_422(door, directors):
    directors.found("jc", "jc", PASSWORD)
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    for content, kind in ((PNG, "image/gif"), (b"", "image/png"), (b"pas une image", "image/png")):
        r = door.put("/director/avatar", content=content, headers={"content-type": kind})
        assert r.status_code == 422 and r.json()["code"] == "AVATAR", kind


def test_without_directors_the_director_has_no_image_to_change(client):
    assert client.get("/director/persona").json() == {"key": "director", "name": "", "avatar": ""}
    assert client.get("/director/avatar").status_code == 404
    for r in (client.put("/director/avatar", content=PNG, headers={"content-type": "image/png"}), client.delete("/director/avatar")):
        assert r.status_code == 409 and r.json()["code"] == "NO_DIRECTORS"


def test_the_door_says_who_is_asking_and_the_journal_signs_each_director(world, gateway, directors):
    directors.found("alice", "Alice", PASSWORD)
    bob_secret = directors.invite("bob", "Bob")
    world.add_board("self", "todo", "draft")
    alice = gateway(directors=directors)
    alice.post("/director", json={"login": "alice", "password": PASSWORD})
    bob = gateway(directors=directors)
    bob.post("/director/welcome", json={"secret": bob_secret, "password": PASSWORD})
    assert alice.get("/director").json()["login"] == "alice" and bob.get("/director").json()["login"] == "bob"
    assert alice.post("/cards", json={"title": "Le tableau", "board": "self"}).status_code == 201
    assert bob.post("/cards/1/archive", json={"reason": "en double"}).status_code == 200
    assert alice.post("/cards/1/unarchive").status_code == 200
    journal = alice.get("/cards/1").json()["journal"]
    assert [(x["actor"], x["actor_name"]) for x in journal if x["kind"] in {"created", "archived", "unarchived"}] == [
        ("director:alice", "alice"),
        ("director:bob", "bob"),
        ("director:alice", "alice"),
    ]


def test_what_awaits_the_director_is_read_for_the_login_the_badge_opens(door, directors, world, tmp_path):
    world.define("auto", AUTO)
    for who in (named("alice"), named("bob"), DIRECTOR):
        world.cards.create(NewCard(title="T", board="auto"), who)
    demo = tmp_path / "demo.gif"
    demo.write_bytes(b"GIF89a")
    for n in "123":
        world.cards.deposits.deposit(n, "demo", [demo])
    directors.found("alice", "Alice", PASSWORD)
    directors.welcome(directors.invite("bob"), PASSWORD)

    def waits(login):
        assert door.post("/director", json={"login": login, "password": PASSWORD}).status_code == 204
        found = [a["card"]["id"] for a in door.get("/cards/awaiting").json()["cards"]]
        assert door.get("/cards/counts").json()["awaiting"] == {"auto": len(found)}
        return sorted(found)

    assert (waits("alice"), waits("bob")) == ([1, 3], [2, 3])
    assert door.get("/cards/2").json()["card"]["director"] == "bob"


def test_a_board_hidden_behind_one_badge_stays_in_the_other_s_list(door, directors, world):
    world.define("auto", AUTO)
    directors.found("alice", "Alice", PASSWORD)
    directors.welcome(directors.invite("bob"), PASSWORD)

    def hidden(login):
        assert door.post("/director", json={"login": login, "password": PASSWORD}).status_code == 204
        return {b["id"]: b["hidden"] for b in door.get("/boards").json()["boards"]}["auto"]

    hidden("alice")
    put = door.put("/boards/auto/hidden")
    assert (put.status_code, put.content) == (204, b"")
    assert (hidden("alice"), hidden("bob")) == (True, False)
    hidden("alice")
    assert door.delete("/boards/auto/hidden").status_code == 204
    assert hidden("alice") is False
    assert door.put("/boards/zz/hidden").status_code == 404


def test_hiding_a_board_leaves_what_awaits_its_director_as_it_was(door, directors, world, tmp_path):
    world.define("auto", AUTO)
    world.cards.create(NewCard(title="T", board="auto"), named("alice"))
    demo = tmp_path / "demo.gif"
    demo.write_bytes(b"GIF89a")
    world.cards.deposits.deposit("1", "demo", [demo])
    directors.found("alice", "Alice", PASSWORD)
    assert door.post("/director", json={"login": "alice", "password": PASSWORD}).status_code == 204

    def reads():
        return door.get("/cards/awaiting").json(), door.get("/cards/counts").json()["awaiting"]

    before = reads()
    assert before[1] == {"auto": 1}
    assert door.put("/boards/auto/hidden").status_code == 204
    assert reads() == before


@pytest.mark.proves("413:C9")
def test_off_loopback_the_key_founds_nothing(gateway, tmp_path, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    exposed = Directors(tmp_path / "director", exposed=True)
    door = gateway(directors=exposed)
    assert door.get("/director").json() == {"director": False, "login": "", "asks": "login", "instance": "", "language": "fr"}
    found = door.post("/director/found", json={"key": "la-cle", "login": "jc", "password": PASSWORD})
    assert found.status_code == 409 and found.json()["code"] == "EXISTS" and not found.cookies and exposed.logins() == []
    assert door.get("/sessions").status_code == 401
    exposed.found("jc", "JC", PASSWORD)
    assert door.post("/director", json={"login": "jc", "password": PASSWORD}).status_code == 204
    assert door.get("/sessions").status_code == 200


def parallel(door, bodies):
    """The time `bodies`, posted at once to the door, took, and their statuses."""
    began = time.monotonic()
    with door, ThreadPoolExecutor(len(bodies)) as pool:  # entered: one event loop serves them all, as the gateway's does
        codes = list(pool.map(lambda b: door.post("/director", json=b).status_code, bodies))
    return time.monotonic() - began, codes


def test_wrong_tries_on_one_login_wait_one_after_another(door, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0.15)
    directors.found("jc", "JC", PASSWORD)
    took, codes = parallel(door, [{"login": "jc", "password": f"faux-{n}"} for n in range(4)])
    assert codes == [401] * 4 and took >= 4 * 0.15


def test_wrong_tries_on_unknown_logins_share_one_line_and_each_known_login_has_its_own(door, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0.2)
    directors.found("jc", "JC", PASSWORD)
    directors.invite("bob")
    directors.welcome(directors.invite("bob"), PASSWORD)
    took, _ = parallel(door, [{"login": f"inconnu-{n}", "password": "x"} for n in range(3)])
    assert took >= 3 * 0.2  # unknown logins: one lock for all, so the names an attacker invents grow nothing
    took, codes = parallel(door, [{"login": "jc", "password": "x"}, {"login": "bob", "password": "x"}])
    assert codes == [401, 401] and took < 2 * 0.2


def test_scrypt_runs_two_at_most(door, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    logins = [f"jc{n}" for n in range(6)]
    directors.found(logins[0], "JC", PASSWORD)
    for login in logins[1:]:
        directors.welcome(directors.invite(login), PASSWORD)
    running, most, real = [0], [0], kernel.verifies

    def spy(password, stored):
        running[0] += 1
        most[0] = max(most[0], running[0])
        time.sleep(0.1)
        running[0] -= 1
        return real(password, stored)

    monkeypatch.setattr(kernel, "verifies", spy)
    _, codes = parallel(door, [{"login": login, "password": "x"} for login in logins])
    assert codes == [401] * 6 and most[0] == 2


@pytest.mark.proves("424:C4")
def test_to_arm_for_you_is_read_for_the_login_the_badge_opens(door, directors, world):
    from debussy.kernel.director import Login
    from debussy.plan import NewIdea, PlanChange

    world.define("auto", AUTO)
    directors.found("alice", "Alice", PASSWORD)
    directors.welcome(directors.invite("bob"), PASSWORD)
    world.logins = [Login("alice", "Alice", "active", ""), Login("bob", "Bob", "active", "")]
    key = world.plans.create(NewIdea(title="Un tri"), DIRECTOR).key
    world.plans.set(key, PlanChange.triaged("ready", board="auto", type="work", brief="b"), DIRECTOR)
    world.plans.set(key, PlanChange.addressed("bob"), DIRECTOR)

    def yours(login):
        assert door.post("/director", json={"login": login, "password": PASSWORD}).status_code == 204
        return [i["key"] for i in door.get("/plan").json()["yours"]]

    assert (yours("alice"), yours("bob")) == ([], [key])
