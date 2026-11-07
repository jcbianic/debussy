"""card-usage (proposition 2026-10-31-d13) : `.usage` que bin/guildery _finish écrit dans l'enregistrement d'une session passe sur
SessionView et sur son nœud ; la fiche porte `usage` = {total, bySession} dès qu'une session de la carte en a un. Une session sans
`usage` (finie avant, ou illisible) n'en a pas, et une carte dont aucune session n'en a garde le coût seul : jamais des jetons à zéro."""
import json

import pytest
from conftest import DAY, HOME, message, proposal, put, stamp

U1, U2 = f"{DAY}-u1", f"{DAY}-u2"
A = {"in": 200, "out": 4000, "cacheRead": 90000, "cacheWrite": 1500, "costUsd": 1.25, "turns": 12,
     "models": {"claude-opus-5-5": {"costUsd": 1.25, "in": 200, "out": 4000}}}
B = {"in": 10, "out": 600, "cacheRead": 5000, "cacheWrite": 300, "costUsd": 0.5,
     "models": {"claude-opus-5-5": {"costUsd": 0.25, "in": 6, "out": 400}, "claude-sonnet-5-5": {"costUsd": 0.25, "in": 4, "out": 200}}}
SESSIONS = {   # id -> (carte, minutes depuis le début, champs de l'enregistrement)
    "s-u1a": (U1, 300, {"cost_usd": 1.25, "turns": 12, "usage": A}),
    "s-u1b": (U1, 200, {"cost_usd": 0.5, "turns": 3, "usage": B}),
    "s-u1c": (U1, 150, {"cost_usd": 0.75, "turns": 5}),                                    # finie avant l'atterrissage : coût seul
    "s-u1d": (U1, 120, {"cost_usd": 0.1, "turns": 1, "usage": {"in": 1, "out": 2, "costUsd": 0.1}}),   # illisible : sans cacheRead
    "s-u2a": (U2, 100, {"cost_usd": 2.0, "turns": 9}),
}


@pytest.fixture(scope="module", autouse=True)
def cards():
    made = []
    for pid in (U1, U2):
        proposal(pid, f"Carte {pid}")
        message(f"{pid}-go", {"from": "director", "proposal": pid, "answer": "go", "at": stamp(400)}, "Go.")
        made += [HOME / f"memory/log/proposals/{pid}.json", HOME / f"bridge/inbox/processed/{pid}-go.md"]
    for sid, (pid, t0, rec) in SESSIONS.items():
        made.append(put(f"runtime/sessions/{sid}.json", json.dumps({"id": sid, "role": f"improve-{pid}", "status": "done",
                                                                      "started_at": stamp(t0), "ended_at": stamp(t0 - 30), **rec})))
    yield
    for p in made:
        p.unlink()


def detail(client, pid):
    return client.get(f"/api/card/{pid}").json()


def test_each_session_gives_its_usage(client):
    by = {r["id"]: r for r in client.get("/api/sessions").json()["sessions"]}
    assert by["s-u1a"]["usage"] == A and by["s-u1b"]["usage"] == B
    assert "usage" not in by["s-u1c"] and "usage" not in by["s-u1d"] and "usage" not in by["s-u2a"]
    assert client.get("/api/session/s-u1a").json()["usage"] == A


def test_the_card_sums_its_sessions_and_keeps_each_one(client):
    d = detail(client, U1)
    nodes = {n["id"]: n for n in d["sessions"]["nodes"]}
    assert nodes["s-u1a"]["usage"] == A and nodes["s-u1b"]["usage"] == B
    assert "usage" not in nodes["s-u1c"] and "usage" not in nodes["s-u1d"]
    assert d["usage"]["bySession"] == {"s-u1a": A, "s-u1b": B}   # clé = SessionNodeView.id
    assert d["usage"]["total"] == {"in": 210, "out": 4600, "cacheRead": 95000, "cacheWrite": 1800, "costUsd": 1.75, "turns": 12,
                                   "models": {"claude-opus-5-5": {"costUsd": 1.5, "in": 206, "out": 4400},
                                              "claude-sonnet-5-5": {"costUsd": 0.25, "in": 4, "out": 200}}}
    # La console fait les totaux de la fiche (en-tête, bande d'étapes) à partir des étapes : l'étape des sessions porte le même total.
    steps = {s["id"]: s.get("usage") for s in d["steps"]}
    assert steps.pop("building") == d["usage"]["total"] and not any(steps.values())


def test_a_card_without_tokens_keeps_its_cost_only(client):
    d = detail(client, U2)
    assert "usage" not in d and all("usage" not in n for n in d["sessions"]["nodes"]) and all("usage" not in s for s in d["steps"])
    assert [e["text"] for e in d["journal"] if e["kind"] == "session"][-1] == "Session terminée · 2,00 $ · 9 tours"
