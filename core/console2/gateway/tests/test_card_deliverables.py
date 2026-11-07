"""Les livrables d'une carte (card-deliverables, proposition 2026-11-04-d18) : ce que sa session a déposé dans bridge/review (improve-<id>-*,
hors paires avant/après, prototype et légendes), sa note de preuve improve-<id>.md et le rapport de l'étude deviennent `deliverables`,
servis en lecture seule par GET /api/card/<tâche>/artifact/<nom> (`note`, `rapport`, ou le nom du fichier). Images et vidéos telles quelles,
.md, .txt et .log en texte brut (jamais HTML) ; ni PDF, ni SVG, ni lien symbolique, ni rien hors bridge/review (sauf le rapport de la carte)."""
import pytest
from conftest import DAY, HOME, message, proposal, put, session, stamp

from guildery_gateway import detail, media

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64
ID = "2026-11-02-d7"
REVIEW = HOME / "bridge/review"
NOTE = "# Preuve\n\n<script>alert(1)</script> bin/test : 812 passés.\n"


@pytest.fixture(autouse=True)
def files():
    REVIEW.mkdir(parents=True, exist_ok=True)
    made = {
        f"improve-{ID}.md": NOTE.encode(),
        f"improve-{ID}-header-avant.png": PNG, f"improve-{ID}-header-apres.png": PNG, f"improve-{ID}-header.txt": b"l'attendu de la paire",
        f"improve-{ID}-header-mobile-avant.png": PNG, f"improve-{ID}-header-mobile-apres.png": PNG, f"improve-{ID}-header-mobile.txt": b"attendu",
        f"improve-{ID}-proto-fiche.png": PNG, f"improve-{ID}-proto-fiche.txt": b"la legende du prototype",
        f"improve-{ID}-carte-epinglage.png": PNG, f"improve-{ID}-parcours.webm": b"webm", f"improve-{ID}-smoke.txt": b"smoke ok\n",
        f"improve-{ID}-bin-test.log": b"812 passed\n", f"improve-{ID}-schema.svg": b"<svg onload=alert(1)/>", f"improve-{ID}-rapport.pdf": b"%PDF",
        "improve-2026-11-02-d8-smoke.txt": b"une autre carte",
    }
    for name, body in made.items():
        (REVIEW / name).write_bytes(body)
    (HOME / "memory").mkdir(exist_ok=True)
    (HOME / "memory/secret.md").write_text("hors de bridge/review")
    yield
    for name in made:
        (REVIEW / name).unlink(missing_ok=True)
    (REVIEW / f"improve-{ID}-lien.md").unlink(missing_ok=True)
    (HOME / "memory/secret.md").unlink(missing_ok=True)


def test_the_deliverables_are_the_note_then_the_files_outside_pairs_proto_and_legends():
    d = detail.deliverables_of({"id": ID})
    assert [(f.name, f.kind, f.source) for f in d.files] == [
        (f"improve-{ID}.md", "text", "note"),
        (f"improve-{ID}-bin-test.log", "text", "session"),
        (f"improve-{ID}-carte-epinglage.png", "image", "session"),
        (f"improve-{ID}-parcours.webm", "video", "session"),
        (f"improve-{ID}-smoke.txt", "text", "session"),
    ]   # ni paire, ni écran du prototype, ni légende ; ni SVG, ni PDF ; jamais une autre carte
    by = {f.name: f for f in d.files}
    assert by[f"improve-{ID}.md"].url == f"/api/card/{ID}/artifact/note"
    assert by[f"improve-{ID}-smoke.txt"].url == f"/api/card/{ID}/artifact/improve-{ID}-smoke.txt" and by[f"improve-{ID}-smoke.txt"].at


def test_no_deliverable_no_section():
    assert detail.deliverables_of({"id": "2026-11-02-d9"}) is None
    for name in [f"improve-{ID}.md", f"improve-{ID}-carte-epinglage.png", f"improve-{ID}-parcours.webm", f"improve-{ID}-smoke.txt", f"improve-{ID}-bin-test.log"]:
        (REVIEW / name).unlink()
    assert detail.deliverables_of({"id": ID}) is None   # les paires, le prototype et leurs légendes restent : pas de livrable


