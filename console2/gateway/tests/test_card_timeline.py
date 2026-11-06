"""La chronologie d'une carte orchestrée (`CardDetailView.timeline`, LOCAL-PATCHES.md n° 17) : le lecteur pur `guildery.domain.card_time` nourri de ce que la
passerelle lit par ses verbes publics (le journal `exchanges.thread_of`, les runs `card-<id>` de `sessions.records`, `landing.events_of`, les nœuds d'agent de
`dag.dag_view`), servi pour une carte orchestrée seulement ; et le fil d'Échanges, qui saute une ligne qu'il ne montre pas (`run`, `agent`, `check`)."""
import json

import pytest
from conftest import DAY, HOME, proposal, put
from test_card_dag import SESSION, TRANSCRIPT, tline, uline
from test_card_exchanges import CLASSIC, ID, JOURNAL, QUESTIONS, ask, write   # noqa: F401 (fixtures)
from test_commands import gw, restore, signed_in, tree, wakes   # noqa: F401 (fixtures)

from guildery.domain import card_log
from guildery_gateway import dag as dag_mod


@pytest.fixture(autouse=True)
def cards():
    dag_mod.forget()
    proposal(ID, "Carte orchestrée", questions=QUESTIONS)
    proposal(CLASSIC, "Carte classique")
    yield
    for p in (JOURNAL, HOME / "memory/log/cards" / f"{CLASSIC}.jsonl", HOME / f"memory/log/proposals/{ID}.json", HOME / f"memory/log/proposals/{CLASSIC}.json"):
        p.unlink(missing_ok=True)


def at(hm: str) -> str:
    return f"2026-11-04T{hm}:00Z"


def jl(hm: str, kind: str, sender: str = "orchestrator", **f) -> str:
    return json.dumps({"at": at(hm), "from": sender, "kind": kind, **f}, ensure_ascii=False)


def record(n: int, start: str, end: str, cost: float):
    rid = f"card-run-{n}"
    put(f"runtime/sessions/{rid}.json", json.dumps({
        "id": rid, "role": f"card-{ID}", "status": "done", "started_at": at(start), "ended_at": at(end), "cost_usd": cost, "model": "sonnet",
        "session": SESSION, "transcript": str(TRANSCRIPT), **({"resumed_from": f"card-run-{n - 1}"} if n > 1 else {})}))


def lands(*events: tuple[str, str, dict]):
    put("memory/log/events/timeline-land.jsonl", "".join(json.dumps({"kind": k, "slug": f"improve-{ID}", "ts": at(hm), **f}) + "\n" for k, hm, f in events))


def card(*extra: str):
    """10:00 armed, 10:10 cadrage déposé, 10:40 Go (30 min d'attente), 10:40 implémentation, 11:30 validation demandée, 11:50 validée (20 min), prête."""
    write(jl("10:00", "armed", "engine", mode="orchestrated", idea="Voir le coût", context=""),
          jl("10:10", "frame", file=f"memory/log/proposals/{ID}.json", title="Cadrage", questions=["f1", "f2"]),
          jl("10:40", "answer", "director", verdict="go"),
          jl("10:40", "phase", label="implémentation"),
          jl("11:30", "ask", **ask("q1", validate=True)),
          jl("11:50", "answer", "director", verdict="validate"),
          jl("11:50", "ready"), *extra)


def runs():
    """Trois runs d'une même session : le coût de l'enregistrement est cumulé (1,0 puis 3,0 puis 3,5), les leurs sont 1,0, 2,0 et 0,5."""
    record(1, "10:00", "10:10", 1.0)
    record(2, "10:40", "11:30", 3.0)
    record(3, "11:50", "12:05", 3.5)
    lands(("land.refused", "11:55", {"reason": "conflict"}), ("land.ok", "12:10", {}))
    put(f"claude/{SESSION}.jsonl", "\n".join([
        tline("10:00", "user", "Réveil"),
        tline("10:02", "assistant", [{"type": "tool_use", "id": "toolu_po", "name": "Agent", "input": {"description": "cadrer", "prompt": "Lis l'idée"}}]),
        tline("10:08", "user", "fin"),
    ]) + "\n")
    put(f"claude/{SESSION}/subagents/agent-a1.meta.json", json.dumps({"toolUseId": "toolu_po", "agentType": "card-po", "description": "cadrer le besoin"}))
    put(f"claude/{SESSION}/subagents/agent-a1.jsonl", "\n".join([
        tline("10:03", "user", "Lis l'idée"),
        uline("10:07", [{"type": "text", "text": "Besoin : le coût par carte"}], "m1", 0, 300, 700, 0),
    ]) + "\n")


