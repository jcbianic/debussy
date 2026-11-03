"""ledger: what happened and what it cost.

One place for the Guildery's account of itself, replacing the readers copied across bin/console and
the gateway:

  record(kind, **data)              one event in memory/log/events/<Paris day>.jsonl
  events(day, days, kinds, limit)   the event log, read back
  journal(day, kind)                the day's journal (governor), daily review or weekly review text
  cost(days)                        what the finished sessions cost: by model, release, purpose, role, effort, day
  quota()                           the real weekly / 5-hour quota as bin/usage left it, and its pacing
  usage(source, refresh)            bin/usage: the quota read again when its cache is stale, its pace, check code and summary
  stats(cards, delivery_ms, lands)  the board's 30-day summary (delivered, rejected, reverted, waiting)

Reads only, apart from `record`. It never refreshes the quota (bin/usage and the tick do, over the
network): it reads runtime/usage.json and asks `guildery.domain.limits` whether the week is on pace.
The $ of a session are the API-equivalent it reports, not quota %.
"""
from __future__ import annotations

import json
import os
import statistics
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Mapping, Optional

from guildery.domain import limits
from guildery.service import _usage
from guildery.service._usage import QuotaSource, UsageReport
from guildery.domain.spend import purpose
from guildery.repository.git import Git, GitError
from guildery.repository.settings import Settings
from guildery.repository.state_store import EVENTS_DIR, PARIS, StateStore

JOURNALS = {"journal": "memory/journal", "daily": "memory/log/daily", "weekly": "memory/log/weekly"}
EFFORTS = ("low", "medium", "high", "xhigh", "max")
EFFORT_DEFAULT = "défaut omp"   # no --thinking passed: omp's own default, not a missing datum
MODEL_FAMILIES = ("sonnet", "opus", "haiku")
NO_RELEASE = "(sans release)"
STATS_WINDOW_DAYS = 30
DEFAULT_TARGET_MIN = 120        # 2 h: the delivery target of an instance with no delivery_target_min
MAX_TARGET_MIN = 60 * 24 * 30


# ---------------------------------------------------------------- results

@dataclass(frozen=True)
class Window:
    """One quota window still in force: % used and when it resets (UTC)."""
    percent: float
    resets_at: datetime


@dataclass(frozen=True)
class Locked:
    """A window the account reports as locked (the message, and the reset of the window it came from)."""
    message: str
    resets_at: Optional[datetime] = None


@dataclass(frozen=True)
class QuotaStatus:
    """runtime/usage.json read as it stands. `week` / `five_hour`: None when not measured, or when it
    reset since the probe (`*_stale`: that second case). `fetched_at`: when bin/usage probed (UTC), None
    without a reading. `pace`: `limits.pace` on that reading ("unknown" when there is none, it is over
    an hour old, or the week reset since)."""
    week: Optional[Window]
    five_hour: Optional[Window]
    fetched_at: Optional[datetime]
    week_stale: bool
    five_hour_stale: bool
    locked: Optional[Locked]
    pace: limits.Pace


@dataclass(frozen=True)
class Row:
    """An aggregate of finished sessions under `key` (a model family, a release, a day, ...)."""
    key: str
    n: int
    cost_usd: float
    cost_mean_usd: Optional[float]     # over the sessions that report a cost
    dur_median_s: Optional[int]
    dur_mean_s: Optional[int]


@dataclass(frozen=True)
class CostReport:
    """The sessions ended in the last `days` Paris days, today included. `total`: the period as one row.
    `by_day`: every day, oldest first (a day with no session is an empty row). The others, by decreasing
    cost (by_effort: EFFORTS order, then « défaut omp »). by_release: the sessions that carry a release."""
    days: int
    since: str
    total: Row
    by_day: tuple[Row, ...]
    by_model: tuple[Row, ...]
    by_effort: tuple[Row, ...]
    by_purpose: tuple[Row, ...]
    by_role: tuple[Row, ...]
    by_release: tuple[Row, ...]


