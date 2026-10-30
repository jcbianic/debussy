"""Lot 1 de la parité : les atterrissages (`land.*` de bin/land) servent `delivery`, `blocked` et le journal d'une carte.
Carte arrêtée = sa branche refusée ou retenue à l'atterrissage depuis le Go (le cas de 2026-10-05-d21)."""
import json

import pytest
from conftest import DAY, HOME, message, proposal, put, session, stamp

from guildery_gateway import landing

K1, K2, K3, K4 = (f"{DAY}-k{i}" for i in "1234")
EVENTS = HOME / "memory/log/events/landing-test.jsonl"


def ev(kind, pid, minutes_ago, **extra):
    return json.dumps({"ts": stamp(minutes_ago), "kind": kind, "slug": f"improve-{pid}", **extra})


@pytest.fixture(scope="module", autouse=True)
def cards():
    # K1 : Go, session finie, land.refused (rebase) -> arrêtée au Go transmis (d21)
    proposal(K1, "Carte K1")
    message("k1-go", {"from": "director", "proposal": K1, "answer": "go", "at": stamp(500)}, "Go.")
    session("s-k1", f"improve-{K1}", "done", 490, 480)
    # K2 : refusée (tests) puis atterrie -> livrée, l'arrêt est de l'histoire
    proposal(K2, "Carte K2")
    message("k2-go", {"from": "director", "proposal": K2, "answer": "go", "at": stamp(400)}, "Go.")
    session("s-k2a", f"improve-{K2}", "done", 390, 380)
    # K3 : retenue (chemins protégés) -> arrêtée
    proposal(K3, "Carte K3")
    message("k3-go", {"from": "director", "proposal": K3, "answer": "go", "at": stamp(300)}, "Go.")
    session("s-k3", f"improve-{K3}", "done", 290, 280)
    # K4 : refus ANTÉRIEUR au nouveau Go -> pas arrêtée (un nouveau Go relance)
    proposal(K4, "Carte K4")
    message("k4-go", {"from": "director", "proposal": K4, "answer": "go", "at": stamp(10)}, "Go.")
    EVENTS.write_text("\n".join([
        ev("land.refused", K1, 470, reason="conflict", detail="rebase on main conflicts in: bin/tick; resolve in /x/y (git rebase main), commit, rerun bin/land z", commits=[], files=[], checks=[]),
        ev("land.refused", K2, 370, reason="test", detail="bin/test ran 323 tests, 326 at the last land.ok", commits=["abc1234"], checks=["bash -n bin/x"]),
        ev("land.ok", K2, 360, commits=["def5678"], checks=["bash -n bin/x", "tests: 327 (80.5 s)"], landed=True),
        ev("land.held", K3, 270, reason="protected", detail="touches protected paths: bin/land", commits=["aaa0001"], checks=[]),
        ev("land.refused", K4, 100, reason="test", detail="bin/test failed", commits=[], checks=[]),
    ]) + "\n")
    landing.forget()
    yield
    for f in ("memory/log/events/landing-test.jsonl",):
        (HOME / f).unlink(missing_ok=True)
    for n in ("k1-go", "k2-go", "k3-go", "k4-go"):
        (HOME / f"bridge/inbox/processed/{n}.md").unlink(missing_ok=True)
    for s in ("s-k1", "s-k2a", "s-k3"):
        (HOME / f"runtime/sessions/{s}.json").unlink(missing_ok=True)
    for k in (K1, K2, K3, K4):
        (HOME / f"memory/log/proposals/{k}.json").unlink(missing_ok=True)
    landing.forget()


def card(client, t):
    return next(c for c in client.get("/api/state").json()["cards"] if c["task"] == t)


def detail(client, t):
    return client.get(f"/api/card/{t}").json()


def test_a_refused_branch_blocks_a_go_sent_card(client):
    c = card(client, K1)
    assert c["step"] == "go-sent"   # le nombre de la v1 ne bouge pas (§ 11)
    assert c["blocked"]["kind"] == "delivery"
    assert c["blocked"]["reason"] == "atterrissage refusé, conflit au rebase : rebase on main conflicts in: bin/tick"
    assert c["blocked"]["at"].endswith("Z")


def test_a_held_branch_blocks_too(client):
    assert card(client, K3)["blocked"]["reason"] == "atterrissage retenue pour revue : touches protected paths: bin/land"


def test_a_refusal_before_the_latest_go_blocks_nothing(client):
    assert "blocked" not in card(client, K4)


def test_a_landed_card_is_not_blocked_but_keeps_its_history(client):
    assert "blocked" not in card(client, K2)
    d = detail(client, K2)["delivery"]
    assert "stopped" not in d
    assert [l["outcome"] for l in d["landings"]] == ["refused", "succeeded"]
    refused, ok = d["landings"]
    assert (refused["before"], refused["after"]) == (326, 323) and refused["reason"].startswith("refusé, tests en échec : bin/test ran 323 tests")
    assert ok["tests"] == 327 and ok["branch"] == f"improve-{K2}" and "reason" not in ok


def test_delivery_section_of_a_stopped_card(client):
    d = detail(client, K1)["delivery"]
    assert d["goAt"].endswith("Z") and [i["iteration"] for i in d["iterations"]] == [1]
    assert d["iterations"][0]["branch"] == f"improve-{K1}" and "tests" not in d["iterations"][0]
    assert d["stopped"]["reason"] == card(client, K1)["blocked"]["reason"]
    assert d["landings"][0]["outcome"] == "refused"


def test_journal_says_the_refusal(client):
    rows = [e for e in detail(client, K1)["journal"] if e["kind"] == "landing"]
    assert not [e for e in detail(client, K1)["journal"] if e["kind"] == "other"]   # le « le maestro vérifie » de la v1 serait faux
    assert [r["text"] for r in rows] == ["Atterrissage refusé, conflit au rebase : rebase on main conflicts in: bin/tick"]
    held = [e for e in detail(client, K3)["journal"] if e["kind"] == "landing"]
    assert held[0]["ref"] == "aaa0001"


def test_a_card_without_go_has_no_delivery(client):
    first = next(c["task"] for c in client.get("/api/state").json()["cards"] if c["step"] == "awaiting-verdict")
    assert "delivery" not in detail(client, first)


def test_rev_changes_with_a_new_landing_event(client):
    before = card(client, K1)["rev"]
    with EVENTS.open("a") as f:
        f.write(ev("land.refused", K1, 1, reason="test", detail="again", commits=[], checks=[]) + "\n")
    after = card(client, K1)
    assert after["rev"] != before and after["blocked"]["reason"].startswith("atterrissage refusé, tests en échec : again")
