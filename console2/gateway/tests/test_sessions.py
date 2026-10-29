"""T1 : /api/sessions, /api/session/:id et /api/card/:id sur l'état factice. Seules les sessions improve-<id> sont exposées."""
import json
import re

from conftest import DAY, HOME, session

C1, D1, F1, G1, J1 = (f"{DAY}-{x}1" for x in "cdfgj")


def sessions(client):
    return client.get("/api/sessions").json()["sessions"]


def test_only_improve_sessions_are_listed_and_mapped(client):
    rows = sessions(client)
    by = {r["id"]: r for r in rows}
    assert set(by) == {"s-c1", "s-d1", "s-f1", "s-j1"}   # ni le governor, ni rien d'autre
    c = by["s-c1"]
    assert c["task"] == C1 and c["role"] == "build" and c["state"] == "running" and c["where"] == "local" and c["context"] == "self"
    assert c["startedAt"].endswith("Z") and "finishedAt" not in c and "durationMs" not in c and c["model"] == "claude-sonnet-5-5"
    assert by["s-d1"]["state"] == "done" and 20 * 60_000 < by["s-d1"]["durationMs"] < 40 * 60_000
    assert by["s-f1"]["state"] == "failed" and by["s-f1"]["error"] == "session échouée"
    assert all("usage" not in r for r in rows)   # le contrat veut des jetons : Guildery ne journalise que le coût
    assert [r["startedAt"] for r in rows] == sorted((r["startedAt"] for r in rows), reverse=True)


def test_lost_and_stopped_are_failed_and_other_statuses_are_not_listed(client):
    session("s-lost", f"improve-{DAY}-zz1", "lost", 200, 190)
    session("s-stop", f"improve-{DAY}-zz2", "stopped", 190, 180)
    session("s-odd", f"improve-{DAY}-zz3", "weird", 170, 160)
    try:
        by = {r["id"]: r for r in sessions(client)}
        assert by["s-lost"]["state"] == "failed" and by["s-lost"]["error"] == "session perdue"
        assert by["s-stop"]["state"] == "failed" and by["s-stop"]["error"] == "session arrêtée"
        assert "s-odd" not in by
    finally:
        for n in ("s-lost", "s-stop", "s-odd"):
            (HOME / f"runtime/sessions/{n}.json").unlink()


def test_the_running_counter_never_disagrees_with_the_list(client):
    snap = client.get("/api/state").json()
    running = [r for r in sessions(client) if r["state"] == "running"]
    assert snap["sessionsRunning"] == len(running) == 1
    assert snap["sessionsWhere"] == {"local": 1, "cloud": 0}
    assert sum(1 for c in snap["cards"] if c["step"] == "building") == len(running)


def test_the_list_is_capped_at_50_but_always_holds_the_running_ones(client):
    names = []
    for i in range(60):
        n = f"s-old{i}"
        session(n, f"improve-{DAY}-old{i}", "done", 5000 + i, 4000 + i)
        names.append(n)
    session("s-oldrun", f"improve-{DAY}-oldrun", "running", 9000)   # la plus ancienne de toutes, mais en cours
    try:
        rows = sessions(client)
        assert len(rows) == 50 and "s-oldrun" in {r["id"] for r in rows}
        assert client.get("/api/state").json()["sessionsRunning"] == 2 == sum(r["state"] == "running" for r in rows)
        assert client.get("/api/session/s-old59").status_code == 200   # hors liste, mais le détail existe
    finally:
        for n in [*names, "s-oldrun"]:
            (HOME / f"runtime/sessions/{n}.json").unlink()


def test_session_detail_has_events_and_the_cost_but_no_secret(client):
    d = client.get("/api/session/s-c1").json()
    assert d["id"] == "s-c1" and [e["kind"] for e in d["events"]] == ["started", "usage"]
    assert d["events"][1]["text"] == "coût 0.42 USD en 7 tours"
    text = json.dumps(d)
    assert "secret" not in text and "transcript" not in text and "/secret" not in text
    f = client.get("/api/session/s-f1").json()
    assert [e["kind"] for e in f["events"]] == ["started", "finished", "error"]


