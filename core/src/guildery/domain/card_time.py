"""guildery.domain.card_time: how long an orchestrated card took, phase by phase, pure.

`timeline` reads what the card left (the lines of its journal, the records of its `card-<id>` runs, the `land.*` events of
`improve-<id>`, its sub-agents) and says it as timed phases, each split into work, Director wait and system time:

    phase     one of PHASES (a free or old label is « autre »), from armed to the land.ok with no gap: the phases' durations add
              up to the card's. The journal moves a phase with its `phase` lines and, by itself, with an `ask --validate`
              (validation, unless the card already reached the landing) and `ready` (livraison); the card starts in cadrage.
    wait      the Director's wait: from a `frame` or an `ask` to its answer (the rule of card_dag: the answer closes the latest
              open wait, a validation or a refuse the validation asks, a verdict the frames); one still open at the end of the
              journal runs to the end. A `blocked` card is not a Director wait, and a free text alone answers nothing.
    work      run time (and sub-agent, check and landing-test time) outside that wait; bin/land's tests count as work.
    system    the rest: pool, queues, lock, a blocked card.

The end is the land.ok; without one the card is live (a run is `running`, or the Director owes an answer: it runs to `now`) or
it ends at the last thing the card left. A phase that cannot be closed stays open (`open`) and no end is invented.

Besides the journal's own kinds, the three timing lines `card_log` defines are read here, in the shape it gives them:
- `run` (engine): `event` start|resume|held|told|delivered, `run` (the run's id), `why`. `held` (`why` the reason, « pool plein »
  when it has none; one line per streak) says the pool was full when the session had to start or resume: it lasts until the
  next run starts. `resume` is the resume signal (when the journal has any `start` or `resume` line it says them, else the run
  records' every run after the first). `told` marks a moment and says nothing more. A run's duration and cost come from the run
  records; with none, a `start` or `resume` line opens a coarse run that the next `held` or `delivered` line (or the next run) ends.
- `agent` (orchestrator): `role`, `state` start|end, `cost_usd` (on the end), `note`. An `end` pairs with the earliest open `start`
  of the same role: that is the agent's start, end and duration; a `start` never ended is an agent still running (`open`, no end
  yet: its time counts as work only while the card is live), an `end` with no `start` has no duration. When the journal has any
  agent line, they replace the DAG's sub-agents.
- `check` (orchestrator): `what` tests|review, `ok`, `text` (its label); it has no duration.

The header of the journal (variant A) is the Timeline itself: `total_s`, `cost_usd`, the three parts `work_s` / `wait_s` /
`system_s` (each phase has the same three), and `friction`, the count of each signal kind (`friction_count`: all but the resumes).

Signals (friction): a refused or held landing, a resume (a `resume` line, else every run record after the first), a « pool plein », a Director wait over
LONG_WAIT_S, and a free-text answer (a message outside a verdict).

Cost: a resumed run's `cost_usd` is the session's cost so far, not its own: a run with the same `session` as an earlier one and a
cost not below that one's costs the difference. A run's cost is split across the phases in proportion to its time in each; the
part of a run outside the card (before the first phase, after the land.ok) goes to the first or last phase, so the phases'
costs add up to the card's. Sub-agent costs are inside the runs' and never added.

No I/O, no clock: `now` is a parameter. It imports `card_log` only (and `moment`).
"""
from __future__ import annotations

import re
import unicodedata
from bisect import bisect_right
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from . import card_log, delivered, moment

PHASES = card_log.PHASES      # the closed list, defined once (card_log)
OTHER = "autre"
LONG_WAIT_S = 20 * 60          # a Director wait over this is friction
SIGNALS = ("refused", "held", "resume", "long_wait", "free_text")   # also the order of two signals of the same instant
DETAIL_MAX = 300
_LAND_CODE = {"worktree": 1, "lock": 1, "usage": 1, "conflict": 2, "test": 3, "tests": 3}   # bin/land's exit codes by reason (as card_dag's)
_TESTS = re.compile(r"tests:\s*\d+\s*\(\s*([0-9.]+)\s*s")
_BY_FOLD: dict[str, str] = {}


@dataclass(frozen=True)
class Signal:
    kind: str                      # one of SIGNALS
    at: datetime
    label: str
    seconds: float | None = None   # how long it lasted, when it lasted (a wait, a pool plein)


@dataclass(frozen=True)
class Wait:
    start: datetime
    end: datetime
    kind: str                      # frame | ask
    seconds: float
    open: bool = False             # still unanswered at the end of the card


