"""The Board brick over HTTP: each route calls `Boards` as the Director and serves its view; refusals become 404, 422, 409. A card moves
on its board through `/cards`."""

import pytest

from conftest import write_agent
from debussy.card import Change, NewCard
from debussy.ids import is_issued

FLOW = (
    '[board]\nname = "Flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\nfrom = ["doing"]\n'
    '[[types]]\nid = "card"\n'
)


def test_a_board_asked_for_starts_its_board_steward_and_is_listed_as_pending(client, world):
    r = client.post("/boards", json={"name": "Livraison", "brief": "Trois états."})
    id = r.json()["board"]
    assert r.status_code == 201 and (r.json()["outcome"], r.json()["name"]) == ("started", f"steward-{id}")
    assert is_issued(id) and world.sessions.get(f"steward-{id}").messages[0].sender == "director"
    assert [p["id"] for p in client.get("/boards").json()["pending"]] == [id]
    with_file = client.post("/boards", json={"name": "Site", "files": [{"name": "n.txt", "data": "bm90ZXM="}]})
    [view] = world.sessions.get(f"steward-{with_file.json()['board']}").messages[-1].files
    assert world.sessions.attachment(f"steward-{with_file.json()['board']}", view.name).read_bytes() == b"notes"


def test_list_detail_file_and_edit_are_the_bricks_reads_and_its_edit(client, world):
    world.define("livraison", FLOW)
    listing = client.get("/boards").json()
    boards = {b["id"]: b for b in listing["boards"]}  # by id: the boards of post have emitted ids, which sort anywhere
    assert (
        listing["total"] == 3
        and boards["livraison"]["model"] == ""
        and sorted(b["model"] for b in boards.values()) == ["", "poste", "poste"]
    )
    assert [b["post"] for b in boards.values()].count(True) == 2 and boards["livraison"]["post"] is False
    d = client.get("/boards/livraison").json()
    assert "file" not in d and d["definition"] == FLOW
    assert client.get("/boards/livraison/file").json()["status"] == "same"
    edited = client.put("/boards/livraison/definition", json={"text": FLOW.replace("Flux", "Autre")})
    assert edited.status_code == 200 and edited.json()["name"] == "Autre"
    assert client.get("/boards", params={"q": "autr", "limit": 1, "offset": 0}).json()["total"] == 1
    assert client.get("/boards", params={"limit": 200}).status_code == 200
    assert client.get("/boards", params={"limit": 201}).status_code == 422


def test_the_recruits_of_a_board_are_a_read_of_their_own_with_the_agents_names(client, world):
    world.define("livraison", FLOW)
    r = client.get("/boards/livraison/recruits")
    assert r.status_code == 200 and r.json() == [
        {
            "agent": "board-steward",
            "agent_name": r.json()[0]["agent_name"],
            "posts": [{"post": "", "function": "board-steward"}],
            "department": "",
            "title": "",
            "description": "",
            "cards": 0,
            "reliefs": 0,
            "working": False,
            "awaits": False,
            "has_face": False,
        }
    ]
    assert "recruits" not in client.get("/boards/livraison").json()  # polled: the agents' files are read here, not there
    assert client.get("/boards/absent/recruits").status_code == 404


def test_a_board_s_name_description_icon_and_colour_are_patched_alone(client, world):
    world.define("livraison", FLOW)
    r = client.patch("/boards/livraison", json={"description": "Ce qui part.", "icon": "rocket", "color": "blue"})
    assert r.status_code == 200 and (r.json()["name"], r.json()["description"], r.json()["icon"]) == ("Flux", "Ce qui part.", "rocket")
    assert [s["id"] for s in r.json()["states"]] == ["todo", "doing", "done"]


def test_a_draft_is_checked_into_its_workflow_without_a_board_and_a_mistake_is_a_422(client):
    ok = client.post("/boards/check", json={"text": FLOW})
    flow = ok.json()["workflow"]
    assert ok.status_code == 200 and [s["id"] for s in flow["states"]] == ["todo", "doing", "done"]
    assert [(e["source"], e["target"]) for e in flow["edges"]] == [("todo", "doing"), ("doing", "done")]
    places = ok.json()["places"]  # where the text writes each setting: the drawing and the page find their lines there
    assert places["board"] == 1 and [places[f"states[{i}]"] for i in range(3)] == [s["line"] for s in flow["states"]]


def test_a_card_moved_by_its_handler_is_read_on_its_board_and_the_director_has_no_route_to_move_it(client, world):
    world.define("flux", FLOW)
    card = client.post("/cards", json={"title": "T", "board": "flux"}).json()
    assert client.post(f"/cards/{card['id']}/state", json={"to": "doing"}).status_code == 404
    world.cards.set(str(card["id"]), Change.to_state("doing"))
    on = client.get("/cards/board/flux").json()
    assert [[s["state"] for s in col["states"]] for col in on["columns"]] == [["todo"], ["doing"], ["done"]]
    assert [x["id"] for x in client.get("/cards", params={"board": "flux"}).json()["cards"]] == [card["id"]]
    assert client.get("/cards/board/flux", params={"query": "T"}).json()["total"] == 1
    assert client.get("/cards/board/flux", params={"query": "absent"}).json()["total"] == 0