@dataclass(frozen=True)
class Delivery:
    """The board's summary over `window_days`. Absent measures are None, never invented."""
    window_days: int
    delivered: int
    delivered_mean_ms: Optional[int]
    delivered_median_ms: Optional[int]
    target_ms: int
    rejected: int
    reverted: int
    waiting_verdict_ms: Optional[int]       # None: no framing was decided in the window
    unpublished: Optional[int]              # None: git cannot say (no repository or no origin/main)
    shipped: tuple[str, ...] = field(default=())   # ids of the delivered cards


# ---------------------------------------------------------------- the service

class Ledger:
    """The account of one home. `home` is needed to list the session records (runtime/sessions/*.json);
    `git` (a Git on that home) only for `stats`' unpublished count; `clock` returns an aware datetime."""

    def __init__(self, store: StateStore, settings: Settings, *, home: Path | str,
                 git: Git | None = None, clock: Callable[[], datetime] | None = None):
        self._store = store
        self._settings = settings
        self._home = Path(home)
        self._git = git
        self._clock = clock or (lambda: datetime.now(PARIS))
        self._sessions_seen: dict[str, tuple[int, Optional[dict]]] = {}   # file -> (mtime_ns, its ended record)

    # ------------------------------------------------------------ events

    def record(self, kind: str, /, **data: Any) -> None:
        """Append one event, now (`StateStore.log`; the bash writers, bin/land among them, write the same line)."""
        self._store.log(kind, **data)

    def events(self, day: str | date | None = None, *, days: int = 1,
               kinds: Iterable[str] | None = None, limit: int | None = None) -> list[dict]:
        """The events of the `days` Paris days ending on `day` (default today), oldest first, only the
        given `kinds` when asked, the last `limit` when asked. A line that is not JSON is skipped."""
        last = _day(day) or self._clock().astimezone(PARIS).date()
        want = set(kinds) if kinds is not None else None
        out = []
        for i in range(days - 1, -1, -1):
            for line in self._store.read(f"{EVENTS_DIR}/{(last - timedelta(days=i)).isoformat()}.jsonl").splitlines():
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and (want is None or e.get("kind") in want):
                    out.append(e)
        out.sort(key=lambda e: e.get("ts", ""))
        return out[-limit:] if limit else out

    def journal(self, day: str | date | None = None, kind: str = "journal") -> str:
        """The text of a day's journal: `journal` (the governor's), `daily` or `weekly` (the reviews
        bin/compact writes); "" when there is none. ValueError for another kind."""
        if kind not in JOURNALS:
            raise ValueError(f"journal kind {kind!r}: one of {', '.join(JOURNALS)}")
        d = _day(day) or self._clock().astimezone(PARIS).date()
        return self._store.read(f"{JOURNALS[kind]}/{d.isoformat()}.md")

    # -------------------------------------------------------------- cost

    def cost(self, days: int = 30) -> CostReport:
        """What the sessions ended in the last `days` Paris days cost (runtime/sessions/*.json, not
        running, with a start and an end). Records are cached per file on its mtime."""
        today = self._clock().astimezone(PARIS).date()
        start = today - timedelta(days=days - 1)
        since = datetime(start.year, start.month, start.day, tzinfo=PARIS)
        rs = [r for r in self._ended_sessions() if r["end"] >= since]

        def group(key: str) -> dict[str, list[dict]]:
            out: dict[str, list[dict]] = {}
            for r in rs:
                out.setdefault(r[key], []).append(r)
            return out

        def by(key: str, order: tuple = (), skip: tuple = ()) -> tuple[Row, ...]:
            rows = [_row(k, v) for k, v in group(key).items() if k not in skip]
            return tuple(sorted(rows, key=lambda x: (order.index(x.key) if x.key in order else len(order), -x.cost_usd)))

        per_day = group("day")
        return CostReport(
            days=days, since=start.isoformat(), total=_row("", rs),
            by_day=tuple(_row(d, per_day.get(d, [])) for d in ((start + timedelta(days=i)).isoformat() for i in range(days))),
            by_model=by("model"), by_effort=by("effort", EFFORTS + (EFFORT_DEFAULT,)),
            by_purpose=by("purpose"), by_role=by("role"), by_release=by("release", skip=(NO_RELEASE,)))

    def _ended_sessions(self) -> list[dict]:
        folder = self._home / "runtime/sessions"
        seen = set()
        for f in folder.glob("*.json"):
            try:
                m = f.stat().st_mtime_ns
            except OSError:
                continue
            seen.add(f.name)
            if self._sessions_seen.get(f.name, (None,))[0] != m:
                self._sessions_seen[f.name] = (m, self._ended_record(f"runtime/sessions/{f.name}"))
        for gone in set(self._sessions_seen) - seen:
            del self._sessions_seen[gone]
        return [r for _, r in self._sessions_seen.values() if r]

    def _ended_record(self, path: str) -> Optional[dict]:
        s = self._store.read(path)
        if not isinstance(s, dict):
            return None
        a, b = _ts(s.get("started_at")), _ts(s.get("ended_at"))
        if s.get("status") == "running" or not a or not b:
            return None
        role, cost = s.get("role") or "", s.get("cost_usd")
        fam = _family(s.get("model_id") or s.get("model"))
        return {"end": b, "day": b.astimezone(PARIS).date().isoformat(), "dur": max(0.0, (b - a).total_seconds()),
                "cost": cost if isinstance(cost, (int, float)) and not isinstance(cost, bool) else None,
                "model": fam if fam in MODEL_FAMILIES else "autre", "effort": s.get("effort") or EFFORT_DEFAULT,
                "purpose": purpose(role, s.get("thread")), "role": role.split("-")[0] or role or "?",
                "release": s.get("release") or NO_RELEASE}

    # ------------------------------------------------------------- quota

    def quota(self) -> QuotaStatus:
        """The quota as runtime/usage.json holds it (never refreshed here), with its pacing. A window
        whose reset has passed says nothing (bin/usage's `fresh` holds it stale alike); a week that reset
        since the probe has no pace (unknown): the strictest of the two readings."""
        raw = self._store.read("runtime/usage.json")
        raw = raw if isinstance(raw, dict) else {}
        week_raw, five_raw = _dict(raw.get("seven_day")), _dict(raw.get("five_hour"))
        now = self._clock()
        week, week_stale = _window(week_raw, now)
        five, five_stale = _window(five_raw, now)
        fetched = raw.get("fetched_at")
        fetched = float(fetched) if _num(fetched) else None
        locked = None
        for r, w in ((week_raw, week), (five_raw, five)):
            if isinstance(r.get("locked_reason"), str) and r["locked_reason"].strip():
                locked = Locked(r["locked_reason"].strip()[:300], w.resets_at if w else None)
                break
        return QuotaStatus(week=week, five_hour=five, fetched_at=_utc(fetched) if fetched is not None else None,
                           week_stale=week_stale, five_hour_stale=five_stale, locked=locked,
                           pace=limits.pace(self._snapshot(week, week_raw, five_raw, fetched, now.timestamp())))

    @classmethod
    def for_tree(cls, code_root: Path | str, environ: Mapping[str, str] | None = None) -> "Ledger":
        """The ledger on the real files: guildery.conf of the tree `code_root` (its GUILDERY_HOME the state)."""
        import os
        env = dict(os.environ if environ is None else environ)
        settings = Settings.load(Path(code_root), env)
        state = Path(settings.get("GUILDERY_HOME") or code_root)
        Path(settings.get("RUNTIME") or state / "runtime").mkdir(parents=True, exist_ok=True)
        ledger = cls(StateStore(state), settings, home=state, git=Git(state, timeout=10))
        ledger._env = env
        return ledger

    def usage(self, source: QuotaSource | None = None, *, refresh: bool = False, fetch: bool = False) -> UsageReport:
        """What `bin/usage` says: the cached reading (runtime/usage.json) fetched again through `source` when it
        is stale, or at once with `refresh`; then its figures (`--json`), `limits.pace`'s check code and the one-line
        summary. Without a source nothing is fetched (`fetch`: the real one, the account's own: CLAUDE_CREDENTIALS or the
        Keychain, then the endpoint). A failed fetch leaves the cache as it was."""
        now = self._clock().timestamp()
        if source is None and fetch:
            env = getattr(self, "_env", None) or dict(os.environ)
            source = _usage.real_source(Path(self._settings.get("CLAUDE_CREDENTIALS") or "~/.claude/.credentials.json").expanduser(), env)
        raw = self._store.read("runtime/usage.json")
        raw = raw if isinstance(raw, dict) else {}
        fetched = failed = False
        if source is not None:
            ttl = self._settings.number("USAGE_TTL_S", 300)
            try:
                cached_at = (self._home / "runtime/usage.json").stat().st_mtime
            except OSError:
                cached_at = 0.0
            stale = refresh or not _usage.is_fresh(raw, now, ttl, source.changed_since(cached_at))
            if stale:
                got = source.fetch()
                if isinstance(got, dict):
                    raw, fetched = _usage.stamp(got, now), True
                    self._store.write("runtime/usage.json", raw, indent=2)
                else:
                    failed = True
        week_raw, five_raw = _dict(raw.get("seven_day")), _dict(raw.get("five_hour"))
        week, _ = _window(week_raw, self._clock())
        fetched_at = raw.get("fetched_at")
        snap = self._snapshot(week, week_raw, five_raw, float(fetched_at) if _num(fetched_at) else None, now)
        tick_log = Path(self._settings.get("LOGS") or self._home / "runtime/logs") / "tick.log"
        try:
            lines = tick_log.read_text(errors="replace").splitlines()
        except OSError:
            lines = []
        data = _usage.figures(raw, _usage.samples(lines), now, snap)
        if data is None:
            return UsageReport(None, 4, "", fetched, failed)
        note = _usage.budget_note((label, self._settings.get(prefix), _ts(self._settings.get(prefix + "_UNTIL")))
                                  for label, prefix in (("week", "BUDGET_WEEK"), ("5h", "BUDGET_5H")))
        return UsageReport(data, limits.pace(snap).rc, _usage.summary(data, note), fetched, failed)

    def _snapshot(self, week: Optional[Window], week_raw: dict, five_raw: dict,
                  fetched: Optional[float], now: float) -> limits.Snapshot:
        s = self._settings
        reading = None
        if week is not None and fetched is not None:
            five = five_raw.get("utilization")
            reading = limits.Quota(week_used=float(week_raw["utilization"]), resets_at=week.resets_at.timestamp(),
                                   fetched_at=fetched, five_hour_used=float(five) if _num(five) else None)
        until = _ts(s.get("PACE_UNTIL"))
        # guildery.conf's values already carry the Director's budget instruction, and `limits` applies
        # it again from the levels below: idempotent (a cap is a min, burn and frugal set the same values).
        lim = limits.Limits(weekly_hard_pct=s.number("WEEKLY_HARD_PCT", 95), five_hour_hold_pct=s.number("FIVE_HOUR_HOLD_PCT", 90),
                            five_hour_frugal_pct=s.number("FIVE_HOUR_FRUGAL_PCT", 40),
                            pace_until=until.timestamp() if until else None)
        budget = limits.Budget(week=self._level("BUDGET_WEEK"), five_hour=self._level("BUDGET_5H"))
        return limits.Snapshot(now=now, quota=reading, limits=lim, budget=budget)

    def _level(self, prefix: str) -> Optional[limits.Level]:
        s = self._settings
        until, mode = _ts(s.get(prefix + "_UNTIL")), s.get(prefix)
        if not mode or until is None:
            return None
        cap = s.get(prefix + "_CAP").strip()
        return limits.Level(mode, until.timestamp(), float(cap) if cap.isdigit() else None)

    # ------------------------------------------------------------- stats

    def stats(self, cards: Iterable[Mapping], delivery_ms: Mapping[str, Optional[int]],
              lands: Mapping[str, list[dict]]) -> Delivery:
        """The board over the last 30 days. `cards`: the improvement cards (id, stage, done_at, framed_at,
        reply{answer, at}); `delivery_ms`: card id -> go-to-landing time when known; `lands`: the land
        events by slug (`improve-<id>`). Waiting counts decided framings only: a wait in progress would
        change the figure every second. Unpublished: shipped cards with a landed commit on main and not
        on origin/main (local refs, no network)."""
        now = self._clock().astimezone(timezone.utc)
        since = now - timedelta(days=STATS_WINDOW_DAYS)

        def inside(s) -> bool:
            d = _ts(s)
            return d is not None and since <= d <= now

        delivered, rejected, waits, shipped, wait_seen = [], 0, 0, [], False
        for c in cards:
            reply = c.get("reply") or {}
            if c["stage"] == "landed" and inside(c.get("done_at")):
                delivered.append(delivery_ms.get(c["id"]))
                shipped.append(c["id"])
            elif c["stage"] == "closed" and reply.get("answer") == "close" and inside(c.get("done_at")):
                rejected += 1
            a, f = _ts(reply.get("at")), _ts(c.get("framed_at"))
            if a and f and a >= f and inside(reply.get("at")):
                waits, wait_seen = waits + int((a - f).total_seconds() * 1000), True
        measured = [ms for ms in delivered if ms is not None]
        reverted = sum(1 for evs in lands.values() for e in evs if _is_revert(e) and inside(e.get("ts")))
        unpublished = None
        if (unpub := self._unpublished_commits()) is not None:
            unpublished = sum(1 for pid in shipped
                              if any(c in unpub for e in lands.get(f"improve-{pid}", []) if _is_success(e)
                                     for c in (e.get("commits") or []) if isinstance(c, str)))
        return Delivery(window_days=STATS_WINDOW_DAYS, delivered=len(delivered),
                        delivered_mean_ms=int(statistics.fmean(measured)) if measured else None,
                        delivered_median_ms=int(statistics.median(measured)) if measured else None,
                        target_ms=self._target_min() * 60_000, rejected=rejected, reverted=reverted,
                        waiting_verdict_ms=waits if wait_seen else None, unpublished=unpublished, shipped=tuple(shipped))

    def _target_min(self) -> int:
        """`delivery_target_min` of operating/improvement-themes.json when a positive, reasonable integer."""
        d = self._store.read("operating/improvement-themes.json")
        v = d.get("delivery_target_min") if isinstance(d, dict) else None
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 < v <= MAX_TARGET_MIN else DEFAULT_TARGET_MIN

    def _unpublished_commits(self) -> Optional[set[str]]:
        if self._git is None:
            return None
        try:
            return set(self._git.read("rev-list", "main", "^origin/main").split())
        except (GitError, OSError):
            return None


