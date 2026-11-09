"""The Card brick over HTTP: each route calls `Cards`; refusals become 404, 422, 409."""

from fastapi.testclient import TestClient

from debussy.session import Start, Tell
from debussy_gateway.app import create_app


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_create_list_detail_state_archive(world):
    c = client(world)
    world.add_board("self", "todo", "draft")
    r = c.post("/cards", json={"title": "Le tableau", "brief": "Une page.", "board": "self"})
    assert r.status_code == 201 and r.json()["id"] == 1 and r.json()["state"] == "todo"
    listing = c.get("/cards").json()
    assert listing["total"] == 1 and listing["cards"][0]["title"] == "Le tableau"
    assert c.post("/cards/1/state", json={"to": "draft"}).json()["state"] == "draft"
    d = c.get("/cards/1").json()
    assert d["card"]["brief"] == "Une page." and [e["kind"] for e in d["journal"]] == ["created", "state", "state"] and d["sessions"] == []
    assert c.post("/cards/1/state", json={"to": "ailleurs"}).status_code == 422  # not a state of its board
    archived = c.post("/cards/1/archive", json={"reason": "en double"}).json()
    assert archived["id"] == 1 and archived["archived_at"]
    assert c.get("/cards").json()["cards"] == [] and c.get("/cards", params={"all": True}).json()["total"] == 1
    d = c.get("/cards/1").json()
    last = d["journal"][-1]
    assert d["card"]["archived_at"] == archived["archived_at"] and {
        k: last[k] for k in ("id", "actor", "actor_name", "kind", "label", "text", "card", "state")
    } == {
        "id": 4,
        "actor": "director",
        "actor_name": "director",
        "kind": "archived",
        "label": "",
        "text": "en double",
        "card": 1,
        "state": "draft",
    }
    assert c.post("/cards/1/state", json={"to": "todo"}).status_code == 409  # an archived card no longer moves
    assert c.post("/cards/1/archive").status_code == 200  # no reason needed, and once is enough


def test_unarchive_brings_a_card_back_and_the_archived_ones_are_listed_alone(world):
    c = client(world)
    for title in ("Gardée", "Rangée"):
        c.post("/cards", json={"title": title})
    c.post("/cards/2/archive")
    assert [x["title"] for x in c.get("/cards", params={"archived": True}).json()["cards"]] == ["Rangée"]
    assert c.get("/cards", params={"archived": True, "all": True}).json()["total"] == 2  # all: every card, whatever `archived`
    back = c.post("/cards/2/unarchive", json={"reason": "pas en double"}).json()
    assert back["id"] == 2 and back["archived_at"] is None
    last = c.get("/cards/2").json()["journal"][-1]
    assert {k: last[k] for k in ("id", "actor", "actor_name", "kind", "label", "text", "card_title")} == {
        "id": 4,
        "actor": "director",
        "actor_name": "director",
        "kind": "unarchived",
        "label": "",
        "text": "pas en double",
        "card_title": "Rangée",
    }
    assert c.get("/cards").json()["total"] == 2 and c.get("/cards", params={"archived": True}).json()["total"] == 0
    assert c.post("/cards/2/unarchive").status_code == 200  # no reason needed, and a card not archived stays as it is
    assert c.post("/cards/7/unarchive").status_code == 404


def test_the_list_narrows_and_pages(world):
    c = client(world)
    world.add_board("self", "todo")
    world.add_board("garden", "todo")
    for title, board in (("Un", "self"), ("Deux", "garden"), ("Trois", "self")):
        c.post("/cards", json={"title": title, "board": board})
    page = c.get("/cards", params={"board": "self", "limit": 1}).json()
    assert [x["title"] for x in page["cards"]] == ["Trois"] and page["total"] == 2
    assert [x["title"] for x in c.get("/cards", params={"q": "deu"}).json()["cards"]] == ["Deux"]
    assert c.get("/cards", params={"limit": 500}).status_code == 422


