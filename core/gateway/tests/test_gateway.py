from fastapi.testclient import TestClient

from debussy.kernel.caller import Caller
from debussy.session import Start, Tell
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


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
    stopped = c.post("/sessions/alpha/stop", json={"reason": "fin"}).json()
    assert stopped["closed"] is True and stopped["killed"]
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
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 422  # still open
    c.post("/sessions/alpha/stop", json={"reason": "fin"})
    assert c.post("/sessions", json={"name": "alpha", "text": "y"}).status_code == 201


def test_health(world):
    assert client(world).get("/health").json() == {"ok": True}


def test_the_listing_carries_id_owner_thread_and_closed_ones_on_demand(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x", "thread": "fil-1"})
    c.post("/sessions", json={"name": "beta", "text": "x"})
    c.post("/sessions/beta/stop", json={"reason": "fin"})
    s = c.get("/sessions").json()["sessions"]
    assert [x["name"] for x in s] == ["alpha"]
    assert s[0]["owner"] == "director" and s[0]["thread"] == "fil-1" and s[0]["id"].startswith("id-")
    every = c.get("/sessions", params={"all": "true"}).json()["sessions"]
    assert {x["name"]: x["closed"] for x in every} == {"alpha": False, "beta": True}
    assert [x["name"] for x in c.get("/sessions", params={"thread": "fil-1"}).json()["sessions"]] == ["alpha"]
    assert c.get("/sessions", params={"status": "sleeping"}).status_code == 422


def test_detail_has_messages_runs_and_steps(world):
    c = client(world)
    run = c.post("/sessions", json={"name": "alpha", "text": "salut"}).json()["run"]
    world.agent.say(run, "je lis")
    d = c.get("/sessions/alpha", params={"steps": 5}).json()
    assert d["messages"][0]["body"] == "salut" and d["messages"][0]["sender"] == "director"
    assert d["runs"][0]["n"] == 1 and d["steps"] == [{"kind": "say", "text": "je lis"}]
    assert c.get("/sessions/alpha", params={"steps": 0}).json()["steps"] == []


def test_a_message_to_a_busy_session_is_queued(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    assert c.post("/sessions/alpha/messages", json={"text": "y"}).json()["outcome"] == "queued"
    assert c.get("/sessions/alpha").json()["session"]["pending"] == 1


def test_a_message_to_a_closed_session_is_a_conflict(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    c.post("/sessions/alpha/stop", json={"reason": "fin"})
    assert c.post("/sessions/alpha/messages", json={"text": "y"}).status_code == 409
    assert c.post("/sessions/ghost/stop").status_code == 404


def test_the_session_is_addressable_by_uuid(world):
    c = client(world)
    sid = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["session"]
    assert c.get(f"/sessions/{sid}").json()["session"]["name"] == "alpha"


def test_a_held_message_is_reported_with_its_reason(world):
    small = type(world)(cap=1)
    c = TestClient(create_app(small.debussy, sweep_every=0))
    c.post("/sessions", json={"name": "a", "text": "x"})
    t = c.post("/sessions", json={"name": "b", "text": "y"}).json()
    assert t["outcome"] == "held" and "1 sessions en cours" in t["why"]
    assert c.get("/sessions").json()["capacity"] == {"running": 1, "cap": 1, "waiting": 1, "paused": False}


def test_the_background_pass_settles_runs(world):
    import time

    with TestClient(create_app(world.debussy, sweep_every=0.05)) as c:
        run = c.post("/sessions", json={"name": "alpha", "text": "x"}).json()["run"]
        world.agent.finish(run, result="fait")
        for _ in range(60):
            if c.get("/sessions/alpha").json()["session"]["status"] == "done":
                break
            time.sleep(0.05)
        assert c.get("/sessions/alpha").json()["runs"][0]["result"] == "fait"


def test_stop_without_a_reason_kills_the_run_and_keeps_the_session(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x"})
    stopped = c.post("/sessions/alpha/stop").json()
    assert stopped["closed"] is False and stopped["killed"]
    d = c.get("/sessions/alpha").json()
    assert d["session"]["status"] == "stopped" and not d["session"]["closed"]
    assert c.post("/sessions/alpha/messages", json={"text": "reprends"}).json()["outcome"] == "resumed"


def test_a_session_can_be_created_without_a_name_and_with_an_effort(world):
    c = client(world)
    r = c.post("/sessions", json={"text": "salut", "cwd": "/w", "model": "opus", "effort": "high"})
    assert r.status_code == 201 and r.json()["name"].startswith("session-")
    assert c.get(f"/sessions/{r.json()['name']}").json()["session"]["effort"] == "high"
    assert c.post("/sessions", json={"text": "x", "effort": "enormous"}).status_code == 422


def test_the_tree_of_a_session_is_its_family_from_the_root(world):
    c = client(world)
    mother = c.post("/sessions", json={"name": "card", "text": "orchestre", "cwd": "/w"}).json()
    kid = world.sessions.tell(
        Tell(name="impl", text="le brief exact", start=Start(cwd="/w", title="Tranche A", role="implementer")),
        Caller("session", session=mother["session"]),
    )
    t = c.get("/sessions/impl/tree").json()
    assert (t["root"], t["focus"], t["partial"]) == (mother["session"], kid.session, False)
    assert [(s["name"], s["depth"], s["title"], s["role"]) for s in t["sessions"]] == [
        ("card", 0, "", ""),
        ("impl", 1, "Tranche A", "implementer"),
    ]
    brief = t["messages"][-1]
    assert (brief["body"], brief["sender_name"], brief["sender_run"], brief["session"], brief["run"]) == (
        "le brief exact",
        "card",
        1,
        kid.session,
        1,
    )


def test_the_tree_of_a_session_that_does_not_exist_is_a_404(world):
    assert client(world).get("/sessions/ghost/tree").status_code == 404


def test_annotate_changes_the_title_and_maps_its_errors(world):
    c = client(world)
    c.post("/sessions", json={"name": "alpha", "text": "x", "cwd": "/w"})
    r = c.post("/sessions/alpha/annotate", json={"title": "Un titre"})
    assert r.status_code == 200 and r.json()["title"] == "Un titre" and r.json()["name"] == "alpha"
    assert c.get("/sessions/alpha").json()["session"]["title"] == "Un titre"
    assert c.post("/sessions/alpha/annotate", json={"title": ""}).json()["title"] == ""
    assert c.post("/sessions/alpha/annotate", json={"title": "a\nb"}).status_code == 422
    assert c.post("/sessions/ghost/annotate", json={"title": "x"}).status_code == 404
