"""The Agent brick over HTTP: the assignments listed and narrowed, one read with its sessions; an unknown one is 404. The owners are made up
(`ticket:7`): Agent names no brick above it."""

import subprocess
from dataclasses import replace

from conftest import write_agent
from debussy import git
from debussy.agent import AgentEdit, Assignments, AssignmentTell, Birth, Delegation
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.library import FILE, Upstream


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


def test_a_conversation_is_closed_by_its_outcome_or_refused(world, client):
    told = world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    assert client.post("/assignments/assignment:1/close", json={"outcome": "done"}).status_code == 409  # its run goes on
    world.agent.finish(told.run, result="Fini.")
    world.sessions.sweep()
    assert client.post("/assignments/assignment:1/close", json={"outcome": "maybe"}).status_code == 422
    done = client.post("/assignments/assignment:1/close", json={"outcome": "done"})
    assert done.status_code == 200 and done.json()["archived"] and done.json()["outcome"] == "done"
    assert client.post("/assignments/personne/close", json={"outcome": "done"}).status_code == 404


def test_errors_map_to_http(world, client):
    assert client.get("/assignments/personne").status_code == 404
    assert client.get("/assignments", params={"owner": "engine:x"}).status_code == 422
    assert client.get("/assignments", params={"limit": 500}).status_code == 422


def test_the_declared_roles_are_listed_with_their_agents_and_a_file_that_does_not_read_with_why(world, gateway):
    assignments = Assignments(world.ledger, world.sessions, ids=world.registry, agents=world.folder.parent / "agents")
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('model = "haiku"\n')
    (world.folder.parent / "agents" / "scribe.toml").write_text("modele = 1\n")
    (world.folder.parent / "agents" / "satie.toml").write_text('department = "Tech"\n')
    c = gateway(replace(world.debussy, assignments=assignments))
    lead, satie, scribe = c.get("/agents").json()["agents"]
    assert (lead["id"], lead["declared_by"], lead["model"], lead["error"]) == ("lead", ["instance"], "haiku", "")
    assert scribe["id"] == "scribe" and "clé inconnue" in scribe["error"]
    assert satie["department"] == "Tech" and "reports_to" not in satie and "reports" not in lead


