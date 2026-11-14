"""The Lane brick over HTTP: each route calls `Lanes` as the Director and serves its view; refusals become 404, 422, 409."""

from debussy.card import NewCard


def test_a_lane_is_opened_and_read_as_the_director(client, world):
    world.add_lane_board("flux")
    r = client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "La 1.8.0", "brief": "Le scope."})
    assert r.status_code == 201
    assert (r.json()["id"], r.json()["state"], r.json()["branch"], r.json()["destination"]) == ("1.8.0", "scope", "release/1.8.0", "")
    d = client.get("/lanes/1.8.0").json()
    assert d["lane"]["brief"] == "Le scope." and d["type"]["label"] == "Release"
    assert [(x["kind"], x["actor"], x["actor_name"]) for x in d["journal"]] == [("opened", "director", "director")]
    r = client.post("/lanes", json={"id": "tableau", "board": "flux", "title": "Le tableau", "type": "feature", "destination": "1.8.0"})
    assert (r.json()["type"], r.json()["destination"], r.json()["branch"]) == ("feature", "1.8.0", "lane/tableau")
    listing = client.get("/lanes", params={"board": "flux"}).json()
    assert [x["id"] for x in listing["lanes"]] == ["tableau", "1.8.0"] and listing["destinations"] == ["1.8.0"]
    assert [t["id"] for t in listing["types"]] == ["release", "feature"]
    every = client.get("/lanes").json()
    assert [x["id"] for x in every["lanes"]] == ["tableau", "1.8.0"] and every["types"] == every["destinations"] == []


def test_refusals_have_their_status_and_their_code(client, world):
    world.add_lane_board("flux")
    world.add_board("sans", "todo")
    assert client.get("/lanes/7.7.7").status_code == 404
    refused = client.post("/lanes", json={"id": "1..8", "board": "flux", "title": "T"})
    assert refused.status_code == 422 and refused.json()["code"] == "ID" and "branche" in refused.json()["detail"]
    assert client.post("/lanes", json={"id": "x", "board": "flux"}).status_code == 422  # no title: a malformed request
    assert client.post("/lanes", json={"id": "x", "board": "inconnu", "title": "T"}).status_code == 404
    no_type = client.post("/lanes", json={"id": "x", "board": "sans", "title": "T"})
    assert no_type.status_code == 409 and no_type.json()["code"] == "NO_TYPE"
    client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "T"})
    assert client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "T"}).status_code == 409


def test_a_lane_moves_where_its_board_admits_and_its_view_says_where_it_can_go(client, world):
    world.add_lane_board("flux")
    client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "La 1.8.0"})
    moves = client.get("/lanes/1.8.0").json()["moves"]
    assert [(m["state"], m["label"], bool(m["refused"])) for m in moves] == [("building", "building", False), ("ready", "Prête", True)]
    r = client.post("/lanes/1.8.0/state", json={"to": "building"})
    assert r.status_code == 200 and r.json()["state"] == "building"
    d = client.get("/lanes/1.8.0").json()
    assert [m["state"] for m in d["moves"]] == ["scope", "ready"] and not d["moves"][1]["refused"]
    assert [(x["kind"], x["text"], x["actor"]) for x in d["journal"]][-1] == ("state", "building", "director")


def test_a_move_the_board_refuses_is_a_409_with_its_reason_and_a_word_that_is_no_state_a_422(client, world):
    world.add_lane_board("flux")
    client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "La 1.8.0"})
    refused = client.post("/lanes/1.8.0/state", json={"to": "ready"})
    assert refused.status_code == 409 and refused.json()["code"] == "FROM" and "building" in refused.json()["detail"]
    assert refused.json()["detail"].endswith(
        client.get("/lanes/1.8.0").json()["moves"][1]["refused"]
    )  # what was offered is what is refused
    assert client.post("/lanes/1.8.0/state", json={"to": "no-such-state"}).status_code == 422
    assert client.post("/lanes/1.8.0/state", json={}).status_code == 422  # malformed
    assert client.post("/lanes/7.7.7/state", json={"to": "building"}).status_code == 404
    assert client.get("/lanes/1.8.0").json()["lane"]["state"] == "scope"