def test_a_card_shows_its_sessions(world):
    c = client(world)
    c.post("/cards", json={"title": "T"})
    world.sessions.tell(Tell(name="orch", text="x", start=Start(owner="card:1")))
    assert [s["name"] for s in c.get("/cards/1").json()["sessions"]] == ["orch"]


def test_a_blank_text_to_the_orchestrator_is_refused_by_the_brick(world):
    c = client(world)
    c.post("/cards", json={"title": "T"})
    r = c.post("/cards/1/orchestrator", json={"text": " "})
    assert r.status_code == 422 and r.json()["code"] == "TEXT"


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/cards/7").status_code == 404
    assert c.get("/cards/abc").status_code == 404
    assert c.post("/cards", json={"title": ""}).status_code == 422
    assert c.post("/cards", json={"title": "T", "state": "deux mots"}).status_code == 422
    assert c.post("/cards/1/state", json={"to": "x"}).status_code == 404
    assert c.post("/cards/7/archive").status_code == 404


AUTO = """
[board]
name = "Auto"
[[types]]
id = "work"
[[types.artifacts]]
id = "demo"
label = "La démo"
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "review"
[[states]]
id = "delivered"
when = { decision = "validation" }
[types.orchestrator]
instructions = "Fais avancer la carte."
[[types.journal]]
id = "question"
label = "Question au Directeur"
by = "session"
[[types.journal]]
id = "answer"
label = "Réponse"
by = "director"
[[types]]
id = "fix"
label = "Correction"
"""


def test_a_card_shows_its_artifacts_and_what_it_awaits_and_the_director_decides(world, tmp_path):
    c = client(world)
    world.define("auto", AUTO)
    c.post("/cards", json={"title": "T", "board": "auto"})
    f = tmp_path / "demo.gif"
    f.write_bytes(b"GIF89a")
    a = world.cards.deposit("1", "demo", f)
    d = c.get("/cards/1").json()
    assert d["orchestrator"]["name"] == "card-1" and [x["id"] for x in d["awaited"]] == ["validation"]
    assert d["artifacts"][0] | {"at": ""} == {
        "id": a.id,
        "type": "demo",
        "label": "La démo",
        "name": "demo.gif",
        "at": "",
        "actor": "director",
        "actor_name": "director",
        "questions": [],
    }
    got = c.get(f"/cards/1/artifacts/{a.id}")
    assert got.status_code == 200 and got.content == b"GIF89a" and got.headers["content-type"] == "image/gif"
    assert got.headers["content-disposition"].startswith("inline")
    assert c.get("/cards/1/artifacts/99").status_code == 404
    assert c.post("/cards/1/decisions", json={"decision": "validation", "option": "fix"}).status_code == 422  # a note is asked for
    decided = c.post("/cards/1/decisions", json={"decision": "validation", "option": "fix", "note": "Trop lent."}).json()
    assert decided["taken"]["text"] == "Validation : Corriger" and decided["told"] == "queued"
    assert c.post("/cards/1/decisions", json={"decision": "validation", "option": "ok"}).json()["taken"]["green"] is True
    assert c.post("/cards/1/state", json={"to": "delivered"}).json()["state"] == "delivered"
    assert c.post("/cards/1/orchestrator", json={"text": "Merci."}).json()["name"] == "card-1"
    assert c.post("/cards/1/orchestrator", json={"text": ""}).status_code == 422
    assert c.post("/cards/1/relaunch").json()["name"] == "card-1"
    assert world.sessions.get("card-1").messages[-1].body.startswith("Où en est ta carte 1")
    assert c.post("/cards/9/relaunch").status_code == 404