def test_one_agent_read_with_its_assignments_and_its_versions_and_its_face_served(world, client):
    repository = world.folder.parent
    (repository / "agents").mkdir(exist_ok=True)
    write_agent(repository / "agents", "lead", persona='name = "Ravel"\nface = "imagery/ravel.svg"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    d = client.get("/agents/lead").json()
    mine = client.get("/agents/lead/assignments", params={"among": "own"}).json()
    assert "assignments" not in d and (d["agent"]["name"], d["versions"][0]["assignments"], d["counts"]["missions"]) == ("Ravel", 1, 1)
    assert (mine["total"], mine["assignments"][0]["key"], mine["assignments"][0]["version"]) == (1, "assignment:1", 1)
    assert client.get("/agents/lead/face").status_code == 404  # named, not there
    (repository / "imagery").mkdir()
    (repository / "imagery" / "ravel.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    face = client.get("/agents/lead/face")
    assert face.status_code == 200 and face.headers["content-type"].startswith("image/svg+xml")
    assert "sandbox" in face.headers["content-security-policy"]  # shown, never run


def test_an_agent_unknown_malformed_or_whose_face_leaves_the_repository_is_refused(world, client):
    assert client.get("/agents/personne").status_code == 404
    assert client.get("/agents/Pas%20un%20id").status_code == 422
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    write_agent(world.folder.parent / "agents", "lead", "", persona='name = "Lead"\nface = "debussy.toml"\n')
    assert client.get("/agents/lead/face").status_code == 422


SELF = '[board]\nname = "Auto"\nself = true\n[[types]]\nid = "work"\nhandler = "card-handler"\n[[states]]\nid = "framing"\n'


def test_the_director_makes_an_agent_learn_a_card_of_the_own_board_is_born(world, client):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('instructions = "Tu mènes."\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    assert client.post("/agents/lead/learn", json={"among": "all"}).status_code == 409  # no board `self`
    world.define("own", SELF)
    r = client.post("/agents/lead/learn", json={"among": "all"})
    assert r.status_code == 201
    assert (r.json()["board"], r.json()["learns"], r.json()["learns_name"], r.json()["title"]) == (
        "own",
        "lead",
        "lead",
        "Apprendre : lead",
    )
    assert client.post("/agents/lead/learn", json={"among": "all"}).status_code == 409  # one is open
    assert client.post("/agents/lead/learn", json={"among": "version", "last": 0}).status_code == 422
    assert client.post("/agents/ghost/learn", json={}).status_code == 404


def test_an_agents_page_counts_its_missions_and_its_comparison_route_is_gone(world, client):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "satie.toml").write_text("")
    world.assignments.tell(AssignmentTell(name="satie-1", text="x", birth=Birth(role="satie", owner="ticket:1")))
    assert client.get("/agents/satie").json()["counts"] == {"missions": 1, "versions": 1, "given": 0, "received": 0}
    assert client.get("/agents/satie/comparisons").status_code == 404


def test_the_persona_of_a_session_is_read_from_its_owner_which_names_its_assignment(world, client):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    write_agent(world.folder.parent / "agents", "lead", persona='name = "Ravel"\nface = "imagery/ravel.svg"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    owner = client.get("/sessions/lead-7").json()["session"]["owner"]
    assert owner == "assignment:1"
    assert client.get(f"/assignments/{owner}/persona").json() == {
        "id": "lead",
        "name": "Ravel",
        "has_face": True,
        "title": "",
        "description": "",
    }
    assert client.get("/assignments/director/persona").json() is None  # no agent owns it: 200, nobody to show
    assert client.get("/assignments/ticket:7/persona").json() is None
    assert client.get("/assignments/assignment:99/persona").status_code == 404


def test_the_director_talks_with_an_agent_in_conversations_shown_on_its_page(world, client):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "air.toml").write_text('instructions = "Tu crées des agents."\n')
    r = client.post("/agents/air/conversations", json={"text": "Crée un agent"})
    assert (r.status_code, r.json()["name"]) == (201, "talk-air")
    assert client.post("/agents/air/conversations", json={"text": "bis", "new": True}).json()["name"] == "talk-air.2"
    assert client.post("/agents/air/conversations", json={"text": "re", "conversation": "talk-air"}).json()["name"] == "talk-air"
    assert (
        client.post("/agents/air/conversations", json={"files": [{"name": "n.txt", "data": "bm90ZXM="}]}).status_code == 201
    )  # a file alone
    assert [c["name"] for c in client.get("/agents/air").json()["conversations"]] == ["talk-air.2", "talk-air"]
    assert client.post("/agents/air/conversations", json={"text": "x", "conversation": "zz"}).status_code == 404
    assert client.post("/agents/ghost/conversations", json={"text": "x"}).status_code == 404
    assert client.post("/agents/air/conversations", json={"text": " "}).status_code == 422
    world.paused = True
    assert client.post("/agents/air/conversations", json={"text": "x"}).status_code == 409


def test_what_a_session_of_an_agent_costs_is_read_in_a_window_and_its_errors_map_to_http(world, client):
    world.at = "2026-11-10T10:00:00Z"
    told = world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    world.agent.finish(told.run, cost=2.0)
    gave = world.assignments.tell(AssignmentTell(name="review", text="x", birth=Birth(role="reviewer", owner="assignment:1")))
    world.agent.finish(gave.run, cost=1.0)
    world.sessions.sweep()
    world.at = "2026-11-12T10:00:00Z"
    got = client.get("/agents/lead/costs").json()
    assert (got["own_usd"], got["delegated_usd"]) == (2.0, 1.0)
    assert got["delegations"] == [
        {
            "agent": "reviewer",
            "agent_name": "reviewer",
            "count": 1,
            "cost_usd": 1.0,
            "mean_usd": 1.0,
            "share": 0.3333,
            "title": "",
            "description": "",
        }
    ]
    assert got["runs"] == {"resolved": 0, "mean": 0.0, "median": 0.0, "histogram": [], "unresolved": 0, "under_way": 1}
    assert (got["since"], got["until"], got["version"]) == ("2026-10-14", "2026-11-12", None)
    assert got["sessions"]["usual"] == {"low": None, "high": None, "n": 1, "need": 8}
    assert (got["sessions"]["count"], got["sessions"]["mean_usd"]) == (1, 2.0) and len(got["series"]) == 30
    assert client.get("/agents/lead/costs", params={"since": "2026-11-11"}).json()["sessions"]["count"] == 0
    assert client.get("/agents/lead/costs", params={"since": "", "version": 1}).json()["sessions"]["count"] == 1
    assert client.get("/agents/personne/costs").status_code == 404
    assert client.get("/agents/lead/costs", params={"version": 9}).status_code == 404
    assert client.get("/agents/lead/costs", params={"since": "2026-11-12", "until": "2026-11-01"}).status_code == 422


def test_the_libraries_the_catalogue_and_an_agents_skills_over_http(world, client, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "tdd").mkdir(parents=True)
    (root / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", "one"], check=True)
    world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{root}", here))
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('instructions = "x"\n')
    assert client.post("/skills/sources", json={"source": str(tmp_path)}).status_code == 422  # a folder is no library
    assert client.post("/skills/sources", json={"source": "nope"}).status_code == 422
    plugged = client.post("/skills/sources", json={"source": "acme/skills"})
    assert (
        plugged.status_code == 201
        and (plugged.json()["available"], plugged.json()["pulled"], plugged.json()["adopted"]) == (1, 0, 0)
        and len(plugged.json()["commit"]) == 7
    )
    assert client.post("/skills/sources", json={"source": "acme/skills"}).status_code == 409
    assert [s["source"] for s in client.get("/skills/sources").json()] == ["acme/skills"]
    assert client.post("/skills/sources/update", json={"source": ""}).json()[0]["available"] == 1
    assert client.get("/skills/tdd").json()["text"].endswith("Body\n") and client.get("/skills/ghost").status_code == 404
    assert client.get("/skills").json()[0]["state"] == "library"
    assert client.post("/skills/pull", json={"skills": ["ghost"]}).status_code == 404
    assert client.post("/skills/pull", json={"skills": ["tdd"]}).json() == ["tdd"]
    assert client.patch("/agents/lead", json={"install": ["ghost"]}).status_code == 404
    installed = client.patch("/agents/lead", json={"install": ["tdd"]}).json()
    assert (installed["skills"], installed["uncallable"]) == (["tdd"], {})
    (funnel,) = client.get("/skills/sources").json()
    assert (funnel["available"], funnel["pulled"], funnel["adopted"], funnel["used"]) == (1, 1, 1, None)
    (read,) = client.get("/skills/sources/usage").json()
    assert (read["available"], read["pulled"], read["adopted"], read["used"]) == (1, 1, 1, 0)  # no session called it
    (got,) = client.get("/skills", params={"agent": "lead"}).json()
    assert {k: got[k] for k in ("name", "state", "installed", "agents", "update")} == {
        "name": "tdd",
        "state": "pulled",
        "installed": True,
        "agents": ["lead"],
        "update": "",
    }
    told = world.assignments.tell(AssignmentTell(name="lead-1", text="x", birth=Birth(role="lead", owner="ticket:1")))
    world.agent.call(told.run, "Skill", "debussy:tdd", skill="debussy:tdd")
    assert client.get("/agents/lead/skills/usage").json()[0] | {"last_used": ""} == {
        "name": "tdd",
        "installed": True,
        "in_catalogue": True,
        "calls": 1,
        "last_used": "",
        "never_used": False,
        "uncallable": "",
    }
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd"]\nallowed_tools = ["Read"]\n')
    assert client.get("/agents/lead/skills/usage").json()[0]["uncallable"] == "no_tool"
    (world.folder.parent / "agents" / "lead.toml").write_text('skills = ["tdd"]\n')
    assert client.post("/skills/drop", json={"skills": ["tdd"]}).status_code == 409  # installed
    assert client.post("/skills/sources/remove", json={"source": "acme/skills"}).status_code == 409
    assert client.post("/skills/upgrade", json={"skills": []}).json() == []
    owned = client.post("/skills/tdd/own")
    assert owned.json()["skill"]["state"] == "own" and owned.json()["skill"]["origin"].startswith("acme/skills@")
    assert client.post("/skills/ghost/unlock").status_code == 404
    unlocked = client.post("/skills/tdd/unlock")  # already the instance's own: the lock line is removed, nothing else asked
    assert unlocked.status_code == 200 and unlocked.json()["skill"]["state"] == "own"
    edited = client.put("/skills/tdd", json={"text": "---\nname: tdd\ndescription: Ours\n---\nOurs\n"})
    assert edited.json()["skill"]["description"] == "Ours" and edited.json()["text"].endswith("Ours\n")
    assert client.put("/skills/tdd", json={"text": "---\nname: other\n---\n"}).status_code == 422
    written = client.post("/skills/write", json={"name": "review", "description": "Check a diff"})
    assert written.status_code == 201 and written.json()["skill"]["state"] == "own"
    assert client.post("/skills/write", json={"name": "review"}).status_code == 409
    assert client.patch("/agents/lead", json={"uninstall": ["tdd"]}).json()["skills"] == []
    assert client.patch("/agents/lead", json={"uninstall": ["tdd"]}).status_code == 404
    assert client.post("/skills/drop", json={"skills": ["review", "tdd"]}).json() == ["review", "tdd"]
    assert client.post("/skills/sources/remove", json={"source": "acme/skills"}).status_code == 204
    assert client.get("/skills/sources").json() == []


def test_an_agents_documents_are_listed_read_edited_by_the_director_and_asked_about(world, client):
    repository = world.folder.parent
    (repository / "agents").mkdir(exist_ok=True)
    (repository / "agents" / "architect.toml").write_text('owns = ["instance:notes/"]\n')
    (repository / "notes").mkdir()
    (repository / "notes" / "a.md").write_text("Un arbitrage\n")
    listing = client.get("/agents/architect/documents").json()
    assert [d["path"] for d in listing["documents"]] == ["instance:notes/a.md"] and listing["owns"][0]["present"] is True
    assert client.get("/agents/architect").json()["agent"]["owns"] == [{"path": "instance:notes", "mode": "shared"}]
    one = client.get("/agents/architect/documents/read", params={"path": "instance:notes/a.md"}).json()
    assert one["text"] == "Un arbitrage\n" and one["edits"] == []
    edited = client.put("/agents/architect/documents", json={"path": "instance:notes/a.md", "text": "Revu\n"}).json()
    assert edited["text"] == "Revu\n" and edited["edits"][0]["by"] == "director"
    assert (repository / "notes" / "a.md").read_text() == "Revu\n"
    r = client.post("/agents/architect/conversations", json={"text": "Pourquoi ?", "document": "instance:notes/a.md"})
    assert r.status_code == 201
    body = world.sessions.get(r.json()["name"]).messages[0].body
    assert "Question sur le document `instance:notes/a.md`" in body and "Revu" in body and "Pourquoi ?" in body
    general = client.post("/agents/architect/conversations", json={"text": "Où en est-on ?", "new": True})
    assert "Question sur le document" not in world.sessions.get(general.json()["name"]).messages[0].body
    assert client.get("/agents/architect/documents/read", params={"path": "repo:docs/x.md"}).status_code == 404
    assert client.get("/agents/architect/documents/read", params={"path": "instance:notes/a.txt"}).status_code == 422
    assert client.post("/agents/architect/conversations", json={"text": "?", "document": "instance:other/x.md"}).status_code == 404


def test_the_director_discusses_an_agent_with_the_instances_steward_in_threads_shown_on_its_page(world, instance_of):
    client = instance_of()
    for folder in (world.folder.parent / "agents", world.folder.parent.parent / "demo" / "agents"):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "air.toml").write_text('instructions = "Tu crées des agents."\n')
    r = client.post("/agents/air/discuss", json={"text": "Que penses-tu d'elle ?"})
    assert (r.status_code, r.json()["name"]) == (201, "agent-air")
    told = world.sessions.get("agent-air").messages[0].body
    assert "Tu ne modifies rien" in told and "conservatorium" not in told  # read-only: an evolution is a card
    assert client.post("/agents/air/discuss", json={"text": "bis", "new": True}).json()["name"] == "agent-air.2"
    assert client.post("/agents/air/discuss", json={"text": "re", "conversation": "agent-air"}).json()["name"] == "agent-air"
    page = client.get("/agents/air").json()
    assert [c["name"] for c in page["discussions"]] == ["agent-air.2", "agent-air"] and page["discussion"]["name"] == "agent-air.2"
    assert page["conversations"] == [] and 'instructions = "Tu crées' in page["file"]
    assert client.post("/agents/air/discuss", json={"text": "x", "conversation": "zz"}).status_code == 404
    assert client.post("/agents/ghost/discuss", json={"text": "x"}).status_code == 404
    assert client.post("/agents/air/discuss", json={"text": " "}).status_code == 422
    world.paused = True
    assert client.post("/agents/air/discuss", json={"text": "x"}).status_code == 409


def test_without_an_instance_there_is_no_steward_to_discuss_with(client):
    assert client.post("/agents/air/discuss", json={"text": "x"}).status_code == 404


def test_the_director_has_a_draft_reworded_and_reads_the_proposal(world, client):
    r = client.post("/agents/rewordings", json={"draft": "un brouillon", "surface": "brief-form", "about": "ticket:7"})
    assert r.status_code == 201 and r.json()["outcome"] == "started"
    told = r.json()
    assert client.get(f"/agents/rewordings/{told['session']}").json() == {"state": "working", "text": "", "why": ""}
    world.agent.finish(told["run"], result="Un brouillon clair.")
    world.sessions.sweep()
    assert client.get(f"/agents/rewordings/{told['session']}").json() == {"state": "done", "text": "Un brouillon clair.", "why": ""}
    assert world.assignments.get(told["name"]).assignment.owner == "reword:brief-form"


def test_a_rewording_that_cannot_be_asked_or_read_maps_to_http(world, client):
    assert client.post("/agents/rewordings", json={"draft": "x", "surface": "Pas un mot"}).status_code == 422
    assert client.post("/agents/rewordings", json={"draft": "  ", "surface": "reply"}).status_code == 422
    assert client.get("/agents/rewordings/personne").status_code == 404
    world.paused = True
    assert client.post("/agents/rewordings", json={"draft": "x", "surface": "reply"}).status_code == 409


def test_the_agents_listing_serves_the_places_the_instance_first_each_agent_with_its_posts_or_as_a_recruit(world, client):
    """The contract the Agents page reads (card 114): `places`, one per place, the instance then the boards; in each, an agent holds posts
    (by their function's name) or is `recruit`."""
    team = '[board]\nname = "Deux"\nrecruits = ["cage"]\n[[states]]\nid = "todo"\n[[states]]\nid = "done"\nfrom = ["todo"]\n'
    world.define("b", team)
    body = client.get("/agents").json()
    [place] = [p for p in body["places"] if p["scope"] == "board:b"]
    assert place["scope_name"] == "Deux"
    assert set(place) == {"scope", "scope_name", "agents"}
    steward, cage = place["agents"]
    assert set(steward) == {"agent", "posts", "recruit"} and steward["recruit"] is False
    assert set(steward["posts"][0]) == {"post", "function_name", "requests"} and steward["posts"][0]["post"] == "Board Steward"
    assert (cage["agent"], cage["posts"], cage["recruit"]) == ("cage", [], True)
    assert "posts" not in body  # no box of posts: the places say what each agent holds


def test_an_avatar_changed_in_its_library_is_shown_beside_the_instances_then_replaced_or_kept_over_http(world, demo, tmp_path):
    client = demo
    old, new = b"\x89PNG\r\n\x1a\nold", b"\x89PNG\r\n\x1a\nnew"
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "avatars" / "bach.png").write_bytes(old)
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]

    def commit() -> None:
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", "x"], check=True)

    commit()
    fetch = lambda url, here: git.clone(f"file://{root}", here)  # noqa: E731
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    client.post("/skills/sources", json={"source": "acme/templates"})
    world.library.avatars.pull(["bach.png"], DIRECTOR)
    assert client.get("/avatars/bach.png").content == old and client.get("/avatars/bach.png").headers["content-type"] == "image/png"
    assert client.get("/avatars/ghost.png").status_code == 404 and client.get("/avatars/bach.png/replace").status_code == 405
    assert client.post("/avatars/bach.png/keep").status_code == 409  # nothing changed upstream
    (root / "avatars" / "bach.png").write_bytes(new)
    commit()
    client.post("/skills/sources/update", json={"source": ""})
    [wait] = [a for a in client.get("/instance/upkeep").json()["attention"] if a["kind"] == "template_changed"]
    assert (wait["count"], wait["names"], wait["act"]) == (1, ["bach.png"], "library")
    assert client.get("/avatars/bach.png/upstream").content == new and client.get("/avatars/bach.png").content == old
    assert client.post("/avatars/bach.png/keep").status_code == 204
    assert client.get("/avatars/bach.png").content == old and "template_changed" not in str(
        client.get("/instance/upkeep").json()["attention"]
    )
    (root / "avatars" / "bach.png").write_bytes(old + b"2")
    commit()
    client.post("/skills/sources/update", json={"source": ""})
    assert client.post("/avatars/bach.png/replace").status_code == 204
    assert client.get("/avatars/bach.png").content == old + b"2"


