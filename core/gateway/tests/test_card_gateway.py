"""The Card brick over HTTP: each route calls `Cards`; refusals become 404, 422, 409."""

from fastapi.testclient import TestClient

from debussy.session import Start, Tell
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_create_list_detail_state_archive(world):
    c = client(world)
    world.add_board("self", "todo", "cadrage")
    r = c.post("/cards", json={"title": "Le tableau", "brief": "Une page.", "board": "self"})
    assert r.status_code == 201 and r.json()["id"] == 1 and r.json()["state"] == "todo"
    listing = c.get("/cards").json()
    assert listing["total"] == 1 and listing["cards"][0]["title"] == "Le tableau"
    assert c.post("/cards/1/state", json={"to": "cadrage"}).json()["state"] == "cadrage"
    d = c.get("/cards/1").json()
    assert (
        d["card"]["brief"] == "Une page."
        and [e["kind"] for e in d["journal"]] == ["created", "type", "state", "state"]
        and d["sessions"] == []
    )
    assert c.post("/cards/1/state", json={"to": "ailleurs"}).status_code == 422  # not a state of its board
    archived = c.post("/cards/1/archive", json={"reason": "en double"}).json()
    assert archived["id"] == 1 and archived["archived_at"]
    assert c.get("/cards").json()["cards"] == [] and c.get("/cards", params={"all": True}).json()["total"] == 1
    d = c.get("/cards/1").json()
    assert d["card"]["archived_at"] == archived["archived_at"] and d["journal"][-1] | {"at": ""} == {
        "id": 5,
        "at": "",
        "actor": "director",
        "kind": "archived",
        "text": "en double",
    }
    assert c.post("/cards/1/state", json={"to": "todo"}).status_code == 409  # an archived card no longer moves
    assert c.post("/cards/1/archive").status_code == 200  # no reason needed, and once is enough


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
    assert c.post("/cards/7/archive").status_code == 404


def test_a_cards_type_changes_on_its_board_and_is_refused_what_the_board_does_not_allow(world):
    c = TestClient(create_app(world.debussy, sweep_every=0))
    world.define(
        "flux",
        '[board]\nname = "Flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\noutcome = "success"\n'
        '[[types]]\nid = "carte"\nstates = ["todo", "done"]\n[[types]]\nid = "vite"\nstates = ["done"]\n',
    )
    made = c.post("/cards", json={"title": "T", "board": "flux"}).json()
    assert (made["type"], made["state"]) == ("carte", "todo")
    detail = c.get(f"/cards/{made['id']}").json()
    assert detail["outcome"] == "" and [(t["type"], bool(t["refused"])) for t in detail["retypes"]] == [("vite", True)]
    refused = c.post(f"/cards/{made['id']}/type", json={"to": "vite"})
    assert refused.status_code == 409 and refused.json()["code"] == "PATH"
    c.post(f"/cards/{made['id']}/state", json={"to": "done"})
    assert c.post(f"/cards/{made['id']}/type", json={"to": "vite"}).json()["type"] == "vite"
    assert c.get(f"/cards/{made['id']}").json()["outcome"] == "success"
    assert c.post("/cards", json={"title": "U", "board": "flux", "type": "nope"}).status_code == 422


def test_every_boards_types_with_their_cards_counted(world):
    c = TestClient(create_app(world.debussy, sweep_every=0))
    world.add_board("self", "todo", "done")
    made = c.post("/cards", json={"title": "T", "board": "self"}).json()
    c.post(f"/cards/{made['id']}/state", json={"to": "done"})
    c.post("/cards", json={"title": "Sans board"})
    t = c.get("/cards/types").json()
    assert t["unboarded"] == 1 and [(b["board"], [(x["type"]["id"], x["success"]) for x in b["types"]]) for b in t["boards"]] == [
        ("self", [("carte", 1)])
    ]
    assert c.get("/cards", params={"board": "self", "type": "carte"}).json()["total"] == 1
    assert c.get("/cards", params={"board": "self", "type": "autre"}).json()["total"] == 0
