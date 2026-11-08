"""La livraison d'une carte : `card.delivered` (ou l'ancien `land.ok`) (écrit par l'agent de la carte, `card <id> delivered`) sert `delivery` ; les anciens `land.refused` / `land.held`
(plus écrits) se lisent sans planter et ne bloquent rien."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from conftest import DAY, HOME, arm, proposal, session, stamp

from guildery_gateway import delivery

K1, K2, K3, K4 = (f"{DAY}-k{i}" for i in "1234")
EVENTS = HOME / "memory/log/events/delivery-test.jsonl"


def ev(kind, pid, minutes_ago, **extra):
    return json.dumps({"ts": stamp(minutes_ago), "kind": kind, "slug": f"improve-{pid}", **extra})


@pytest.fixture(scope="module", autouse=True)
def cards():
    # K1 : Go, un ancien land.refused -> rien ne la bloque ; K2 : ancien refus puis livrée par sa carte ; K3 : ancien land.held ; K4 : Go, session qui tourne
    proposal(K1, "Carte K1")
    arm(K1, "go")
    proposal(K2, "Carte K2")
    arm(K2, "built")
    proposal(K3, "Carte K3")
    arm(K3, "go")
    proposal(K4, "Carte K4")
    arm(K4, "go", go_at=datetime.now(ZoneInfo("Europe/Paris")).replace(microsecond=0).isoformat())
    session("s-k4", f"card-{K4}", "running", 1)   # son orchestrateur tourne
    EVENTS.write_text("\n".join([
        ev("land.refused", K1, 470, reason="conflict", detail="rebase on main conflicts in: bin/tick", commits=[], files=[], checks=[]),
        ev("land.refused", K2, 370, reason="test", detail="bin/test failed", commits=["abc1234"], checks=[]),
        ev("card.delivered", K2, 360, card=K2, ref="def5678"),
        ev("land.held", K3, 270, reason="protected", detail="touches protected paths", commits=["aaa0001"], checks=[]),
    ]) + "\n")
    delivery.forget()
    yield
    for f in ("memory/log/events/delivery-test.jsonl",):
        (HOME / f).unlink(missing_ok=True)
    (HOME / "runtime/sessions/s-k4.json").unlink(missing_ok=True)
    for k in (K1, K2, K3, K4):
        (HOME / f"memory/log/proposals/{k}.json").unlink(missing_ok=True)
        (HOME / f"memory/log/cards/{k}.jsonl").unlink(missing_ok=True)
    delivery.forget()


def card(client, t):
    return next(c for c in client.get("/api/state").json()["cards"] if c["task"] == t)


def detail(client, t):
    return client.get(f"/api/card/{t}").json()


def test_old_refusals_and_holds_block_nothing(client):
    for k in (K1, K3, K4):
        c = card(client, k)
        assert "delivering" not in c
        assert "livraison" not in (c.get("blocked") or {}).get("reason", "")
        assert not [e for e in detail(client, k)["journal"] if e["kind"] == "delivery"]


def test_delivery_section_has_the_go_and_nothing_of_the_lander(client):
    d = detail(client, K1)["delivery"]
    assert d["goAt"].endswith("Z") and d["iterations"] == []
    assert "landings" not in d and "stopped" not in d


def test_a_card_without_go_has_no_delivery(client):
    first = next(c["task"] for c in client.get("/api/state").json()["cards"] if c["step"] == "awaiting-verdict")
    assert "delivery" not in detail(client, first)


def test_rev_changes_with_a_new_delivered_event(client):
    before = card(client, K1)["rev"]
    with EVENTS.open("a") as f:
        f.write(ev("land.ok", K1, 1, by="card", ref="abc1234") + "\n")
    assert card(client, K1)["rev"] != before