def test_the_avatars_a_source_offers_are_listed_seen_and_pulled_over_http(world, demo, tmp_path):
    client = demo
    png = b"\x89PNG\r\n\x1a\nbach"
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "avatars" / "bach.png").write_bytes(png)
    (root / "avatars" / "logo.svg").write_text("<svg/>")
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"], check=True)
    fetch = lambda url, here: git.clone(f"file://{root}", here)  # noqa: E731
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    assert client.get("/avatars").json() == []
    client.post("/skills/sources", json={"source": "acme/templates"})
    assert [(a["name"], a["state"]) for a in client.get("/avatars").json()] == [("bach.png", "offered"), ("logo.svg", "offered")]
    assert client.get("/avatars/bach.png/upstream").content == png  # seen before it is pulled
    assert client.get("/avatars/nope.png/upstream").status_code == 404
    assert client.post("/avatars/pull", json={"avatars": ["nope.png"]}).status_code == 404
    assert client.post("/avatars/pull", json={"avatars": ["logo.svg"]}).status_code == 422
    assert not (world.folder.parent / "avatars").exists()
    assert client.post("/avatars/pull", json={"avatars": ["bach.png"]}).json() == ["bach.png"]
    assert client.get("/avatars/bach.png").content == png
    assert [(a["name"], a["state"]) for a in client.get("/avatars").json()] == [("bach.png", "pulled"), ("logo.svg", "offered")]
    assert client.post("/avatars/pull", json={"avatars": ["bach.png"]}).status_code == 409


