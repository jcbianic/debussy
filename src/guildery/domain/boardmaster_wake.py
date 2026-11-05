"""boardmaster_wake: whether the tick wakes the Board Master this pass, and the brief it hands it (SUP-13, design § 11, § 12), pure.

The tick sees, an LLM judges: the Board Master is woken about hourly when the board changed, at once when its inbox holds a
message (a task-master's escalate, the tick's supervisor-failed, the Director). No I/O, no clock: the caller passes its state
(runtime/supervision/boardmaster.json, the tick its only writer), this pass's digest and `now`.

  decide(state, digest, inbox, *, active, running, failures, last_failure_at, now, every_s, backoff_s, what) -> Decision
      first row that matches wins (SUP_BM off is the caller's: no decision at all):
      a wake of the Board Master still running            skip, nothing saved (whoever started it)
      2 failures in a row, the last within backoff        held "failed" (then one try once the backoff is over)
      no live card, no incident in 24 h (`active` False),  nothing
        and no inbox
      the inbox holds n messages                          wake, reason `urgent: inbox (n)`, the interval ignored
      1 failure and the digest is not the committed one   wake, reason `retry`
      the digest is the committed one                     nothing
      the last opened wake is younger than `every_s`      nothing, nothing saved (tried again next pass)
      otherwise                                           wake, reason `changed: <what>`
  A wake's digest is what to commit once it ends done (or stopped): until then it is pending, and a failed, lost or
  over-budget wake leaves the committed one, so the same change is tried again.

  board_digest(rows, last_episode, registry_rows, inbox, held=()) -> str   sha256 of: the sorted (card, class) of the live
      cards, keys left out (a new run of a moving card is no change); the newest closed episode's id; the task-masters'
      registry (id, live slots, failures, retired); the cards held SUP_HELD_MIN or more; the inbox's file names.
  headline(rows) -> str   what changed, for the reason: `2 live, judgment: d14 blocked`.
  state_of(doc) -> State   the committed digest and the last opened wake's instant; anything malformed reads as nothing.

The brief (« ## The board », what Supervision._prompt puts between the inbox and the verbs):
  flow(rows, incidents, now) -> {now: {step: {live, judgment, oldest: (card, class, age_s)}}, steps: {step: {24h, 7d: {n, p50_s,
      p90_s}}}, causes: {cause: {24h, 7d, episodes}}}: the speed of the board. A card's step is its SELF_WORKFLOW step
      (episodes.step_id); `oldest` is the card longest in its class among those needing judgment (else among all); the history
      is the closed episodes (incidents.aggregate) of the last 24 h and 7 days. The lead time Go -> landed is not built yet.
  brief(rows, incidents, episodes_open, registry, memos, report, costs, proposals, now, *, acts_flag, actions, postmortems,
        every) -> str
      one line per section: the header (SUP_BM_ACTS, the day's proposals out of PROPOSALS_DAY), flow now, stalls by step, by
      cause (with the episode ids a proposal cites), the open episodes and the acts in them, the held cards and why, the
      task-masters (slots, failures, the day's wakes and cost, their memo cut to MEMO_CHARS), the day's costs per family, its
      last report, its proposals of 7 days and their state, then (SUP-17) the sealed task-master post-mortems no roll-up covers
      yet (`postmortems`, oldest sealed first; `every`: SUP_PM_EVERY_TM), one line each: leads, never evidence for `propose`.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta

from . import incidents as incidents_
from . import moment
from .custody import Registry
from .episodes import Episode
from .incidents import Incident
from .supervision import FAILURES, JUDGMENT

PROPOSALS_DAY = 2     # the Board Master's proposals a Paris day (supervise_caps.RULES["propose"])
MEMO_CHARS = 300      # a task-master's memo, as the brief cuts it
DAY_S, WEEK_S = 86400, 7 * 86400


@dataclass(frozen=True)
class Row:
    """One live card for the brief: its class and since when, its step, whether it needs judgment, why it is held."""
    card: str
    cls: str
    since: datetime | None
    step: str
    judgment: bool
    held_why: str = ""


@dataclass(frozen=True)
class State:
    """What the Board Master last judged (the committed digest) and when its last wake was opened (`at`)."""
    digest: str = ""
    at: datetime | None = None


@dataclass(frozen=True)
class Decision:
    """`wake`: open a session (`reason` says why, `digest` what it commits once it ends done); `held`: why it is held."""
    wake: bool = False
    reason: str = ""
    held: str = ""
    digest: str = ""


def state_of(doc) -> State:
    """The State of runtime/supervision/boardmaster.json ({digest, at, ...}); a malformed field reads as empty."""
    doc = doc if isinstance(doc, Mapping) else {}
    digest = doc.get("digest") if isinstance(doc.get("digest"), str) else ""
    at = moment.parse(doc["at"]) if isinstance(doc.get("at"), str) else None
    return State(digest, at)


def board_digest(rows: Iterable[tuple[str, str]], last_episode: str, registry_rows: Iterable[tuple[str, int, int, bool]],
                 inbox: Iterable[str], held: Iterable[str] = ()) -> str:
    """sha256 of what the Board Master watches (the module's doc): order-independent, no timestamp, no class key in it."""
    doc = {"cards": sorted([str(c), str(k)] for c, k in rows), "episode": last_episode or "",
           "registry": sorted([str(i), int(n), int(f), bool(r)] for i, n, f, r in registry_rows),
           "held": sorted(set(held)), "inbox": sorted(inbox)}
    return hashlib.sha256(json.dumps(doc).encode()).hexdigest()


def headline(rows: Iterable[tuple[str, str]]) -> str:
    """`<n> live`, then the cards in a judgment class: `2 live, judgment: d14 blocked, d16 director-overdue`."""
    rows = sorted(rows)
    judged = [f"{c} {k}" for c, k in rows if k in JUDGMENT]
    return f"{len(rows)} live" + (f", judgment: {', '.join(judged)}" if judged else "")


def decide(state: State, digest: str, inbox: list[str], *, active: bool, running: bool, failures: int,
           last_failure_at: datetime | None, now: datetime, every_s: float, backoff_s: float, what: str = "") -> Decision:
    """This pass's decision for the Board Master (the table of the module's doc)."""
    if running:
        return Decision()
    if failures >= FAILURES and last_failure_at is not None and (now - last_failure_at).total_seconds() < backoff_s:
        return Decision(held="failed")
    if not active and not inbox:
        return Decision()
    if inbox:
        return Decision(wake=True, reason=f"urgent: inbox ({len(inbox)})", digest=digest)
    if failures == 1 and digest != state.digest:
        return Decision(wake=True, reason="retry", digest=digest)
    if digest == state.digest:
        return Decision()
    if state.at is not None and (now - state.at).total_seconds() < every_s:
        return Decision()
    return Decision(wake=True, reason=f"changed: {what}" if what else "changed", digest=digest)


# ---------------------------------------------------------------------- the brief

def _age(seconds: float) -> str:
    m = max(0, int(seconds // 60))
    return f"{m} min" if m < 120 else f"{m // 60} h {m % 60:02d}"


def _hm(at: datetime) -> str:
    return at.astimezone(moment.PARIS).strftime("%H:%M")


def _span(i: Incident, now: datetime, seconds: float) -> bool:
    return i.at is not None and now.timestamp() - seconds <= i.at.timestamp() <= now.timestamp()


def flow(rows: Iterable[Row], incidents: Iterable[Incident], now: datetime) -> dict:
    """The speed of the board (the module's doc): now per step, the closed episodes by step and by cause over 24 h and 7 d."""
    out: dict = {"now": {}, "steps": {}, "causes": {}}
    by_step: dict[str, list[Row]] = {}
    for r in rows:
        by_step.setdefault(r.step, []).append(r)
    for step, group in sorted(by_step.items()):
        judged = [r for r in group if r.judgment]
        pool = [r for r in (judged or group) if r.since is not None]
        old = min(pool, key=lambda r: r.since, default=None)
        out["now"][step] = {"live": len(group), "judgment": len(judged),
                            "oldest": (old.card, old.cls, int((now - old.since).total_seconds())) if old else None}
    found = list(incidents)
    agg = {k: incidents_.aggregate(found, now - timedelta(seconds=s), now) for k, s in (("24h", DAY_S), ("7d", WEEK_S))}
    for step in sorted(set(agg["7d"]["by_step"]) | set(agg["24h"]["by_step"])):
        out["steps"][step] = {k: {f: (agg[k]["by_step"].get(step) or {"n": 0, "p50_s": None, "p90_s": None})[f]
                                  for f in ("n", "p50_s", "p90_s")} for k in agg}
    week = incidents_.dedup(i for i in found if _span(i, now, WEEK_S))
    for cause in sorted({i.cause for i in week}):
        mine = [i for i in week if i.cause == cause]
        out["causes"][cause] = {"24h": sum(1 for i in mine if _span(i, now, DAY_S)), "7d": len(mine),
                                "episodes": [i.episode for i in mine if i.episode]}
    return out


def _bucket(b: Mapping) -> str:
    words = [f"n{b['n']}"]
    words += [f"{k} {_age(b[f])}" for k, f in (("p50", "p50_s"), ("p90", "p90_s")) if b.get(f) is not None]
    return " ".join(words)


def _acts(card: str, since: datetime, actions: Iterable[Mapping]) -> str:
    out = []
    for a in actions:
        at = moment.parse(a.get("at")) if isinstance(a, Mapping) and isinstance(a.get("at"), str) else None
        if at is None or a.get("card") != card or at < since or not str(a.get("result") or "").startswith("ok"):
            continue
        out.append(f"{a.get('verb')} by {a.get('by')} {_hm(at)}")
    return ", ".join(out) or "none"


def _one(text: str, n: int) -> str:
    return " ".join(str(text).split())[:n]


def brief(rows: Iterable[Row], incidents: Iterable[Incident], episodes_open: Iterable[Episode], registry: Registry,
          memos: Mapping[str, str], report: tuple[str, datetime | None] | None, costs: Mapping[str, tuple[float, float]],
          proposals: Iterable[Mapping], now: datetime, *, acts_flag: str = "off", actions: Iterable[Mapping] = (),
          postmortems: Iterable[Mapping] = (), every: int = 5) -> str:
    """The Board Master's « ## The board » (the module's doc), one line per section, « none » when a section is empty."""
    rows, actions, proposals = list(rows), list(actions), [p for p in proposals if isinstance(p, Mapping)]
    f = flow(rows, incidents, now)
    today = now.astimezone(moment.PARIS).date()
    n_today = sum(1 for p in proposals if (t := moment.parse(str(p.get("at") or ""))) and t.astimezone(moment.PARIS).date() == today)
    lines = [f"## The board · acts {acts_flag} · proposals today {n_today}/{PROPOSALS_DAY}"]
    steps = []
    for step, d in f["now"].items():
        word = f"{step or '(no step)'} {d['live']} live"
        if d["judgment"] and d["oldest"]:
            card, cls, age = d["oldest"]
            word += f" ({d['judgment']} judgment; oldest {card} {cls} {_age(age)})"
        steps.append(word)
    lines.append("Flow now: " + (" · ".join(steps) or "no live card"))
    lines.append("Stalls by step 24 h | 7 d: " + (" · ".join(f"{step or '(no step)'} {_bucket(b['24h'])} | {_bucket(b['7d'])}"
                                                             for step, b in f["steps"].items()) or "none"))
    lines.append("By cause 24 h | 7 d: " + (" · ".join(f"{c} {b['24h']} | {b['7d']}" + (f" ({', '.join(b['episodes'])})" if b["episodes"] else "")
                                                      for c, b in f["causes"].items()) or "none"))
    eps = [f"{e.card} {e.cause} since {_hm(e.since)}" + (f" « {_one(e.detail, 200)} »" if e.detail else "")
           + f" · acts: {_acts(e.card, e.since, actions)}" for e in sorted(episodes_open, key=lambda e: (e.card, e.cause))]
    lines.append("Open episodes: " + (" ; ".join(eps) or "none"))
    held = [f"{r.card} {_age((now - r.since).total_seconds())}" + (f" (limits: {r.held_why})" if r.held_why else "")
            for r in sorted(rows, key=lambda r: r.card) if r.cls == "held" and r.since is not None]
    lines.append("Held: " + (" · ".join(held) or "none"))
    tms = []
    for i in registry.instances:
        if i.retired_at is not None:
            continue
        live = [s.card for s in i.slots if s.ended_at is None]
        day = (i.extra.get("wake") or {}).get("day") if isinstance(i.extra.get("wake"), Mapping) else None
        day = day if isinstance(day, Mapping) and day.get("date") == today.isoformat() else {}
        memo = _one(memos.get(i.id) or "", MEMO_CHARS)
        tms.append(f"{i.id} {len(i.slots)}/{i.capacity} ({' '.join(live) or 'no card'}) · failures {i.failures} · "
                   f"{int(day.get('wakes') or 0)} wakes {float(day.get('cost_usd') or 0):g} $" + (f" · memo « {memo} »" if memo else ""))
    lines.append("Task-masters: " + (" ; ".join(tms) or "none"))
    lines.append("Costs today: " + (" · ".join(f"{fam} {spent:g}/{cap:g} $" for fam, (spent, cap) in costs.items()) or "none"))
    if report and report[0].strip():
        lines.append(f"Your last report{f' ({_hm(report[1])})' if report[1] else ''}: « {_one(report[0], 600)} »")
    else:
        lines.append("Your last report: none")
    week = [p for p in proposals if (t := moment.parse(str(p.get("at") or ""))) and (now - t).total_seconds() <= WEEK_S]
    lines.append("Your proposals 7 d: " + (" · ".join(f"{p.get('card')} {p.get('cause')} {p.get('state') or 'open'}" for p in week) or "none"))
    pms = sorted((d for d in postmortems if isinstance(d, Mapping)), key=lambda d: str(d.get("sealed_at") or ""))
    lines.append(f"Post-mortems not rolled up yet: {len(pms)} of the {every} a roll-up takes" if pms else "Post-mortems not rolled up yet: none")
    lines += [_postmortem_line(d) for d in pms]
    return "\n".join(lines) + "\n"


def _postmortem_line(d: Mapping) -> str:
    m = d.get("metrics") if isinstance(d.get("metrics"), Mapping) else {}
    causes = m.get("by_cause") if isinstance(m.get("by_cause"), Mapping) else {}
    at = moment.parse(str(d.get("sealed_at") or ""))
    less = [str(f.get("rule")) for f in d.get("findings") or [] if isinstance(f, Mapping) and f.get("kind") == "worked_less"]
    return (f"- {d.get('id')} {d.get('status')} sealed {_hm(at) if at else '?'} · cards {m.get('cards', 0)}, landed {m.get('landed', 0)} · "
            f"episodes {m.get('episodes', 0)}" + (f" ({', '.join(f'{c} {n}' for c, n in sorted(causes.items()))})" if causes else "")
            + f" · worked less: {', '.join(less) or 'none'}")
