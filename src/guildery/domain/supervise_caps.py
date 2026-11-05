"""supervise_caps: who may call each supervisor verb, on which card class, and how often (SUP-9, design § 8.2), pure.

    refusal(verb, kind=…, card_class=…, lines=…, by=…, card=…, episode=…, wake=…, now=…, tz=…) -> str
        why the call is refused ("" when allowed): the caller's kind (tm, boardmaster), the card's class, then the caps
    RULES[verb]           the Rule: who, the classes, the caps, the text limit, the arguments it needs
    kind_of(role)         tm for a tm-<board>-<n>, boardmaster for the Board Master, "" for any other role
    default_episode(c)    <card>:<class>:<key>, the episode a cap « per episode » counts in (SUP-2 brings its own ids)

A cap counts the ledger's lines (runtime/supervision/actions.jsonl, as dicts) of the same verb whose result starts with « ok »:
per episode (same card and episode), per card per day, per card for its lifetime, per caller per day (same `by`), per wake
(same `by` and `run`: a verb that targets no run stores the caller's session in `run`). A day is the Paris day of `now` (the
`tz` the service passes); a line whose `at` is no instant counts for no day. No I/O, no clock.

The table (design § 8.2; NUDGE: the classes a task-master may move, not the Director's waits, a landing, a held start, a later
or a budget):
  look           tm, bm   any live class   free
  aside          tm, bm   any live class   1000 characters (its caps and cost guard: supervise_verbs)
  note           tm, bm   any live class   6 per card per day, 600 characters
  nudge, rebase  tm       NUDGE            1 per episode
  stop           tm       run-silent       1 per episode, 2 per card per day
  retry          tm, bm   restarts-spent   1 per episode
  grant          tm       budget           1 per card for its lifetime
  escalate       tm       no card          3 per day
  memo           tm, bm   no card          1 per wake, 2000 characters
  reassign       bm       any live class   3 per day
  report         bm       no card          1 per wake, 1500 characters
  tell-director  bm       no card          3 per day
"""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, tzinfo

from . import moment
from .supervision import CardClass

TM, BM = "tm", "boardmaster"
NUDGE = ("blocked", "restarts-spent", "run-silent", "land-stuck", "stopped", "restarting", "moving")
_WHO = {TM: "a task-master", BM: "the Board Master"}


@dataclass(frozen=True)
class Rule:
    """`who`: the kinds that may call it; `classes`: the card classes it takes (None: any live class, () for a verb on no card);
    the caps (0: none); `chars`: the text's limit (0: none); `needs`: the arguments it takes (card, text, topic, run, to)."""
    who: tuple[str, ...]
    needs: tuple[str, ...]
    classes: tuple[str, ...] | None = None
    episode: int = 0
    card_day: int = 0
    card_life: int = 0
    day: int = 0
    wake: int = 0
    chars: int = 0

    @property
    def card(self) -> bool:
        return "card" in self.needs


RULES = {
    "look": Rule((TM, BM), ("card",)),
    "aside": Rule((TM, BM), ("card", "text"), chars=1000),
    "note": Rule((TM, BM), ("card", "text", "topic"), card_day=6, chars=600),
    "nudge": Rule((TM,), ("card", "text"), NUDGE, episode=1),
    "rebase": Rule((TM,), ("card",), NUDGE, episode=1),
    "stop": Rule((TM,), ("card", "run"), ("run-silent",), episode=1, card_day=2),
    "retry": Rule((TM, BM), ("card",), ("restarts-spent",), episode=1),
    "grant": Rule((TM,), ("card", "text"), ("budget",), card_life=1),
    "escalate": Rule((TM,), ("text",), (), day=3),
    "memo": Rule((TM, BM), ("text",), (), wake=1, chars=2000),
    "reassign": Rule((BM,), ("card", "to"), day=3),
    "report": Rule((BM,), ("text",), (), wake=1, chars=1500),
    "tell-director": Rule((BM,), ("text",), (), day=3),
}


def kind_of(role: str) -> str:
    """tm for a task-master's role (tm-<board>-<n>), boardmaster for the Board Master, "" for any other."""
    if role == BM:
        return BM
    if role.startswith("tm-") and role.count("-") >= 2:
        return TM
    return ""


def default_episode(c: CardClass) -> str:
    """The episode a cap « per episode » counts in: the card, its class and the key of that class (a new run, a new episode)."""
    return f"{c.card}:{c.cls}:{c.key}"


def refusal(verb: str, *, kind: str, card_class: str = "", lines: Iterable[dict] = (), by: str = "", card: str = "",
            episode: str = "", wake: str = "", now: datetime, tz: tzinfo) -> str:
    """Why `by` (of `kind`) may not call `verb` now on `card` (class `card_class`, in `episode`), "" when it may."""
    rule = RULES.get(verb)
    if rule is None:
        return f"{verb}: unknown verb"
    if kind not in rule.who:
        return f"{verb}: {' or '.join(_WHO[k] for k in rule.who)}'s verb, not {_WHO.get(kind, repr(kind))}'s"
    if rule.card and rule.classes is not None and card_class not in rule.classes:
        return f"{verb}: the card is {card_class}, not {' | '.join(rule.classes)}"
    day = now.astimezone(tz).date()

    def today(line: dict) -> bool:
        t = moment.parse(line.get("at")) if line.get("at") else None
        return t is not None and t.astimezone(tz).date() == day

    done = [l for l in lines if l.get("verb") == verb and str(l.get("result") or "").startswith("ok")]
    on_card = [l for l in done if l.get("card") == card]
    mine = [l for l in done if l.get("by") == by]
    caps = ((rule.episode, [l for l in on_card if l.get("episode") == episode], f"{rule.episode} per episode ({episode})"),
            (rule.card_day, [l for l in on_card if today(l)], f"{rule.card_day} per card per day"),
            (rule.card_life, on_card, f"{rule.card_life} per card for its lifetime"),
            (rule.day, [l for l in mine if today(l)], f"{rule.day} per day"),
            (rule.wake, [l for l in mine if l.get("run") == wake], f"{rule.wake} per wake"))
    for cap, counted, what in caps:
        if cap and len(counted) >= cap:
            return f"{verb}: cap spent, {what}"
    return ""