def test_the_personas_a_source_offers_are_pulled_with_their_avatar_then_replaced_or_kept_over_http(world, demo, tmp_path):
    client = demo
    png, farrenc = b"\x89PNG\r\n\x1a\nf", 'name = "Farrenc"\nface = "avatars/farrenc.png"\npersonality = "Rigoureuse."\n'
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "avatars").mkdir(parents=True)
    (root / "personas").mkdir()
    (root / "avatars" / "farrenc.png").write_bytes(png)
    (root / "personas" / "farrenc.toml").write_text(farrenc)

    def commit() -> None:
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"], check=True)

    commit()
    fetch = lambda url, here: git.clone(f"file://{root}", here)  # noqa: E731
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    world.library.personas = type(world.library.personas)(
        Upstream(world.folder.parent / FILE, tmp_path / "rt" / "library", fetch=fetch), names=world.assignments.agent_names
    )
    client.post("/skills/sources", json={"source": "acme/templates"})
    [one] = client.get("/personas/offered").json()
    assert (one["word"], one["state"], one["personality"]) == ("farrenc", "offered", "Rigoureuse.")
    assert client.get("/personas/farrenc/upstream").text == farrenc and client.get("/personas/ghost/upstream").status_code == 404
    assert client.post("/personas/pull", json={"words": ["ghost"]}).status_code == 404
    assert client.post("/personas/pull", json={"words": ["farrenc"], "version": "0000000"}).status_code == 409  # MOVED
    assert client.post("/personas/pull", json={"words": ["farrenc"]}).json() == ["farrenc"]
    assert client.get("/avatars/farrenc.png").content == png and not (world.folder.parent / "cast.toml").exists()
    assert client.post("/personas/pull", json={"words": ["farrenc"]}).status_code == 409  # EXISTS
    [mine] = client.get("/personas").json()
    assert (mine["state"], mine["source"], mine["update"]) == ("pulled", "acme/templates", "")
    assert client.post("/personas/farrenc/keep").status_code == 409  # nothing changed upstream
    (root / "personas" / "farrenc.toml").write_text(farrenc.replace("Farrenc", "Farrenc II"))
    commit()
    client.post("/skills/sources/update", json={"source": ""})
    [wait] = [a for a in client.get("/instance/upkeep").json()["attention"] if a["kind"] == "template_changed"]
    assert (wait["count"], wait["names"]) == (1, ["farrenc"])
    assert client.get("/personas/farrenc/upstream").text.startswith('name = "Farrenc II"')
    assert client.post("/personas/farrenc/replace").status_code == 204
    assert client.get("/personas").json()[0]["name"] == "Farrenc II" and not (world.folder.parent / "cast.toml").exists()


