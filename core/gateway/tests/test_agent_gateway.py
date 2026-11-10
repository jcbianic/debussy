"""The Agent brick over HTTP: the agents listed and narrowed, one read with its sessions; an unknown one is 404. The owners are made up
(`ticket:7`): Agent names no brick above it."""

from debussy.agent import AgentTell, Birth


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
