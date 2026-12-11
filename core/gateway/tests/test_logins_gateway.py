"""The logins read from the console (card 449): the list is `Directors.logins()`'s, and whether the browser sits at the hub is a fact the
console says in a header (`x-debussy-at-hub`), which the gateway reads and never invents."""

import pytest

from debussy.kernel import director as kernel
from debussy.kernel.director import Directors
from debussy_gateway import director

PASSWORD = "un mot de passe assez long"
AT_HUB = "x-debussy-at-hub"


@pytest.fixture(autouse=True)
def cheap_scrypt(monkeypatch):
    monkeypatch.setattr(kernel, "SCRYPT", (2**4, 8, 1))


@pytest.fixture
def directors(tmp_path):
    (tmp_path / "director").mkdir()
    (tmp_path / "director" / "director.key").write_text("la-cle\n")
    return Directors(tmp_path / "director")


@pytest.fixture
def door(gateway, directors, monkeypatch):
    monkeypatch.setattr(director, "PAUSE", 0)
    return gateway(directors=directors)


@pytest.fixture
def opened(door, directors):
    """jc (active), bob (invited), eve (revoked); the door open on jc's badge."""
    directors.found("jc", "Jean-Claude", PASSWORD)
    directors.invite("bob", "Bob")
    directors.invite("eve", "Eve")
    directors.revoke("eve")
    door.post("/director", json={"login": "jc", "password": PASSWORD})
    return door


@pytest.mark.proves("449:C1")
def test_the_list_is_the_one_the_terminal_gives_and_says_who_you_are(opened, directors):
    r = opened.get("/director/logins", headers={AT_HUB: "1"})
    assert r.status_code == 200
    assert r.json() == {
        "logins": [
            {"login": "jc", "name": "Jean-Claude", "state": "active", "last": True},  # the only active one: the domain says it
            {"login": "bob", "name": "Bob", "state": "invited", "last": False},
            {"login": "eve", "name": "Eve", "state": "revoked", "last": False},
        ],
        "manages": True,
        "you": "jc",
    }
    assert [(x["login"], x["name"], x["state"]) for x in r.json()["logins"]] == [(x.login, x.name, x.state) for x in directors.logins()]


@pytest.mark.proves("449:C6")
def test_the_logins_are_managed_from_the_hub_alone_and_without_the_fact_the_answer_is_no(opened):
    assert opened.get("/director/logins", headers={AT_HUB: "0"}).json()["manages"] is False
    assert opened.get("/director/logins", headers={AT_HUB: "yes"}).json()["manages"] is False
    assert opened.get("/director/logins").json()["manages"] is False


@pytest.mark.proves("449:C5")
def test_without_a_badge_the_list_is_401_even_from_the_hub(door, directors):
    directors.found("jc", "Jean-Claude", PASSWORD)
    for headers in ({AT_HUB: "1"}, {AT_HUB: "1", "authorization": "Bearer un-jeton-de-run"}):
        r = door.get("/director/logins", headers=headers)
        assert r.status_code == 401 and r.json()["code"] == "UNAUTHENTICATED", headers


@pytest.mark.proves("449:C2")
def test_the_hub_invites_and_the_secret_opens_the_welcome_once(opened, directors):
    r = opened.post("/director/logins/carl/invite", json={"name": "Carl"}, headers={AT_HUB: "1"})
    assert r.status_code == 200 and set(r.json()) == {"login", "secret"} and r.json()["login"] == "carl"
    again = opened.post("/director/logins/bob/invite", json={}, headers={AT_HUB: "1"}).json()  # an invited login: its link is made again
    assert again["secret"] != r.json()["secret"]
    assert [x.state for x in directors.logins() if x.login == "carl"] == ["invited"]
    assert opened.post("/director/welcome", json={"secret": r.json()["secret"], "password": PASSWORD}).status_code == 204
    assert opened.post("/director/welcome", json={"secret": r.json()["secret"], "password": PASSWORD}).status_code == 401


