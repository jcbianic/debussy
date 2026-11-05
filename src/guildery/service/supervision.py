"""supervision: what each live orchestrated card is doing, gathered from the home and classified (SUP-1, design § 3, § 5).

    sup = Supervision.for_tree(code_root)
    sup.scan()      # [Scan(card_class, signals, at)], one per armed orchestrated card not closed, by card id
    sup.incidents(days)   # [Incident] of the event log's last `days` days, normalized, one per episode (SUP-2)

Read-only: scan() writes nothing (the session records are read as they stand, `list(settle=False)`). Per card it reads

  - its journal (memory/log/cards/<id>.jsonl): the state, the `blocked` line's instant, the Director's oldest open item;
  - the newest run of `card-<id>` (runtime/sessions/): id, status, start;
  - that run's activity, `stat` only: the latest mtime of its stream (runtime/logs/<run>.jsonl), its transcript and its
    sub-agents' `<transcript stem>/subagents/agent-*.jsonl`, never before the run's start (a resume reuses an old
    transcript); an `agent-*.meta.json` with `finished: false` is a live sub-agent. No journal line is activity: a
    supervisor's note, an engine line or a Director's answer moves nothing here (an answer only feeds the wait);
  - the tool in flight: the last 64 KB of the transcript and of each live sub-agent's file, the newest unanswered leaf call
    (an Agent/Task call whose sub-agent is live is none);
  - runtime/cards/<id>.engine.json (respawns, budget_said, held_since, held_why), and whether the run went over its own cap
    (budget_exceeded in its record), runtime/land/improve-<id> ("<code> <head> <tries>"
    and its mtime), bin/land's land.ok of improve-<id> at or after the journal's build (memory/log/events/, the days since
    the build only);
  - the Director's presence: runtime/presence.json and the presence.span events since the wait opened
    (guildery.domain.presence.director_active).

The thresholds are guildery.conf's SUP_*_MIN (guildery.domain.supervision.Thresholds).
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import incidents, moment, presence, supervision
from guildery.domain.incidents import Incident
from guildery.domain.supervision import CardClass, Signals, Thresholds
from guildery.repository.settings import Settings
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.card_journal import CardJournal, CardRefused
from guildery.service.sessions import Session, Sessions

TAIL_BYTES = 64 * 1024
ENGINE = "runtime/cards/{}.engine.json"
LAND = "runtime/land/improve-{}"
PRESENCE = "runtime/presence.json"
EVENTS = "memory/log/events"


@dataclass(frozen=True)
class Scan:
    """One card: its class, the signals it came from, and the instant of the scan (`at`, what their ages are counted from)."""
    card_class: CardClass
    signals: Signals
    at: datetime


class Supervision:
    """`home`: the state (GUILDERY_HOME); `cards` its journals, `sessions` its runs (only read); `clock()` the aware now."""

    def __init__(self, home: Path | str, store: StateStore, settings: Settings, cards: CardJournal, sessions: Sessions, *,
                 clock: Callable[[], datetime] | None = None):
        self._home, self._store, self._settings = Path(home), store, settings
        self._cards, self._sessions = cards, sessions
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._logs = Path(settings.get("LOGS") or Path(settings.get("RUNTIME") or self._home / "runtime") / "logs")

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Supervision":
        """The service on the real adapters: guildery.conf of the tree `code_root`, its GUILDERY_HOME the state; a reader's
        Sessions (`supervised=False`)."""
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(code_root, env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        return cls(state, StateStore(state), settings, CardJournal.for_tree(code_root, env),
                   Sessions.for_tree(code_root, env, supervised=False))

    def scan(self) -> list[Scan]:
        """Every armed orchestrated card whose verdict is not close, classified, by card id."""
        now = self._clock()
        th = Thresholds.of(self._settings.number)
        live = {cid: j for cid, j in self._cards.journals().items() if j.mode == "orchestrated" and j.verdict != "close"}
        if not live:
            return []
        runs: dict[str, Session] = {}
        for s in self._sessions.list(settle=False):   # newest first: the first of a role is its last run
            if s.role.startswith("card-"):
                runs.setdefault(s.role[len("card-"):], s)
        out = []
        for cid in sorted(live):
            sig = self._signals(cid, live[cid], runs.get(cid), now)
            out.append(Scan(supervision.classify(sig, th, now), sig, now))
        return out

    def incidents(self, days: int = 7) -> list[Incident]:
        """The incident.* entries of the event log's last `days` Paris days (today's included), normalized, oldest first,
        one per episode (guildery.domain.incidents)."""
        since = self._clock() - timedelta(days=max(1, days) - 1)
        return incidents.dedup(i for e in self._events(since) if (i := incidents.normalize(e)) is not None)

    # ------------------------------------------------------------------ signals

    def _signals(self, cid: str, j, run: Session | None, now: datetime) -> Signals:
        try:
            entries = self._cards.thread(cid)
        except CardRefused:
            entries = []
        engine = self._store.read(self._home / ENGINE.format(cid))
        engine = engine if isinstance(engine, dict) else {}
        blocked = [e for e in entries if e.get("kind") == "blocked"]
        wait_since, wait_item = supervision.wait_of(entries) if j.awaiting else (None, "")
        started = moment.parse(run.started_at) if run and run.started_at else None
        activity, live_ids = self._activity(run, started)
        flight = self._in_flight(run, live_ids) if run and run.running else None
        refusal, land_since = self._land(cid)
        respawns = engine.get("respawns")
        return Signals(
            card=cid, journal=j, run_id=run.id if run else "", run_status=run.status if run else "", run_started_at=started,
            activity_at=activity, in_flight=flight, subagents_live=len(live_ids),
            respawns=respawns if isinstance(respawns, int) and not isinstance(respawns, bool) else 0,
            budget_said=engine.get("budget_said") is True, budget_run=bool(run is not None and run.budget_exceeded),
            landed=self._landed(cid, j.built_at),
            land_refusal=refusal, land_since=land_since, wait_since=wait_since, wait_item=wait_item,
            director_active=self._director_active(now, wait_since) if wait_since else False,
            held_since=moment.parse(engine["held_since"]) if engine.get("held_since") else None,
            held_why=engine["held_why"] if isinstance(engine.get("held_why"), str) else "",
            blocked_at=moment.parse(blocked[-1]["at"]) if blocked else None)

    def _subagent_dir(self, run: Session) -> Path | None:
        return Path(run.transcript).with_suffix("") / "subagents" if run.transcript else None

    def _activity(self, run: Session | None, started: datetime | None) -> tuple[datetime | None, list[str]]:
        """The latest mtime of the run's files, never before its start, and the tool_use ids of its live sub-agents."""
        if run is None:
            return None, []
        stamps = [_mtime(self._logs / f"{run.id}.jsonl")]
        live: list[str] = []
        if run.transcript:
            stamps.append(_mtime(Path(run.transcript)))
            d = self._subagent_dir(run)
            for f in _glob(d, "agent-*.jsonl"):
                stamps.append(_mtime(f))
            for f in _glob(d, "agent-*.meta.json"):
                meta = self._store.read(f)
                if isinstance(meta, dict) and meta.get("finished") is False:
                    live.append(str(meta.get("toolUseId") or f.name))
        stamps = [t for t in [*stamps, started] if t is not None]
        return (max(stamps) if stamps else None), live

    def _in_flight(self, run: Session, live_ids: list[str]):
        """The newest unanswered leaf call of the transcript and of the live sub-agents' files (their last 64 KB)."""
        if not run.transcript:
            return None
        files = [Path(run.transcript)]
        d = self._subagent_dir(run)
        for meta_file in _glob(d, "agent-*.meta.json"):
            meta = self._store.read(meta_file)
            if isinstance(meta, dict) and meta.get("finished") is False:
                files.append(meta_file.with_name(meta_file.name.removesuffix(".meta.json") + ".jsonl"))
        found = [c for f in files if (c := supervision.in_flight(_tail(f), live=live_ids)) is not None]
        return max(found, key=lambda c: c.since, default=None)

    def _land(self, cid: str) -> tuple[tuple[int, int] | None, datetime | None]:
        p = self._home / LAND.format(cid)
        try:
            text = p.read_text()
        except OSError:
            return None, None
        code, _head, tries = (text.split() + ["", "", ""])[:3]
        if not code.isdigit():
            return None, None
        return (int(code), int(tries) if tries.isdigit() else 0), _mtime(p)

    def _events(self, since: datetime):
        """The event log's objects of the Paris days from `since`'s on."""
        day = since.astimezone(PARIS).date().isoformat()
        for f in sorted((self._home / EVENTS).glob("*.jsonl")):
            if f.stem < day:
                continue
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            for line in text.splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict):
                    yield e

    def _landed(self, cid: str, built_at: datetime | None) -> bool:
        if built_at is None:
            return False
        slug = f"improve-{cid}"
        for e in self._events(built_at):
            if e.get("kind") == "land.ok" and e.get("slug") == slug:
                t = moment.parse(e.get("ts")) if e.get("ts") else None
                if t is not None and t >= built_at:
                    return True
        return False

    def _director_active(self, now: datetime, since: datetime) -> bool:
        doc = self._store.read(self._home / PRESENCE)
        spans = presence.spans_of(self._events(since))
        return presence.director_active(now, doc if isinstance(doc, dict) else None, since, spans)


def _mtime(p: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(p.stat().st_mtime, timezone.utc)
    except OSError:
        return None


def _glob(d: Path | None, pattern: str) -> list[Path]:
    if d is None:
        return []
    try:
        return sorted(d.glob(pattern))
    except OSError:
        return []


def _tail(p: Path, n: int = TAIL_BYTES) -> list[str]:
    """The last `n` bytes of `p` as lines (the first one, likely cut, is dropped when the file is longer); [] if unreadable."""
    try:
        with open(p, "rb") as fh:
            size = fh.seek(0, os.SEEK_END)
            fh.seek(max(0, size - n))
            data = fh.read()
    except OSError:
        return []
    lines = data.decode("utf-8", errors="replace").splitlines()
    return lines[1:] if size > n else lines
