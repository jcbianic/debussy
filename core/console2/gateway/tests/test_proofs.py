"""Lot 6 : les preuves déposées (improve_proof) et le rapport d'étude (REPORT_RE) de la v1 entrent au journal de la carte, en lecture."""
import pytest
from conftest import DAY, HOME, message, proposal, put, session, stamp

R1 = f"{DAY}-p1"
EVENTS = HOME / "memory/log/events/proofs-test.jsonl"


@pytest.fixture(scope="module", autouse=True)
def card():
    proposal(R1, "Carte P1", files=["departments/ops/etude.md"])
    message("p1-go", {"from": "director", "proposal": R1, "answer": "go", "at": stamp(200)}, "Go.")
    session("s-p1", f"improve-{R1}", "done", 190, 180)
    EVENTS.write_text('{"ts": "%s", "kind": "land.ok", "slug": "improve-%s", "commits": [], "landed": true, "checks": []}\n' % (stamp(170), R1))
    for name in (f"improve-{R1}.md", f"improve-{R1}-mobile-390.png", f"improve-{R1}-demo.webm", f"improve-{R1}.log"):
        put(f"bridge/review/{name}", "x")
    from guildery_gateway import delivery
    delivery.forget()
    yield
    for name in (f"improve-{R1}.md", f"improve-{R1}-mobile-390.png", f"improve-{R1}-demo.webm", f"improve-{R1}.log"):
        (HOME / f"bridge/review/{name}").unlink(missing_ok=True)
    EVENTS.unlink(missing_ok=True)
    (HOME / "bridge/inbox/processed/p1-go.md").unlink(missing_ok=True)
    (HOME / f"runtime/sessions/s-p1.json").unlink(missing_ok=True)
    (HOME / f"memory/log/proposals/{R1}.json").unlink(missing_ok=True)
    delivery.forget()


def rows(client):
    d = client.get(f"/api/card/{R1}").json()
    return [e for e in d["journal"] if e["kind"] == "other"]


def test_proof_files_are_journalled_with_their_kind_and_path(client):
    texts = {e["text"]: e["ref"] for e in rows(client)}
    assert texts[f"Preuve déposée : improve-{R1}.md (note)"] == f"bridge/review/improve-{R1}.md"
    assert f"Preuve déposée : improve-{R1}-mobile-390.png (image)" in texts and f"Preuve déposée : improve-{R1}-demo.webm (vidéo)" in texts
    assert not [t for t in texts if t.endswith(".log (log)") or ".log" in t]   # un fichier d'un autre genre n'est pas une preuve de la v1


def test_a_landed_study_has_its_report_in_the_journal(client):
    c = next(c for c in client.get("/api/state").json()["cards"] if c["task"] == R1)
    assert c["step"] == "delivered"
    assert {"Rapport d'étude livré : departments/ops/etude.md": "departments/ops/etude.md"}.items() <= {e["text"]: e.get("ref") for e in rows(client)}.items()


def test_a_card_without_screens_has_no_visual_section(client):
    assert "visual" not in client.get(f"/api/card/{R1}").json() and "card-visual" not in client.get("/api/state").json()["unavailable"]
