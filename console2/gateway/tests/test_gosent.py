"""T2 : l'étape « Go transmis » (go-sent). `building` ne reste que pour une vraie session `running` ; les autres états du `stage`
building de la v1 (Go transmis, en file, session échouée/perdue, appliquée pas encore dans main) sont go-sent."""
from collections import Counter

import pytest
from conftest import DAY, HOME, session

from test_commands import signed_in  # noqa: F401  (fixture : les écritures exigent une session)
from guildery_gateway.state import SOURCE

C1, F1, G1, H1, I1, J1 = (f"{DAY}-{x}1" for x in "cfghij")


def cards(client):
    return {c["task"]: c for c in client.get("/api/state").json()["cards"]}


def why(client, task):
    return [e["text"] for e in client.get(f"/api/card/{task}").json()["journal"] if e["kind"] == "other"]


def test_only_a_running_session_is_building(client):
    by = cards(client)
    assert by[C1]["step"] == "building" and by[C1]["session"] == "s-c1" and by[C1]["where"] == "local"
    for t in (F1, G1, H1, I1, J1):
        assert by[t]["step"] == "go-sent" and "where" not in by[t]


def test_a_go_sent_card_keeps_the_v1_why(client):
    assert why(client, G1) == ["Go en file : pool plein"]
    assert why(client, H1) == ["Go transmis : le maestro la fait appliquer"]
    assert why(client, I1) == ["Go en attente du maestro"]
    assert why(client, J1) == ["appliquée, pas encore dans main (bin/land) : le maestro vérifie"]
    assert why(client, F1) == ["application échouée : le maestro reprend"]
    assert why(client, C1)[0].startswith("application en cours depuis")   # l'étape building a aussi son why


def test_only_a_failed_run_blocks_a_card(client):
    by = cards(client)
    assert by[F1]["blocked"]["kind"] == "delivery"
    assert all("blocked" not in by[t] for t in (C1, G1, H1, I1, J1))   # en file ou transmis n'est pas un blocage


def test_go_sent_step_declares_its_wait_cause_and_is_between_verdict_and_building(client):
    steps = client.get("/api/state").json()["steps"]
    ids = [s["id"] for s in steps]
    assert ids.index("awaiting-verdict") < ids.index("go-sent") < ids.index("building")
    assert next(s for s in steps if s["id"] == "go-sent") == {"id": "go-sent", "label": "Go transmis", "waitCause": "governor"}


def test_same_numbers_as_the_v1_building_is_go_sent_plus_building(client):
    """Les nombres de conftest.build_state : 1 idée (B), 1 cadrée (A), 1 session qui tourne (C), 5 Go sans session qui tourne (F, G, H, I, J), 1 atterrie (D), 1 fermée (E)."""
    mine = Counter(c["step"] for c in client.get("/api/state").json()["cards"])
    assert mine["building"] == 1 and mine["go-sent"] == 5      # `building` de l'ancienne console = les deux : 6
    assert (mine["framing"], mine["awaiting-verdict"], mine["delivered"], mine["closed"]) == (1, 1, 1, 1)
    assert sum(mine.values()) == 10


@pytest.mark.parametrize("task", [G1, H1, I1, F1, J1])
def test_a_go_sent_card_is_already_decided(client, task, signed_in):
    from test_commands import gw, verdict, written
    c = gw()
    assert verdict(c, task, "validate").status_code == 409
    assert verdict(c, task, "adjust", "n").status_code == 409
    assert "déjà tranchée" in verdict(c, task, "validate").json()["error"]["message"]
    assert written() == []


def test_a_session_started_moves_the_card_from_go_sent_to_building(client):
    assert cards(client)[H1]["step"] == "go-sent"
    session("s-h1", f"improve-{DAY}-h1", "running", 1)
    try:
        c = cards(client)[H1]
        assert c["step"] == "building" and c["session"] == "s-h1" and c["where"] == "local"
        assert client.get("/api/state").json()["sessionsRunning"] == 2
    finally:
        (HOME / "runtime/sessions/s-h1.json").unlink()