def test_an_orchestrated_card_detail_serves_its_timeline(client):
    card()
    runs()
    d = client.get(f"/api/card/{ID}").json()
    t = d["timeline"]
    assert (t["start"], t["end"], t["live"]) == (at("10:00"), at("12:10"), False)
    assert (t["totalSec"], t["workSec"], t["waitSec"], t["systemSec"]) == (130 * 60, 75 * 60, 50 * 60, 5 * 60)
    assert t["costUsd"] == pytest.approx(3.5) and t["heldSec"] == 0
    assert {f["kind"]: f["count"] for f in t["friction"]} == {"refused": 1, "held": 0, "resume": 2, "long_wait": 1, "free_text": 0} and t["frictionCount"] == 2
    p = {x["label"]: x for x in t["phases"]}
    assert [x["label"] for x in t["phases"]] == ["cadrage", "implémentation", "validation", "atterrissage"]
    assert [(x["durationSec"], x["workSec"], x["waitSec"], x["systemSec"]) for x in t["phases"]] == [
        (40 * 60, 10 * 60, 30 * 60, 0), (50 * 60, 50 * 60, 0, 0), (20 * 60, 0, 20 * 60, 0), (20 * 60, 15 * 60, 0, 5 * 60)]
    assert [x["costUsd"] for x in t["phases"]] == [pytest.approx(1.0), pytest.approx(2.0), pytest.approx(0), pytest.approx(0.5)]
    assert t["phases"][-1]["open"] is False and p["cadrage"]["start"] == at("10:00") and p["cadrage"]["end"] == at("10:40")
    land_phase = p["atterrissage"]
    assert [(a["outcome"], a["reason"], a["code"]) for a in land_phase["lands"]] == [("refused", "conflict", 2), ("ok", "", 0)]
    assert [(w["kind"], w["seconds"]) for w in p["cadrage"]["waits"]] == [("frame", 30 * 60)]
    assert [(g["type"], g["label"], g["id"]) for g in p["cadrage"]["agents"]] == [("po", "cadrer le besoin", "a1")]
    assert {s["kind"] for s in land_phase["signals"]} == {"refused", "resume"} and [s["kind"] for s in p["cadrage"]["signals"]] == ["long_wait"]
    assert [(r["n"], r["costUsd"]) for r in t["runs"]] == [(1, pytest.approx(1.0)), (2, pytest.approx(2.0)), (3, pytest.approx(0.5))]
    assert d["exchanges"]["entries"] and d["journal"] is not None


def test_a_classic_card_has_no_timeline_and_keeps_its_journal(client):
    d = client.get(f"/api/card/{CLASSIC}").json()
    assert "timeline" not in d and "exchanges" not in d and isinstance(d["journal"], list)


@pytest.mark.parametrize("accepted", [False, True])
def test_a_run_agent_or_check_line_of_the_journal_is_not_an_exchange(client, monkeypatch, accepted):
    """Tant que `card_log` ne connaît pas ces lignes, `thread` les écarte ; dès qu'il les accepte, Échanges les saute au lieu de lever (`kind` est un Literal)."""
    if accepted:
        monkeypatch.setattr(card_log, "KINDS", card_log.KINDS + ("run", "agent", "check"))
    card(jl("10:20", "run", started_at=at("10:00"), ended_at=at("10:10"), cost_usd=1.0, session=SESSION),
         jl("10:30", "agent", agent="card-planner", title="planifier", started_at=at("10:10"), ended_at=at("10:20"), cost_usd=0.1, id="p1"),
         jl("10:35", "check", name="tests", ok=True, duration_s=60.0))
    runs()
    r = client.get(f"/api/card/{ID}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert [e["kind"] for e in d["exchanges"]["entries"]] == ["armed", "frame", "answer", "phase", "ask", "answer", "ready"]
    assert d["timeline"]["totalSec"] == 130 * 60
    if accepted:   # l'agent écrit au journal remplace les sous-agents du transcript
        assert [(g["type"], g["source"]) for ph in d["timeline"]["phases"] for g in ph["agents"]] == [("planner", "journal")]
