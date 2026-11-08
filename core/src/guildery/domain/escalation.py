"""escalation: who hears what the tick has to say about an orchestrated card it cannot fix itself (SUP-14, design § 4, § 11),
pure.

    route(kind, orchestrated, sup_bm, acts, down, paused, port) -> "governor" | "boardmaster"
    as_bm(kind, key, cid, mail) -> str      the body of the Board Master's inbox message that carries the governor's mail
    from_bm(text) -> Escalation | None      an inbox file read back (front matter included); None: not an escalation
    forwarded(mail) -> str                  the governor's mail with a `forwarded: boardmaster` line under its `from:` line
    forward_due(age_s, seen_by_wake, route_now, min_s) -> bool   whether a pending one goes to the governor now

The kinds: card-blocked, card-capped and card-budget (step 3'' cards, `from: cards`) and land (step 2c, `from: land`, an
orchestrated card with no run of card-<id>). The routing table, first match wins:
  kind not one of them                          governor
  the card not orchestrated                     governor
  SUP_BM (`sup_bm`) not on                      governor
  SUP_BM_ACTS (`acts`) neither talk nor on      governor
  runtime/supervision/boardmaster-down.json     governor   (`down`)
  operating/PAUSE                               governor   (`paused`: the supervise step cannot wake it)
  no supervision port                           governor   (`port` False)
  otherwise                                     boardmaster

The message: « [escalation <kind>] card <cid> · key <key> », a line saying what it is, then the governor's mail verbatim
between « <<<mail » and the last « mail>>> », so the tick can forward it as it was. forward_due: a message a wake of the Board
Master saw (running, or ended done: it counts as consumed) never; else at once when the route went back to the governor;
else once it is `min_s` old (SUP_BM_ESCALATE_MIN). No I/O, no clock.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

KINDS = ("card-blocked", "card-capped", "card-budget", "land")
SENDERS = ("cards", "land")
OPEN, CLOSE = "<<<mail\n", "mail>>>"
_HEAD = re.compile(r"\[escalation (\S+)\] card (\S+) · key (\S+)")


@dataclass(frozen=True)
class Escalation:
    kind: str
    key: str
    cid: str
    mail: str     # the governor's mail, byte for byte
    sender: str   # cards or land
    at: str       # the inbox file's `at`


def route(kind: str, orchestrated: bool, sup_bm: str, acts: str, down: bool, paused: bool, port: bool) -> str:
    if kind not in KINDS or not orchestrated:
        return "governor"
    if (sup_bm or "").strip() != "on" or (acts or "").strip() not in ("talk", "on"):
        return "governor"
    if down or paused or not port:
        return "governor"
    return "boardmaster"


def as_bm(kind: str, key: str, cid: str, mail: str) -> str:
    return (f"[escalation {kind}] card {cid} · key {key}\n"
            "The tick's escalation, yours while SUP_BM is on: the governor's mail it replaces, verbatim (left unread "
            "SUP_BM_ESCALATE_MIN minutes, it is forwarded to him):\n"
            f"{OPEN}{mail}{CLOSE}\n")


def from_bm(text: str) -> Escalation | None:
    if not text.startswith("---\n") or "\n---\n" not in text[4:]:
        return None
    front, body = text[4:].split("\n---\n", 1)
    head = dict(l.split(": ", 1) for l in front.splitlines() if ": " in l)
    sender = head.get("from", "")
    first, _, rest = body.partition("\n")
    m = _HEAD.fullmatch(first)
    if sender not in SENDERS or m is None or OPEN not in rest or CLOSE not in rest:
        return None
    start = rest.index(OPEN) + len(OPEN)
    end = rest.rindex(CLOSE)
    if end < start:
        return None
    return Escalation(m.group(1), m.group(3), m.group(2), rest[start:end], sender, head.get("at", ""))


def forwarded(mail: str) -> str:
    lines = mail.split("\n")
    i = next((n for n, l in enumerate(lines) if l.startswith("from: ")), None)
    if i is None:
        return "forwarded: boardmaster\n" + mail
    return "\n".join(lines[:i + 1] + ["forwarded: boardmaster"] + lines[i + 1:])


def forward_due(age_s: float, seen_by_wake: bool, route_now: str, min_s: float) -> bool:
    if seen_by_wake:
        return False
    return route_now == "governor" or age_s >= min_s