@dataclass(frozen=True)
class Agent:
    type: str                      # implementer, reviewer… (without `card-`)
    label: str
    start: datetime | None
    end: datetime | None
    duration_s: float | None
    cost_usd: float | None         # already inside the runs' cost
    id: str = ""
    source: str = "dag"            # journal | dag
    open: bool = False             # started and not ended (a journal agent still running)


@dataclass(frozen=True)
class Attempt:
    at: datetime
    outcome: str                   # ok | refused | held
    reason: str
    code: int                      # bin/land's exit code (0 landed, 0 also when the reason is unknown)
    detail: str
    tests_s: float | None = None   # the time of its bin/test, when the event says it


@dataclass(frozen=True)
class Check:
    at: datetime
    label: str
    ok: bool | None
    duration_s: float | None


@dataclass(frozen=True)
class Run:
    n: int
    id: str
    start: datetime
    end: datetime | None           # None while it runs or when the record has no end
    duration_s: float | None
    cost_usd: float | None         # its own cost (see the module's note on resumed runs)
    status: str = ""
    session: str = ""


@dataclass(frozen=True)
class Phase:
    label: str                     # one of PHASES, or « autre »
    start: datetime
    end: datetime
    open: bool                     # the last phase of a card that has no land.ok
    duration_s: float
    work_s: float
    wait_s: float
    system_s: float
    cost_usd: float | None
    raw: tuple = ()                # « autre »: the labels the journal wrote
    actors: tuple = ()             # orchestrator, director, the agent types, land
    agents: tuple = ()
    lands: tuple = ()
    checks: tuple = ()
    waits: tuple = ()
    signals: tuple = ()


@dataclass(frozen=True)
class Timeline:
    start: datetime | None = None
    end: datetime | None = None
    live: bool = False
    total_s: float = 0
    work_s: float = 0
    wait_s: float = 0
    system_s: float = 0
    cost_usd: float | None = None
    phases: tuple = ()
    signals: tuple = ()
    runs: tuple = ()
    friction: tuple = ()           # ((kind, n), …) for each of SIGNALS, in that order
    friction_count: int = 0        # the signals but the resumes (every Director answer wakes the session: a resume is the norm)
    held_s: float = 0              # the time lost to a full pool


def _fold(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)).strip()


def _label(raw) -> str:
    """The closed-list name of a `phase` label (case and accents aside), else « autre »."""
    if not _BY_FOLD:
        _BY_FOLD.update({_fold(p): p for p in PHASES})
        _BY_FOLD[_fold("atterrissage")] = "livraison"   # the old label of the same phase, still in the journals written before
    return _BY_FOLD.get(_fold(str(raw)), OTHER)


def _get(x, name: str, default=None):
    """A field of a record: a dict key or an attribute (a `run_reading.Subagent`)."""
    v = x.get(name) if isinstance(x, Mapping) else getattr(x, name, None)
    return default if v is None else v


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _t(s) -> datetime | None:
    return moment.parse(s) if s else None


def _cut(s, n: int = DETAIL_MAX) -> str:
    s = str(s or "")
    return s if len(s) <= n else s[: n - 1] + "…"


# --- intervals (epoch seconds) -------------------------------------------------------------------

def _merge(iv: Iterable[tuple[float, float]]) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    for a, b in sorted(x for x in iv if x[1] > x[0]):
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def _minus(iv: list[tuple[float, float]], cut: list[tuple[float, float]]) -> list[tuple[float, float]]:
    out = []
    for a, b in iv:
        for c, d in cut:
            if d <= a or c >= b:
                continue
            if c > a:
                out.append((a, c))
            a = max(a, d)
            if a >= b:
                break
        if a < b:
            out.append((a, b))
    return out


def _overlap(iv: list[tuple[float, float]], a: float, b: float) -> float:
    return sum(max(0.0, min(y, b) - max(x, a)) for x, y in iv)


# --- the journal ---------------------------------------------------------------------------------

def _lines(entries: Sequence) -> list[tuple[datetime, dict]]:
    """The valid lines since the last `armed`, with their instant: those that pass `card_log`'s `entry_faults`."""
    out: list[tuple[datetime, dict]] = []
    for e in entries:
        if not isinstance(e, Mapping):
            continue
        e = dict(e)
        if card_log.entry_faults(e):
            continue
        if e["kind"] == "armed":
            out = []
        out.append((moment.parse(e["at"]), e))
    return out


