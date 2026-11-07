"""A supervision state to read (SUP-12): two task-masters (tm-self-1 at work, tm-self-2 down after 2 failed wakes), their
slots, the cards' classes and open episodes, a wake of tm-self-1 that cost 0.42 $, inboxes and outboxes, memos, the Board
Master's report and its word to the Director, side questions, and 3 incidents (plus one episode written twice). Standard
library only: the gateway's tests, tests/guildery/test_supervision_board.py and a smoke test on a throwaway home all seed it.

    seed(home, now) -> {"cards": [s0, s1, s2, s3], "day": "<Paris day of now>"}
    seed_activity(home, now) -> {"cards", "retired", "day"}   on top of seed() (SUP-16): the cards' journals, tm-self-1's ledger,
                                  notes and escalation, tm-self-3 retired yesterday (the board's supervisor panel)
    python3 supervision_fixture.py <home>      both, at the current instant (a smoke test's home: never the live one)
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
SUP = "runtime/supervision"


def _iso(t: datetime) -> str:
    return t.astimezone(PARIS).isoformat(timespec="seconds")


def _put(home: Path, rel: str, content) -> Path:
    p = home / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content if isinstance(content, str) else json.dumps(content, ensure_ascii=False))
    return p


def _lines(home: Path, rel: str, rows: list[dict]) -> None:
    p = home / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)


def _message(home: Path, role: str, at: datetime, sender: str, text: str, done: bool = False) -> None:
    stamp = int(at.astimezone(timezone.utc).strftime("%Y%m%d%H%M%S")) * 10**9
    folder = f"{SUP}/inbox/{role}" + ("/done" if done else "")
    _put(home, f"{folder}/{stamp}.md", f"---\nfrom: {sender}\nat: {_iso(at)}\n---\n{text}\n")


def _episode(card: str, cause: str, since: datetime, step: str, detail: str = "") -> dict:
    stamp = since.astimezone(PARIS).strftime("%Y%m%dT%H%M")
    return {"id": f"{card}:{cause}:{stamp}", "card": card, "cause": cause, "key": "k", "step": step, "detail": detail,
            "since": since.isoformat(), "opened_at": since.isoformat()}


def seed(home: Path | str, now: datetime) -> dict:
    home = Path(home)
    day = now.astimezone(PARIS).date().isoformat()
    m = lambda n: now - timedelta(minutes=n)   # noqa: E731
    s0, s1, s2, s3 = (f"{day}-s{n}" for n in range(4))
    _put(home, f"{SUP}/tm/tm-self-1.json", {
        "id": "tm-self-1", "board": "self", "created_at": _iso(m(300)),
        "slots": [{"card": s0, "assigned_at": _iso(m(300)), "ended_at": _iso(m(120)), "outcome": "landed"},
                  {"card": s1, "assigned_at": _iso(m(200))}, {"card": s2, "assigned_at": _iso(m(100))}],
        "failures": 0,
        "wake": {"run": "w-tm1", "at": _iso(m(30)), "status": "done", "counted": True,
                 "day": {"date": day, "wakes": 2, "cost_usd": 0.42}}})
    _put(home, f"{SUP}/tm/tm-self-2.json", {
        "id": "tm-self-2", "board": "self", "created_at": _iso(m(90)), "slots": [{"card": s3, "assigned_at": _iso(m(90))}],
        "failures": 2, "last_failure_at": _iso(m(10))})
    _put(home, f"{SUP}/cards/{s1}.json", {"class": "run-silent", "key": "r1", "since": m(47).isoformat(),
                                          "episodes": {"run-silent": _episode(s1, "run-silent", m(47), "building", "tool Bash in flight")}})
    _put(home, f"{SUP}/cards/{s2}.json", {"class": "moving", "key": "", "since": m(5).isoformat(), "episodes": {}})
    _put(home, f"{SUP}/cards/{s3}.json", {"class": "blocked", "key": "b", "since": m(60).isoformat(),
                                          "episodes": {"blocked": _episode(s3, "blocked", m(60), "building")}})
    _put(home, f"{SUP}/wakes/tm-self-1.json", {"run": "w-tm1", "at": _iso(m(30)), "reason": f"changed: {s1} run-silent",
                                               "inbox": [], "settled": True})
    _put(home, "runtime/sessions/w-tm1.json", {"id": "w-tm1", "role": "tm-self-1", "status": "done", "agent": "claude",
                                                "started_at": _iso(max(m(30), now.astimezone(PARIS).replace(hour=0, minute=0, second=1))),
                                                "ended_at": _iso(m(1)), "cost_usd": 0.42, "budget_usd": 1})
    _message(home, "tm-self-1", m(40), "director", f"Regarde {s1} : le bin/test me semble figé.", done=True)
    _lines(home, f"{SUP}/outbox/tm-self-1.jsonl", [{"at": _iso(m(29)), "role": "tm-self-1",
                                                     "text": "Vu : bin/test figé 45 min, arrêté une fois ; le tick le relance."}])
    _message(home, "tm-self-1", m(3), "director", "Et maintenant ?")
    _put(home, "memory/log/supervision/tm-self-1.md", f"{s1} : bin/test figé deux fois cette semaine sur le port de la passerelle.\n")
    _put(home, f"{SUP}/board.json", {"report": "Rien d'urgent : une carte arrêtée puis relancée.", "report_at": _iso(m(20))})
    _lines(home, f"{SUP}/outbox/boardmaster.jsonl", [{"at": _iso(m(15)), "role": "boardmaster",
                                                       "text": f"{s3} bloquée : un droit manque sur core/console2/.output."}])
    _lines(home, "memory/log/supervision/asides.jsonl", [
        {"at": _iso(m(50)), "by": "tm-self-1", "card": s1, "run": "r1", "q": "Que fait bin/test ?", "a": "Il attend le port 8910.",
         "tier": "digest", "cost_usd": 0.03},
        {"at": _iso(m(35)), "by": "tm-self-1", "card": s1, "run": "r1", "q": "Et le sous-agent ?", "a": "Fini.", "tier": "digest",
         "cost_usd": 0.02}])
    incident = lambda at, card, cause, since, dur, outcome: {   # noqa: E731
        "ts": _iso(at), "kind": "incident.card", "v": 2, "episode": f"{card}:{cause}:{since.astimezone(PARIS).strftime('%Y%m%dT%H%M')}",
        "board": "self", "card": card, "cause": cause, "detail": "", "step": "building", "since": _iso(since), "until": _iso(at),
        "duration_s": dur, "detected_by": "tick", "remedies": [{"at": _iso(at), "by": "tm-self-1", "act": "stop", "run": "r0"}],
        "outcome": outcome}
    first = incident(m(150), s0, "run-silent", m(200), 3000, "moved")
    _lines(home, f"memory/log/events/{day}.jsonl", [
        first, dict(first),   # the same episode twice: a tick killed between its write and its state
        incident(m(130), s0, "restarts-spent", m(140), 600, "cleared"),
        incident(m(70), s3, "blocked", m(80), 600, "director-acted")])
    return {"cards": [s0, s1, s2, s3], "day": day}


def _zulu(t: datetime) -> str:
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


TITLES = ("Notes de signal : nommer l'item attendu", "Le tick relance un bin/test figé", "Un réveil compté en une seule écriture",
          "Un droit manque sur core/console2/.output")


def seed_activity(home: Path | str, now: datetime) -> dict:
    """What the board's supervisor panel reads on top of seed() (SUP-16), the same cards: their journals (armed orchestrated, framed,
    Go; s0 landed by a land.ok event, s1-s3 run by a live card-<id> session), tm-self-1's ledger lines (a tick `wake` with its reason,
    look, an aside's pending and final lines under one `hold`, notes, a refused nudge, escalate, stop, memo), its signed notes on
    s0 (diagnosis) and s1 (escalated), its escalation waiting unread in the Board Master's inbox, an earlier wake of the day, and
    tm-self-3 retired yesterday with its 5 slots ended (and a few lines of its own). Returns {"cards", "retired", "day"}."""
    home = Path(home)
    day = now.astimezone(PARIS).date().isoformat()
    yday = (now.astimezone(PARIS) - timedelta(days=1)).date().isoformat()
    m = lambda n: now - timedelta(minutes=n)   # noqa: E731
    cards = [f"{day}-s{n}" for n in range(4)]
    s0, s1, s2, s3 = cards
    goes = {s0: 310, s1: 210, s2: 110, s3: 95}
    for cid, title in zip(cards, TITLES):
        _put(home, f"memory/log/proposals/{cid}.json", {
            "source": "retro", "week_ending": day,
            "proposals": [{"id": cid, "title": title, "problem": "p", "evidence": ["e"], "change": "c", "expected_effect": "x",
                           "size": "S", "risk": "faible", "files": ["bin/x"]}]})
        go = goes[cid]
        rows = [{"at": _zulu(m(go + 10)), "from": "engine", "kind": "armed", "mode": "orchestrated", "idea": title, "context": ""},
                {"at": _zulu(m(go + 5)), "from": "orchestrator", "kind": "frame", "file": f"memory/log/proposals/{cid}.json",
                 "title": title, "questions": []},
                {"at": _zulu(m(go)), "from": "director", "kind": "answer", "verdict": "go"},
                {"at": _zulu(m(go - 3)), "from": "orchestrator", "kind": "phase", "label": "building"},
                {"at": _zulu(m(go - 4)), "from": "orchestrator", "kind": "build", "worktree": f".worktrees/improve-{cid}",
                 "branch": f"improve-{cid}"}]
        _lines(home, f"memory/log/cards/{cid}.jsonl", rows)
        if cid != s0:
            _put(home, f"runtime/sessions/card-{cid}-r.json", {"id": f"card-{cid}-r", "role": f"card-{cid}", "status": "running",
                                                               "agent": "claude", "started_at": _iso(m(go - 2)), "budget_usd": 5})
    _lines(home, f"memory/log/cards/{s0}.jsonl", [
        {"at": _zulu(m(129)), "from": "taskmaster", "kind": "note", "topic": "diagnosis", "by": "tm-self-1",
         "text": "relances épuisées : bin/test tient encore le port 8910 après le stop."}])
    _lines(home, f"memory/log/cards/{s1}.jsonl", [
        {"at": _zulu(m(20)), "from": "taskmaster", "kind": "note", "topic": "escalated", "by": "tm-self-1",
         "text": "port 8910 : je demande au Board Master un nettoyage des passerelles de test."}])
    _lines(home, f"memory/log/events/{day}.jsonl", [{"ts": _iso(m(120)), "kind": "land.ok", "slug": f"improve-{s0}"}])
    # tm-self-1's ledger, oldest first; its wake (by the tick) says why it was opened.
    e0, e1 = f"{s0}:run-silent:{m(200).astimezone(PARIS).strftime('%Y%m%dT%H%M')}", f"{s1}:run-silent:{m(47).astimezone(PARIS).strftime('%Y%m%dT%H%M')}"
    act = lambda n, verb, result, **k: {"at": _iso(m(n)), "by": k.pop("by", "tm-self-1"), "verb": verb, **k, "result": result}   # noqa: E731
    _lines(home, f"{SUP}/actions.jsonl", [
        act(160, "wake", "opened tm-self-1", by="tick", run="w-tm1a", reason=f"changed: {s0} run-silent"),
        act(154, "look", "ok", card=s0, run="r0", episode=e0),
        act(150, "stop", "ok", card=s0, run="r0", episode=e0),
        act(129, "note", "ok diagnosis", card=s0, run="r0", episode=e0),
        act(30, "wake", "opened tm-self-1", by="tick", run="w-tm1", reason=f"changed: {s1} run-silent"),
        act(28, "look", "ok", card=s1, run="r1", episode=e1),
        act(27, "aside", "pending", card=s1, run="r1", episode=e1, cost_usd=0.5, hold="a1b2c3d4e5f6"),
        act(26, "aside", "ok digest", card=s1, run="r1", episode=e1, cost_usd=0.03, hold="a1b2c3d4e5f6"),
        act(21, "nudge", "refused: nudge: run-silent takes a stop, not a nudge", card=s1, run="r1", episode=e1),
        act(20, "note", "ok escalated", card=s1, run="r1", episode=e1),
        act(16, "escalate", "ok 1.md", run="w-tm1"),
        act(2, "memo", "ok", run="w-tm1")])
    _put(home, "runtime/sessions/w-tm1a.json", {"id": "w-tm1a", "role": "tm-self-1", "status": "done", "agent": "claude",
                                                 "started_at": _iso(m(160)), "ended_at": _iso(m(152)), "cost_usd": 0.15, "budget_usd": 1})
    _message(home, "boardmaster", m(16), "tm-self-1", "port 8910 : un nettoyage des passerelles de test, deux bin/test figés cette semaine.")
    # tm-self-3: yesterday's instance, its 5 slots ended, retired at 18:02.
    y = lambda h, mi=0: datetime.fromisoformat(f"{yday}T{h:02d}:{mi:02d}:00").replace(tzinfo=PARIS)   # noqa: E731
    ended = [(1, (9, 12), (11, 40), "landed"), (2, (9, 30), (14, 5), "landed"), (3, (10, 2), (13, 20), "close"),
             (4, (11, 45), (17, 55), "close"), (5, (14, 10), (16, 30), "landed")]
    _put(home, f"{SUP}/tm/tm-self-3.json", {
        "id": "tm-self-3", "board": "self", "created_at": _iso(y(9, 10)), "retired_at": _iso(y(18, 2)),
        "slots": [{"card": f"{yday}-s{n}", "assigned_at": _iso(y(*a)), "ended_at": _iso(y(*b)), "outcome": o} for n, a, b, o in ended],
        "failures": 0})
    _lines(home, f"{SUP}/actions.jsonl", [
        {"at": _iso(y(14, 22)), "by": "tm-self-3", "verb": "look", "card": f"{yday}-s4", "run": "r4", "result": "ok"},
        {"at": _iso(y(15, 2)), "by": "tm-self-3", "verb": "rebase", "card": f"{yday}-s4", "run": "r4",
         "result": "refused: rebase: 1 per episode"},
        {"at": _iso(y(17, 58)), "by": "tm-self-3", "verb": "memo", "run": "w-tm3", "result": "ok"}])
    return {"cards": cards, "retired": ["tm-self-3"], "day": day}


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: supervision_fixture.py <home>   (a throwaway home, never the live one)")
    at = datetime.now(timezone.utc)
    print(json.dumps({**seed(Path(sys.argv[1]), at), **seed_activity(Path(sys.argv[1]), at)}))
