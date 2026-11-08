"""The Card brick over HTTP: each route calls `Cards`; refusals become 404, 422."""

from fastapi.testclient import TestClient

from debussy.session import Start, Tell
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_create_list_detail_state_delete(world):
    c = client(world)
    world.add_board("self", "todo", "cadrage")
    r = c.post("/cards", json={"title": "Le tableau", "brief": "Une page.", "board": "self"})
    assert r.status_code == 201 and r.json()["id"] == 1 and r.json()["state"] == "todo"
    listing = c.get("/cards").json()
    assert listing["total"] == 1 and listing["cards"][0]["title"] == "Le tableau"
    assert c.post("/cards/1/state", json={"to": "cadrage"}).json()["state"] == "cadrage"
    d = c.get("/cards/1").json()
    assert d["card"]["brief"] == "Une page." and [e["kind"] for e in d["journal"]] == ["created", "state", "state"] and d["sessions"] == []
    assert c.post("/cards/1/state", json={"to": "ailleurs"}).status_code == 422  # not a state of its board
    assert c.delete("/cards/1").json() == {"id": 1, "title": "Le tableau"}
    assert c.get("/cards").json()["cards"] == []


def test_the_list_narrows_and_pages(world):
    c = client(world)
    world.add_board("self", "todo")
    world.add_board("inklyne", "todo")
    for title, board in (("Un", "self"), ("Deux", "inklyne"), ("Trois", "self")):
        c.post("/cards", json={"title": title, "board": board})
    page = c.get("/cards", params={"board": "self", "limit": 1}).json()
    assert [x["title"] for x in page["cards"]] == ["Trois"] and page["total"] == 2
    assert [x["title"] for x in c.get("/cards", params={"q": "deu"}).json()["cards"]] == ["Deux"]
    assert c.get("/cards", params={"limit": 500}).status_code == 422


def test_a_card_shows_its_sessions(world):
    c = client(world)
    c.post("/cards", json={"title": "T"})
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1")))
    assert [s["name"] for s in c.get("/cards/1").json()["sessions"]] == ["orch"]


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/cards/7").status_code == 404
    assert c.get("/cards/abc").status_code == 404
    assert c.post("/cards", json={"title": ""}).status_code == 422
    assert c.post("/cards", json={"title": "T", "state": "deux mots"}).status_code == 422
    assert c.post("/cards/1/state", json={"to": "x"}).status_code == 404
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:2")))
    c.post("/cards", json={"title": "T"})
    c.post("/cards", json={"title": "U"})
    r = c.delete("/cards/2")
    assert r.status_code == 409 and r.json()["code"] == "HAS_SESSIONS"
