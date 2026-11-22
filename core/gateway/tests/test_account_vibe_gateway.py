"""/account?harness=vibe through HTTP, on a played Mistral Vibe (`world.vibe`): the same routes, the key in the body of the code's route,
never in an answer; refusals become statuses."""

from debussy.session import Start, Tell

KEY = "sk-good-1234abcd"
CONSOLE = "https://console.mistral.ai/api-keys"


def test_the_mistral_account_is_asked_by_its_harness_and_claude_s_keeps_its_shape(client):
    a = client.get("/account", params={"harness": "vibe"}).json()
    assert a["harness"] == "vibe" and a["logged_in"] is False and a["hint"] == ""
    assert "harness" not in client.get("/account").json()


def test_an_unknown_harness_is_422(client):
    for call in (client.get("/account", params={"harness": "gpt"}), client.post("/account/check", params={"harness": "gpt"})):
        assert call.status_code == 422 and call.json()["code"] == "HARNESS"


def test_a_key_is_given_to_the_login_and_only_its_last_four_characters_come_back(client):
    c, q = client, {"harness": "vibe"}
    started = c.post("/account/login", params=q).json()
    assert started["url"] == CONSOLE and started["wants"] == "key"
    assert c.post("/account/login/code", params=q, json={"code": ""}).status_code == 422
    r = c.post("/account/login/code", params=q, json={"code": KEY})
    assert r.status_code == 200 and r.json()["logged_in"] is True and r.json()["hint"] == "abcd" and KEY not in r.text
    assert KEY not in c.get("/account", params=q).text
    assert c.post("/account/login/code", params=q, json={"code": KEY}).status_code == 404  # none under way


def test_a_refused_key_is_422_without_the_key(client, world):
    world.vibe(echo_key=True)
    q = {"harness": "vibe"}
    client.post("/account/login", params=q)
    r = client.post("/account/login/code", params=q, json={"code": "sk-bad-9999wxyz"})
    assert r.status_code == 422 and r.json()["code"] == "KEY_REFUSED" and "sk-bad" not in r.text and "9999wxyz" not in r.text
    assert client.get("/account", params=q).json()["logged_in"] is False


def test_the_check_says_ok_or_why_and_the_logout_takes_the_key_out(client, world):
    q = {"harness": "vibe"}
    assert client.post("/account/check", params=q).json()["ok"] is False
    client.post("/account/login", params=q)
    client.post("/account/login/code", params=q, json={"code": KEY})
    c = client.post("/account/check", params=q).json()
    assert c["ok"] is True and c["why"] == "" and c["at"] and c["account"]["hint"] == "abcd"
    assert client.post("/account/logout", params=q).json()["logged_in"] is False
    assert client.post("/account/check").json()["ok"] is True  # Claude Code's, by default


def test_a_logout_is_refused_while_a_session_of_that_harness_runs(client, world):
    q = {"harness": "vibe"}
    client.post("/account/login", params=q)
    client.post("/account/login/code", params=q, json={"code": KEY})
    world.sessions.tell(Tell(name="alpha", text="x", start=Start(cwd=".")))
    assert client.post("/account/logout", params=q).status_code == 200  # a Claude session does not hold Mistral's key
    world.sessions.tell(Tell(name="beta", text="x", start=Start(cwd=".", harness="vibe")))
    assert client.post("/account/logout", params=q).status_code == 409