def test_the_steward_has_conversations_told_by_name_or_a_new_one(client, world):
    world.define("b", FLOW)
    client.post("/boards/b/steward", json={"text": "un"})
    new = client.post("/boards/b/steward", json={"text": "deux", "new": True}).json()
    assert new["name"] == "steward-b.2"
    d = client.get("/boards/b").json()
    assert [c["name"] for c in client.get("/boards/b/steward").json()] == ["steward-b.2", "steward-b"] and d["steward"][
        "name"
    ] == "steward-b.2"
    assert client.post("/boards/b/steward", json={"text": "x", "conversation": "steward-b"}).json()["name"] == "steward-b"
    assert client.post("/boards/b/steward", json={"text": "x", "conversation": "zz"}).status_code == 404


def test_the_steward_is_told_through_its_board_as_the_director(client, world):
    world.define("b", FLOW)
    told = client.post("/boards/b/steward", json={"text": "Où en est-on ?"}).json()
    assert (told["outcome"], told["name"]) == ("started", "steward-b")
    assert world.sessions.get("steward-b").messages[0].sender == "director"
    assert client.get("/boards/b").json()["steward"]["name"] == "steward-b"


def test_the_journal_is_read_through_the_journal_and_the_director_writes_no_note_in_it(client, world):
    world.define("b", FLOW)
    client.post("/boards/b/steward", json={"text": "Où en est-on ?"})
    assert not {"journal", "sessions"} & client.get("/boards/b").json().keys()
    journal = client.get("/journal", params={"scope": "board:b"}).json()["lines"]
    assert [(x["kind"], x["text"]) for x in journal] == [("created", "Flux"), ("told", "Où en est-on ?")]
    assert client.post("/boards/b/journal", json={"text": "Vu."}).status_code == 404  # no such route: his lines are his acts' (ADR 0065)


def test_a_boards_repository_and_its_clone_are_asked_through_their_routes(client, world, tmp_path):
    assert client.post("/boards", json={"name": "Site", "repository": "acme/site", "clone": str(tmp_path / "site")}).status_code == 201
    world.define("b", FLOW)
    designated = client.put("/boards/b/clone", json={"path": str(tmp_path / "b")})
    assert designated.status_code == 200 and designated.json()["designated"] is True
    assert client.put("/boards/b/clone", json={}).json()["designated"] is False
    assert client.post("/boards/b/clone").status_code == 405


