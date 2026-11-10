"""The Agent brick over HTTP: the assignments listed and narrowed, one read with its sessions; an unknown one is 404. The owners are made up
(`ticket:7`): Agent names no brick above it."""

from dataclasses import replace

from fastapi.testclient import TestClient

from debussy.agent import Assignments, AssignmentTell, Birth, Role
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_the_agents_listed_narrowed_and_one_read_with_its_sessions(world):
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    world.assignments.birth("keeper", Birth(role="keeper", owner="ticket:8"))
    c = client(world)
    assert [a["name"] for a in c.get("/assignments").json()["assignments"]] == ["keeper", "lead-7"]
    listed = c.get("/assignments", params={"owner": "ticket:7"}).json()
    assert (
        listed["total"] == 1 and listed["assignments"][0]["key"] == "assignment:1" and listed["assignments"][0]["owner_name"] == "ticket:7"
    )
    assert c.get("/assignments", params={"role": "keeper", "all": True}).json()["total"] == 1
    d = c.get("/assignments/lead-7").json()
    assert (
        d["assignment"]["current"]["name"] == "lead-7" and d["assignment"]["current"]["owner"] == "assignment:1" and len(d["sessions"]) == 1
    )
    assert c.get("/assignments/assignment:2").json()["assignment"]["current"] is None


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/assignments/personne").status_code == 404
    assert c.get("/assignments", params={"owner": "engine:x"}).status_code == 422
    assert c.get("/assignments", params={"limit": 500}).status_code == 422


def test_the_declared_roles_are_listed_with_their_agents_and_a_file_that_does_not_read_with_why(world):
    assignments = Assignments(world.ledger, world.sessions, roles=world.folder.parent / "roles", core=(Role("lead", model="haiku"),))
    (world.folder.parent / "roles").mkdir(exist_ok=True)
    (world.folder.parent / "roles" / "scribe.toml").write_text("modele = 1\n")
    c = TestClient(create_app(replace(world.debussy, assignments=assignments), sweep_every=0))
    lead, scribe = c.get("/roles").json()["roles"]
    assert (lead["id"], lead["declared_by"], lead["model"], lead["error"]) == ("lead", ["core"], "haiku", "")
    assert scribe["id"] == "scribe" and "clé inconnue" in scribe["error"]
