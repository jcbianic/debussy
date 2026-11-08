from fastapi.testclient import TestClient

from debussy.api.gateway.app import create_app


def client(world):
    return TestClient(create_app(world.sessions, sweep_every=0))


def test_create_list_detail_message_stop(world):
    c = client(world)
    r = c.post("/sessions", json={"name": "alpha", "text": "salut", "cwd": "/w"})
    assert r.status_code == 201 and r.json()["outcome"] == "started"
    run = r.json()["run"]
    listing = c.get("/sessions").json()
    assert listing["sessions"][0]["name"] == "alpha" and listing["capacity"]["running"] == 1
    world.agent.say(run, "en cours")
    world.agent.finish(run, result="fait", cost=0.1)
    world.sessions.sweep()
    d = c.get("/sessions/alpha").json()
    assert d["session"]["status"] == "done" and d["runs"][0]["result"] == "fait"
    r = c.post("/sessions/alpha/messages", json={"text": "encore"})
    assert r.json()["outcome"] == "resumed"
    assert c.post("/sessions/alpha/stop", json={"reason": "fin"}).status_code == 200
    assert c.get("/sessions").json()["sessions"] == []


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/sessions/ghost").status_code == 404
    assert c.post("/sessions/ghost/messages", json={"text": "x"}).status_code == 404
    assert c.post("/sessions", json={"name": "Bad Name", "text": "x"}).status_code == 422
    world.paused = True
    assert c.post("/sessions", json={"name": "a", "text": "x"}).status_code == 409
    assert c.post("/sessions", json={"name": "a", "text": ""}).status_code == 422


def test_creating_reuses_the_name_of_a_closed_session(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 422   # still open
    c.post("/sessions/alpha/stop")
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 201
