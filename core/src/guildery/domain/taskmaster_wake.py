"""taskmaster_wake: whether the tick wakes a task-master this pass, and the brief it hands it (SUP-11, design § 8.4, § 12), pure.

The tick sees, an LLM judges: a task-master is woken only when one of its cards entered a class that needs judgment
(supervision.needs_judgment) that it has not judged yet, or when its inbox holds a message. No I/O, no clock: the caller
passes the instance's state (the `wake` sub-document of runtime/supervision/tm/<id>.json), its cards' classes and `now`.

  decide(state, classes, inbox, *, failures, last_failure_at, now, backoff_s) -> Decision   first row that matches wins:
      retired, or no live card and no inbox          skip, nothing saved
      a wake of the instance still running           skip, nothing saved (whoever started it: the tick, a cron, a person)
      2 failures in a row, the last within backoff   held "failed", nothing saved (then one try once the backoff is over)
      the inbox holds n messages                     wake, reason `inbox (n)`
      a card needing judgment whose `cls|key` is     wake, reason `changed: d14 run-silent, d15 blocked`
        not what the instance last judged (`seen`)
      the digest (or `flagged`) changed, nothing     save the digest and `seen` at once, no wake
        needs judgment
      otherwise                                      nothing
  A wake's digest, `seen` and `flagged` are what to commit once it ends done (or stopped): until then they are pending, and a
  failed, lost or over-budget wake leaves the last committed ones, so the same change is tried again. `flagged` holds
  `<card>|<ask>` for each director-overdue card a wake was shown: once per ask (supervision.needs_judgment).

  brief(classes, seen, signals, tails, acts, now) -> str   the « Cards in custody » body: the changed cards in detail (class
      before → now, signals, the in-flight tool, the open episode and the acts in it, the last 5 journal lines not from the
      engine), then one line of the unchanged ones. Supervision._prompt puts the header, memo, inbox and verbs around it.
  state_of(doc, *, retired, running) -> State   the `wake` sub-document read; anything malformed reads as nothing judged.
"""
from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import datetime

from . import episodes, moment, supervision
from .supervision import CardClass, Signals, Thresholds

FAILURES = supervision.FAILURES   # consecutive failed wakes that hold the instance for the backoff (and raise incident.board once)
JOURNAL_LINES = 5     # the last journal lines a changed card shows
_RUN_CLASSES = ("budget", "restarts-spent", "stopped", "run-silent", "restarting", "moving", "held")
_WAIT_CLASSES = ("director-overdue", "awaiting-director")


@dataclass(frozen=True)
class State:
    """What the instance last judged: the digest, `seen` {card: "cls|key"}, `flagged` ["card|ask"]; whether it is retired and
    whether a wake of it is running."""
    digest: str = ""
    seen: Mapping[str, str] = field(default_factory=dict)
    flagged: tuple[str, ...] = ()
    retired: bool = False
    running: bool = False


@dataclass(frozen=True)
class Decision:
    """`wake`: open a session (`reason` says why); `save`: commit digest, seen and flagged now (no wake); `held`: why the
    instance is held ("failed"); digest, seen and flagged: what a wake commits once it ends done, what `save` commits now."""
    wake: bool = False
    reason: str = ""
    save: bool = False
    held: str = ""
    digest: str = ""
    seen: Mapping[str, str] = field(default_factory=dict)
    flagged: tuple[str, ...] = ()


def state_of(doc, *, retired: bool = False, running: bool = False) -> State:
    """The State of a `wake` sub-document ({digest, seen, flagged, ...}); a malformed field reads as empty."""
    doc = doc if isinstance(doc, Mapping) else {}
    seen = doc.get("seen")
    seen = {str(k): v for k, v in seen.items() if isinstance(v, str)} if isinstance(seen, Mapping) else {}
    flagged = doc.get("flagged")
    flagged = tuple(f for f in flagged if isinstance(f, str)) if isinstance(flagged, list) else ()
    digest = doc.get("digest") if isinstance(doc.get("digest"), str) else ""
    return State(digest, seen, flagged, retired, running)


def mark_of(c: CardClass) -> str:
    """What `seen` keeps of a card: `cls|key`."""
    return f"{c.cls}|{c.key}"


def _flags(c: CardClass, flagged: Iterable[str]) -> set[str]:
    """The asks of `c`'s card already flagged."""
    lead = f"{c.card}|"
    return {f[len(lead):] for f in flagged if f.startswith(lead)}