# ---------------------------------------------------------------- internal

def _day(d: str | date | None) -> Optional[date]:
    return date.fromisoformat(d) if isinstance(d, str) else d


def _ts(s: Any) -> Optional[datetime]:
    """An ISO timestamp as an aware datetime (a naive one is Paris time); None when it is not one."""
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=PARIS)


def _utc(epoch: float) -> datetime:
    return datetime.fromtimestamp(epoch, timezone.utc)


def _num(x: Any) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _dict(x: Any) -> dict:
    return x if isinstance(x, dict) else {}


def _window(w: dict, now: datetime) -> tuple[Optional[Window], bool]:
    """(the window, stale?). No utilization, or no reset date (the window has not started): no window, not stale."""
    u = w.get("utilization")
    at = _ts(w.get("resets_at"))
    if not _num(u) or at is None:
        return None, False
    if at <= now:
        return None, True
    return Window(round(float(u), 1), at.astimezone(timezone.utc)), False


def _family(m: Any) -> str:
    """'claude-sonnet-5-5' and 'sonnet' are one family; the raw id when it is none of them."""
    m = str(m or "").lower()
    return next((f for f in MODEL_FAMILIES if f in m), m or "?")


def _row(key: str, rs: list[dict]) -> Row:
    costs, durs = [r["cost"] for r in rs if r["cost"] is not None], [r["dur"] for r in rs]
    return Row(key=key, n=len(rs), cost_usd=round(sum(costs), 2),
               cost_mean_usd=round(sum(costs) / len(costs), 2) if costs else None,
               dur_median_s=round(statistics.median(durs)) if durs else None,
               dur_mean_s=round(sum(durs) / len(durs)) if durs else None)


def _is_success(e: dict) -> bool:
    return e.get("kind") == "land.ok" or (e.get("kind") == "land.approved" and e.get("landed") is True)


def _is_revert(e: dict) -> bool:
    """bin/land undid a landing: a service did not come back up."""
    return e.get("kind") == "land.refused" and e.get("reason") == "inactive" and "reverted by" in str(e.get("detail") or "")
