"""episodes: a live orchestrated card's episodes, from its class tick after tick, and the incident each one leaves (SUP-2, design § 6), pure.

An episode opens when the card's class enters an incident cause and closes when it leaves it; the tick writes ONE incident
(incidents v2) when it closes, never one per tick. What is open right now is the live class, never an incident.

  class (supervision.CLASSES)       cause (incidents.CAUSES)   opened when
  budget                            budget-run | budget-card   at once (budget-run: the last run went over its own cap)
  blocked                           blocked                    at once
  restarts-spent                    restarts-spent             at once
  run-silent                        run-silent                 at once
  land-stuck                        land-stuck                 at once (detail: bin/land's exit code)
  director-overdue                  director-wait              at once, since the Director's wait opened; it stays open
                                                               while the class is awaiting-director on the same item
  held                              held                       once held for Thresholds.held_s (detail: the limits' cause)
  stopped, and every other class    none                       (a deliberate stop is a gesture, not an incident)

The episode is the cause plus its `key` (the class's attention key: the run, the ask, the land head...): a new key for the
same cause closes the old episode and opens a new one. Its id, `<card>:<cause>:<since, UTC %Y%m%dT%H%M%S>`, is the same at
every tick, so a reader deduplicates on it.

  step(open_, c, sig, th, now) -> (open episodes by cause, [Ended])   c None: the card is gone (closed, landed, unarmed)
  incident(e, actions, board, after) -> the incident.card v2 fields; remedies = the card's acts in (since, until], never at
                                  or before `after` (the card's last incident's until): each line in one incident at most; a
                                  line naming an episode only in the episode of its key (no look, no refused, failed or
                                  pending line: an aside counts once)
  outcome: closed (the card closed or was gone), superseded (another episode took over), director-acted (a remedy by the
           Director), moved (another remedy), cleared (none)
  load(doc) / dump(open_)       the open episodes of runtime/supervision/cards/<id>.json, `episodes`
  action(at, by, verb, card, run=None, **f) -> one line of ACTIONS (the action ledger, append-only, design § 8.3): its `verb`
           is an incident remedy's `act`
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone

from . import moment, stage, supervision
from .supervision import CardClass, Signals, Thresholds

ACTIONS = "runtime/supervision/actions.jsonl"
BOARD = "self"
GONE = "gone"
_AT_ONCE = {"blocked": "blocked", "restarts-spent": "restarts-spent", "run-silent": "run-silent", "land-stuck": "land-stuck",
            "director-overdue": "director-wait"}


@dataclass(frozen=True)
class Episode:
    id: str
    card: str
    cause: str
    key: str
    since: datetime
    opened_at: datetime
    step: str = ""
    detail: str = ""


@dataclass(frozen=True)
class Ended:
    """An episode closed at `until`, the class the card had then (`gone`: none), and whether another episode took over."""
    episode: Episode
    until: datetime
    next_cls: str
    superseded: bool = False


def _cause(c: CardClass | None, sig: Signals | None, th: Thresholds, now: datetime) -> tuple[str, str] | None:
    """(cause, detail) of the class, or None when it is no incident (yet, for held)."""
    if c is None or sig is None:
        return None
    if c.cls == "budget":
        return ("budget-run" if sig.budget_run else "budget-card"), ""
    if c.cls == "held":
        if sig.held_since is None or (now - sig.held_since).total_seconds() < th.held_s:
            return None
        return "held", sig.held_why
    cause = _AT_ONCE.get(c.cls)
    if cause is None:
        return None
    return cause, _detail(c, sig, now)


def _detail(c: CardClass, sig: Signals, now: datetime) -> str:
    if c.cls == "land-stuck" and sig.land_refusal:
        return str(sig.land_refusal[0])
    if c.cls == "blocked":
        return sig.journal.blocked[:200]
    if c.cls == "restarts-spent":
        return f"run {sig.run_id} {sig.run_status}"
    if c.cls == "run-silent":
        if sig.in_flight is not None:
            return f"tool {sig.in_flight.name} in flight {int((now - sig.in_flight.since).total_seconds() // 60)} min"
        since = sig.activity_at or sig.run_started_at
        return f"silent {int((now - since).total_seconds() // 60)} min" if since else "silent"
    if c.cls == "director-overdue":
        return sig.wait_item
    return ""


def step_id(sig: Signals, now: datetime) -> str:
    """The SELF_WORKFLOW step the card is at (stage.step_of of its orchestrated stage), "" when there is none."""
    j = sig.journal
    run = stage.RunFacts(sig.run_status, sig.run_started_at, None, sig.run_id) if sig.run_id else None
    facts = stage.CardFacts(id=sig.card, now=now, framed=bool(j.verdict or j.awaiting or j.go_at), answer=j.verdict,
                            answer_at=j.verdict_at, landed=sig.landed, mode="orchestrated", awaiting=j.awaiting,
                            validating=j.validating, ready=j.ready, orchestrator=run)
    try:
        return stage.step_of(stage.stage_of(facts)).id
    except ValueError:
        return ""


def _stamp(at: datetime) -> str:
    return at.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%S")


def step(open_: dict[str, Episode], c: CardClass | None, sig: Signals | None, th: Thresholds,
         now: datetime) -> tuple[dict[str, Episode], list[Ended]]:
    """The card's open episodes after this tick's class, and those it closed."""
    want = _cause(c, sig, th, now)
    kept: dict[str, Episode] = {}
    ended: list[Ended] = []
    for cause, e in open_.items():
        key = c is not None and (c.key == e.key or (cause == "director-wait" and supervision.same_key(e.key, c.key)))
        same = want is not None and want[0] == cause and key
        waiting = cause == "director-wait" and c is not None and c.cls == "awaiting-director" and key
        if same or waiting:
            kept[cause] = replace(e, key=c.key)   # an old bare key (before review 1's X2) takes its stamp
        else:
            ended.append(Ended(e, now, c.cls if c is not None else GONE, superseded=want is not None))
    if want is not None and want[0] not in kept:
        since = c.since or now
        kept[want[0]] = Episode(f"{c.card}:{want[0]}:{_stamp(since)}", c.card, want[0], c.key, since, now,
                                step_id(sig, now), want[1])
    return kept, ended


def _outcome(e: Ended, remedies: list[dict]) -> str:
    if e.next_cls in (GONE, "closed"):
        return "closed"
    if e.superseded:
        return "superseded"
    if any(r.get("by") == "director" for r in remedies):
        return "director-acted"
    return "moved" if remedies else "cleared"


def _paris(at: datetime) -> str:
    return at.astimezone(moment.PARIS).isoformat(timespec="seconds")


def _acted(a: dict) -> bool:
    """An act that happened: not a `look` (it reads), and its result, when it has one (a supervisor verb's; the tick's and the
    Director's lines carry none), « ok »: a refused or failed call did nothing, an aside's `pending` reservation is the same act
    as its final line."""
    return a.get("verb") != "look" and ("result" not in a or str(a.get("result") or "").startswith("ok"))


def _ours(a: dict, ep: Episode) -> bool:
    """A supervisor's line names the episode it acted in (`episode`: card:class:key, supervise_caps.default_episode): it is
    this episode's only when its card and key are this episode's (the class may have moved on: a nudge after a stop is
    `stopped`, an overdue wait goes on as awaiting-director). A line with no id (the tick's resume, the Director's retry) is
    attributed by its time alone."""
    tag = a.get("episode")
    if not isinstance(tag, str) or not tag:
        return True
    card, _, rest = tag.partition(":")
    _, _, key = rest.partition(":")
    return card == ep.card and (supervision.same_key(ep.key, key) or supervision.same_key(key, ep.key))


def incident(e: Ended, actions: list[dict], board: str = BOARD, after: datetime | None = None) -> dict:
    """The fields of the incident.card v2 the closed episode leaves (the event log adds `ts` and `kind`). `actions`: the
    action ledger's lines (dicts); the card's within (start, until] are its remedies, their `verb` its `act`, where start is
    the episode's since or `after` (the until of the card's last incident) if later: exclusive, so a line at the instant one
    episode closes and the next one starts (a stop, a nudge and the new run they start) is the first one's only. A line
    with an episode id is moreover this episode's only if the id's key is its key (_ours)."""
    ep = e.episode
    start = max(ep.since, after) if after is not None else ep.since
    remedies = []
    for a in actions:
        t = moment.parse(a.get("at")) if isinstance(a, dict) and isinstance(a.get("at"), str) else None
        if t is None or a.get("card") != ep.card or not start < t <= e.until or not _acted(a) or not _ours(a, ep):
            continue
        remedies.append({"at": _paris(t), "by": str(a.get("by") or ""), "act": str(a.get("verb") or ""), "run": a.get("run")})
    return {"v": 2, "episode": ep.id, "board": board, "card": ep.card, "cause": ep.cause, "detail": ep.detail, "step": ep.step,
            "since": _paris(ep.since), "until": _paris(e.until), "duration_s": max(0, int((e.until - ep.since).total_seconds())),
            "detected_by": "tick", "remedies": remedies, "outcome": _outcome(e, remedies)}


def dump(open_: dict[str, Episode]) -> dict:
    return {cause: {**asdict(e), "since": e.since.isoformat(), "opened_at": e.opened_at.isoformat()} for cause, e in open_.items()}


def load(doc) -> dict[str, Episode]:
    """The open episodes of a state file's `episodes`; an entry that is not a well-formed episode is dropped."""
    out: dict[str, Episode] = {}
    for cause, d in (doc.items() if isinstance(doc, dict) else ()):
        if not isinstance(d, dict):
            continue
        since, opened = moment.parse(d.get("since")), moment.parse(d.get("opened_at"))
        fields = [d.get(k) for k in ("id", "card", "cause", "key", "step", "detail")]
        if since is None or opened is None or not all(isinstance(f, str) for f in fields):
            continue
        i, card, c, key, st, detail = fields
        out[cause] = Episode(i, card, c, key, since, opened, st, detail)
    return out


def action(at: datetime, by: str, verb: str, card: str, run: str | None = None, **f) -> str:
    """One line of the action ledger (ACTIONS), newline included: {at, by, verb, card[, run], **f}."""
    doc = {"at": _paris(at), "by": by, "verb": verb, "card": card, **({"run": run} if run else {}), **f}
    return json.dumps(doc, ensure_ascii=False) + "\n"