def test_a_symlink_is_neither_listed_nor_served(client):
    (REVIEW / f"improve-{ID}-lien.md").symlink_to(HOME / "memory/secret.md")
    assert f"improve-{ID}-lien.md" not in [f.name for f in detail.deliverables_of({"id": ID}).files]
    assert client.get(f"/api/card/{ID}/artifact/improve-{ID}-lien.md").status_code == 404


def test_text_is_served_raw_media_as_is(client):
    note = client.get(f"/api/card/{ID}/artifact/note")
    assert note.status_code == 200 and note.text == NOTE and note.headers["content-type"] == "text/plain; charset=utf-8"
    assert note.headers["x-content-type-options"] == "nosniff" and note.headers["content-security-policy"] == "sandbox"
    log = client.get(f"/api/card/{ID}/artifact/improve-{ID}-bin-test.log")
    assert log.status_code == 200 and log.headers["content-type"].startswith("text/plain")
    vid = client.get(f"/api/card/{ID}/artifact/improve-{ID}-parcours.webm")
    assert vid.status_code == 200 and vid.headers["content-type"] == "video/webm"
    img = client.get(f"/api/card/{ID}/artifact/improve-{ID}-carte-epinglage.png")
    assert img.status_code == 200 and img.content == PNG


def test_the_route_refuses_what_is_not_a_deliverable(client):
    for task, name in [(ID, "..%2F..%2Fmemory%2Fsecret.md"), (ID, f"improve-{ID}-..%2F..%2Fmemory%2Fsecret.md"), (ID, f"improve-{ID}-schema.svg"),
                       (ID, f"improve-{ID}-rapport.pdf"), (ID, "improve-2026-11-02-d8-smoke.txt"), ("2026-11-02-d8", f"improve-{ID}-smoke.txt"),
                       (ID, "secret.md"), (ID, f"improve-{ID}-absent.md"), ("2026-11-02-d9", "note"), (ID, "rapport")]:
        assert client.get(f"/api/card/{task}/artifact/{name}").status_code == 404, (task, name)
    # La route des démos de PR ne sert toujours pas de texte ; le texte ne sort jamais de bridge/review.
    assert media.resolve(f"bridge/review/improve-{ID}-smoke.txt") is None
    assert media.resolve(f"bridge/review/improve-{ID}-smoke.txt", text=True) is not None
    for rel in ["memory/secret.md", "bridge/review/../../memory/secret.md", f"bridge/review/improve-{ID}-schema.svg", f"bridge/review/improve-{ID}-rapport.pdf"]:
        assert media.resolve(rel, text=True) is None, rel


def test_the_report_of_a_study_is_a_deliverable(client):
    pid = f"{DAY}-p9"
    proposal(pid, "Étude P9", files=["instance/guildery/departments/ops/etude-p9.md"])
    message("p9-go", {"from": "director", "proposal": pid, "answer": "go", "at": stamp(200)}, "Go.")
    session("s-p9", f"improve-{pid}", "done", 190, 180)
    put("instance/guildery/departments/ops/etude-p9.md", "# Étude\n")
    put("instance/guildery/departments/ops/charter.md", "# Charte\n")
    try:
        d = client.get(f"/api/card/{pid}").json()
        assert [(f["name"], f["kind"], f["source"], f["url"]) for f in d["deliverables"]["files"]] == [
            ("etude-p9.md", "text", "report", f"/api/card/{pid}/artifact/rapport")]
        r = client.get(f"/api/card/{pid}/artifact/rapport")
        assert r.status_code == 200 and r.text == "# Étude\n" and r.headers["content-type"] == "text/plain; charset=utf-8"
        assert "card-deliverables" not in client.get("/api/state").json()["unavailable"]
        assert media.resolve_report("departments/ops/etude-p9.md") == media.resolve_report("instance/guildery/departments/ops/etude-p9.md")   # a card written before the move
        for rel in ["instance/guildery/departments/ops/charter.md", "departments/../memory/secret.md", "memory/secret.md", f"bridge/review/improve-{ID}.md"]:
            assert media.resolve_report(rel) is None, rel
    finally:
        for rel in [f"memory/log/proposals/{pid}.json", "bridge/inbox/processed/p9-go.md", "runtime/sessions/s-p9.json",
                    "instance/guildery/departments/ops/etude-p9.md", "instance/guildery/departments/ops/charter.md"]:
            (HOME / rel).unlink(missing_ok=True)
