"""The module Journal over HTTP (ADR 0070): `GET /journal` serves a page of the lines at a scope, a card's, a board's, the instance's;
`/cards/journal`, which it replaces, is gone."""

from debussy.card import Change


def test_a_journal_is_read_at_a_scope_a_day_a_page(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.cards.set("1", Change.to_state("draft"))
    page = client.get("/journal", params={"scope": "board:self", "state": "draft"}).json()
    assert [(x["owner"], x["kind"], x["role"], x["parent"]) for x in page["lines"]] == [("card:1", "state", "moves", "board:self")]
    assert page["day"].startswith("2026-") and page["more"] is False
    whole = client.get("/journal", params={"scope": "*"}).json()["lines"]
    assert {"board:self", "card:1"} <= {x["owner"] for x in whole}
    mine = client.get("/journal", params={"scope": "card:1", "actor": "director", "day": page["day"]}).json()
    assert [x["kind"] for x in mine["lines"]] == ["created", "state", "state"]
    last = page["lines"][-1]["id"]
    assert client.get("/journal", params={"scope": "card:1", "after": last}).json() == {"lines": [], "more": False, "day": ""}
    world.cards.set("1", Change.to_state("todo"))
    news = client.get("/journal", params={"scope": "card:1", "after": last}).json()
    assert [(x["kind"], x["text"]) for x in news["lines"]] == [("state", "todo")]


def test_a_journal_is_refused_on_a_bad_scope_an_unknown_owner_or_a_malformed_page(client, world):
    world.add_board("self", "todo")
    client.post("/cards", json={"title": "Un", "board": "self"})
    assert client.get("/journal").status_code == 422  # no scope
    assert client.get("/journal", params={"scope": "nothing:1"}).status_code == 422
    assert client.get("/journal", params={"scope": "card:9"}).status_code == 404
    assert client.get("/journal", params={"scope": "board:nope"}).status_code == 404
    assert client.get("/journal", params={"scope": "*", "day": "2026-11-08", "after": 1}).status_code == 422
    assert client.get("/journal", params={"scope": "*", "before": -1}).status_code == 422


def test_the_cards_journal_route_is_gone(client, world):
    world.add_board("self", "todo")
    client.post("/cards", json={"title": "Un", "board": "self"})
    assert client.get("/cards/journal", params={"card": "1"}).status_code == 404
    assert client.get("/cards/1").status_code == 200


def test_a_digest_is_read_at_a_scope_over_some_days(client, world):
    world.add_board("self", "todo", "done")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.cards.set("1", Change.to_state("done"))
    digest = client.get("/journal/digest", params={"scope": "board:self", "days": 2}).json()
    assert [x["day"][:4] for x in digest["days"]] == ["2026", "2026"] and len(digest["days"][0]["hours"]) == 24
    assert digest["days"][0]["moved"] == ["card:1"] and "card:1" in [o["owner"] for o in digest["owners"]]
    assert digest["waiting_now"] == []
    assert len(client.get("/journal/digest", params={"scope": "*"}).json()["days"]) == 7  # a week by default


def test_a_digest_is_refused_on_a_bad_scope_or_days(client, world):
    world.add_board("self", "todo")
    assert client.get("/journal/digest").status_code == 422
    assert client.get("/journal/digest", params={"scope": "card:9"}).status_code == 404
    assert client.get("/journal/digest", params={"scope": "*", "days": 0}).status_code == 422
    assert client.get("/journal/digest", params={"scope": "*", "days": 32}).status_code == 422


def test_a_journal_is_read_by_kind_each_parameter_one_more(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.cards.set("1", Change.to_state("draft"))
    kinds = lambda **q: {x["kind"] for x in client.get("/journal", params={"scope": "board:self", **q}).json()["lines"]}  # noqa: E731
    assert kinds(kind="state") == {"state"}
    assert kinds(kind=["state", "created"]) == {"state", "created"}
    assert kinds(kind="nothing") == set()


def test_a_journal_is_refused_a_kind_that_is_not_one_word(client, world):
    world.add_board("self", "todo")
    res = client.get("/journal", params={"scope": "*", "kind": ["state", "Two Words"]})
    assert res.status_code == 422 and "KIND" in res.text
