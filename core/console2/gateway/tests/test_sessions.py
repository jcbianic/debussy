"""T1 : /api/sessions, /api/session/:id, /api/session/:id/thread et /api/card/:id sur l'état factice. Seules les sessions improve-<id> sont exposées."""
import json
import os
import re
import time

from conftest import DAY, HOME, arm, proposal, put, session, stamp
from guildery_gateway import sessions as sess_mod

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


# ── la session de cadrage d'une carte (proposition 2026-11-04-d5) ──
def framing_session(sid: str, role: str, status: str, thread: str | None, started: int, ended: int | None = None):
    session(sid, role, status, started, ended)
    path = HOME / f"runtime/sessions/{sid}.json"
    path.write_text(json.dumps({**json.loads(path.read_text()), **({"thread": thread} if thread else {})}))


def test_a_running_framing_session_is_the_card_s_cadrage_session_and_only_while_it_runs(client):
    B1 = f"{DAY}-b1"
    framing_session("s-fr", "dept-ops", "running", f"proposal-{B1}", 2)
    framing_session("s-frgov", "governor", "running", f"proposal-{DAY}-a1-20261104-165300", 1)   # suffixe de tick ôté
    framing_session("s-frdone", "dept-ops", "done", f"proposal-{B1}", 30, 29)   # un cadrage fini n'est pas servi
    framing_session("s-other", "dept-ops", "running", "dept-ops-20261104-165000", 3)   # un autre fil : jamais rattaché
    framing_session("s-nothread", "dept-ops", "running", None, 3)
    try:
        by = {r["id"]: r for r in sessions(client)}
        fr = by["s-fr"]
        assert fr["task"] == B1 and fr["role"] == "cadrage" and fr["profile"] == "cadrage" and fr["state"] == "running"
        assert fr["stepAtStart"] == "framing" and fr["context"] == "self"
        assert by["s-frgov"]["task"] == f"{DAY}-a1" and by["s-frgov"]["role"] == "cadrage"
        assert not {"s-frdone", "s-other", "s-nothread", "s-gov"} & set(by)
        assert by["s-c1"]["role"] == "build" and by["s-c1"]["task"] == C1   # la construction ne change pas
        snap = client.get("/api/state").json()
        assert snap["sessionsRunning"] == sum(r["state"] == "running" for r in by.values()) == 3   # le compteur suit la liste
        assert client.get("/api/session/s-fr").json()["role"] == "cadrage"
        for sid in ("s-frdone", "s-other", "s-nothread"):
            assert client.get(f"/api/session/{sid}").status_code == 404
        assert [n["id"] for n in detail(client, B1)["sessions"]["nodes"]] == []   # pas un nœud de construction
    finally:
        for n in ("s-fr", "s-frgov", "s-frdone", "s-other", "s-nothread"):
            (HOME / f"runtime/sessions/{n}.json").unlink()


def test_a_running_orchestrator_is_its_card_s_session_and_only_while_it_runs(client):
    proposal(f"{DAY}-o1", "Carte orchestrée")   # la carte existe : son détail se lit, sans nœud de session
    session("s-orch", f"card-{DAY}-o1", "running", 2)
    session("s-orchdone", f"card-{DAY}-o2", "done", 30, 29)   # un orchestrateur fini n'est pas servi
    session("s-orchbare", "card-", "running", 3)   # pas d'id derrière « card- » : aucune carte
    try:
        rows = sessions(client)
        by = {r["id"]: r for r in rows}
        o = by["s-orch"]
        assert o["task"] == f"{DAY}-o1" and o["role"] == "autre" and o["profile"] == "orchestration"
        assert o["state"] == "running" and o["context"] == "self" and "stepAtStart" not in o
        assert not {"s-orchdone", "s-orchbare"} & set(by)
        assert by["s-c1"]["role"] == "build" and by["s-c1"]["task"] == C1   # la construction ne change pas
        assert client.get("/api/session/s-orch").status_code == 200
        assert client.get("/api/session/s-orchdone").status_code == 404
        assert client.get("/api/state").json()["sessionsRunning"] == sum(r["state"] == "running" for r in rows) == 2
        assert detail(client, f"{DAY}-o1")["sessions"]["nodes"] == []   # task_of() reste improve seulement
    finally:
        for n in ("s-orch", "s-orchdone", "s-orchbare"):
            (HOME / f"runtime/sessions/{n}.json").unlink()
        (HOME / f"memory/log/proposals/{DAY}-o1.json").unlink()


def test_an_improve_session_stays_build_whatever_its_thread(client):
    framing_session("s-imp", f"improve-{DAY}-zz9", "running", f"proposal-{DAY}-b1", 4)
    try:
        r = next(r for r in sessions(client) if r["id"] == "s-imp")
        assert r["task"] == f"{DAY}-zz9" and r["role"] == "build" and r["stepAtStart"] == "building"
    finally:
        (HOME / "runtime/sessions/s-imp.json").unlink()


