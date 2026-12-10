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
            {"login": "jc", "name": "Jean-Claude", "state": "active"},
            {"login": "bob", "name": "Bob", "state": "invited"},
            {"login": "eve", "name": "Eve", "state": "revoked"},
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
