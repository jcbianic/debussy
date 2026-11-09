"""/account through HTTP, on a played Claude Code (`world.claude`): each route calls `Accounts` and returns its view; refusals become
statuses."""

from fastapi.testclient import TestClient

from debussy.session import Start, Tell
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0, update_every=0))


def test_the_account_and_nothing_of_claude_s_secrets(world):
    r = client(world).get("/account")
    assert r.status_code == 200 and {k: v for k, v in r.json().items() if k != "expected"} == {
        "logged_in": True,
        "method": "claude.ai",
        "provider": "firstParty",
        "email": "jean.dupont@example.org",
        "organization": "Atelier Dupont",
        "plan": "max",
        "expires_at": "",
        "login": None,
    }


def test_a_claude_that_does_not_answer_is_404(world):
    world.claude(broken=True)
    assert client(world).get("/account").status_code == 404


def test_a_login_from_the_console_address_then_code(world):
    c = client(world)
    world.claude(account={"loggedIn": False}, next={"loggedIn": True, "email": "marie@example.org"})
    started = c.post("/account/login").json()
    assert started["url"] == "https://claude.example/oauth/authorize?state=x"
    assert c.get("/account").json()["login"] == started
    assert c.post("/account/login/code", json={"code": ""}).status_code == 422  # awaited, not given
    done = c.post("/account/login/code", json={"code": "bon"}).json()
    assert done["logged_in"] and done["email"] == "marie@example.org" and done["login"] is None
    assert c.post("/account/login/code", json={"code": "bon"}).status_code == 404  # none under way


def test_a_logout_is_refused_while_a_session_runs(world):
    c = client(world)
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    assert c.post("/account/logout").status_code == 409
    world.sessions.stop("alpha")
    assert c.post("/account/logout").json()["logged_in"] is False


def test_the_quota_read_cheaply_then_probed(world):
    c = client(world)
    none = {"email": "", "seen": "", "seen_at": None, "differs": False}
    assert c.get("/account/quota").json() == {
        "reading": None,
        "level": "neutral",
        "fresh": False,
        "probed_at": None,
        "problem": "",
        "expected": none,
    }
    world.claude(quota={"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.25, "resetsAt": 1794236400})
    q = c.post("/account/quota/probe", json={}).json()
    assert q["reading"]["source"] == "probe" and q["reading"]["windows"][0] == {
        "kind": "five_hour",
        "used": 0.25,
        "resets_at": "2026-11-09T15:00:00Z",
        "status": "allowed",
        "reset": False,
        "level": "ok",
    }
    assert c.post("/account/quota/probe", json={"force": True}).json()["probed_at"] != q["probed_at"]
    assert c.get("/account/quota").json()["reading"]["source"] == "probe"


def test_the_quota_s_history(world):
    c = client(world)
    assert c.get("/account/quota/history").json()["series"] == []
    world.claude(quota={"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.25, "resetsAt": 1794236400})
    c.post("/account/quota/probe", json={})
    world.debussy.sweep()
    h = c.get("/account/quota/history", params={"period": "30d"}).json()
    assert h["period"] == "30d" and h["step"] == 3600 and h["series"][0]["kind"] == "five_hour"
    assert h["series"][0]["points"][0]["used"] == 0.25 and h["series"][0]["points"][0]["restarted"] is False
    assert c.get("/account/quota/history", params={"period": "1y"}).status_code == 422


def test_the_expected_account_set_then_warned_of_then_none(world):
    c = client(world)
    a = c.put("/account/expected", json={"email": "jean.dupont@example.org"}).json()
    assert a["expected"]["email"] == "jean.dupont@example.org" and not a["expected"]["differs"]
    world.claude(account={"loggedIn": True, "email": "marie@example.org"})
    assert c.get("/account").json()["expected"]["differs"] and c.get("/account/quota").json()["expected"]["differs"]
    assert c.put("/account/expected", json={"email": "pas un email"}).status_code == 422
    assert c.put("/account/expected", json={}).json()["expected"] == {
        "email": "",
        "seen": "marie@example.org",
        "seen_at": c.get("/account/quota").json()["expected"]["seen_at"],
        "differs": False,
    }