# ── le fil d'une session (écart local n° 2) ──
T_ID, T_GOV = "0b5e7a1c-0000-4000-8000-00000000d015", "0b5e7a1c-0000-4000-8000-0000000060f0"


def omp_line(role: str, content, at: str | None = "2026-10-31T22:47:06.042Z", **extra) -> str:
    return json.dumps({"type": "message", **({"timestamp": at} if at else {}), "message": {"role": role, "content": content, **extra}}) + "\n"


def omp_session(sid: str, role: str, status: str, lines: list[str]):
    """Un enregistrement omp qui nomme son transcript (`transcript`), comme bin/guildery l'écrit ; le transcript sous l'état factice."""
    path = HOME / f"transcripts/{sid}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(lines))
    put(f"runtime/sessions/{sid}.json", json.dumps({"id": sid, "role": role, "status": status, "started_at": "2026-10-31T23:47:04+01:00",
                                                    "agent": "omp", "session": sid, "transcript": str(path)}))
    return path


def test_thread_reads_the_transcript_steps_truncated_like_v1(client):
    lines = [omp_line("user", "x" * 1000),
             omp_line("assistant", [{"type": "text", "text": "Je lis le\n  fichier."}, {"type": "toolCall", "name": "read", "arguments": {"path": "a" * 500}}]),
             omp_line("toolResult", [{"type": "text", "text": "r" * 1000}], at=None),
             omp_line("toolResult", [{"type": "text", "text": "boom"}], isError=True),
             json.dumps({"type": "custom", "timestamp": "2026-10-31T22:47:07Z"}) + "\n", "pas du json\n"]
    omp_session(T_ID, f"improve-{DAY}-t1", "running", lines)
    try:
        t = client.get(f"/api/session/{T_ID}/thread").json()
        assert t["live"] is True
        assert [s["kind"] for s in t["steps"]] == ["prompt", "say", "tool", "result", "error"]
        prompt, say, tool, result, error = t["steps"]
        assert prompt["text"] == "x" * 400 and prompt["at"] == "2026-10-31T22:47:06Z"
        assert say["text"] == "Je lis le fichier."
        assert tool["text"] == "read: " + "a" * 160 and result["text"] == "r" * 160
        assert "at" not in result and error["text"] == "boom"   # une ligne sans instant n'en reçoit pas d'inventé
        assert "transcript" not in json.dumps(t) and str(HOME) not in json.dumps(t)
    finally:
        (HOME / f"runtime/sessions/{T_ID}.json").unlink()


def test_thread_keeps_the_last_200_steps_and_rereads_a_growing_transcript(client):
    path = omp_session(T_ID, f"improve-{DAY}-t1", "running", [omp_line("assistant", f"étape {i}") for i in range(250)])
    try:
        steps = client.get(f"/api/session/{T_ID}/thread").json()["steps"]
        assert len(steps) == 200 and steps[0]["text"] == "étape 50" and steps[-1]["text"] == "étape 249"
        with path.open("a") as f:   # la session écrit encore : le cache (taille, mtime) ne doit pas resservir l'ancien fil
            f.write(omp_line("assistant", "étape 250"))
        steps = client.get(f"/api/session/{T_ID}/thread").json()["steps"]
        assert len(steps) == 200 and steps[-1]["text"] == "étape 250"
        put(f"runtime/sessions/{T_ID}.json", json.dumps({"id": T_ID, "role": f"improve-{DAY}-t1", "status": "done", "agent": "omp",
                                                          "started_at": "2026-10-31T23:47:04+01:00", "ended_at": "2026-11-01T00:14:07+01:00",
                                                          "session": T_ID, "transcript": str(path)}))
        assert client.get(f"/api/session/{T_ID}/thread").json()["live"] is False   # finie : la console cesse de relire
    finally:
        (HOME / f"runtime/sessions/{T_ID}.json").unlink()


def test_thread_is_404_unless_the_session_is_exposed_and_empty_without_transcript(client):
    omp_session(T_GOV, "governor", "running", [omp_line("assistant", "secret du governor")])
    try:
        assert client.get(f"/api/session/{T_GOV}/thread").status_code == 404   # un transcript existe, mais la session n'est pas exposée
        assert client.get("/api/session/s-gov/thread").status_code == 404
        assert client.get("/api/session/nope/thread").status_code == 404
        assert client.get("/api/session/s-d1/thread").json() == {"live": False, "steps": []}   # exposée, sans transcript lisible
    finally:
        (HOME / f"runtime/sessions/{T_GOV}.json").unlink()


# ── le détail de carte ──
def detail(client, task):
    r = client.get(f"/api/card/{task}")
    assert r.status_code == 200
    return r.json()


def steps(d):
    return {s["id"]: s for s in d["steps"]}


