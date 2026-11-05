"""_tick_boardmaster — the Board Master's wake in step 3''' supervise (SUP-13, design § 11, § 12; private to `_tick_supervise`).

After the task-masters, each pass:
  liveness    the Board Master's last wake (runtime/supervision/wakes/boardmaster.json, whoever started it): True while it runs
  wake        SUP_BM: off (default) nobody; dry a `supervise: would wake boardmaster (<reason>)` line in tick.log and the brief in
              runtime/supervision/briefs/boardmaster.md, taken as judged; on one Supervision.wake when
              guildery.domain.boardmaster_wake.decide says so (the board changed and the last wake is SUP_BM_EVERY_MIN old, or
              its inbox holds a message). A wake held by Supervision.wake's gate (NO_IMPROVE, PAUSE, the day's cap,
              SUP_CONCURRENT, busy) saves nothing and is tried again next pass.

  runtime/supervision/boardmaster.json   {digest, at, run, status, counted, pending: {digest}, failures, last_failure_at,
                                         day}: the tick is its only writer
A dry run (--dry-run) prints `act: wake boardmaster (<reason>)` and writes nothing.
"""
from __future__ import annotations

from datetime import datetime, timedelta

from guildery.domain import boardmaster_wake, moment
from guildery.repository.state_store import PARIS
from guildery.service._tick_pass import Pass, Ports

BM = "boardmaster"
STATE = "runtime/supervision/boardmaster.json"
WAKE = "runtime/supervision/wakes/boardmaster.json"
INBOX = "runtime/supervision/inbox/boardmaster"
BRIEF = "runtime/supervision/briefs/boardmaster.md"


def _mode(p: Pass) -> str:
    """SUP_BM: off (default, and any unknown word), dry or on."""
    m = (p.settings.get("SUP_BM") or "off").strip()
    return m if m in ("off", "dry", "on") else "off"


def boardmaster(p: Pass, x: Ports, scans: dict, now: datetime, seen) -> str:
    """The Board Master of this pass: its liveness, then (SUP_BM dry or on) its wake. The step line's tail, "" when off."""
    mode = _mode(p)
    if x.supervision is None:
        return ""
    doc = p.store.read(p.home / STATE)
    doc = dict(doc) if isinstance(doc, dict) else {}
    running = _liveness(p, x, doc, now)
    if mode == "off":
        return ""
    rows = sorted((cid, s.card_class.cls) for cid, s in scans.items() if s.card_class.cls != "closed")
    inbox = _names(p)
    incidents = _incidents(x)
    last = next((i.episode for i in reversed(incidents) if i.episode), "")
    recent = any(i.at is not None and i.at >= now - timedelta(hours=24) for i in incidents)
    registry = _registry(x)
    held_s = p.settings.number("SUP_HELD_MIN", 60) * 60
    held = [cid for cid, s in scans.items() if s.card_class.cls == "held" and s.card_class.since is not None
            and (now - s.card_class.since).total_seconds() >= held_s]
    digest = boardmaster_wake.board_digest(rows, last, registry, inbox, held)
    d = boardmaster_wake.decide(boardmaster_wake.state_of(doc), digest, inbox, active=bool(rows) or recent, running=running,
                                failures=int(doc.get("failures") or 0), last_failure_at=_at(doc.get("last_failure_at")), now=now,
                                every_s=p.settings.number("SUP_BM_EVERY_MIN", 60) * 60,
                                backoff_s=p.settings.number("SUP_FAIL_BACKOFF_MIN", 60) * 60, what=boardmaster_wake.headline(rows))
    if d.held:
        return f"boardmaster held ({d.held})"
    if not d.wake:
        return "boardmaster running" if running else "boardmaster idle"
    if p.dry:
        p.act("wake", BM, f"({d.reason})")
        return "boardmaster would wake" if mode == "dry" else "boardmaster 1 woken"
    text = _brief(p, x, scans, now, seen)
    if mode == "dry":   # said and kept for the Director to read, taken as judged: the next change waits the interval
        p.log(f"supervise: would wake {BM} ({d.reason})")
        p.write(p.home / BRIEF, f"## Wake {BM} · {_iso(now)} · reason: {d.reason}\n{text}")
        p.write(p.home / STATE, {**doc, "digest": d.digest, "at": _iso(now)})
        return "boardmaster would wake"
    w = x.supervision.wake(BM, d.reason, text)
    if w.status == "opened":
        p.write(p.home / STATE, {**doc, "pending": {"digest": d.digest}, "run": w.run, "at": _iso(now), "status": "running",
                                 "counted": False})
        return "boardmaster woken"
    if w.status == "held":
        return f"boardmaster held ({w.cause})"
    p.log(f"supervise: wake of {BM} {w.status} ({w.reason})")
    return f"boardmaster {w.status}"


def _liveness(p: Pass, x: Ports, doc: dict, now: datetime) -> bool:
    """True while the Board Master's last wake (wakes/boardmaster.json's run) runs."""
    wf = p.store.read(p.home / WAKE)
    run_id = wf.get("run") if isinstance(wf, dict) else None
    if not isinstance(run_id, str) or not run_id:
        return False
    rec = next((s for s in x.sessions.list(settle=False) if s.id == run_id), None)
    return rec is not None and rec.running


def _brief(p: Pass, x: Ports, scans: dict, now: datetime, seen) -> str:
    return "## The board\n(the board's brief comes with SUP-13 slice 3)\n"


def _incidents(x: Ports) -> list:
    try:
        return x.supervision.incidents(2)
    except Exception:
        return []


def _registry(x: Ports) -> list[tuple[str, int, int, bool]]:
    if x.custody is None:
        return []
    try:
        instances = x.custody.registry().instances
    except Exception:
        return []
    return [(i.id, sum(1 for s in i.slots if s.ended_at is None), i.failures, i.retired_at is not None) for i in instances]


def _names(p: Pass) -> list[str]:
    try:
        return sorted(f.name for f in (p.home / INBOX).glob("*.md"))
    except OSError:
        return []


def _at(v) -> datetime | None:
    return moment.parse(v) if isinstance(v, str) and v else None


def _iso(t: datetime) -> str:
    return t.astimezone(PARIS).isoformat(timespec="seconds")
