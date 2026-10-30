"""Lot 4 de la parité : coût dans le journal, métriques (taille du changement et coût, référence = médiane des 20 dernières livrées),
post-mortem « à écrire » (le déterministe seulement)."""
import json
import shutil
import subprocess

import pytest
from conftest import DAY, HOME, message, proposal, put, stamp

from guildery_gateway import diffs, landing, metrics
from guildery_gateway.sessions import cost_text

P = [f"{DAY}-n{i}" for i in range(1, 8)]   # 7 cartes livrées ; P[6] est la plus grosse
EVENTS = HOME / "memory/log/events/metrics-test.jsonl"


def git(*args):
    return subprocess.run(["git", "-C", str(HOME), "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture(scope="module", autouse=True)
def delivered():
    git("init", "-q")
    events = []
    for i, pid in enumerate(P):
        n = 40 if i == 6 else 2   # lignes ajoutées
        rel = f"code/f{i}.txt"
        put(rel, "".join(f"l{k}\n" for k in range(n)))
        git("add", "code")
        git("commit", "-q", "-m", f"carte {i}")
        head = git("rev-parse", "--short", "HEAD")
        proposal(pid, f"Carte {i}", expected_effect="Un effet attendu." if i != 2 else "")
        message(f"{pid}-go", {"from": "director", "proposal": pid, "answer": "go", "at": stamp(1000 - 100 * i)}, "Go.")
        put(f"runtime/sessions/s-{pid}.json", json.dumps({"id": f"s-{pid}", "role": f"improve-{pid}", "status": "done", "started_at": stamp(990 - 100 * i), "ended_at": stamp(980 - 100 * i),
                                                           **({"cost_usd": 2.5 if i == 6 else 0.5, "turns": 40} if i != 3 else {})}))
        events.append({"ts": stamp(970 - 100 * i), "kind": "land.ok", "slug": f"improve-{pid}", "commits": [head], "landed": True, "checks": []})
    EVENTS.write_text("\n".join(json.dumps(e) for e in events) + "\n")
    landing.forget()
    diffs._CACHE.clear()
    yield
    shutil.rmtree(HOME / ".git", ignore_errors=True)
    shutil.rmtree(HOME / "code", ignore_errors=True)
    EVENTS.unlink(missing_ok=True)
    for pid in P:
        for f in (f"bridge/inbox/processed/{pid}-go.md", f"runtime/sessions/s-{pid}.json", f"memory/log/proposals/{pid}.json"):
            (HOME / f).unlink(missing_ok=True)
    landing.forget()
    diffs._CACHE.clear()


def detail(client, pid):
    return client.get(f"/api/card/{pid}").json()


def by_id(d):
    return {m["id"]: m for m in d["metrics"]}


def test_every_card_is_delivered(client):
    assert {c["step"] for c in client.get("/api/state").json()["cards"] if c["task"] in P} == {"delivered"}


def test_metrics_compare_to_the_median_of_delivered_cards(client):
    m = by_id(detail(client, P[6]))
    assert set(m) == {"files", "added", "removed", "cost"}
    assert m["added"]["value"] == 40 and m["added"]["reference"] == 2.0 and m["added"]["state"] == "bad"   # 41 > 3 x 2
    assert m["cost"]["value"] == 2.5 and m["cost"]["unit"] == "$" and m["cost"]["reference"] == 0.5 and m["cost"]["state"] == "bad"
    assert all(x["direction"] == "lower" for x in m.values())
    small = by_id(detail(client, P[0]))
    assert small["added"]["state"] == "ok" and small["cost"]["state"] == "ok"


def test_warn_between_one_and_a_half_and_three_times():
    assert [metrics.state_of(v, 10) for v in (15, 15.1, 30, 30.1)] == ["ok", "warn", "warn", "bad"]
    assert metrics.state_of(5, None) == "ok" and metrics.state_of(5, 0) == "ok"


def test_no_reference_under_five_cards(client, monkeypatch):
    monkeypatch.setattr(metrics, "MIN_CARDS", 99)
    assert all("reference" not in m and m["state"] == "ok" for m in detail(client, P[6])["metrics"])


def test_a_card_without_cost_in_the_log_has_no_cost_metric(client):
    assert "cost" not in by_id(detail(client, P[3]))   # jamais un coût supposé


def test_a_card_without_anything_measurable_has_no_metrics(client):
    first = next(c["task"] for c in client.get("/api/state").json()["cards"] if c["step"] == "awaiting-verdict")
    assert "metrics" not in detail(client, first)


def test_postmortem_is_to_write_with_the_deterministic_part_only(client):
    pm = detail(client, P[6])["postmortem"]
    assert pm["status"] == "à écrire" and pm["expected"] == "Un effet attendu." and pm["costUsd"] == 2.5 and pm["deliveryMs"] > 0
    assert not {"outcome", "observed", "wentWell", "toImprove", "followups", "recordedAt", "targetDeliveryMs"} & pm.keys()
    assert "expected" not in detail(client, P[2])["postmortem"]   # un cadrage sans effet attendu n'en invente pas
    assert "costUsd" not in detail(client, P[3])["postmortem"]


def test_postmortem_only_for_a_delivered_card(client):
    first = next(c["task"] for c in client.get("/api/state").json()["cards"] if c["step"] == "awaiting-verdict")
    assert "postmortem" not in detail(client, first)


def test_features_are_served(client):
    u = client.get("/api/state").json()["unavailable"]
    assert "card-metrics" not in u and "card-postmortem" not in u and "card-usage" in u   # les jetons ne sont pas journalisés


def test_journal_gives_the_cost_and_turns_of_a_session(client):
    texts = [e["text"] for e in detail(client, P[6])["journal"] if e["kind"] == "session"]
    assert texts == ["Session démarrée", "Session terminée · 2,50 $ · 40 tours"]
    assert [e["text"] for e in detail(client, P[3])["journal"] if e["kind"] == "session"] == ["Session démarrée", "Session terminée"]


def test_cost_text_never_supposes():
    assert cost_text({}) == "" and cost_text({"cost_usd": True, "turns": True}) == ""
    assert cost_text({"cost_usd": 0.5}) == "0,50 $" and cost_text({"turns": 1}) == "1 tour"