def test_unknown_or_non_improve_sessions_are_404(client):
    assert client.get("/api/session/nope").status_code == 404
    assert client.get("/api/session/s-gov").status_code == 404   # le governor n'est pas exposé
    assert client.get("/api/card/nope").status_code == 404


# ── le détail de carte ──
def detail(client, task):
    r = client.get(f"/api/card/{task}")
    assert r.status_code == 200
    return r.json()


def steps(d):
    return {s["id"]: s for s in d["steps"]}


def test_card_detail_of_a_building_card(client):
    d = detail(client, C1)
    card = next(c for c in client.get("/api/state").json()["cards"] if c["task"] == C1)
    assert d["task"] == C1 and d["rev"] == card["rev"] and re.fullmatch(r"[0-9a-f]{16}", d["rev"])
    assert d["description"] == f"problème de {C1}"
    assert [s["id"] for s in d["steps"]] == ["framing", "awaiting-verdict", "go-sent", "building", "delivered"]
    st = steps(d)
    assert st["building"]["status"] == "now" and st["building"]["passes"][0].keys() == {"enteredAt"}   # ouvert : sans sortie
    assert st["go-sent"]["status"] == "done" and st["go-sent"]["waitCause"] == "governor"
    assert st["awaiting-verdict"]["status"] == "done" and st["delivered"]["status"] == "planned" and st["delivered"]["passes"] == []
    assert st["building"]["ms"] >= 29 * 60_000
    assert [n["id"] for n in d["sessions"]["nodes"]] == ["s-c1"] and d["sessions"]["nodes"][0]["state"] == "running"
    assert d["sessions"]["edges"] == []
    for absent in ("usage", "diff", "metrics", "questions", "pistes", "comments", "thread", "visual", "postmortem", "testQueue", "delivery", "deliveryMs"):
        assert absent not in d


def test_card_detail_of_a_failed_run_goes_back_to_go_sent(client):
    d = detail(client, F1)
    st = steps(d)
    assert st["go-sent"]["status"] == "now" and len(st["go-sent"]["passes"]) == 2   # Go -> début de session, puis échec -> reprise
    assert "leftAt" not in st["go-sent"]["passes"][1]
    assert st["building"]["status"] == "done" and len(st["building"]["passes"]) == 1 and "leftAt" in st["building"]["passes"][0]
    why = [e for e in d["journal"] if e["kind"] == "other"]
    assert [e["text"] for e in why] == ["application échouée : le maestro reprend"] and why[0]["step"] == "go-sent"


def test_card_detail_of_a_delivered_card_has_delivery_ms_and_no_open_step(client):
    d = detail(client, D1)
    assert 0 < d["deliveryMs"] < 3 * 3600_000
    st = steps(d)
    assert st["delivered"]["status"] == "done" and all(s["status"] == "done" for s in d["steps"])
    assert all("leftAt" in p for s in d["steps"] for p in s["passes"])   # rien n'est ouvert sur une carte terminée
    assert any(e["kind"] == "landing" for e in d["journal"]) and any(e["text"] == "Go donné" for e in d["journal"])


def test_card_detail_of_awaiting_closed_and_framing_cards(client):
    a = detail(client, f"{DAY}-a1")
    assert steps(a)["awaiting-verdict"]["status"] == "now" and steps(a)["awaiting-verdict"]["humanWaitMs"] == steps(a)["awaiting-verdict"]["ms"]
    assert [s["id"] for s in a["steps"]][-3:] == ["go-sent", "building", "delivered"] and steps(a)["building"]["status"] == "planned"
    e = detail(client, f"{DAY}-e1")
    assert [s["id"] for s in e["steps"]] == ["framing", "awaiting-verdict", "closed"] and steps(e)["closed"]["status"] == "done"
    assert [x["text"] for x in e["journal"] if x["kind"] == "verdict"] == ["Carte fermée : pas utile"]
    b = detail(client, f"{DAY}-b1")
    assert steps(b)["framing"]["status"] == "now" and b["journal"][0]["text"] == "Idée déposée"


def test_journal_ids_are_stable_and_unique(client):
    j = detail(client, F1)["journal"]
    assert len({e["id"] for e in j}) == len(j) and all(re.fullmatch(r".+Z:[a-z]+:\d+", e["id"]) for e in j)
    assert j == detail(client, F1)["journal"]