def test_a_collection_of_avatars_is_listed_and_pulled_whole_over_http(world, demo, tmp_path):
    client = demo
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    for path in ("musiciens/bach.png", "musiciens/liszt.png", "peintres/bach.png", "robots/r2.png", "logo.png"):
        (root / "avatars" / path).parent.mkdir(parents=True, exist_ok=True)
        (root / "avatars" / path).write_bytes(b"\x89PNG\r\n\x1a\n" + path.encode())
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"], check=True)
    fetch = lambda url, here: git.clone(f"file://{root}", here)  # noqa: E731
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    client.post("/skills/sources", json={"source": "acme/templates"})
    assert {(a["name"], a["collection"]) for a in client.get("/avatars").json()} >= {("r2.png", "robots"), ("logo.png", "")}
    assert client.post("/avatars/pull", json={"collection": "nope"}).status_code == 404
    assert client.post("/avatars/pull", json={"collection": "robots"}).json() == ["r2.png"]
    assert client.post("/avatars/pull", json={"collection": "musiciens"}).status_code == 409  # bach.png: two collections
    assert not (world.folder.parent / "avatars" / "liszt.png").exists()


def test_the_agents_a_source_offers_are_listed_shown_whole_then_pulled_exactly_as_shown_over_http(world, demo, tmp_path):
    client = demo
    from debussy.agent import remember_commands
    from debussy.agent.templates import Templates
    from debussy.ids import Ids

    text = 'instructions = "Tu es Ravel. `debussy agent show --id 3`"\nmodel = "opus"\nskills = ["tdd"]\n'
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "agents").mkdir(parents=True)
    (root / "agents" / "ravel.toml").write_text(text)
    (root / "agents" / "bad.toml").write_text(text.replace("agent show", "agent shw"))
    (root / "personas").mkdir()
    (root / "personas" / "chopin.toml").write_text('name = "Chopin"\nface = "avatars/ravel.png"\n')
    (root / "cast.toml").write_text('ravel = "chopin"\n')  # the source says who plays its template
    (root / "avatars").mkdir()
    (root / "avatars" / "ravel.png").write_bytes(b"\x89PNG\r\n\x1a\nravel")
    (root / "skills" / "tdd").mkdir(parents=True)
    (root / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\n---\nBody\n")

    def commit() -> None:
        subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "x"], check=True)

    commit()
    fetch = lambda url, here: git.clone(f"file://{root}", here)  # noqa: E731
    agents = world.folder.parent / "agents"
    agents.mkdir(exist_ok=True)
    world.fonds(tmp_path / "rt", fetch)
    world.assignments._templates = Templates(
        agents,
        Ids(world.ledger),
        runtime=tmp_path / "rt",
        fetch=fetch,
        upstream=world.library,
        skills=world.library.skills,
        faces=lambda: {"ravel.png"},
    )
    remember_commands(tmp_path / "rt", {"agent": [], "agent show": ["--id"]})
    client.post("/skills/sources", json={"source": "acme/templates"})
    offered = [t for t in client.get("/templates").json() if t["source"]]
    assert [(t["id"], t["state"], t["update"]) for t in offered] == [("bad", "to_pull", ""), ("ravel", "to_pull", "")]
    shown = client.get("/templates/ravel/preview", params={"source": "acme/templates"}).json()
    assert shown["text"] == text and shown["model"] == "opus" and shown["face_offer"] == "ravel.png" and shown["commands"][0]["wrong"] == ""
    assert client.get("/templates/nope/preview", params={"source": "acme/templates"}).status_code == 404
    assert client.get("/templates/ravel/preview", params={"source": "acme/none"}).status_code == 404
    assert not list(agents.glob("*.toml"))  # a preview writes nothing
    bad = client.get("/templates/bad/preview", params={"source": "acme/templates"}).json()
    assert "no command" in bad["commands"][0]["wrong"]
    assert client.post("/templates/bad/pull", json={"source": "acme/templates", "version": bad["version"]}).status_code == 422
    (root / "agents" / "ravel.toml").write_text(text + "# moved\n")
    commit()
    client.post("/skills/sources/update", json={"source": ""})
    assert client.post("/templates/ravel/pull", json={"source": "acme/templates", "version": shown["version"]}).status_code == 409
    assert not list(agents.glob("*.toml"))  # MOVED: nothing written
    again = client.get("/templates/ravel/preview", params={"source": "acme/templates"}).json()
    [need] = again["skills_needed"]
    assert (need["name"], need["state"], need["version"]) == ("tdd", "to_pin", again["version"])
    pins = {"tdd": need["version"]}
    (root / "skills" / "tdd" / "SKILL.md").write_text("---\nname: tdd\n---\nmoved\n")
    commit()
    client.post("/skills/sources/update", json={"source": ""})
    stale = client.post("/templates/ravel/pull", json={"source": "acme/templates", "version": "", "pins": pins})
    assert stale.status_code == 409 and not list(agents.glob("*.toml"))  # a skill's copy moved: nothing written
    again = client.get("/templates/ravel/preview", params={"source": "acme/templates"}).json()
    pins = {"tdd": again["skills_needed"][0]["version"]}
    pulled = client.post("/templates/ravel/pull", json={"source": "acme/templates", "version": again["version"], "pins": pins})
    assert pulled.status_code == 200 and pulled.json()["state"] == "pulled"
    assert [s["name"] for s in client.get("/skills").json() if s["state"] == "pulled"] == ["tdd"]
    assert (agents / f"{pulled.json()['agent']}.toml").read_text() == again["text"]
    assert client.post("/templates/ravel/pull", json={"source": "acme/templates", "version": again["version"]}).status_code == 409