def _waits(lines: list[tuple[datetime, dict]]) -> tuple[list[Wait], tuple[datetime, str] | None]:
    """The answered Director waits, and the latest wait still open: card_dag's rule (the answer closes the latest open wait)."""
    done: list[Wait] = []
    opened: list[tuple[datetime, str, str, bool]] = []   # (at, kind, ask id, validate)
    for t, e in lines:
        k = e["kind"]
        if k == "frame":
            opened.append((t, "frame", "", False))
        elif k == "ask":
            opened.append((t, "ask", e["id"], bool(e["validate"])))
        elif k == "answer":
            verdict, q = e.get("verdict"), e.get("question")
            if not (verdict or q):
                continue    # a text alone is the Director's own message: it answers nothing
            if opened:
                done.append(Wait(opened[-1][0], t, opened[-1][1], (t - opened[-1][0]).total_seconds()))
            if q:
                opened = [w for w in opened if w[2] != q]
            elif verdict in ("validate", "refuse"):
                opened = [w for w in opened if not w[3]]
            else:
                opened = [w for w in opened if w[1] != "frame"]
    return done, ((opened[-1][0], opened[-1][1]) if opened else None)


def _attempts(lands: Sequence, start: datetime) -> list[Attempt]:
    out = []
    for e in lands:
        t = _t(_get(e, "ts"))
        kind = _get(e, "kind", "")
        if t is None or t < start or not isinstance(kind, str):
            continue
        if delivered.is_delivered({"kind": kind, "landed": _get(e, "landed")}):
            outcome = "ok"
        elif kind in ("land.refused", "land.held"):
            outcome = "held" if kind == "land.held" else "refused"
        else:
            continue
        reason = str(_get(e, "reason", ""))
        tests = _get(e, "tests_s")
        if not _num(tests):
            found = [float(m.group(1)) for c in (_get(e, "checks", []) if isinstance(_get(e, "checks", []), list) else [])
                     for m in [_TESTS.search(str(c))] if m]
            tests = found[0] if found else None
        out.append(Attempt(t, outcome, reason, 0 if outcome == "ok" else _LAND_CODE.get(reason, 0), _cut(_get(e, "detail", "")), tests))
    return sorted(out, key=lambda a: a.at)


def _records(runs: Sequence, lines: list[tuple[datetime, dict]]) -> list[dict]:
    """The run records, by start: the `runs` given, else a coarse run for each `start` or `resume` line, ended by the next `held` or `delivered`."""
    recs = [dict(r) for r in runs if isinstance(r, Mapping)]
    if not recs:
        cur = None
        for _, e in (x for x in lines if x[1]["kind"] == "run"):
            if e["event"] in ("start", "resume"):
                recs += [cur] if cur else []
                cur = {"id": e.get("run") or "", "started_at": e["at"]}
            elif e["event"] in ("held", "delivered") and cur:
                recs.append({**cur, "ended_at": e["at"]})
                cur = None
        recs += [cur] if cur else []
    return sorted((r for r in recs if _t(r.get("started_at"))), key=lambda r: _t(r["started_at"]))


def _journal_agents(lines: list[tuple[datetime, dict]]) -> list[Agent]:
    """Each `end` paired with the earliest open `start` of its role; a start left open is a running agent, an end alone has no duration."""
    pending: dict[str, list[tuple[datetime, dict]]] = {}
    out: list[tuple[datetime, Agent]] = []
    for t, e in lines:
        if e["kind"] != "agent":
            continue
        role = e["role"]
        if e["state"] == "start":
            pending.setdefault(role, []).append((t, e))
            continue
        began = pending[role].pop(0) if pending.get(role) else None
        note = e.get("note") or (began[1].get("note") if began else None)
        cost = e.get("cost_usd") if _num(e.get("cost_usd")) else None
        out.append((began[0] if began else t, Agent(role, str(note or role), began[0] if began else None, t,
                                                   (t - began[0]).total_seconds() if began else None, cost, "", "journal")))
    out += [(t, Agent(role, str(e.get("note") or role), t, None, None, None, "", "journal", True))
            for role, started in pending.items() for t, e in started]
    return [a for _, a in sorted(out, key=lambda x: x[0])]


def _agents(agents: Sequence, lines: list[tuple[datetime, dict]]) -> list[Agent]:
    mine = _journal_agents(lines)
    if mine:
        return mine
    for a in agents:
        start, end = _t(_get(a, "started_at")), _t(_get(a, "ended_at"))
        if start is None and end is None:
            continue
        kind = str(_get(a, "agent_type", "") or "agent")
        usage = _get(a, "usage")
        cost = usage.get("costUsd") if isinstance(usage, Mapping) and _num(usage.get("costUsd")) else None
        dur = _get(a, "duration_s")
        mine.append(Agent(kind[5:] if kind.startswith("card-") else kind, str(_get(a, "description", "") or kind), start, end,
                          dur if _num(dur) else (end - start).total_seconds() if start and end else None, cost, str(_get(a, "agent_id", "")), "dag"))
    return mine


