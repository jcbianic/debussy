"""Lot 3 de la parité : le fil de la carte = la conversation `proposal-<id>` (idée, réponses d'AIOps) et les verdicts du Director."""
import pytest
from conftest import DAY, HOME, message, proposal, stamp

T1, T2 = f"{DAY}-m1", f"{DAY}-m2"
TAIL = "\n\n— Idée déposée sur le tableau Auto-amélioration"


@pytest.fixture(scope="module", autouse=True)
def cards():
    names = []

    def msg(name, meta, body):
        message(name, meta, body)
        names.append(name)
    proposal(T1, "Carte M1")
    msg("m1-idea", {"from": "director", "idea": T1, "thread": f"proposal-{T1}", "at": stamp(300)}, "Je voudrais un rail." + TAIL)
    msg("m1-ops", {"from": "ops", "thread": f"proposal-{T1}", "at": stamp(290)}, "Cadrée : un rail sticky.")
    msg("m1-reframe", {"from": "director", "proposal": T1, "answer": "reframe", "thread": "dept-governor-x", "at": stamp(280)}, "Reprends.\n\nNote : plus court")
    msg("m1-go", {"from": "director", "proposal": T1, "answer": "go", "thread": "dept-governor-x", "at": stamp(270)}, "Amélioration… **Go.** Fais-la appliquer")
    proposal(T2, "Carte M2")   # cadrée, aucun message
    yield
    for n in names:
        (HOME / f"bridge/inbox/processed/{n}.md").unlink(missing_ok=True)
    for t in (T1, T2):
        (HOME / f"memory/log/proposals/{t}.json").unlink(missing_ok=True)


def detail(client, t):
    return client.get(f"/api/card/{t}").json()


def test_the_thread_is_the_conversation_and_the_verdicts(client):
    th = detail(client, T1)["thread"]
    assert [(e["from"], e["kind"]) for e in th] == [("humain", "message"), ("agent", "message"), ("humain", "verdict"), ("humain", "verdict")]
    assert th[0]["text"] == "Je voudrais un rail."   # sans la queue « Idée déposée sur le tableau »
    assert th[1]["text"] == "Cadrée : un rail sticky."
    assert th[2]["text"] == "Recadrage demandé : plus court" and th[3]["text"] == "Go donné"   # pas le gabarit du message au governor
    assert [e["at"] for e in th] == sorted(e["at"] for e in th) and th[0]["at"].endswith("Z")
    assert len({e["id"] for e in th}) == 4


def test_a_card_without_messages_has_no_thread(client):
    assert "thread" not in detail(client, T2)


def test_the_feature_is_served_and_nothing_is_writable(client):
    s = client.get("/api/state").json()
    assert "card-thread" not in s["unavailable"] and s["capabilities"] == ["verdict", "close", "problem", "later", "comment", "retry", "answer", "answers", "message"]


def test_rev_follows_the_thread(client):
    before = next(c["rev"] for c in client.get("/api/state").json()["cards"] if c["task"] == T2)
    message("m2-ops", {"from": "ops", "thread": f"proposal-{T2}", "at": stamp(5)}, "Une réponse.")
    try:
        after = next(c["rev"] for c in client.get("/api/state").json()["cards"] if c["task"] == T2)
        assert after != before and detail(client, T2)["thread"][0]["text"] == "Une réponse."
    finally:
        (HOME / "bridge/inbox/processed/m2-ops.md").unlink()


def test_long_messages_are_clipped(client):
    message("m2-long", {"from": "ops", "thread": f"proposal-{T2}", "at": stamp(4)}, "x" * 5000)
    try:
        t = detail(client, T2)["thread"][-1]["text"]
        assert len(t) == 2001 and t.endswith("…")
    finally:
        (HOME / "bridge/inbox/processed/m2-long.md").unlink()