def test_a_card_of_a_type_and_the_director_writes_to_its_journal(world):
    c = client(world)
    world.define("auto", AUTO)
    assert c.post("/cards", json={"title": "Un bug", "board": "auto", "type": "fix"}).json()["type"] == "fix"
    assert c.post("/cards", json={"title": "T", "board": "auto", "type": "bug"}).status_code == 422
    idea = c.post("/cards", json={"title": "Une idée", "board": "auto"}).json()
    d = c.get(f"/cards/{idea['id']}").json()
    assert d["type"]["id"] == "work" and [k["id"] for k in d["writable"]] == ["answer"]
    written = c.post(f"/cards/{idea['id']}/journal", json={"kind": "answer", "text": "Une seule."}).json()
    assert (written["entry"]["kind"], written["entry"]["label"], written["told"]) == ("answer", "Réponse", "queued")
    assert c.post(f"/cards/{idea['id']}/journal", json={"kind": "question", "text": "x"}).status_code == 409
    assert c.post(f"/cards/{idea['id']}/journal", json={"kind": "answer", "text": ""}).status_code == 422


def test_a_journal_is_read_at_a_scope(world):
    c = client(world)
    world.add_board("self", "todo", "draft")
    c.post("/cards", json={"title": "Le tableau", "board": "self"})
    c.post("/cards", json={"title": "Sans board"})
    c.post("/cards/1/state", json={"to": "draft"})
    page = c.get("/cards/journal", params={"board": "self", "state": "draft"}).json()
    assert [(x["card"], x["kind"], x["text"], x["state_label"]) for x in page["lines"]] == [(1, "state", "draft", "draft")]
    assert not page["more"]
    every = c.get("/cards/journal", params={"limit": 2}).json()
    assert len(every["lines"]) == 2 and every["more"] and every["lines"][-1]["text"] == "draft"
    assert {x["card_title"] for x in c.get("/cards/journal", params={"card": "2"}).json()["lines"]} == {"Sans board"}
    assert c.get("/cards/journal", params={"card": "9"}).status_code == 404
    assert c.get("/cards/journal", params={"limit": 0}).status_code == 422
    assert c.get("/cards/1").status_code == 200  # /journal is no card


def test_a_questionnaire_is_answered_and_the_page_reads_its_course_and_groups(world, tmp_path):
    c = client(world)
    world.define(
        "ask",
        '[board]\nname = "Ask"\n[[states]]\nid = "todo"\n[[types]]\nid = "idea"\n[[types.artifacts]]\nid = "questions"\ngroup = "Cadrage"\nform = "questionnaire"\n',
    )
    c.post("/cards", json={"title": "T", "board": "ask"})
    f = tmp_path / "q.toml"
    f.write_text("[[questions]]\nid = 'tri'\ntext = 'Quel tri ?'\noptions = [{id='a', label='Activité'}, {id='c', label='Création'}]\n")
    a = world.cards.deposit("1", "questions", f)
    r = c.post("/cards/1/answers", json={"artifact": a.id, "question": "tri", "option": "c"})
    assert r.status_code == 200 and r.json() == {"text": "Quel tri ? : Création", "told": "", "why": ""}
    d = c.get("/cards/1").json()
    [group] = d["groups"]
    assert group["label"] == "Cadrage" and group["types"][0]["form"] == "questionnaire" and group["types"][0]["open"] == 0
    assert group["types"][0]["versions"][0]["deposits"][0]["questions"][0]["answer"]["label"] == "Création"
    assert [s["status"] for s in d["course"]] == ["current"] and d["since"]
    assert c.post("/cards/1/answers", json={"artifact": a.id, "question": "tri", "option": "z"}).status_code == 422
    assert c.post("/cards/1/answers", json={"artifact": 99, "question": "tri", "option": "a"}).status_code == 404


def test_a_board_shows_what_each_of_its_cards_is_doing(world):
    c = client(world)
    world.define("auto", AUTO)
    c.post("/cards", json={"title": "T", "board": "auto"})
    world.cards.progress("1", "Je commence.")
    [placed] = c.get("/cards/board/auto").json()["columns"][0]["lanes"][0]["cards"]
    a = placed["activity"]
    assert (a["word"], a["orchestrator_name"], a["active"], a["progress"], a["late"]) == ("running", "card-1", 1, "Je commence.", False)
    assert c.get("/cards/1").json()["activity"]["word"] == "running"