def _checks(lines: list[tuple[datetime, dict]]) -> list[Check]:
    return [Check(t, e["text"], e["ok"], None) for t, e in lines if e["kind"] == "check"]


def _transitions(lines: list[tuple[datetime, dict]], start: datetime) -> list[tuple[datetime, str, str]]:
    """(instant, label, raw label) each time the phase changes; the card starts in cadrage."""
    out = [(start, "cadrage", "")]
    for t, e in lines:
        new = raw = None
        if e["kind"] == "phase":
            new, raw = _label(e["label"]), e["label"]
        elif e["kind"] == "ask" and e["validate"] and out[-1][1] != "livraison":
            new = "validation"
        elif e["kind"] == "ready":
            new = "livraison"
        if new:
            out.append((max(t, out[-1][0]), new, raw if new == OTHER else ""))
    return out


def _segments(trans: list[tuple[datetime, str, str]], end: datetime) -> list[list]:
    """[label, raws, start, end] without the zero-length ones, the adjacent ones of the same label merged."""
    segs: list[list] = []
    for i, (t, label, raw) in enumerate(trans):
        stop = trans[i + 1][0] if i + 1 < len(trans) else end
        t, stop = min(t, end), min(stop, end)
        if stop <= t and (i or len(trans) > 1):
            continue
        if segs and segs[-1][0] == label:
            segs[-1][1] += (raw,) if raw and raw not in segs[-1][1] else ()
            segs[-1][3] = stop
        else:
            segs.append([label, (raw,) if raw else (), t, stop])
    return segs


def _run_costs(recs: list[dict]) -> list[float | None]:
    """Each run's own cost: a resumed run's `cost_usd` is the session's total so far (see the module's note)."""
    last: dict[str, float] = {}
    out: list[float | None] = []
    for r in recs:
        c, s = r.get("cost_usd"), str(r.get("session") or "")
        if not _num(c):
            out.append(None)
            continue
        out.append(c - last[s] if s in last and c >= last[s] else float(c))
        if s:
            last[s] = float(c)
    return out