def judged(c: CardClass, state: State) -> bool:
    """Whether the instance already judged `c` (or it needs no judgment)."""
    return not supervision.needs_judgment(c, _flags(c, state.flagged)) or _seen(state.seen.get(c.card), c)


def _seen(mark: str | None, c: CardClass) -> bool:
    """Whether `seen`'s mark of the card is `c`'s (an old bare director key, before review 1's X2, matches its item)."""
    cls, _, key = (mark or "").partition("|")
    return mark == mark_of(c) or (mark is not None and cls == c.cls and c.cls in _WAIT_CLASSES and supervision.same_key(key, c.key))


def _kept(flagged: Iterable[str], classes: list[CardClass]) -> tuple[str, ...]:
    """The flags of the cards still in custody; an old bare one (`card|item`, before review 1's X2) is rewritten once to the
    stamped key of the class it matches, or dropped if it matches none, so its loose match never outlives that ask (review 3)."""
    now = {c.card: c for c in classes}
    out: list[str] = []
    for f in flagged:
        card, _, key = f.partition("|")
        c = now.get(card)
        if c is None:
            continue
        if "@" not in key:
            if not supervision.same_key(key, c.key):
                continue
            f = f"{card}|{c.key}"
        if f not in out:
            out.append(f)
    return tuple(out)


def decide(state: State, classes: list[CardClass], inbox: list[str], *, failures: int, last_failure_at: datetime | None,
           now: datetime, backoff_s: float) -> Decision:
    """This pass's decision for one instance (the table of the module's doc)."""
    if state.retired or (not classes and not inbox):
        return Decision()
    if state.running:
        return Decision()
    if failures >= FAILURES and last_failure_at is not None and (now - last_failure_at).total_seconds() < backoff_s:
        return Decision(held="failed")
    digest = supervision.digest(classes, inbox)
    seen = {c.card: mark_of(c) for c in classes}
    kept = _kept(state.flagged, classes)
    fresh = [c for c in sorted(classes, key=lambda c: c.card) if not judged(c, state)]
    flagged = kept + tuple(f"{c.card}|{c.key}" for c in classes
                           if c.cls == "director-overdue" and f"{c.card}|{c.key}" not in kept)
    if inbox:
        return Decision(wake=True, reason=f"inbox ({len(inbox)})", digest=digest, seen=seen, flagged=flagged)
    if fresh:
        return Decision(wake=True, reason="changed: " + ", ".join(f"{c.card} {c.cls}" for c in fresh), digest=digest, seen=seen,
                        flagged=flagged)
    if digest != state.digest or kept != state.flagged:
        return Decision(save=True, digest=digest, seen=seen, flagged=kept)
    return Decision()


# ---------------------------------------------------------------------- the brief

def _hm(at: datetime) -> str:
    return at.astimezone(moment.PARIS).strftime("%H:%M")


