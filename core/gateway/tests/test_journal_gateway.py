"""The module Journal over HTTP (ADR 0070): `GET /journal` serves a page of the lines at a scope, a card's, a board's, the instance's;
`/cards/journal`, which it replaces, is gone."""


def test_a_journal_is_read_at_a_scope_a_day_a_page(client, world):
    world.add_board("self", "todo", "draft")
    client.post("/cards", json={"title": "Le tableau", "board": "self"})
    world.cards.set_state("1", "draft")
    page = client.get("/journal", params={"scope": "board:self", "state": "draft"}).json()
    assert [(x["owner"], x["kind"], x["role"], x["parent"]) for x in page["lines"]] == [("card:1", "state", "moves", "board:self")]
    assert page["day"].startswith("2026-") and page["more"] is False
    whole = client.get("/journal", params={"scope": "*"}).json()["lines"]
    assert {"board:self", "card:1"} <= {x["owner"] for x in whole}
    mine = client.get("/journal", params={"scope": "card:1", "actor": "director", "day": page["day"]}).json()
    assert [x["kind"] for x in mine["lines"]] == ["created", "state", "state"]
    last = page["lines"][-1]["id"]
    assert client.get("/journal", params={"scope": "card:1", "after": last}).json() == {"lines": [], "more": False, "day": ""}
    world.cards.set_state("1", "todo")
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
