"""A supervision state to read (SUP-12): two task-masters (tm-self-1 at work, tm-self-2 down after 2 failed wakes), their
slots, the cards' classes and open episodes, a wake of tm-self-1 that cost 0.42 $, inboxes and outboxes, memos, the Board
Master's report and its word to the Director, side questions, and 3 incidents (plus one episode written twice). Standard
library only: the gateway's tests, tests/guildery/test_supervision_board.py and a smoke test on a throwaway home all seed it.

    seed(home, now) -> {"cards": [s0, s1, s2, s3], "day": "<Paris day of now>"}
    python3 supervision_fixture.py <home>      the same, at the current instant (a smoke test's home: never the live one)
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
                                                       "text": f"{s3} bloquée : un droit manque sur console2/.output."}])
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


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: supervision_fixture.py <home>   (a throwaway home, never the live one)")
    print(json.dumps(seed(Path(sys.argv[1]), datetime.now(timezone.utc))))
