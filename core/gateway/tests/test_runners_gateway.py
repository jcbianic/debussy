"""The door of the runners (card 300, 300-2.1, ADR 0106): `/runners/*`, a runner's token its only key, but for `join`, opened by a
Director's login and password. The tests check the translation: a request reaches the right verb of `Runners`, a refusal gets its status."""

import threading
import time

import pytest

from debussy.kernel.director import Directors
from debussy.kernel.settings import Settings
from debussy.runners import PROTOCOL
from debussy.session import Start, Tell
from debussy_gateway import director


@pytest.fixture
def directors(tmp_path):
    """The Directors with one login, `jc`, whose password is `un-mot-de-passe`."""
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    kept = Directors(tmp_path / "director")
    kept.welcome(kept.invite("jc", "JC"), "un-mot-de-passe")
    return kept


@pytest.fixture
def door(gateway, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    return gateway(directors=directors)


def test_without_a_runner_token_every_route_but_join_answers_401(door):
    for method, path in (
        ("get", "/runners/abc/orders"),
        ("post", "/runners/abc/orders/1/take"),
        ("post", "/runners/abc/orders/1/report"),
        ("put", "/runners/abc/orders/1/stream?offset=0"),
        ("get", "/runners/abc/files/runtime:skills/x"),
        ("get", "/runners"),
    ):
        for headers in ({}, {"authorization": "Bearer pas-un-jeton"}):
            r = door.request(method, path, headers=headers, json={})
            assert r.status_code == 401, (path, headers)
    assert door.post("/runners/join", json={"login": "jc", "password": "faux faux faux", "name": "m", "protocol": 1}).status_code == 401
    joined = door.post("/runners/join", json={"login": "jc", "password": "un-mot-de-passe", "name": "m", "protocol": 1})
    assert joined.status_code == 200
    token, runner = joined.json()["token"], joined.json()["id"]
    assert door.get(f"/runners/{runner}/orders", headers={"authorization": f"Bearer {token}"}).json() == []
    assert door.get(f"/runners/{runner}/orders", headers={"authorization": "Bearer un-autre"}).status_code == 401
    assert door.get("/runners/autre/orders", headers={"authorization": f"Bearer {token}"}).status_code == 401  # the token of another runner


def joined(door, name="m", **more):
    """A machine that joined as `jc`: (its id, the headers that prove it)."""
    r = door.post("/runners/join", json={"login": "jc", "password": "un-mot-de-passe", "name": name, "protocol": 1, **more})
    assert r.status_code == 200, r.text
    return r.json()["id"], {"authorization": f"Bearer {r.json()['token']}"}


def test_orders_wait_and_answer_as_soon_as_an_order_is_written(gateway, directors, world, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    door = gateway(directors=directors, watch_every=0.02)  # the watch of the ledger, which wakes the wait
    with door:  # its lifespan starts the watch
        runner, headers = joined(door)
        assert door.get(f"/runners/{runner}/orders?wait=0", headers=headers).json() == []
        started = time.monotonic()
        threading.Timer(0.3, lambda: world.runners.order(runner, "probe.ping", "{}", "ref:1")).start()
        found = door.get(f"/runners/{runner}/orders?wait=20", headers=headers).json()
        assert [o["kind"] for o in found] == ["probe.ping"] and time.monotonic() - started < 5
        assert door.get(f"/runners/{runner}/orders?after={found[0]['id']}&wait=0", headers=headers).json() == []


def test_a_stream_pushed_twice_at_an_offset_is_kept_once_and_a_gap_answers_409(door, world):
    runner, headers = joined(door)
    order = world.runners.order(runner, "probe.ping", "{}", "ref:1").id
    base = f"/runners/{runner}/orders/{order}"
    taken = door.post(f"{base}/take", headers=headers, json={})
    assert taken.status_code == 200 and taken.json()["secret"]
    assert door.put(f"{base}/stream?offset=0", headers=headers, content=b"abc").json() == {"size": 3}
    assert door.put(f"{base}/stream?offset=0", headers=headers, content=b"abc").json() == {"size": 3}
    assert door.put(f"{base}/stream?offset=3", headers=headers, content=b"def").json() == {"size": 6}
    gap = door.put(f"{base}/stream?offset=9", headers=headers, content=b"x")
    assert gap.status_code == 409 and "attendu 6" in gap.json()["detail"]
    assert world.runners.stream(order).read_bytes() == b"abcdef"
    ended = door.post(f"{base}/report", headers=headers, json={"code": 0})
    assert ended.status_code == 200 and ended.json()["report"]["code"] == 0 and ended.json()["ended_at"]
    assert door.post(f"{base}/take", headers=headers, json={}).status_code == 409


def test_the_door_serves_no_file_outside_its_runner_s_sessions_and_the_skills(gateway, directors, world, tmp_path, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    runtime = tmp_path / "runtime"
    served = world.debussy_for(Settings(home=None, runtime=runtime, instance=None))
    door = gateway(served, directors=directors)
    mine, headers = joined(door)
    here = world.sessions.tell(
        Tell(owner="ticket:1", role="lead", name="mine", text="go", start=Start(cwd="runtime:work", instructions="x", runner=mine))
    )
    there = world.sessions.tell(Tell(owner="ticket:2", role="lead", name="other", text="go", start=Start(cwd="/w", instructions="x")))
    (runtime / "media" / "sessions" / here.session).mkdir(parents=True)
    (runtime / "media" / "sessions" / here.session / "a.txt").write_bytes(b"mine")
    (runtime / "media" / "sessions" / there.session).mkdir(parents=True)
    (runtime / "media" / "sessions" / there.session / "b.txt").write_bytes(b"theirs")
    (runtime / "skills" / "kit").mkdir(parents=True)
    (runtime / "skills" / "kit" / "SKILL.md").write_bytes(b"skill")
    (runtime / "secret.txt").write_bytes(b"no")
    get = lambda key: door.get(f"/runners/{mine}/files/{key}", headers=headers)  # noqa: E731
    ok = get(f"runtime:media/sessions/{here.session}/a.txt")
    assert ok.status_code == 200 and ok.content == b"mine" and ok.headers["etag"]
    assert get(f"runtime:media/sessions/{here.session}/a.txt").headers["etag"] == ok.headers["etag"]
    again = door.get(
        f"/runners/{mine}/files/runtime:media/sessions/{here.session}/a.txt", headers={**headers, "if-none-match": ok.headers["etag"]}
    )
    assert again.status_code == 304
    assert get("runtime:skills/kit/SKILL.md").content == b"skill"
    folder = get("runtime:skills/kit")
    assert folder.status_code == 200 and b"SKILL.md" in folder.content
    for key in (
        f"runtime:media/sessions/{there.session}/b.txt",  # a session of another runner
        f"runtime:media/sessions/{here.session}/../{there.session}/b.txt",
        "runtime:skills/../secret.txt",
        "runtime:secret.txt",
        "runtime:debussy.sqlite",
        "instance:boards/x.toml",
        "/etc/passwd",
        "runtime:skills/nothing",
    ):
        assert get(key).status_code in (404, 422), key
    (runtime / "skills" / "leak").symlink_to(runtime / "secret.txt")
    assert get("runtime:skills/leak").status_code == 404


def test_a_join_at_another_protocol_answers_409_and_says_both_numbers(door):
    r = door.post("/runners/join", json={"login": "jc", "password": "un-mot-de-passe", "name": "m", "protocol": 7})
    assert r.status_code == 409 and r.json()["code"] == "PROTOCOL" and "7" in r.json()["detail"] and str(PROTOCOL) in r.json()["detail"]


def test_a_join_with_a_wrong_password_answers_401(door, world):
    r = door.post("/runners/join", json={"login": "jc", "password": "pas le bon mot de passe", "name": "m", "protocol": 1})
    assert r.status_code == 401 and r.json()["code"] == "WRONG_LOGIN"
    assert (
        door.post("/runners/join", json={"login": "inconnu", "password": "un-mot-de-passe", "name": "m", "protocol": 1}).status_code == 401
    )
    assert [x.director for x in world.runners.list()] == [""]  # no runner was made


def test_a_join_from_its_own_folder_renews_the_runner_and_the_directors_list_shows_it(door):
    runner, headers = joined(door)
    token = headers["authorization"].removeprefix("Bearer ")
    again = door.post(
        "/runners/join", json={"login": "jc", "password": "un-mot-de-passe", "name": "m2", "protocol": 1, "id": runner, "token": token}
    )
    assert again.json()["id"] == runner and again.json()["token"] != token
    assert door.get(f"/runners/{runner}/orders", headers=headers).status_code == 401  # the former token proves nothing now
    door.post("/director", json={"login": "jc", "password": "un-mot-de-passe"})  # the Director's badge, in the client's cookies
    listed = door.get("/runners").json()
    assert [(x["director"], x["name"]) for x in listed] == [("", ""), ("jc", "m2")]
