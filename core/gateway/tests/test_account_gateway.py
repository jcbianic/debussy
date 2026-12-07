"""/account through HTTP, on a played Claude Code (`world.claude`): each route calls `Accounts` and returns its view; refusals become
statuses."""

from debussy.session import Start, Tell


def test_the_account_and_nothing_of_claude_s_secrets(client):
    r = client.get("/account")
    assert r.status_code == 200 and {k: v for k, v in r.json().items() if k != "expected"} == {
        "logged_in": True,
        "method": "claude.ai",
        "provider": "firstParty",
        "email": "jean.dupont@example.org",
        "organization": "Atelier Dupont",
        "plan": "max",
        "expires_at": "",
        "login": None,
        "setup": False,
    }


def test_a_claude_that_does_not_answer_is_404(client, world):
    world.claude(broken=True)
    assert client.get("/account").status_code == 404


def test_a_login_from_the_console_address_then_code(client, world):
    c = client
    world.claude(account={"loggedIn": False}, next={"loggedIn": True, "email": "marie@example.org"})
    started = c.post("/account/login").json()
    assert started["url"] == "https://claude.example/oauth/authorize?state=x"
    assert c.get("/account").json()["login"] == started
    assert c.post("/account/login/code", json={"code": ""}).status_code == 422  # awaited, not given
    done = c.post("/account/login/code", json={"code": "bon"}).json()
    assert done["logged_in"] and done["email"] == "marie@example.org" and done["login"] is None
    assert c.post("/account/login/code", json={"code": "bon"}).status_code == 404  # none under way


def test_a_logout_is_refused_while_a_session_runs(client, world):
    c = client
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    assert c.post("/account/logout").status_code == 409
    world.sessions.stop("alpha")
    assert c.post("/account/logout").json()["logged_in"] is False


def test_the_quota_is_read_cheaply_then_probed_and_force_probes_again(client, world):
    assert client.get("/account/quota").json()["reading"] is None
    world.claude(quota={"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.25, "resetsAt": 1794236400})
    q = client.post("/account/quota/probe", json={}).json()
    assert q["reading"]["source"] == "probe" and q["reading"]["windows"][0]["kind"] == "five_hour"
    assert client.post("/account/quota/probe", json={"force": True}).json()["probed_at"] != q["probed_at"]
    assert client.get("/account/quota").json()["reading"]["source"] == "probe"


def test_a_refused_window_closes_the_quota_and_the_view_says_until_when(client, world):
    assert client.get("/account/quota").json()["closed"] is None
    world.claude(quota={"status": "rejected", "rateLimitType": "seven_day", "utilization": 1.0, "resetsAt": 4102444800})  # 2100-01-01
    q = client.post("/account/quota/probe", json={"force": True}).json()
    assert q["closed"] == {"kind": "seven_day", "until": "2100-01-01T00:00:00Z"}
    assert client.get("/account/quota").json()["closed"] == q["closed"]


def test_the_quota_s_history_is_asked_for_a_period_and_an_unknown_one_is_422(client, world):
    world.claude(quota={"status": "allowed", "rateLimitType": "five_hour", "utilization": 0.25, "resetsAt": 1794236400})
    client.post("/account/quota/probe", json={})
    world.debussy.sweep()
    h = client.get("/account/quota/history", params={"period": "30d"}).json()
    assert h["period"] == "30d" and h["series"][0]["kind"] == "five_hour"
    assert client.get("/account/quota/history", params={"period": "1y"}).status_code == 422


def test_the_expected_account_is_set_and_cleared_and_a_bad_one_is_422(client):
    a = client.put("/account/expected", json={"email": "jean.dupont@example.org"}).json()
    assert a["expected"]["email"] == "jean.dupont@example.org"
    assert client.put("/account/expected", json={"email": "pas un email"}).status_code == 422
    assert client.put("/account/expected", json={}).json()["expected"]["email"] == ""


def test_the_pace_is_set_and_comes_back_in_the_quota_and_a_bad_one_is_422(client):
    q = client.put("/account/pace", json={"mode": "target", "kind": "five_hour"})
    assert q.status_code == 200 and (q.json()["pacing"]["mode"], q.json()["pacing"]["kind"]) == ("target", "five_hour")
    assert client.get("/account/quota").json()["pacing"]["mode"] == "target"
    assert client.put("/account/pace", json={"mode": "sprint", "kind": "five_hour"}).status_code == 422
    assert client.put("/account/pace", json={"mode": "target", "kind": "month"}).status_code == 422
    assert client.get("/account/quota").json()["pacing"]["kind"] == "five_hour"  # a refused one writes nothing


def test_showing_the_account_keeps_who_was_seen_on_a_ledger_in_a_file(file_world, gateway):
    """A GET reads apart, and what it writes goes through a transaction: the account seen is kept, not refused as a write on a reader."""
    r = gateway(file_world.debussy).get("/account")
    assert r.status_code == 200 and r.json()["expected"]["seen"] == "jean.dupont@example.org"


def test_an_mcp_server_s_login_from_the_console_address_then_redirect_url(client, world):
    (world.folder.parent / "mcp.toml").write_text('[notion]\nurl = "https://mcp.notion.com/mcp"\n')
    c = client
    started = c.post("/account/mcp/notion/login").json()
    assert started["url"] == "https://mcp.example/authorize?state=x" and started["wants"] == "redirect"
    assert c.post("/account/mcp/notion/login/code", json={"code": ""}).status_code == 422  # awaited, not given
    assert c.post("/account/mcp/notion/login/code", json={"code": "http://localhost:3118/callback?code=abc"}).status_code == 200
    assert c.post("/account/mcp/notion/login/code", json={"code": "x"}).status_code == 404  # none under way
    assert c.post("/account/mcp/nope/login").status_code == 404


def test_an_mcp_login_cancelled_is_forgotten(client, world):
    (world.folder.parent / "mcp.toml").write_text('[notion]\nurl = "https://mcp.notion.com/mcp"\n')
    client.post("/account/mcp/notion/login")
    assert client.delete("/account/mcp/notion/login").status_code == 204
    assert client.post("/account/mcp/notion/login/code", json={"code": "x"}).status_code == 404


def test_a_connector_of_the_account_is_no_server_of_mcp_toml(client):
    assert client.post("/account/mcp/claude.ai Gmail/login").status_code == 404