def test_an_archived_lane_leaves_the_default_list_keeps_its_page_and_no_longer_moves(client, world):
    world.add_lane_board("flux")
    for id in ("1.8.0", "1.9.0"):
        client.post("/lanes", json={"id": id, "board": "flux", "title": f"La {id}"})
    r = client.post("/lanes/1.8.0/archive", json={"reason": "abandonnée"})
    assert r.status_code == 200 and r.json()["archived_at"]
    assert [x["id"] for x in client.get("/lanes", params={"board": "flux"}).json()["lanes"]] == ["1.9.0"]
    every = client.get("/lanes", params={"board": "flux", "all": "true"}).json()
    assert [(x["id"], bool(x["archived_at"])) for x in every["lanes"]] == [("1.9.0", False), ("1.8.0", True)]
    assert every["destinations"] == ["1.9.0"]  # an archived lane is no destination
    d = client.get("/lanes/1.8.0").json()
    assert d["moves"] == [] and (d["journal"][-1]["kind"], d["journal"][-1]["text"]) == ("archived", "abandonnée")
    moved = client.post("/lanes/1.8.0/state", json={"to": "building"})
    assert moved.status_code == 409 and moved.json()["code"] == "ARCHIVED"
    assert client.post("/lanes/1.9.0/archive").status_code == 200  # a reason is optional
    assert client.post("/lanes/7.7.7/archive").status_code == 404
    again = client.post("/lanes", json={"id": "tableau", "board": "flux", "title": "T", "destination": "1.8.0"})
    assert again.status_code == 409 and again.json()["code"] == "DESTINATION"


def test_cards_join_move_and_leave_a_lane_and_the_lane_serves_them_in_its_boards_columns(client, world):
    world.add_lane_board("flux")
    for id in ("1.8.0", "1.9.0"):
        client.post("/lanes", json={"id": id, "board": "flux", "title": id})
    a, b = (world.cards.create(NewCard(title=t, board="flux")).id for t in ("A", "B"))
    r = client.post("/lanes/1.8.0/join", json={"cards": [a, b]})
    assert r.status_code == 200 and r.json()["cards"] == [a, b] and [t["card"] for t in r.json()["told"]] == [a, b]
    assert client.get("/lanes/1.8.0").json()["cards"] == [a, b]
    on = client.get("/lanes/1.8.0/cards").json()
    assert on["board"] == "flux" and on["total"] == 2
    assert sorted(p["card"]["title"] for col in on["columns"] for s in col["states"] for p in s["cards"]) == ["A", "B"]
    refused = client.post("/lanes/1.9.0/join", json={"cards": [a]})
    assert refused.status_code == 409 and refused.json()["code"] == "IN_LANE"
    assert client.post("/lanes/1.9.0/join", json={"cards": [a], "move": True}).json()["cards"] == [a]
    assert client.get("/lanes/1.8.0").json()["cards"] == [b]
    assert client.post("/lanes/1.8.0/leave", json={"cards": [b]}).json()["cards"] == []
    assert client.post("/lanes/1.8.0/leave", json={"cards": [b]}).status_code == 404  # it is not there any more
    assert client.post("/lanes/1.8.0/join", json={"cards": []}).status_code == 422
    assert client.post("/lanes/1.8.0/join", json={}).status_code == 422
    assert client.get("/lanes/7.7.7/cards").status_code == 404


def test_a_lane_is_told_and_says_where_it_is_and_its_page_shows_its_orchestrator(client, world):
    from conftest import LANE_BOARD

    board = LANE_BOARD.format(name="flux").replace('id = "release"\n', 'id = "release"\norchestrator = "chef"\n', 1)
    world.define("flux", board + '[agents.chef]\nfunction = "lane-master"\ninstructions = "Tu fais avancer ta lane."\n')
    client.post("/lanes", json={"id": "1.8.0", "board": "flux", "title": "La 1.8.0"})
    assert client.get("/lanes/1.8.0").json()["orchestrator"] is None
    told = client.post("/lanes/1.8.0/tell", json={"text": "Prépare le scope"})
    assert told.status_code == 200 and told.json()["name"] == "lane-1.8.0"
    sent = client.post("/lanes/1.8.0/tell", json={"files": [{"name": "n.txt", "data": "bm90ZXM="}]})
    assert sent.status_code == 200  # a file alone is a message
    page = client.get("/lanes/1.8.0").json()
    assert page["orchestrator"]["name"] == "lane-1.8.0" and [s["name"] for s in page["sessions"]] == ["lane-1.8.0"]
    said = client.post("/lanes/1.8.0/progress", json={"text": "Le scope est posé"})
    assert said.status_code == 200 and said.json()["kind"] == "progress"
    assert client.get("/lanes/1.8.0").json()["activity"]["progress"] == "Le scope est posé"
    assert client.post("/lanes/1.8.0/tell", json={"text": " "}).status_code == 422
    assert client.post("/lanes/7.7.7/tell", json={"text": "x"}).status_code == 404
    client.post("/lanes", json={"id": "t", "board": "flux", "title": "T", "type": "feature"})
    assert client.post("/lanes/t/tell", json={"text": "x"}).status_code == 404  # its type declares no orchestrator
    client.post("/lanes/1.8.0/archive")
    assert client.post("/lanes/1.8.0/progress", json={"text": "x"}).status_code == 409
