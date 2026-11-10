"""The Lane brick over HTTP: each route calls `Lanes` as the Director and serves its view; refusals become 404, 422, 409."""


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
