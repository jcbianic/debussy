"""The Agent brick over HTTP: the assignments listed and narrowed, one read with its sessions; an unknown one is 404. The owners are made up
(`ticket:7`): Agent names no brick above it."""

from dataclasses import replace

from debussy.agent import Agent, Assignments, AssignmentTell, Birth


def test_the_agents_listed_narrowed_and_one_read_with_its_sessions(world, client):
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:8"))
    assert [a["name"] for a in client.get("/assignments").json()["assignments"]] == ["keeper", "lead-7"]
    listed = client.get("/assignments", params={"owner": "ticket:7"}).json()
    assert (
        listed["total"] == 1 and listed["assignments"][0]["key"] == "assignment:1" and listed["assignments"][0]["owner_name"] == "ticket:7"
    )
    assert client.get("/assignments", params={"role": "keeper", "all": True}).json()["total"] == 1
    d = client.get("/assignments/lead-7").json()
    assert (
        d["assignment"]["current"]["name"] == "lead-7" and d["assignment"]["current"]["owner"] == "assignment:1" and len(d["sessions"]) == 1
    )
    assert client.get("/assignments/assignment:2").json()["assignment"]["current"] is None


def test_errors_map_to_http(world, client):
    assert client.get("/assignments/personne").status_code == 404
    assert client.get("/assignments", params={"owner": "engine:x"}).status_code == 422
    assert client.get("/assignments", params={"limit": 500}).status_code == 422


def test_the_declared_roles_are_listed_with_their_agents_and_a_file_that_does_not_read_with_why(world, gateway):
    assignments = Assignments(world.ledger, world.sessions, agents=world.folder.parent / "agents", core=(Agent("lead", model="haiku"),))
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "scribe.toml").write_text("modele = 1\n")
    c = gateway(replace(world.debussy, assignments=assignments))
    lead, scribe = c.get("/agents").json()["agents"]
    assert (lead["id"], lead["declared_by"], lead["model"], lead["error"]) == ("lead", ["core"], "haiku", "")
    assert scribe["id"] == "scribe" and "clé inconnue" in scribe["error"]
