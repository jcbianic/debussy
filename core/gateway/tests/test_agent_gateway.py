"""The Agent brick over HTTP: the agents listed and narrowed, one read with its sessions; an unknown one is 404. The owners are made up
(`ticket:7`): Agent names no brick above it."""

from dataclasses import replace

from debussy.agent import Agents, AgentTell, Birth, Role


def test_the_agents_listed_narrowed_and_one_read_with_its_sessions(world, client):
    world.agents.tell(AgentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    world.agents.birth("keeper", Birth(role="keeper", owner="ticket:8"))
    assert [a["name"] for a in client.get("/agents").json()["agents"]] == ["keeper", "lead-7"]
    listed = client.get("/agents", params={"owner": "ticket:7"}).json()
    assert listed["total"] == 1 and listed["agents"][0]["key"] == "agent:1" and listed["agents"][0]["owner_name"] == "ticket:7"
    assert client.get("/agents", params={"role": "keeper", "all": True}).json()["total"] == 1
    d = client.get("/agents/lead-7").json()
    assert d["agent"]["current"]["name"] == "lead-7" and d["agent"]["current"]["owner"] == "agent:1" and len(d["sessions"]) == 1
    assert client.get("/agents/agent:2").json()["agent"]["current"] is None


def test_errors_map_to_http(world, client):
    assert client.get("/agents/personne").status_code == 404
    assert client.get("/agents", params={"owner": "engine:x"}).status_code == 422
    assert client.get("/agents", params={"limit": 500}).status_code == 422


def test_the_declared_roles_are_listed_with_their_agents_and_a_file_that_does_not_read_with_why(world, gateway):
    agents = Agents(world.ledger, world.sessions, roles=world.folder.parent / "roles", core=(Role("lead", model="haiku"),))
    (world.folder.parent / "roles").mkdir(exist_ok=True)
    (world.folder.parent / "roles" / "scribe.toml").write_text("modele = 1\n")
    c = gateway(replace(world.debussy, agents=agents))
    lead, scribe = c.get("/roles").json()["roles"]
    assert (lead["id"], lead["declared_by"], lead["model"], lead["error"]) == ("lead", ["core"], "haiku", "")
    assert scribe["id"] == "scribe" and "clé inconnue" in scribe["error"]
