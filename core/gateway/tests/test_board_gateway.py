"""The Board brick over HTTP: each route calls `Boards`; refusals become 404, 422, 409. A card moves on its board through `/cards`."""

from fastapi.testclient import TestClient

from debussy.board.model import starter
from debussy_gateway.app import create_app

FLOW = '[board]\nname = "Flux"\n[[states]]\nid = "todo"\n[[states]]\nid = "doing"\nfrom = ["todo"]\n[[states]]\nid = "done"\nfrom = ["doing"]\n'


def client(world):
    return TestClient(create_app(world.debussy, sweep_every=0))


def test_a_board_asked_for_starts_its_author_session_and_is_pending(world):
    c = client(world)
    r = c.post("/boards", json={"id": "livraison", "name": "Livraison", "brief": "Trois états."})
    assert r.status_code == 201 and (r.json()["outcome"], r.json()["name"]) == ("started", "author-livraison")
    assert c.get("/boards").json()["pending"] == [
        {"id": "livraison", "session": r.json()["session"], "session_name": "author-livraison", "status": "starting"}
    ]
    again = c.post("/boards", json={"id": "livraison"})
    assert again.status_code == 409 and again.json()["code"] == "CREATING"


def test_list_detail_edit(world):
    c = client(world)
    world.define("livraison", starter("Livraison"))
    listing = c.get("/boards").json()
    assert listing["total"] == 1 and listing["boards"][0]["id"] == "livraison" and listing["unloaded"] == []
    d = c.get("/boards/livraison").json()
    assert "file" not in d and d["definition"].startswith("# Un board") and d["master"] is None  # polled: it reads no file
    file = c.get("/boards/livraison/file").json()
    assert (file["status"], file["path"], file["text"]) == ("same", str(world.folder / "livraison.toml"), d["definition"])
    assert [s["id"] for s in d["board"]["states"]] == ["todo", "doing", "done"] and d["board"]["states"][0]["start"]
    assert (listing["boards"][0]["icon"], d["board"]["color"]) == ("kanban", "blue")  # its look, which the console draws
    edited = c.put("/boards/livraison/definition", json={"text": FLOW})
    assert edited.status_code == 200 and edited.json()["name"] == "Flux"
    assert c.get("/boards", params={"q": "flu"}).json()["total"] == 1


def test_a_card_moves_on_its_board_and_is_refused_what_the_board_does_not_allow(world):
    c = client(world)
    world.define("flux", FLOW)
    card = c.post("/cards", json={"title": "T", "board": "flux"}).json()
    assert card["state"] == "todo"
    refused = c.post(f"/cards/{card['id']}/state", json={"to": "done"})
    assert refused.status_code == 409 and refused.json()["code"] == "FROM"
    assert c.post(f"/cards/{card['id']}/state", json={"to": "doing"}).json()["state"] == "doing"
    assert [x["id"] for x in c.get("/cards", params={"board": "flux"}).json()["cards"]] == [card["id"]]
    on = c.get("/cards/board/flux").json()
    assert [[lane["state"] for lane in col["lanes"]] for col in on["columns"]] == [["todo"], ["doing"], ["done"]]
    placed = on["columns"][1]["lanes"][0]["cards"][0]
    assert (placed["card"]["id"], [(m["state"], m["refused"]) for m in placed["moves"]]) == (card["id"], [("todo", ""), ("done", "")])
    assert [m["refused"] for m in c.get(f"/cards/{card['id']}").json()["moves"]] == ["", ""]
    assert c.get("/cards/board/absent").status_code == 404


def test_the_master_is_told_through_its_board(world):
    c = client(world)
    world.define("b", FLOW)
    told = c.post("/boards/b/master", json={"text": "Où en est-on ?"}).json()
    assert (told["outcome"], told["name"]) == ("started", "master-b")
    assert c.get("/boards/b").json()["master"]["name"] == "master-b"


def test_a_board_whose_definition_no_longer_reads_is_served_with_why_its_cards_wait_and_its_master_repairs_it(world):
    c = client(world)
    world.define("b", FLOW)
    world.outdate("b", FLOW + '[[artifacts]]\nid = "diff"\n')  # ADR 0021's board-wide artifacts, a card type's since
    board = c.get("/boards/b").json()["board"]
    assert board["problem"].startswith("artifacts : se déclare dans un type de carte") and board["states"] == []
    assert [b["problem"] != "" for b in c.get("/boards").json()["boards"]] == [True]
    assert c.get("/boards/b/file").json()["status"] == "same"
    on = c.get("/cards/board/b")
    assert on.status_code == 409 and on.json()["code"] == "UNREADABLE"
    assert c.post("/boards/b/master", json={"text": "Aide-moi à le réparer."}).json()["outcome"] == "started"
    assert c.put("/boards/b/definition", json={"text": FLOW}).json()["problem"] == ""
    assert c.get("/cards/board/b").status_code == 200


def test_a_blank_text_to_the_master_is_refused_by_the_brick(world):
    c = client(world)
    world.define("b", FLOW)
    r = c.post("/boards/b/master", json={"text": "  "})
    assert r.status_code == 422 and r.json()["code"] == "TEXT"


def test_errors_map_to_http(world):
    c = client(world)
    assert c.get("/boards/absent").status_code == 404
    assert c.get("/boards/absent/file").status_code == 404
    assert c.post("/boards", json={"id": ""}).status_code == 422
    assert c.post("/boards", json={"id": "Pas Un Id"}).status_code == 422
    world.define("b", FLOW)
    exists = c.post("/boards", json={"id": "b"})
    assert exists.status_code == 409 and exists.json()["code"] == "EXISTS"
    bad = c.put("/boards/b/definition", json={"text": "[board]\nname = 'x'\n"})
    assert bad.status_code == 422 and bad.json()["code"] == "DEFINITION" and "au moins un état" in bad.json()["detail"]
    assert c.put("/boards/b/definition", json={"text": ""}).status_code == 422
    assert c.post("/boards/absent/master", json={"text": "x"}).status_code == 404
    assert c.get("/boards", params={"limit": 500}).status_code == 422


def test_a_boards_repository_and_its_clone(world, tmp_path):
    c = client(world)
    assert c.post("/boards", json={"id": "site", "repository": "acme/site", "clone": str(tmp_path / "site")}).status_code == 201
    assert c.post("/boards", json={"id": "x", "clone": "relatif"}).json()["code"] == "PATH"
    world.remote("acme/produit")
    world.define("b", FLOW)
    d = c.get("/boards/b").json()
    assert (d["board"]["repository"], d["board"]["product"]) == ("acme/produit", True)
    assert d["clone"] == {"path": str(world.folder.parent / "runtime" / "clones" / "b"), "designated": False, "present": False}
    r = c.put("/boards/b/clone", json={"path": str(tmp_path / "b")})
    assert r.status_code == 200 and r.json()["designated"] is True
    assert c.put("/boards/b/clone", json={"path": "relatif"}).status_code == 422
    r = c.post("/boards/b/clone")
    assert r.status_code == 200 and r.json()["present"] is True
    world.define("c", FLOW.replace('name = "Flux"', 'name = "Flux"\nrepository = "acme/absent"'))
    assert c.post("/boards/c/clone").status_code == 409
    assert c.post("/boards/z/clone").status_code == 404