def _age(since: datetime, now: datetime) -> str:
    m = max(0, int((now - since).total_seconds() // 60))
    return f"{m} min" if m < 120 else f"{m // 60} h {m % 60:02d}"


def _flat(text) -> str:
    """A journal's text on one line: every run of whitespace, newlines included, one space, so a text that writes the inbox's
    « - from … » or « > » format never starts a line of the brief (review 2 Q1)."""
    return " ".join(str(text or "").split())


def _summary(e: Mapping) -> str:
    kind = e.get("kind")
    if kind == "phase":
        return _flat(e.get("label"))
    if kind == "note":
        return f"{_flat(e.get('topic'))} « {_flat(e.get('text'))[:120]} »"
    if kind == "answer" and e.get("verdict"):
        return _flat(e["verdict"])
    text = e.get("text") or e.get("why") or e.get("title") or e.get("file") or e.get("branch") or ""
    return f"« {_flat(text)[:120]} »" if text else ""


def _journal(entries: list[Mapping]) -> str:
    out = []
    for e in [e for e in entries if isinstance(e, Mapping) and e.get("from") != "engine"][-JOURNAL_LINES:]:
        at = moment.parse(e.get("at")) if isinstance(e.get("at"), str) else None
        words = [_hm(at) if at else "?", _flat(e.get("from")) or "?", _flat(e.get("kind")) or "?", _summary(e)]
        out.append(" ".join(w for w in words if w))
    return " · ".join(out)


def _flag_note(card: str, entries: list[Mapping], since: datetime | None) -> str:
    for e in reversed(entries):
        if isinstance(e, Mapping) and e.get("kind") == "note" and e.get("topic") == "flag":
            at = moment.parse(e.get("at")) if isinstance(e.get("at"), str) else None
            if since is None or (at is not None and at >= since):
                return f"« {_flat(e.get('text'))[:200]} »"
    return "none yet"


def _episode(c: CardClass, sig: Signals | None, now: datetime):
    if sig is None:
        return None
    open_, _ = episodes.step({}, c, sig, Thresholds(), now)
    return next(iter(open_.values()), None)


def _acts(card: str, since: datetime, acts: Iterable[Mapping]) -> str:
    out = []
    for a in acts:
        at = moment.parse(a.get("at")) if isinstance(a, Mapping) and isinstance(a.get("at"), str) else None
        if at is None or a.get("card") != card or at < since:
            continue
        out.append(f"{_flat(a.get('verb'))} by {_flat(a.get('by'))} {_hm(at)}")
    return ", ".join(out) or "none"


def _card(c: CardClass, prev: str, sig: Signals | None, entries: list[Mapping], acts: Iterable[Mapping], now: datetime) -> list[str]:
    head = f"- {c.card} · {prev} → {c.cls}"
    if c.since is not None:
        head += f" since {_hm(c.since)} ({_age(c.since, now)})"
    parts: list[str] = []
    if sig is not None:
        j = sig.journal
        if c.cls in _WAIT_CLASSES:
            parts += [f"ask {_flat(sig.wait_item)}" if sig.wait_item else "ask ?",
                      "Director active after the ask" if sig.director_active else "Director not seen since the ask",
                      f"flag note: {_flag_note(c.card, entries, sig.wait_since)}"]
        else:
            if c.cls == "blocked":
                parts.append(f"blocked « {_flat(j.blocked)[:200]} »")
            if c.cls == "land-stuck" and sig.land_refusal:
                parts.append(f"bin/land refused {sig.land_refusal[0]} (tries {sig.land_refusal[1]})")
            if c.cls == "budget":
                parts.append("over the run's own cap" if sig.budget_run else "over the card's budget")
            if c.cls == "restarts-spent":
                parts.append(f"resumes spent {sig.respawns}")
            if j.phase:
                parts.append(f"phase {_flat(j.phase)}")
            parts.append(f"run {_flat(sig.run_id)} {_flat(sig.run_status)}" if sig.run_id else "no run")
            if sig.activity_at is not None and sig.run_status == "running":
                parts.append(f"activity {_age(sig.activity_at, now)} ago")
            if sig.run_status == "running":
                parts.append(f"sub-agents live {sig.subagents_live}")
    lines = [" · ".join([head, *parts])]
    second = []
    if sig is not None and sig.run_status == "running" and c.cls not in _WAIT_CLASSES:
        second.append(f"in flight: {_flat(sig.in_flight.name)} {_age(sig.in_flight.since, now)}" if sig.in_flight else "in flight: none")
    ep = _episode(c, sig, now)
    if ep is not None and c.cls not in _WAIT_CLASSES:
        second += [f"episode {ep.id}", f"acts this episode: {_acts(c.card, ep.since, acts)}"]
    if second:
        lines.append("  " + " · ".join(second))
    journal = _journal(entries)
    if journal:
        lines.append(f"  journal: {journal}")
    return lines


def brief(classes: list[CardClass], seen: Mapping[str, str], signals: Mapping[str, Signals], tails: Mapping[str, list[dict]],
          acts: list[dict], now: datetime) -> str:
    """The « Cards in custody » body: the cards whose `cls|key` is not `seen`, in detail, by id; then `Unchanged cards: …`."""
    lines: list[str] = []
    same = []
    for c in sorted(classes, key=lambda c: c.card):
        if _seen(seen.get(c.card), c):
            same.append(f"{c.card} ({c.cls})")
            continue
        prev = seen[c.card].split("|", 1)[0] if c.card in seen else "new"
        lines += _card(c, prev, signals.get(c.card), tails.get(c.card) or [], acts, now)
    if same:
        lines.append("Unchanged cards: " + ", ".join(same))
    return "\n".join(lines) + "\n" if lines else "(none)\n"