def test_the_console_never_resets_an_active_login_nor_gives_a_revoked_one_again(opened, directors):
    for login, code in (("jc", "ACTIVE"), ("eve", "REVOKED")):
        r = opened.post(f"/director/logins/{login}/invite", json={}, headers={AT_HUB: "1"})
        assert r.status_code == 409 and r.json()["code"] == code
    assert directors.opens("jc", PASSWORD)  # still opens
    assert opened.post("/director/logins/Bad Login/invite", json={}, headers={AT_HUB: "1"}).status_code == 422
    assert opened.post("/director/logins/dan/invite", json={"name": "x" * 61}, headers={AT_HUB: "1"}).status_code == 422


@pytest.mark.proves("449:C6")
def test_off_the_hub_nothing_is_invited_and_the_file_is_unchanged(opened, directors):
    before = directors.logins()
    for headers in ({AT_HUB: "0"}, {}):
        r = opened.post("/director/logins/carl/invite", json={}, headers=headers)
        assert r.status_code == 409 and r.json()["code"] == "NOT_AT_HUB"
    assert directors.logins() == before


@pytest.mark.proves("449:C5")
def test_without_a_badge_inviting_is_401_even_from_the_hub(door, directors):
    directors.found("jc", "Jean-Claude", PASSWORD)
    r = door.post("/director/logins/carl/invite", json={}, headers={AT_HUB: "1", "authorization": "Bearer un-jeton-de-run"})
    assert r.status_code == 401
    assert "carl" not in [x.login for x in directors.logins()]


@pytest.mark.proves("449:C3")
def test_the_hub_revokes_a_login_and_its_badge_is_refused_at_the_next_request(opened, directors, gateway):
    badge = directors.welcome(directors.invite("carl", "Carl"), PASSWORD)
    carl = gateway(directors=directors)
    carl.cookies.set(director.cookie(directors.key()), badge)
    assert carl.get("/sessions").status_code == 200
    r = opened.post("/director/logins/carl/revoke", headers={AT_HUB: "1"})
    assert r.status_code == 200 and {x["login"]: x["state"] for x in r.json()["logins"]}["carl"] == "revoked"
    assert r.json()["you"] == "jc" and r.json()["manages"] is True
    assert carl.get("/sessions").status_code == 401
    assert [x.state for x in directors.logins() if x.login == "carl"] == ["revoked"]


@pytest.mark.proves("449:C4")
def test_the_last_active_login_is_not_revoked_from_the_console_either(opened, directors):
    r = opened.post("/director/logins/jc/revoke", headers={AT_HUB: "1"})
    assert r.status_code == 409 and r.json()["code"] == "LAST_LOGIN"
    assert opened.post("/director/logins/nobody/revoke", headers={AT_HUB: "1"}).status_code == 404
    assert opened.get("/sessions").status_code == 200 and directors.opens("jc", PASSWORD)


@pytest.mark.proves("449:C6")
def test_off_the_hub_nothing_is_revoked(opened, directors):
    directors.welcome(directors.invite("carl"), PASSWORD)
    before = directors.logins()
    for headers in ({AT_HUB: "0"}, {}):
        r = opened.post("/director/logins/carl/revoke", headers=headers)
        assert r.status_code == 409 and r.json()["code"] == "NOT_AT_HUB"
    assert directors.logins() == before


@pytest.mark.proves("449:C5")
def test_without_a_badge_revoking_is_401_even_from_the_hub(door, directors):
    directors.found("jc", "Jean-Claude", PASSWORD)
    directors.welcome(directors.invite("carl"), PASSWORD)
    r = door.post("/director/logins/carl/revoke", headers={AT_HUB: "1", "authorization": "Bearer un-jeton-de-run"})
    assert r.status_code == 401
    assert [x.state for x in directors.logins()] == ["active", "active"]