def test_card_detail_of_a_building_card(client):
    O1 = f"{DAY}-o1"
    proposal(O1, "Carte orchestrée")
    arm(O1, "go")
    session("s-o1", f"card-{O1}", "running", 30)
    try:
        d = detail(client, O1)
        card = next(c for c in client.get("/api/state").json()["cards"] if c["task"] == O1)
        assert d["task"] == O1 and d["rev"] == card["rev"] and re.fullmatch(r"[0-9a-f]{16}", d["rev"])
        assert d["description"] == f"problème de {O1}"
        assert [s["id"] for s in d["steps"]] == ["framing", "awaiting-verdict", "building", "validation", "delivering", "delivered"]   # pas de passage en Go transmis
        st = steps(d)
        assert st["building"]["status"] == "now" and st["building"]["passes"][0].keys() == {"enteredAt"}   # ouvert : sans sortie, depuis le Go
        assert st["awaiting-verdict"]["status"] == "done" and st["delivered"]["status"] == "planned" and st["delivered"]["passes"] == []
        assert d["sessions"]["nodes"] == [] and d["sessions"]["edges"] == []   # la session de l'orchestrateur n'est pas un nœud de construction
        for absent in ("usage", "diff", "pistes", "comments", "visual", "postmortem", "testQueue", "deliveryMs"):
            assert absent not in d
    finally:
        (HOME / "runtime/sessions/s-o1.json").unlink()
        (HOME / f"memory/log/proposals/{O1}.json").unlink()


def test_card_detail_of_a_card_whose_orchestrator_stopped_stays_in_go_sent(client):
    O2 = f"{DAY}-o2"
    proposal(O2, "Carte calée")
    arm(O2, "go")
    session("s-o2", f"card-{O2}", "failed", 20, 15)
    try:
        d = detail(client, O2)
        st = steps(d)
        assert st["go-sent"]["status"] == "now" and st["building"]["status"] == "planned"
        why = [e for e in d["journal"] if e["kind"] == "other"]
        assert [e["text"] for e in why] == ["calée : l'orchestrateur ne tourne plus"] and why[0]["step"] == "go-sent"
    finally:
        (HOME / "runtime/sessions/s-o2.json").unlink()
        (HOME / f"memory/log/proposals/{O2}.json").unlink()


def test_card_detail_of_a_delivered_card_has_delivery_ms_and_no_open_step(client):
    d = detail(client, D1)
    assert 0 < d["deliveryMs"] < 3 * 3600_000
    st = steps(d)
    assert st["delivered"]["status"] == "done" and all(s["status"] == "done" for s in d["steps"])
    assert all("leftAt" in p for s in d["steps"] for p in s["passes"])   # rien n'est ouvert sur une carte terminée
    assert any(e["kind"] == "delivery" for e in d["journal"]) and any(e["text"] == "Go donné" for e in d["journal"])


def test_card_detail_of_awaiting_closed_and_framing_cards(client):
    a = detail(client, f"{DAY}-a1")
    assert steps(a)["awaiting-verdict"]["status"] == "now" and steps(a)["awaiting-verdict"]["humanWaitMs"] == steps(a)["awaiting-verdict"]["ms"]
    assert [s["id"] for s in a["steps"]][-4:] == ["building", "validation", "delivering", "delivered"] and steps(a)["building"]["status"] == "planned"
    e = detail(client, f"{DAY}-e1")
    assert [s["id"] for s in e["steps"]] == ["framing", "awaiting-verdict", "closed"] and steps(e)["closed"]["status"] == "done"
    assert [x["text"] for x in e["journal"] if x["kind"] == "verdict"] == ["Carte fermée : pas utile"]
    arm(f"{DAY}-b1", "armed")   # une idée que son orchestrateur n'a pas encore cadrée
    b = detail(client, f"{DAY}-b1")
    assert steps(b)["framing"]["status"] == "now" and b["journal"][0]["text"] == "Idée déposée"


def test_journal_ids_are_stable_and_unique(client):
    j = detail(client, F1)["journal"]
    assert len({e["id"] for e in j}) == len(j) and all(re.fullmatch(r".+Z:[a-z]+:\d+", e["id"]) for e in j)
    assert j == detail(client, F1)["journal"]


def test_active_agents_counts_unfinished_subagents_touched_since_the_run_started():
    uuid = "aa-active-agents"
    folder = f"claude/{uuid}/subagents"
    rec = {"started_at": stamp(30), "transcript": str(HOME / f"claude/{uuid}.jsonl")}
    recent = time.time()
    old = recent - 3600
    made = []
    try:
        for name, meta, mtime in (("a1", '{"finished": true}', recent), ("a2", "{}", recent), ("a3", "{}", old),
                                  ("a4", '{"finished": false}', recent), ("a5", "not json", recent)):
            made.append(put(f"{folder}/agent-{name}.meta.json", meta))
            j = put(f"{folder}/agent-{name}.jsonl", "")
            made.append(j)
            os.utime(j, (mtime, mtime))
        assert sess_mod.active_agents(rec) == 2
        assert sess_mod.active_agents({**rec, "transcript": str(HOME / "claude/missing.jsonl")}) == 0
        assert sess_mod.active_agents({"started_at": rec["started_at"]}) is None
    finally:
        for p in made:
            p.unlink()
        (HOME / folder).rmdir()
        (HOME / folder).parent.rmdir()