def test_the_title_of_an_agent_is_written_by_patch_and_a_bad_one_or_an_unknown_agent_is_refused(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "lead", persona='name = "Léa"\n')
    ok = client.patch("/agents/lead", json={"title": "Cheffe", "description": "Elle mène."})
    assert ok.status_code == 200 and (ok.json()["agent"]["title"], ok.json()["agent"]["description"]) == ("Cheffe", "Elle mène.")
    assert client.patch("/agents/ghost", json={"title": "x", "description": ""}).status_code == 404
    assert client.patch("/agents/lead", json={"title": "", "description": "d" * 281}).status_code == 422


def test_the_model_and_the_effort_of_an_agent_are_written_by_patch_and_read_in_its_page(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text('model = "sonnet"\n')
    ok = client.patch("/agents/lead", json={"model": "opus"})
    assert ok.status_code == 200 and ok.json()["agent"]["model"] == "opus" and ok.json()["dropped"] == []
    assert (folder / "lead.toml").read_text() == 'model = "opus"\n'
    page = client.get("/agents/lead").json()["settings"]
    assert (page["model"], page["model_from"], page["effort_from"]) == ("opus", "agent", "harness")
    assert client.patch("/agents/ghost", json={"model": "opus"}).status_code == 404
    assert client.patch("/agents/lead", json={"effort": "enormous"}).status_code == 422
    assert (folder / "lead.toml").read_text() == 'model = "opus"\n'


def test_an_agents_delegations_are_counted_by_its_page_and_paged_by_its_route_newest_first_and_bounded(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    boss = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    for n in range(5):
        world.assignments.tell(Delegation(to="satie", name=f"d-{n}", text="x"), Caller("session", boss.session))
    page = client.get("/agents/ravel").json()
    assert "given" not in page and "received" not in page and page["counts"]["given"] == 5
    first = client.get("/agents/ravel/assignments", params={"among": "given", "limit": 2}).json()
    rest = client.get("/agents/ravel/assignments", params={"among": "given", "limit": 2, "offset": 4}).json()
    assert (first["total"], [a["name"] for a in first["assignments"]], first["assignments"][0]["version"]) == (5, ["d-4", "d-3"], 0)
    assert (rest["total"], [a["name"] for a in rest["assignments"]]) == (5, ["d-0"])
    assert client.get("/agents/satie").json()["counts"]["received"] == 5
    own = client.get("/agents/satie/assignments", params={"among": "received"}).json()
    assert (own["total"], own["assignments"][0]["version"]) == (5, 1)
    assert len(client.get("/agents/ravel/assignments").json()["assignments"]) == 1  # `own` by default: its one assignment
    assert client.get("/agents/ravel/assignments", params={"limit": 201}).status_code == 422
    assert client.get("/agents/ravel/assignments", params={"among": "all"}).status_code == 422
    assert client.get("/agents/ghost/assignments").status_code == 404


def test_what_a_page_of_an_agent_sends_does_not_grow_with_its_delegations(world, client):
    """The rule of card 152: a read the console repeats stays under its bound, whatever the history."""
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    boss = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7")))
    for n in range(60):
        world.assignments.tell(Delegation(to="satie", name=f"d-{n}", text="x"), Caller("session", boss.session))
    assert len(client.get("/agents/ravel/assignments", params={"among": "given"}).json()["assignments"]) == 50
    assert client.get("/agents/ravel/assignments", params={"among": "given"}).json()["total"] == 60
    assert "assignments" not in client.get("/agents/ravel").json()


def test_what_the_page_of_an_agent_sends_stays_under_a_bound_as_its_missions_grow(world, client):
    """The rule of card 152: GET /agents/{id} is light whatever the history, its missions being paged apart."""
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "ravel.toml").write_text("")
    sizes = []
    born = 0
    for total in (5, 100):
        for n in range(born, total):
            world.assignments.tell(AssignmentTell(name=f"ravel-{n}", text="x" * 200, birth=Birth(role="ravel", owner=f"ticket:{n}")))
        born = total
        page = client.get("/agents/ravel")
        sizes.append(len(page.content))
        assert page.json()["counts"]["missions"] == total and "assignments" not in page.json()
    assert sizes[1] < 8_000 and sizes[1] - sizes[0] < 200  # 95 missions more: no mission is carried, only their count moved
    assert client.get("/agents/ravel/assignments").json()["total"] == 100
    assert len(client.get("/agents/ravel/assignments").json()["assignments"]) == 50


def test_the_face_and_the_persona_served_are_those_of_the_persona_of_the_day(world, client):
    repository = world.folder.parent
    (repository / "agents").mkdir(exist_ok=True)
    (repository / "agents" / "lead.toml").write_text('title = "Cheffe"\n')
    (repository / "personas").mkdir()
    (repository / "personas" / "farrenc.toml").write_text('name = "Farrenc"\nface = "imagery/f.svg"\n')
    (repository / "imagery").mkdir()
    (repository / "imagery" / "f.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    (repository / "cast.toml").write_text('lead = "farrenc"\n')
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    agent = client.get("/agents/lead").json()["agent"]
    assert (agent["persona"], agent["name"], agent["shown"], agent["face"], agent["title"]) == (
        "farrenc",
        "Farrenc",
        "Farrenc",
        "imagery/f.svg",
        "Cheffe",
    )
    assert client.get("/agents/lead/face").status_code == 200
    assert client.get("/assignments/assignment:1/persona").json() == {
        "id": "lead",
        "name": "Farrenc",
        "has_face": True,
        "title": "Cheffe",
        "description": "",
    }
    (repository / "cast.toml").write_text("")  # dissociated: no persona, no face
    assert client.get("/agents/lead/face").status_code == 404
    assert client.get("/assignments/assignment:1/persona").json()["has_face"] is False


def test_the_personas_are_written_cast_renamed_and_dropped_by_their_routes(world, client):
    from debussy.agent import NewAgent

    a = world.assignments.create(NewAgent(name="Alpha"), DIRECTOR).id
    b = world.assignments.create(NewAgent(name="Beta"), DIRECTOR).id
    world.assignments.edit(b, AgentEdit(persona=""), DIRECTOR)
    made = client.post("/personas", json={"name": "Farrenc", "personality": "Rigoureuse."})
    assert made.status_code == 201 and made.json()["word"] == "farrenc"
    assert client.post("/personas", json={"name": ""}).status_code == 422
    assert client.put("/personas/farrenc", json={"name": "Farrenc II"}).json()["name"] == "Farrenc II"
    assert client.put("/personas/ghost", json={"name": "X"}).status_code == 404
    assert {p["word"] for p in client.get("/personas").json()} >= {"alpha", "farrenc"}
    cast = client.patch(f"/agents/{b}", json={"persona": "farrenc"})
    assert cast.status_code == 200 and cast.json()["agent"]["persona"] == "farrenc"
    assert client.patch(f"/agents/{a}", json={"persona": "farrenc"}).status_code == 409  # held by Beta
    assert client.patch("/agents/ghost", json={"persona": ""}).status_code == 404
    assert client.patch(f"/agents/{b}", json={"persona": "ghost"}).status_code == 404
    assert client.post("/personas/farrenc/rename", json={"to": "alpha"}).status_code == 409
    renamed = client.post("/personas/farrenc/rename", json={"to": "ravel"})
    assert renamed.status_code == 200 and renamed.json()["agent"] == b
    assert client.delete("/personas/ravel").status_code == 409
    assert client.patch(f"/agents/{b}", json={"persona": ""}).json()["agent"]["persona"] == ""
    assert client.delete("/personas/ravel").status_code == 204


def _delegating(world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("ravel", "satie"):
        (folder / f"{id}.toml").write_text("")
    told = world.assignments.tell(AssignmentTell(name="ravel-7", text="go", birth=Birth(role="ravel", owner="ticket:7", cwd="/w")))
    for n in (1, 2):
        world.assignments.tell(Delegation(to="satie", name=f"d-{n}", text="Fais."), Caller("session", told.session))


def test_an_agents_delegations_by_partner_are_read_in_one_call_and_an_unknown_agent_is_404(world, client):
    _delegating(world)
    body = client.get("/agents/ravel/delegations").json()
    assert (body["given"], body["received"]) == (2, 0)
    assert [(p["agent"], p["agent_name"], p["given"], p["received"]) for p in body["partners"]] == [("satie", "satie", 2, 0)]
    assert client.get("/agents/ghost/delegations").status_code == 404


def test_the_partner_narrows_an_agents_assignments_and_own_with_a_partner_is_422(world, client):
    _delegating(world)
    params = {"among": "given", "partner": "satie"}
    assert client.get("/agents/ravel/assignments", params=params).json()["total"] == 2
    assert client.get("/agents/ravel/assignments", params={"among": "given", "partner": "faure"}).json()["total"] == 0
    assert client.get("/agents/ravel/assignments", params={"among": "own", "partner": "satie"}).status_code == 422


def test_instructions_are_read_and_written_by_the_fingerprint_and_a_stale_one_is_a_409_that_writes_nothing(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text("instructions = '''\nTu mènes.\n'''\nmodel = \"opus\"\n")
    got = client.get("/agents/lead/instructions")
    assert got.status_code == 200 and got.json()["text"] == "Tu mènes.\n"
    ok = client.patch("/agents/lead", json={"instructions": "Tu tranches.", "fingerprint": got.json()["fingerprint"]})
    assert ok.status_code == 200 and ok.json()["instructions"]["text"] == "Tu tranches."
    kept = (folder / "lead.toml").read_bytes()
    stale = client.patch("/agents/lead", json={"instructions": "Autre.", "fingerprint": got.json()["fingerprint"]})
    assert stale.status_code == 409 and "CHANGED" in stale.text and (folder / "lead.toml").read_bytes() == kept
    assert client.get("/agents/ghost/instructions").status_code == 404


def test_a_patch_writes_the_instructions_and_the_get_says_where_the_commit_stands(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    (folder / "lead.toml").write_text("instructions = 'Tu mènes.'\n")
    got = client.get("/agents/lead/instructions").json()
    assert got["commit"] == {"state": "written", "hash": "", "why": ""}  # no draft records it here: not a repository
    put = client.patch("/agents/lead", json={"instructions": "Tu tranches.", "fingerprint": got["fingerprint"]})
    assert put.status_code == 200 and put.json()["instructions"]["commit"]["state"] == "written"
    assert client.get("/agents/lead/instructions").json()["text"] == "Tu tranches."


def test_installing_a_skill_answers_those_the_agent_cannot_call(world, client, tmp_path):
    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "tdd").mkdir(parents=True)
    (root / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    ident = ["-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), *ident, "commit", "-q", "-m", "one"], check=True)
    world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{root}", here))
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('allowed_tools = ["Read"]\ndisallowed_tools = ["Skill"]\n')
    client.post("/skills/sources", json={"source": "acme/skills"})
    installed = client.patch("/agents/lead", json={"install": ["tdd"]}).json()
    assert (installed["skills"], installed["uncallable"]) == (["tdd"], {"tdd": "no_tool"})


def test_one_agent_read_says_its_harness(world, client):
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('harness = "vibe"\n')
    (world.folder.parent / "agents" / "plain.toml").write_text('model = "opus"\n')
    assert client.get("/agents/lead").json()["agent"]["harness"] == "vibe"
    assert client.get("/agents/plain").json()["agent"]["harness"] == "claude"


def test_patch_switches_the_harness_and_says_409_harness_while_vibe_cannot_launch(world, client):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    text = 'model = "opus"\neffort = "high"\n'
    (folder / "lead.toml").write_text(text)
    world.agent.unready("vibe", "Mistral Vibe n'est pas connecté : sa clé manque.")
    page = {h["harness"]: h for h in client.get("/agents/lead").json()["harnesses"]}
    assert page["vibe"]["why"].startswith("Mistral Vibe") and [k["key"] for k in page["vibe"]["drops"]] == ["model", "effort"]
    refused = client.patch("/agents/lead", json={"harness": "vibe"})
    assert (refused.status_code, refused.json()["code"]) == (409, "HARNESS")
    assert (folder / "lead.toml").read_text() == text
    world.agent.unready("vibe", "")
    ok = client.patch("/agents/lead", json={"harness": "vibe"})
    assert ok.status_code == 200 and [k["key"] for k in ok.json()["dropped"]] == ["model", "effort"]
    assert (folder / "lead.toml").read_text() == 'harness = "vibe"\n'


def test_an_assignment_says_whose_turn_it_is_and_what_its_session_heard_said_and_when_it_was_archived(world, client):
    world.assignments.tell(AssignmentTell(name="lead-7", text="x", birth=Birth(role="lead", owner="ticket:7")))
    got = client.get("/assignments", params={"owner": "ticket:7"}).json()["assignments"][0]
    assert got["hand"]["who"] == "agent" and got["hand"]["since"]
    assert (got["current"]["heard"], got["current"]["said"], got["current"]["archived_at"]) == ("director", "", None)


def test_the_connectors_are_served_as_a_catalogue_and_a_page_without_any_value_of_a_variable(world, client):
    secret = "s3cr3t-307-VALUE"
    root = world.folder.parent
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\nargs = ["-y", "srv"]\nenv = ["GITHUB_TOKEN", "NOTES_KEY"]\n')
    (root / ".env.local").write_text(f"GITHUB_TOKEN={secret}\n")
    catalogue = client.get("/connectors")
    page = client.get("/connectors/github")
    assert catalogue.status_code == 200 and page.status_code == 200
    entry = catalogue.json()["entries"][0]
    assert (entry["server"], entry["defined"], catalogue.json()["to_fix"]) == ("github", True, 1)
    assert [(v["name"], v["present"]) for v in entry["variables"]] == [("GITHUB_TOKEN", True), ("NOTES_KEY", False)]
    assert (page.json()["command"], page.json()["args"]) == ("npx", ["-y", "srv"])
    assert secret not in catalogue.text and secret not in page.text
    assert client.get("/connectors/ghost").status_code == 404
    assert client.get("/connectors/a b").status_code == 422


def test_an_attach_over_http_writes_the_same_file_as_the_domain_and_strict_is_a_409(world, client):
    root = world.folder.parent
    (root / "agents").mkdir(exist_ok=True)
    (root / "mcp.toml").write_text('[github]\ncommand = "npx"\n')
    path = root / "agents" / "lead.toml"
    path.write_text('instructions = "Tu mènes."\n')
    raw = path.read_bytes()
    plan = client.get("/agents/lead/strict", params={"keep": ["github"]})
    assert plan.status_code == 200 and [(k["server"], k["kept"]) for k in plan.json()["keeps"]] == [("github", True)]
    assert client.patch("/agents/lead", json={"connect": ["github"]}).status_code == 409
    assert path.read_bytes() == raw
    assert client.patch("/agents/lead", json={"connect": ["github"], "strict": True}).status_code == 200
    over_http = path.read_bytes()
    path.write_bytes(raw)
    world.assignments.edit("lead", AgentEdit(connect=["github"], strict=True), DIRECTOR)
    assert path.read_bytes() == over_http


def test_installing_a_plugin_on_a_vibe_agent_is_a_409(world, client, tmp_path):
    root = tmp_path / "remote"
    (root / "plugin" / ".claude-plugin").mkdir(parents=True)
    (root / "plugin" / ".claude-plugin" / "plugin.json").write_text('{"name": "impeccable"}')
    (root / "tdd").mkdir()
    (root / "tdd" / "SKILL.md").write_text("---\nname: tdd\ndescription: Test first\n---\nBody\n")
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "one"], check=True)
    lib = world.fonds(tmp_path / "rt", lambda url, here: git.clone(f"file://{root}", here))
    (world.folder.parent / "agents").mkdir(exist_ok=True)
    (world.folder.parent / "agents" / "lead.toml").write_text('harness = "vibe"\ninstructions = "x"\n')
    lib.add("acme/skills", DIRECTOR)
    lib.pin_plugin("acme/skills", "plugin", DIRECTOR)
    refused = client.patch("/agents/lead", json={"install": ["impeccable"]})
    assert refused.status_code == 409 and "plugin" in refused.json()["detail"]