def timeline(entries: Sequence, runs: Sequence, lands: Sequence, agents: Sequence, now: datetime) -> Timeline:
    """The card's phases and their summary. `entries`: the journal's lines; `runs`: the records of the role card-<id>; `lands`: the land.* events
    of improve-<id>; `agents`: the DAG's sub-agents (`run_reading.Subagent` or dicts of the same fields); `now`: the instant a live
    card runs to. A journal with no orchestrated `armed` line has no timeline (an empty Timeline)."""
    entries = list(entries)
    j = card_log.fold(entries)
    if j.mode != "orchestrated" or j.armed_at is None:
        return Timeline()
    start = j.armed_at
    lines = _lines(entries)
    recs = _records(runs, lines)
    attempts = _attempts(lands, start)
    ags = _agents(agents, lines)
    checks = _checks(lines)
    done, open_wait = _waits(lines)

    ok = [a.at for a in attempts if a.outcome == "ok"]
    seen = [t for t, _ in lines] + [a.at for a in attempts] + [d for r in recs for d in (_t(r["started_at"]), _t(r.get("ended_at"))) if d] \
        + [d for a in ags for d in (a.start, a.end) if d]
    awaiting = j.awaiting == "director" and not j.reframing and j.verdict != "close"
    live = not ok and (any(r.get("status") == "running" for r in recs) or awaiting)
    end = max(ok) if ok else max(now, max(seen)) if live else max(seen)
    end = max(end, start)
    if open_wait and awaiting and open_wait[0] < end:
        done.append(Wait(open_wait[0], end, open_wait[1], (end - open_wait[0]).total_seconds(), True))

    segs = _segments(_transitions(lines, start), end)
    starts = [s[2].timestamp() for s in segs]
    a0, b0 = start.timestamp(), end.timestamp()

    def phase_of(t: datetime) -> int:
        return min(max(bisect_right(starts, t.timestamp()) - 1, 0), len(segs) - 1)

    # the runs: their span (an unended one closes at the next run, the last at the end) and their own cost
    spans, costs = [], _run_costs(recs)
    for i, r in enumerate(recs):
        s = _t(r["started_at"])
        stop = _t(r.get("ended_at")) or (_t(recs[i + 1]["started_at"]) if i + 1 < len(recs) else end)
        spans.append((s.timestamp(), max(stop.timestamp(), s.timestamp())))
    run_list = tuple(Run(i + 1, str(r.get("id") or ""), _t(r["started_at"]), _t(r.get("ended_at")),
                         (spans[i][1] - spans[i][0]) if _t(r.get("ended_at")) or r.get("status") == "running" else None, costs[i],
                         str(r.get("status") or ""), str(r.get("session") or "")) for i, r in enumerate(recs))

    waits = _merge((w.start.timestamp(), w.end.timestamp()) for w in done)
    working = _merge(spans + [(a.start.timestamp(), (a.end or (end if live else a.start)).timestamp()) for a in ags if a.start]
                     + [(a.at.timestamp() - a.tests_s, a.at.timestamp()) for a in attempts if a.tests_s]
                     + [(c.at.timestamp() - c.duration_s, c.at.timestamp()) for c in checks if c.duration_s])
    working = _minus(working, waits)

    held: list[Signal] = []
    run_starts = sorted(s for s, _ in spans)
    for t, e in lines:
        if e["kind"] == "run" and e["event"] == "held":
            nxt = next((s for s in run_starts if s > t.timestamp()), None)
            held.append(Signal("held", t, _cut(e.get("why"), 120) or "pool plein", nxt - t.timestamp() if nxt else None))
    said = any(e["kind"] == "run" and e["event"] in ("start", "resume") for _, e in lines)
    resumes = [Signal("resume", t, _cut(e.get("why"), 80) or e.get("run") or "reprise") for t, e in lines if e["kind"] == "run" and e["event"] == "resume"] \
        if said else [Signal("resume", r.start, f"run {r.n}") for r in run_list[1:]]
    signals = held + [Signal("refused", a.at, a.reason or a.outcome) for a in attempts if a.outcome != "ok"] \
        + resumes \
        + [Signal("long_wait", w.start, w.kind, w.seconds) for w in done if w.seconds > LONG_WAIT_S] \
        + [Signal("free_text", t, _cut(e.get("text"), 80)) for t, e in lines
           if e["kind"] == "answer" and e.get("verdict") is None and e.get("question") is None]
    signals.sort(key=lambda s: (s.at, SIGNALS.index(s.kind)))

    # the cost of each run, split across the phases by the time it spent in each (the first and last phases reach out)
    cost = [0.0] * len(segs)
    for (s, e), c in zip(spans, costs):
        if not c:
            continue
        for i in range(len(segs)):
            lo = float("-inf") if i == 0 else starts[i]
            hi = float("inf") if i == len(segs) - 1 else segs[i][3].timestamp()
            cost[i] += c * ((max(0.0, min(e, hi) - max(s, lo)) / (e - s)) if e > s else float(lo <= s < hi))
    known = [c for c in costs if c is not None]

    phases = []
    for i, (label, raws, p0, p1) in enumerate(segs):
        a, b = p0.timestamp(), p1.timestamp()
        wait_s, work_s = _overlap(waits, a, b), _overlap(working, a, b)
        mine = [x for x in done if phase_of(x.start) == i]
        mine_ags = tuple(g for g in ags if phase_of(g.start or g.end) == i)
        mine_lands = tuple(x for x in attempts if phase_of(x.at) == i)
        in_phase = [x for x in range(len(recs)) if spans[x][0] < b and spans[x][1] > a]
        actors = (("orchestrator",) if in_phase else ()) + (("director",) if wait_s else ()) \
            + tuple(dict.fromkeys(g.type for g in mine_ags)) + (("land",) if mine_lands else ())
        phases.append(Phase(label, p0, p1, not ok and i == len(segs) - 1, b - a, work_s, wait_s, (b - a) - wait_s - work_s,
                            cost[i] if known else None, raws, actors, mine_ags, mine_lands,
                            tuple(c for c in checks if phase_of(c.at) == i), tuple(mine),
                            tuple(s for s in signals if phase_of(s.at) == i)))

    total, wait_all, work_all = b0 - a0, _overlap(waits, a0, b0), _overlap(working, a0, b0)
    system_all = total - wait_all - work_all
    counts = {k: sum(1 for s in signals if s.kind == k) for k in SIGNALS}
    friction = tuple((k, counts[k]) for k in SIGNALS)
    return Timeline(start, end, live, total, work_all, wait_all, system_all, sum(known) if known else None, tuple(phases),
                    tuple(signals), run_list, friction, sum(n for k, n in friction if k != "resume"), sum(x.seconds or 0 for x in held))