def test_a_board_says_its_repositories(client, world):
    world.define("b", FLOW + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n')
    b = client.get("/boards/b").json()["board"]
    assert b["repositories"] == [{"id": "app", "repository": "acme/app", "role": "", "default": True, "product": False}]


def test_a_boards_repositories_are_designated_each_through_the_same_route(client, world, tmp_path):
    world.define(
        "b",
        FLOW
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n',
    )
    got = client.get("/boards/b").json()["clones"]
    assert [c["repository"] for c in got] == ["app", "api"] and got[1]["path"].endswith("clones/b+api")
    designated = client.put("/boards/b/clone", json={"path": str(tmp_path / "api"), "repository": "api"}).json()
    assert (designated["repository"], designated["designated"]) == ("api", True)
    assert [c["designated"] for c in client.get("/boards/b").json()["clones"]] == [False, True]
    (tmp_path / "api").mkdir()
    assert [c["present"] for c in client.get("/boards/b").json()["clones"]] == [False, True]
    assert client.put("/boards/b/clone", json={"repository": "web"}).status_code == 422


def test_a_group_carries_its_repository(client, world):
    world.define(
        "b",
        FLOW
        + '[[repositories]]\nid = "app"\nrepository = "acme/app"\ndefault = true\n[[repositories]]\nid = "api"\nrepository = "acme/api"\n',
    )
    r = client.put("/boards/b/groups", json={"id": "back", "assignee": "", "repository": "api"})
    assert r.status_code == 200 and [(g["id"], g["repository"], g["connected"]) for g in r.json()["groups"]] == [("back", "api", True)]
    client.put("/boards/b/groups", json={"id": "front", "assignee": ""})
    assert [(g["id"], g["repository"], g["connected"]) for g in client.get("/boards/b").json()["board"]["issues"]] == [
        ("back", "api", True),
        ("front", "app", False),
    ]
    assert client.put("/boards/b/groups", json={"id": "x", "repository": "web"}).status_code == 422
    assert client.put("/boards/b/groups", json={"id": "x", "repository": "Deux mots"}).status_code == 422


def test_each_kind_of_refusal_has_its_status_and_its_code(client, world):
    world.define("b", FLOW)
    assert client.get("/boards/absent").status_code == 404 and client.get("/boards/absent/file").status_code == 404
    assert client.post("/boards/absent/steward", json={"text": "x"}).status_code == 404
    assert client.put("/boards/z/clone", json={}).status_code == 404 and client.get("/cards/board/absent").status_code == 404
    assert client.post("/boards", json={"name": ""}).status_code == 422 and client.post("/boards", json={}).status_code == 422
    assert client.put("/boards/b/clone", json={"path": "relatif"}).status_code == 422
    assert client.post("/boards/b/steward", json={"text": "  "}).json()["code"] == "TEXT"
    world.outdate("b", FLOW + '[[artifacts]]\nid = "diff"\n')
    unreadable = client.get("/cards/board/b")
    assert unreadable.status_code == 409 and unreadable.json()["code"] == "UNREADABLE"


def test_a_boards_issue_groups_are_set_and_removed(client, world):
    world.add_board("p", "todo")
    r = client.put("/boards/p/groups", json={"id": "backlog", "label": "À cadrer", "milestone": "v5"})
    assert r.status_code == 200 and [(g["id"], g["criteria"]) for g in r.json()["groups"]] == [
        ("backlog", "ouvertes · assignées à vous (@me) · milestone « v5 »")
    ]
    assert (
        client.put("/boards/p/groups", json={"id": "bugs", "state": "all", "assignee": ""}).json()["groups"][1]["criteria"]
        == "ouvertes ou fermées"
    )
    assert [g["id"] for g in client.get("/boards/p").json()["board"]["issues"]] == ["backlog", "bugs"]
    assert client.put("/boards/p/groups", json={"id": "b", "state": "opened"}).status_code == 422
    assert client.put("/boards/zz/groups", json={"id": "b"}).status_code == 404
    assert [g["id"] for g in client.delete("/boards/p/groups/backlog").json()["groups"]] == ["bugs"]


def test_a_boards_lots_are_set_landed_and_removed(client, world):
    world.add_board("p", "todo")
    r = client.put("/boards/p/lots", json={"name": "1.9.0", "goal": "Mise en avant"})
    assert r.status_code == 200 and [(x["name"], x["goal"], x["state"]) for x in r.json()["lots"]] == [("1.9.0", "Mise en avant", "open")]
    landed = client.put("/boards/p/lots", json={"name": " 1.9.0 ", "state": "landed"}).json()["lots"]
    assert [(x["name"], x["goal"], x["state"]) for x in landed] == [("1.9.0", "Mise en avant", "landed")]
    assert [x["name"] for x in client.get("/boards/p").json()["board"]["lots"]] == ["1.9.0"]
    abandoned = client.put("/boards/p/lots", json={"name": "1.9.0", "state": "abandoned"}).json()["lots"]
    assert [x["state"] for x in abandoned] == ["abandoned"]
    assert client.put("/boards/p/lots", json={"name": "1.9.0", "state": "fermé"}).status_code == 422
    assert client.put("/boards/p/lots", json={"name": "x" * 41}).status_code == 422
    assert client.put("/boards/zz/lots", json={"name": "a"}).status_code == 404
    assert client.delete("/boards/p/lots/inconnu").status_code == 404
    client.put("/boards/p/lots", json={"name": "2.0.0"})
    taken = client.post("/boards/p/lots/1.9.0/rename", json={"to": "2.0.0"})
    assert taken.status_code == 409 and taken.json()["code"] == "LOT_TAKEN"
    assert client.post("/boards/p/lots/inconnu/rename", json={"to": "a"}).status_code == 404
    assert client.post("/boards/p/lots/1.9.0/rename", json={"to": "x" * 41}).status_code == 422
    renamed = client.post("/boards/p/lots/1.9.0/rename", json={"to": "1.10.0"})
    assert renamed.status_code == 200 and "1.10.0" in [x["name"] for x in renamed.json()["lots"]]
    client.post("/boards/p/lots/1.10.0/rename", json={"to": "1.9.0"})
    client.delete("/boards/p/lots/2.0.0")
    assert client.delete("/boards/p/lots/1.9.0").json()["lots"] == []


def test_a_boards_capacity_is_set_read_with_who_waits(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n')
    assert client.put("/boards/b/capacity", json={"value": 1}).json() == {"board": "b", "capacity": 1, "state": ""}
    assert client.get("/boards/b").json()["board"]["capacity"] == 1
    for title in ("un", "deux", "trois"):
        client.post("/cards", json={"title": title, "board": "b"})
    on = client.get("/cards/board/b").json()
    assert on["turns"] == {"capacity": 1, "active": [1], "queue": [2, 3], "paused": False}
    queued = [p for col in on["columns"] for s in col["states"] for p in s["cards"] if p["activity"]["word"] == "queued"]
    assert sorted(p["activity"]["turn"] for p in queued) == [1, 2]
    assert client.put("/boards/b/capacity", json={"value": -1}).status_code == 422
    assert client.put("/boards/zz/capacity", json={"value": 2}).status_code == 404


def test_a_card_type_is_asked_of_the_boards_steward(client, world):
    world.define("flux", FLOW)
    board = client.get("/boards/flux").json()["board"]
    assert [(t["id"], t["states"], t["birth"]) for t in board["types"]] == [("card", ["todo", "doing", "done"], "todo")]
    told = client.post("/boards/flux/types", json={"id": "analyse", "label": "Analyse", "brief": "Une question."})
    assert told.status_code == 200 and told.json()["name"] == "steward-flux"
    filed = client.post("/boards/flux/types", json={"id": "autre", "files": [{"name": "n.txt", "data": "bm90ZXM="}]})
    assert filed.status_code == 200 and len(world.sessions.get("steward-flux").messages[-1].files) == 1
    exists = client.post("/boards/flux/types", json={"id": "card"})
    assert exists.status_code == 409 and exists.json()["code"] == "EXISTS"
    assert client.post("/boards/flux/types", json={"id": ""}).status_code == 422


def test_a_states_capacity_is_set_read_and_held_against_the_cards_at_it(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n')
    assert client.put("/boards/b/capacity", json={"value": 1, "state": "doing"}).json() == {"board": "b", "capacity": 1, "state": "doing"}
    assert client.get("/boards/b").json()["board"]["state_capacity"] == {"doing": 1}
    for title in ("un", "deux"):
        client.post("/cards", json={"title": title, "board": "b"})
    for n in (1, 2):
        world.cards.set(str(n), Change.to_state("doing"))
    on = client.get("/cards/board/b").json()
    assert on["state_lines"] == {"doing": {"capacity": 1, "placed": [1], "queue": [2], "paused": False}}
    assert client.get("/cards/2").json()["activity"]["turn"] == 1
    assert client.put("/boards/b/capacity", json={"value": 1, "state": "nowhere"}).status_code == 422


def test_a_board_is_paused_with_no_state_held_against_its_cards_and_resumed(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n')
    assert client.put("/boards/b/capacity", json={"value": 2}).status_code == 200
    assert client.put("/boards/b/pause", json={"paused": True}).json() == {"board": "b", "state": "", "paused": True}
    assert client.get("/boards/b").json()["board"]["paused"] is True
    [listed] = [x for x in client.get("/boards").json()["boards"] if x["id"] == "b"]
    assert listed["paused"] is True
    client.post("/cards", json={"title": "un", "board": "b"})
    turns = client.get("/cards/board/b").json()["turns"]
    assert (turns["capacity"], turns["paused"], turns["active"], turns["queue"]) == (2, True, [], [1])
    assert client.put("/boards/b/pause", json={"paused": False}).json()["paused"] is False
    assert client.get("/boards/b").json()["board"]["paused"] is False
    assert client.put("/boards/b/pause", json={}).status_code == 422
    assert client.put("/boards/zz/pause", json={"paused": True}).status_code == 404


def test_a_state_is_paused_read_with_who_waits_and_resumed(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n')
    assert client.put("/boards/b/pause", json={"state": "doing", "paused": True}).json() == {"board": "b", "state": "doing", "paused": True}
    assert list(client.get("/boards/b").json()["board"]["state_pause"]) == ["doing"]
    client.post("/cards", json={"title": "un", "board": "b"})
    world.cards.set("1", Change.to_state("doing"))
    line = client.get("/cards/board/b").json()["state_lines"]["doing"]
    assert (line["paused"], line["placed"], line["queue"]) == (True, [], [1])
    assert client.get("/cards/1").json()["activity"]["paused"] is True
    assert client.put("/boards/b/pause", json={"state": "doing", "paused": False}).json()["paused"] is False
    assert client.get("/boards/b").json()["board"]["state_pause"] == {}
    assert client.put("/boards/b/pause", json={"state": "nulle", "paused": True}).status_code == 422
    assert client.put("/boards/b/pause", json={"state": "doing"}).status_code == 422
    assert client.put("/boards/zz/pause", json={"state": "doing", "paused": True}).status_code == 404


def test_a_boards_routines_are_read_run_and_switched(client, world):
    world.define(
        "b",
        FLOW
        + 'handler = "card-handler"\n'
        + '[[routines]]\nid = "hygiene"\nevery = "30m"\ntitle = "Hygiène"\n[routines.when]\nplaces = 1\n',
    )
    world.at = "2026-11-10T10:00:00Z"
    assert [r["id"] for r in client.get("/boards/b").json()["board"]["routines"]] == ["hygiene"]
    got = client.get("/boards/b/routines").json()
    assert got["board"] == "b" and got["routines"][0]["held"] == "" and got["routines"][0]["routine"]["every"] == 30
    off = client.put("/boards/b/routines/hygiene", json={"on": False})
    assert off.status_code == 200 and (off.json()["on"], off.json()["held"]) == (False, "off")
    why = client.put("/boards/b/routines/hygiene", json={"on": False, "why": "rien à prendre"})
    assert why.json()["off_why"] == "rien à prendre" and why.json()["why"] == "coupée par director : rien à prendre"
    assert client.put("/boards/b/routines/hygiene", json={"on": False, "why": "a\nb"}).status_code == 422
    run = client.post("/boards/b/routines/hygiene/run")
    assert run.status_code == 201 and (run.json()["routine"], run.json()["requester"]) == ("hygiene", "director")
    assert client.get("/boards/b/routines").json()["routines"][0]["card"] == run.json()["id"]
    assert client.get("/cards/1").json()["card"]["routine"] == "hygiene"
    assert client.put("/boards/b/routines/hygiene", json={}).status_code == 422
    assert client.get("/boards/zz/routines").status_code == 404


def test_the_workflow_and_a_card_type_are_served_from_the_active_definition(client, world):
    world.define("livraison", FLOW)
    w = client.get("/boards/livraison/workflow").json()
    assert w["board"] == "livraison" and "## Le board « Flux »" in w["text"]
    t = client.get("/boards/livraison/card-type").json()
    assert (t["type"], "## Le type de carte" in t["text"]) == ("card", True)
    assert client.get("/boards/livraison/card-type", params={"type": "card"}).json() == t
    assert client.get("/boards/livraison/card-type", params={"type": "nope"}).status_code == 404
    assert client.get("/boards/nope/workflow").status_code == 404


def test_a_preset_of_the_board_is_applied_at_once(client, world):
    world.define("b", FLOW + '[[presets]]\nid = "slow"\nlabel = "Lent"\ncapacity = 1\n[presets.states]\ndoing = 2\n')
    assert [(p["id"], p["label"]) for p in client.get("/boards/b").json()["board"]["presets"]] == [("slow", "Lent")]
    r = client.put("/boards/b/preset", json={"name": "slow"})
    assert r.status_code == 200 and (r.json()["preset"], r.json()["capacity"], r.json()["state_capacity"]) == ("slow", 1, {"doing": 2})
    assert client.get("/boards/b").json()["board"]["preset"] == "slow"
    assert client.put("/boards/b/preset", json={"name": ""}).status_code == 422


def test_the_recruitable_are_listed_and_recruiting_and_dismissing_edit_the_board_file(client, world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    write_agent(folder, "chopin", persona='name = "Chopin"\n')
    world.define("livraison", FLOW)
    r = client.get("/boards/livraison/recruitable")
    assert r.status_code == 200 and r.json() == [
        {"agent": "chopin", "agent_name": "Chopin", "has_face": False, "title": "", "description": ""}
    ]
    r = client.post("/boards/livraison/recruits", json={"agent": "chopin"})
    assert r.status_code == 200 and r.json()["bounded"] and r.json()["file"] == "boards/livraison.toml"
    assert [x["agent"] for x in client.get("/boards/livraison/recruits").json()] == ["board-steward", "chopin"]
    assert client.get("/boards/livraison/recruitable").json() == []
    assert client.post("/boards/livraison/recruits", json={"agent": "chopin"}).status_code == 409
    assert client.post("/boards/livraison/recruits", json={"agent": "ghost"}).status_code == 404
    assert client.post("/boards/livraison/recruits", json={"agent": ""}).status_code == 422
    assert client.get("/boards/absent/recruitable").status_code == 404
    assert client.delete("/boards/livraison/recruits/board-steward").status_code == 409
    assert client.delete("/boards/livraison/recruits/chopin").status_code == 200
    assert [x["agent"] for x in client.get("/boards/livraison/recruits").json()] == ["board-steward"]
    assert client.delete("/boards/livraison/recruits/chopin").status_code == 404
    assert client.post("/boards/livraison/recruits", json={"agent": "chopin", "post": "Board Steward"}).status_code == 200


def test_a_recruit_is_talked_to_and_its_conversations_listed_with_how_it_is_held_to_read(client, world):
    folder = world.folder.parent / "agents"
    folder.mkdir(exist_ok=True)
    for id in ("chopin", "ravel"):
        write_agent(folder, id, persona=f'name = "{id.title()}"\n')
    world.define("livraison", FLOW)
    assert client.post("/boards/livraison/recruits/ravel/conversations", json={"text": "x"}).status_code == 409
    client.post("/boards/livraison/recruits", json={"agent": "chopin"})
    r = client.post("/boards/livraison/recruits/chopin/conversations", json={"text": "Où en est-on ?"})
    assert r.status_code == 201 and r.json()["name"] == "talk-livraison-chopin"
    client.post("/boards/livraison/recruits/chopin/conversations", json={"text": "Autre", "new": True})
    listed = client.get("/boards/livraison/recruits/chopin/conversations").json()
    assert listed["read_only"] == "declared" and [c["name"] for c in listed["conversations"]] == [
        "talk-livraison-chopin.2",
        "talk-livraison-chopin",
    ]
    assert client.post("/boards/livraison/recruits/chopin/conversations", json={"text": "x", "conversation": "nope"}).status_code == 404
    assert client.post("/boards/absent/recruits/chopin/conversations", json={"text": "x"}).status_code == 404


def test_the_former_master_route_no_longer_answers(client, world):
    world.define("b", FLOW)
    assert client.post("/boards/b/master", json={"text": "x"}).status_code in (404, 405)


def test_a_boards_stewards_are_read(client, world):
    world.define(
        "b",
        FLOW
        + 'handler = "card-handler"\n'
        + '[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n'
        + '[[states]]\nid = "landing"\nsteward = "lander"\nsteward_after = "4h"\n',
    )
    got = client.get("/boards/b/stewards").json()
    assert got["board"] == "b" and [m["id"] for m in got["stewards"]] == ["watch", "stage:landing"]
    watch, stage = got["stewards"]
    assert (watch["kind"], watch["status"], watch["stalled"], watch["pool"], watch["cards"]) == ("task", "unborn", 15, 5, [])
    assert watch["post"]["agent"] == "gardien" and (stage["after"], stage["state"]) == (240, "landing")
    world.define("plain", FLOW)
    assert got["at_work"] == []
    assert client.get("/boards/plain/stewards").json() == {"board": "plain", "stewards": [], "at_work": []}
    assert client.post("/cards", json={"title": "T", "board": "b"}).status_code in (200, 201)
    assert client.get("/boards/b/stewards").json()["at_work"] == ["card-handler"]
    assert client.get("/boards/zz/stewards").status_code == 404


def test_a_steward_is_relieved_by_the_director_or_refused(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n')
    gone = client.post("/boards/b/stewards/watch/relieve", json={"reason": "x"})
    assert gone.status_code == 404 and gone.json()["code"] == "STEWARD"
    assert client.post("/boards/b/stewards/watch/relieve", json={}).status_code == 422
    assert client.post("/boards/zz/stewards/watch/relieve", json={"reason": "x"}).status_code == 404
    client.put("/boards/b/stewards/watch", json={"on": False})
    off = client.post("/boards/b/stewards/watch/relieve", json={"reason": "x"})
    assert off.status_code == 409 and off.json()["code"] == "OFF"


def test_a_steward_is_switched_off_and_on(client, world):
    world.define(
        "b",
        FLOW
        + 'handler = "card-handler"\n'
        + '[watch]\nsteward = "gardien"\nstalled = "15m"\npool = 5\n'
        + '[[states]]\nid = "landing"\nsteward = "lander"\n',
    )
    off = client.put("/boards/b/stewards/watch", json={"on": False})
    assert off.status_code == 200 and off.json()["board"] == "b"
    watch, stage = off.json()["stewards"]
    assert (watch["status"], watch["off_since"] != "", stage["status"], stage["off_since"]) == ("off", True, "unborn", "")
    assert client.get("/boards/b/stewards").json()["stewards"][0]["status"] == "off"
    off = client.put("/boards/b/stewards/stage%3Alanding", json={"on": False})
    assert [m["status"] for m in off.json()["stewards"]] == ["off", "off"]
    on = client.put("/boards/b/stewards/watch", json={"on": True}).json()
    assert [m["status"] for m in on["stewards"]] == ["unborn", "off"] and on["stewards"][0]["off_since"] == ""
    missing = client.put("/boards/b/stewards/stage%3Anowhere", json={"on": True})
    assert missing.status_code == 404 and missing.json()["code"] == "STEWARD"
    assert client.put("/boards/b/stewards/watch", json={}).status_code == 422
    assert client.put("/boards/zz/stewards/watch", json={"on": True}).status_code == 404


def test_the_stewards_are_read_with_their_keepers_and_their_cards(client, world):
    world.define(
        "b",
        FLOW.replace('[[types]]\nid = "card"\n', "")
        + '[[types]]\nid = "card"\nhandler = "card-handler"\n[watch]\nsteward = "gardien"\nstalled = "1m"\n',
    )
    assert client.get("/boards/b/stewards").json()["stewards"][0]["keepers"] == []
    card = world.cards.create(NewCard(title="Une carte", board="b"))
    world.agent.finish(world.sessions.get(world.cards.get(str(card.id)).handler.name).runs[-1].id)
    world.sessions.sweep()
    for _ in range(60):
        world.clock()
    assert [x["card"] for x in client.get("/boards/b/stewards").json()["stewards"][0]["cards"] if not x["told"]] == [card.id]
    world.sweep()
    watch = client.get("/boards/b/stewards").json()["stewards"][0]
    (keeper,) = watch["keepers"]
    assert (keeper["name"], watch["held"], watch["cost_usd"]) == ("task-b-1", 0, 0.0)
    assert (keeper["cards"][0]["id"], keeper["cards"][0]["n"], keeper["cards"][0]["tries"]) == (card.id, 1, 2)
    assert client.get("/boards/b/watch").status_code in (404, 405)


def test_the_library_serves_the_boards_a_source_offers_its_screen_and_the_pull_over_http(gateway, world, tmp_path):
    import dataclasses
    import subprocess

    from debussy import git
    from debussy.board import BoardFiles, Boards
    from debussy.kernel.caller import DIRECTOR
    from debussy.library import Upstream, parse_source

    root = tmp_path / "remote"
    subprocess.run(["git", "init", "-q", "-b", "main", str(root)], check=True)
    (root / "boards").mkdir(parents=True)
    (root / "boards" / "flux.toml").write_text(FLOW)
    (root / "boards" / "casse.toml").write_text('[board]\nname = "Cassé"\n')
    (root / "boards" / "produit.toml").write_text(
        FLOW + '[[repositories]]\nid = "produit"\nrepository = ""\nrole = "le produit"\ndefault = true\n'
    )
    (root / "boards" / "besoin.toml").write_text(FLOW.replace('id = "card"', 'id = "card"\nhandler = "inconnu-de-tous"'))
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(root), "commit", "-q", "-m", "boards"], check=True)
    up = Upstream(world.folder.parent / "library.toml", tmp_path / "rt", fetch=lambda url, here: git.clone(f"file://{root}", here))
    world.registry.lenient = False
    boards = Boards(
        world.ledger,
        world.assignments,
        BoardFiles(world.folder),
        cwd=str(world.folder.parent),
        instance="Test",
        ids=world.registry,
        upstream=up,
    )
    up.declare("board", check=lambda name: name, only="Director").plug(parse_source("acme/boards"), DIRECTOR)
    client = gateway(dataclasses.replace(world.debussy, boards=boards))

    assert sorted(o["word"] for o in client.get("/library/boards").json()) == ["besoin", "casse", "flux", "produit"]
    shown = client.get("/library/boards/flux/preview", params={"source": "acme/boards"})
    assert shown.status_code == 200 and shown.json()["name"] == "Flux" and shown.json()["text"] == FLOW
    assert client.get("/library/boards/casse/preview", params={"source": "acme/boards"}).status_code == 422
    assert client.get("/library/boards/nope/preview", params={"source": "acme/boards"}).status_code == 404
    lacking = client.post("/library/boards/besoin/pull", json={"source": "acme/boards"})
    assert lacking.status_code == 409 and lacking.json()["code"] == "MISSING_AGENT" and "inconnu-de-tous" in lacking.json()["detail"]
    assert client.post("/library/boards/flux/pull", json={"source": "acme/boards", "version": "0000000"}).status_code == 409
    version = shown.json()["version"]
    done = client.post(
        "/library/boards/flux/pull", json={"source": "acme/boards", "version": version, "versions": {"acme/boards": version}}
    )
    assert (
        done.status_code == 200 and is_issued(done.json()["board"]) and (world.folder / f"{done.json()['board']}.toml").read_text() == FLOW
    )
    shown = client.get("/library/boards/produit/preview", params={"source": "acme/boards"}).json()
    assert shown["slots"] == [{"id": "produit", "role": "le produit", "default": True}]
    wrong = client.post("/library/boards/produit/pull", json={"source": "acme/boards", "repositories": {"produit": "acme"}})
    assert wrong.status_code == 422 and wrong.json()["code"] == "SLOT"
    named = client.post("/library/boards/produit/pull", json={"source": "acme/boards", "repositories": {"produit": "acme/app"}})
    assert named.status_code == 200 and 'repository = "acme/app"' in (world.folder / f"{named.json()['board']}.toml").read_text()


def test_what_an_agent_does_on_a_board_is_read_and_an_unknown_board_is_not_found(client, world):
    world.define("b", FLOW + 'handler = "card-handler"\n')
    assert client.post("/cards", json={"title": "Une carte", "board": "b"}).status_code in (200, 201)
    got = client.get("/boards/b/recruits/card-handler/work").json()
    assert (got["board"], got["agent"], got["elsewhere"]) == ("b", "card-handler", 0)
    assert [(c["title"], c["working"]) for c in got["cards"]] == [("Une carte", True)]
    [line] = got["sessions"]
    assert (line["kind"], line["what"], line["delegated"], line["working"]) == ("card", "Une carte", False, True)
    assert client.get("/boards/b/recruits/nobody/work").json()["cards"] == []
    assert client.get("/boards/absent/recruits/card-handler/work").status_code == 404


def test_the_stewards_route_serves_each_relief_with_its_cards(client, world):
    world.define("b", FLOW + '[[states]]\nid = "landing"\nsteward = "lander"\n[[states]]\nid = "fin"\nend = "success"\n')
    n = client.post("/cards", json={"title": "Livrée", "board": "b"}).json()["id"]
    world.cards.set(str(n), Change.to_state("landing"))
    world.cards.set(str(n), Change.to_state("fin"))
    stage = next(m for m in client.get("/boards/b/stewards").json()["stewards"] if m["id"] == "stage:landing")
    assert stage["reliefs_out"] == 0
    (relief,) = stage["reliefs"]
    assert (relief["n"], relief["live"], relief["ended_at"]) == (1, True, "") and relief["assignment"].startswith("assignment:")
    (card,) = relief["cards"]
    assert (card["card"], card["title"], card["outcome"], card["to"], card["way"]) == (n, "Livrée", "left", "fin", "forward")
    assert (card["came_from"], card["passed_to"]) == (0, 0)


def test_hiding_without_a_login_is_refused_whatever_the_board(client, world):
    world.define("livraison", FLOW)
    refused = client.put("/boards/livraison/hidden")
    assert (refused.status_code, refused.json()["code"]) == (409, "NO_LOGIN")
    assert client.delete("/boards/livraison/hidden").status_code == 409
    assert not any(b["hidden"] for b in client.get("/boards").json()["boards"])
    assert client.put("/boards/zz/hidden").status_code == 409


@pytest.mark.proves("442:C7")
def test_a_pull_group_is_put_by_its_labels_and_read_apart_from_the_issue_groups(client, world):
    world.define("b", FLOW)
    r = client.put("/boards/b/groups", json={"id": "remises", "kind": "pulls", "labels": ["remise:backend"]})
    assert r.status_code == 200 and [(g["kind"], g["labels"], g["assignee"]) for g in r.json()["groups"]] == [
        ("pulls", ["remise:backend"], "")
    ]
    client.put("/boards/b/groups", json={"id": "back"})
    board = client.get("/boards/b").json()["board"]
    assert ([g["id"] for g in board["issues"]], [g["id"] for g in board["pulls"]]) == (["back"], ["remises"])
    assert client.put("/boards/b/groups", json={"id": "x", "kind": "pulls", "labels": ["a"], "milestone": "v5"}).status_code == 422
    assert client.put("/boards/b/groups", json={"id": "x", "labels": ["a"]}).json()["groups"][-1]["labels"] == ["a"]


@pytest.mark.proves("473:C7")
def test_a_pull_group_without_labels_is_put(client, world):
    world.define("b", FLOW)
    r = client.put("/boards/b/groups", json={"id": "ouvertes", "kind": "pulls", "labels": []})
    assert r.status_code == 200 and [(g["kind"], g["labels"]) for g in r.json()["groups"]] == [("pulls", [])]


@pytest.mark.proves("598:C6")
def test_the_conversations_of_a_lot_are_opened_by_a_message_and_read_with_its_post_and_its_state(client, world):
    world.define("livraison", FLOW + '\n[lots]\nsteward = "gestionnaire"\n')
    client.put("/boards/livraison/lots", json={"name": "Lot été 2"})
    where = "/boards/livraison/lots/Lot%20%C3%A9t%C3%A9%202/conversations"
    assert client.get(where).json() == {"conversations": [], "steward": "gestionnaire", "steward_name": "gestionnaire"}
    r = client.post(where, json={"text": "Où en est-on ?"})
    assert r.status_code == 201 and r.json()["outcome"] == "started"
    assert [c["thread"] for c in client.get(where).json()["conversations"]] == ["lot:Lot été 2"]
    assert client.post(where, json={"text": "x", "new": True}).status_code == 201
    assert client.post(where, json={"text": "x", "conversation": "n"}).status_code == 404
    client.put("/boards/livraison/lots", json={"name": "Lot été 2", "state": "abandoned"})
    assert client.post(where, json={"text": "x"}).status_code == 409  # LOT_NOT_OPEN
    assert client.post("/boards/livraison/lots/absent/conversations", json={"text": "x"}).status_code == 404
    assert client.get("/boards/livraison/lots/absent/conversations").status_code == 404


@pytest.mark.proves("598:C5")
def test_a_board_without_the_post_refuses_the_message_to_a_lot_with_a_409(client, world):
    world.define("livraison", FLOW)
    client.put("/boards/livraison/lots", json={"name": "1.9.0"})
    r = client.post("/boards/livraison/lots/1.9.0/conversations", json={"text": "x"})
    assert r.status_code == 409 and r.json()["code"] == "NO_LOT_STEWARD"
    assert client.get("/boards/livraison/lots/1.9.0/conversations").json()["steward"] == ""
