"""T2 : l'étape « Go transmis » (go-sent). Une carte orchestrée dont le Go est donné est `building` seulement tant que la session de son orchestrateur
(`card-<id>`) tourne ; sans elle, elle est go-sent, et « calée » (bloquée : « Relancer » reprend sa session). Une archive (sans journal) n'est jamais ni l'un ni l'autre."""
from collections import Counter

from conftest import DAY, HOME, arm, session

C1, F1, H1 = (f"{DAY}-{x}1" for x in "cfh")


def cards(client):
    return {c["task"]: c for c in client.get("/api/state").json()["cards"]}


def why(client, task):
    return [e["text"] for e in client.get(f"/api/card/{task}").json()["journal"] if e["kind"] == "other"]


def test_only_a_running_orchestrator_is_building(client):
    arm(C1, "go")
    arm(H1, "go")
    session("s-c1o", f"card-{C1}", "running", 30)
    try:
        by = cards(client)
        assert by[C1]["step"] == "building" and by[C1]["session"] == "s-c1o" and by[C1]["where"] == "local"
        assert by[H1]["step"] == "go-sent" and "where" not in by[H1] and "session" not in by[H1]
    finally:
        (HOME / "runtime/sessions/s-c1o.json").unlink()


def test_a_go_sent_card_says_why_it_is_stuck_and_a_building_one_says_its_phase(client):
    arm(C1, "go")
    arm(H1, "go")
    session("s-c1o", f"card-{C1}", "running", 30)
    try:
        assert why(client, H1) == ["calée : l'orchestrateur ne tourne plus"]
        assert why(client, C1) == ["construction"]
    finally:
        (HOME / "runtime/sessions/s-c1o.json").unlink()


def test_only_a_card_whose_orchestrator_stopped_is_blocked(client):
    arm(C1, "go")
    arm(H1, "go")
    arm(F1, "go")
    session("s-c1o", f"card-{C1}", "running", 30)
    session("s-f1o", f"card-{F1}", "failed", 20, 15)
    try:
        by = cards(client)
        assert "blocked" not in by[C1]
        assert by[H1]["blocked"] == {"kind": "delivery", "reason": "calée : l'orchestrateur ne tourne plus", "at": by[H1]["blocked"]["at"]}
        assert by[F1]["blocked"]["kind"] == "delivery" and by[F1]["blocked"]["reason"] == "calée : l'orchestrateur ne tourne plus"
    finally:
        for s in ("s-c1o", "s-f1o"):
            (HOME / f"runtime/sessions/{s}.json").unlink()


def test_go_sent_step_declares_its_wait_cause_and_is_between_verdict_and_building(client):
    steps = client.get("/api/state").json()["steps"]
    ids = [s["id"] for s in steps]
    assert ids.index("awaiting-verdict") < ids.index("go-sent") < ids.index("building")
    assert next(s for s in steps if s["id"] == "go-sent") == {"id": "go-sent", "label": "Go transmis", "waitCause": "governor"}


def test_an_archive_is_never_go_sent_or_building(client):
    """Les cartes de conftest.build_state sont d'avant : A (cadrée, que le Go arme encore), D (livrée), les huit autres fermées."""
    mine = Counter(c["step"] for c in client.get("/api/state").json()["cards"])
    assert mine["building"] == mine["go-sent"] == mine["delivering"] == mine["framing"] == 0
    assert (mine["awaiting-verdict"], mine["delivered"], mine["closed"]) == (1, 1, 8)
    assert sum(mine.values()) == 10


def test_a_session_started_moves_the_card_from_go_sent_to_building(client):
    arm(H1, "go")
    assert cards(client)[H1]["step"] == "go-sent"
    session("s-h1", f"card-{H1}", "running", 1)
    try:
        c = cards(client)[H1]
        assert c["step"] == "building" and c["session"] == "s-h1" and c["where"] == "local"
        assert client.get("/api/state").json()["sessionsRunning"] == 2
    finally:
        (HOME / "runtime/sessions/s-h1.json").unlink()
