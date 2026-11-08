"""Post-mortems written by the real writers (SUP-17's guildery.service.postmortems.Postmortems on guildery.domain.postmortem), at a
fixed clock so their JSON never changes: the sample the console's tab is tested against (core/console2/app/utils/postmortems.sample.json,
captured from the gateway's own endpoints by test_postmortems_wiring.py) and a smoke test's home.

    tm-self-4   retired, judged by itself (its slots: two landed, one closed; a remedy that moved a card, a cause twice on one card)
    tm-self-5   retired, sealed facts-only (no judgment in time); its one card closed
    tm-self-6 … tm-self-8   retired, sealed facts-only, their card landed
    bm-1        the Board Master's roll-up of the five sealed reports tm-self-4 … tm-self-8, judged by the Board Master
    tm-self-9   retired, its facts written, its judgment still awaited (status `facts`, covered by no roll-up)

    seed(home) -> the ids written, in their order: the registry's instances (runtime/supervision/tm/), the incidents, the ledger,
                  and memory/log/supervision/postmortems/<id>.json + .md, as the tick and the supervisors write them
    python3 postmortem_sample.py <home>      the same on a throwaway home (never the live one)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

ROOT = next((p for p in Path(__file__).resolve().parents if (p / "guildery.conf").is_file()), Path(__file__).resolve().parents[3])
if str(ROOT / "core/src") not in sys.path:
    sys.path.insert(0, str(ROOT / "core/src"))

from guildery.domain import card_log  # noqa: E402
from guildery.domain.moment import PARIS  # noqa: E402
from guildery.repository.settings import Settings  # noqa: E402
from guildery.repository.state_store import StateStore  # noqa: E402
from guildery.service.postmortems import DIR, Postmortems  # noqa: E402

T0 = datetime(2026, 11, 2, 18, 0, tzinfo=PARIS)   # tm-self-4 retires then; the others an hour apart after it
SUP = "runtime/supervision"


def _iso(t: datetime) -> str:
    return t.isoformat(timespec="seconds")


def _put(home: Path, rel: str, doc) -> None:
    p = home / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False))


def _append(home: Path, rel: str, rows: list[dict]) -> None:
    p = home / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def _go(at: datetime) -> card_log.Journal:
    a = _iso(at)
    return card_log.fold([{"at": a, "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": "x", "context": ""},
                          {"at": a, "from": "director", "kind": "answer", "verdict": "go"}])


def _incident(card: str, cause: str, since: datetime, minutes: int, outcome: str, remedies=()) -> dict:
    stamp = since.strftime("%Y%m%dT%H%M")
    until = since + timedelta(minutes=minutes)
    return {"ts": _iso(until), "kind": "incident.card", "v": 2, "cause": cause, "episode": f"{card}:{cause}:{stamp}", "board": "self",
            "card": card, "step": "build", "since": _iso(since), "until": _iso(until), "duration_s": minutes * 60,
            "detected_by": "tick", "remedies": list(remedies), "outcome": outcome}


def seed(home: Path | str) -> list[str]:
    home = Path(home)
    journals: dict = {}
    runs: list = []
    events: list[dict] = []
    ledger: list[dict] = []
    # tm-self-4: three cards in a day, a run-silent remedied by its nudge (moved), a card blocked twice then closed
    start = T0 - timedelta(hours=9)
    a, b, c = "2026-11-02-pm-a", "2026-11-02-pm-b", "2026-11-02-pm-c"
    _put(home, f"{SUP}/tm/tm-self-4.json", {
        "id": "tm-self-4", "board": "self", "created_at": _iso(start), "retired_at": _iso(T0), "failures": 0,
        "slots": [{"card": a, "assigned_at": _iso(start), "ended_at": _iso(start + timedelta(hours=4)), "outcome": "landed"},
                  {"card": b, "assigned_at": _iso(start), "ended_at": _iso(start + timedelta(hours=7)), "outcome": "landed"},
                  {"card": c, "assigned_at": _iso(start + timedelta(hours=1)), "ended_at": _iso(T0), "outcome": "close"}]})
    journals.update({a: _go(start - timedelta(hours=1)), b: _go(start - timedelta(hours=2)), c: _go(start)})
    events += [_incident(a, "run-silent", start + timedelta(hours=1), 25, "moved", [{"by": "tm-self-4", "act": "nudge"}]),
               _incident(c, "blocked", start + timedelta(hours=2), 40, "cleared"),
               _incident(c, "blocked", start + timedelta(hours=5), 55, "closed")]
    ledger += [{"at": _iso(start + timedelta(hours=1, minutes=10)), "by": "tm-self-4", "verb": "nudge", "card": a, "result": "ok"},
               {"at": _iso(start + timedelta(hours=3)), "by": "tm-self-4", "verb": "look", "card": b, "result": "ok"},
               {"at": _iso(start + timedelta(hours=6)), "by": "tm-self-4", "verb": "note", "card": c, "result": "ok"}]
    runs += [SimpleNamespace(id="R-tm4-1", role="tm-self-4", status="done", cost_usd=0.31, started_at=_iso(start + timedelta(hours=1)),
                             resumed_from="", raw={"context_tokens": 180_000, "context_window": 1_000_000}),
             SimpleNamespace(id="R-tm4-2", role="tm-self-4", status="failed", cost_usd=0.07, started_at=_iso(start + timedelta(hours=5)),
                             resumed_from="R-tm4-1", raw={"context_tokens": 420_000, "context_window": 1_000_000})]
    # tm-self-5 … tm-self-9: one card each, retired an hour apart; tm-self-5's closed (a theme the roll-up finds twice), the others landed
    for n in range(5, 10):
        born, gone = T0 + timedelta(hours=n - 9), T0 + timedelta(hours=n - 4)
        card = f"2026-11-02-pm-{n}"
        _put(home, f"{SUP}/tm/tm-self-{n}.json", {
            "id": f"tm-self-{n}", "board": "self", "created_at": _iso(born), "retired_at": _iso(gone), "failures": 0,
            "slots": [{"card": card, "assigned_at": _iso(born), "ended_at": _iso(gone), "outcome": "close" if n == 5 else "landed"}]})
        journals[card] = _go(born)
    _append(home, "memory/log/events/2026-11-02.jsonl", events)
    _append(home, f"{SUP}/actions.jsonl", ledger)

    clock = {"now": T0 + timedelta(minutes=5)}
    pm = Postmortems(home, StateStore(home, clock=lambda: clock["now"]), Settings.load(home, {"SUP_PM_EVERY_TM": "5"}),
                     journals=lambda: journals, runs=lambda: runs, clock=lambda: clock["now"])
    written = []
    pm.record_facts("tm-self-4")
    clock["now"] += timedelta(minutes=10)
    pm.judge("tm-self-4", json.dumps({
        "worked": [{"text": "The nudge moved the silent run on " + a + " within the hour", "evidence": ["f1"]}],
        "worked_less": [{"text": c + " stayed blocked twice and was closed without landing", "evidence": ["f2", "f3"]}],
        "lessons": [{"text": "A second block on one card calls for the Director, not a third wait", "evidence": [c]}],
        "suggestions": [{"text": "Escalate a card at its second blocked episode", "cause": "blocked", "evidence": ["f2"],
                         "expected_effect": "one closed card fewer a week"}]}), by="tm-self-4", run="R-tm4-1")
    written.append("tm-self-4")
    for n in range(5, 10):
        clock["now"] = T0 + timedelta(hours=n - 4, minutes=5)
        pm.record_facts(f"tm-self-{n}")
        written.append(f"tm-self-{n}")
        if n < 9:
            clock["now"] += timedelta(minutes=30)
            pm.seal(f"tm-self-{n}", "no judgment in time")
    clock["now"] = T0 + timedelta(hours=6)
    bm = pm.record_facts("bm-next")
    clock["now"] += timedelta(minutes=20)
    pm.judge(bm["id"], json.dumps({
        "worked": [{"text": "Four of five instances landed every card they held", "evidence": ["tm-self-5", "tm-self-6"]}],
        "worked_less": [{"text": "tm-self-4 closed a card blocked twice", "evidence": ["tm-self-4"]}],
        "lessons": [], "suggestions": []}), by="boardmaster", run="R-bm-1")
    written.append(bm["id"])
    return written


if __name__ == "__main__":
    print(json.dumps({"written": seed(sys.argv[1]), "dir": DIR}))
