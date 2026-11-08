"""model: the words and the pure rules of the Session brick. Nothing here touches a file, a process or the ledger.

A **session** is a thread of conversation with Claude Code: its uuid is the key, its `name` the handle callers use (unique among the
sessions not archived). It has a fixed **owner** (who it works for: the Director, a session, `external`, or something of another
brick, which Session holds as an opaque `<kind>:<ref>` and never reads), a **requester** (who asked for it, a fact of the trail) and a **role** (free text for now: the Agent brick will give it its meaning, a
role over a scope). It chains **runs** (one `claude -p` each, numbered from 1) that read the **messages** told to it, in order, one
batch per run. Its `status` is the roll-up of its runs (`held` while it has none). It can always be woken, archived or not:
**archiving** takes it out of the default lists and frees its name, nothing more."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal, Protocol, get_args

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found

type RunStatus = Literal["starting", "running", "done", "failed", "stopped", "lost"]
type SessionStatus = Literal["held", "starting", "running", "done", "failed", "stopped", "lost"]
type MessageState = Literal["pending", "delivered"]
type Effort = Literal["", "low", "medium", "high", "xhigh", "max"]  # Claude Code's `--effort`; empty is Claude's own default

SESSION_STATUSES: tuple[SessionStatus, ...] = get_args(SessionStatus.__value__)
LIVE: tuple[RunStatus, ...] = ("starting", "running")
ENDED: tuple[RunStatus, ...] = ("done", "failed", "stopped", "lost")
# What a read can ask for besides one status: the sessions still going (or about to), and the ones that are over.
STATUS_GROUPS: dict[str, tuple[SessionStatus, ...]] = {"ongoing": ("held", *LIVE), "ended": ENDED}
# The owners Session itself knows. Any other kind names something of another brick, given by that brick: Session keeps it as it was
# given (`<kind>:<ref>`), shows it, filters on it, and never reads into it (ADR 0016).
OWN_OWNERS = ("director", "session", "external")
KIND = re.compile(r"[a-z][a-z0-9-]{0,31}")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")
TITLE_MAX = 120  # a title is a few words on one line


def valid_name(name: str) -> bool:
    return NAME.fullmatch(name) is not None


def valid_title(title: str) -> bool:
    return len(title) <= TITLE_MAX and "\n" not in title and "\r" not in title


class Party(Protocol):
    """Someone a session deals with: its owner, its requester, a message's sender (an `Owner` or a `kernel.caller.Caller`)."""

    @property
    def kind(self) -> str: ...
    @property
    def ref(self) -> str: ...


def key(p: Party) -> str:
    """A party as one word, the one every view gives and a link follows: a session by its id (a name is freed by archiving, an id
    never), `director`, `external`, an engine entry (`engine:sweep`), something of another brick as it was given (`ticket:12`)."""
    if p.kind == "session":
        return p.ref
    return f"{p.kind}:{p.ref}" if p.ref else p.kind


def shown(p: Party, names: Mapping[str, str]) -> str:
    """A party for a person: a session by its name (`names` maps ids to names; its id when the name is not known), else its key."""
    return names.get(p.ref, p.ref) if p.kind == "session" else key(p)


@dataclass(frozen=True)
class Owner:
    """Who a session works for, fixed at its creation. `ref` is the session's id for a session, what another brick gave for something
    of its own; it is empty for the Director and for `external` (a session started outside the model: nothing can be told to its
    owner)."""

    kind: str = "director"
    ref: str = ""


def parse_owner(text: str) -> Owner:
    """`director`, `external`, `session:<name>`, or `<kind>:<ref>` for something of another brick (`ticket:12`)."""
    kind, _, ref = text.partition(":")
    # the engine is a caller, never an owner; the Director and `external` name no one else
    if KIND.fullmatch(kind) is None or kind == "engine" or (kind in ("director", "external")) != (ref == ""):
        raise ValueError(f"owner: director, external, session:<name> or <kind>:<ref> from another brick, not {text!r}")
    return Owner(kind, ref)


def default_owner(caller: Caller) -> Owner:
    """The owner of a session created without one: the calling session, the Director, or `external` for the engine."""
    if caller.kind == "session":
        return Owner("session", caller.ref)
    return Owner("director") if caller.kind == "director" else Owner("external")


@dataclass(frozen=True)
class Run:
    id: str
    session: str
    n: int
    status: RunStatus
    started_at: str
    requested_by: Caller = DIRECTOR
    ended_at: str | None = None
    cost_usd: float | None = None
    turns: int | None = None
    result: str = ""
    pid: int | None = None
    exit_code: int | None = None
    transcript: str | None = None
    stop_reason: str = ""

    @property
    def live(self) -> bool:
        return self.status in LIVE


@dataclass(frozen=True)
class SessionEntry:
    """A session as the ledger holds it. `status`, `ended_at` and `cost_usd` are the roll-up of its runs (`rollup`); `archived_at`
    set means it is archived."""

    id: str
    name: str
    started_at: str
    owner: Owner = Owner()
    requester: Caller = DIRECTOR
    status: SessionStatus = "held"
    cwd: str = ""
    model: str = ""
    effort: Effort = ""
    role: str = ""
    title: str = ""  # what it is for, in a few words, for a human: the one thing about a session that `annotate` can change
    thread: str = ""
    ended_at: str | None = None
    cost_usd: float = 0.0
    archived_at: str | None = None
    archived_reason: str = ""

    @property
    def archived(self) -> bool:
        return self.archived_at is not None


@dataclass(frozen=True)
class Listed:
    """A session as a read shows it: the entry, its counts (runs, pending messages, sub-sessions), and the names of the sessions its owner
    and requester point to."""

    entry: SessionEntry
    runs: int = 0
    pending: int = 0
    sub_sessions: int = 0  # its sub-sessions not archived
    owner_name: str = ""
    requester_name: str = ""


@dataclass(frozen=True)
class Message:
    """Something told to a session: `pending` until a run reads it (`run` is that run), then `delivered`. `by` is its sender, the
    caller who told it, derived and never claimed (a session by its id: what a link follows; its name is read when it is shown).
    `id` is the ledger's order (None before it is added)."""

    session: str
    at: str
    body: str
    state: MessageState = "pending"
    id: int | None = None
    run: str = ""
    delivered_at: str | None = None
    by: Caller = DIRECTOR


@dataclass(frozen=True)
class Event:
    """One line of the trail: who declared what, which verb, on which session or run, and how it went."""

    at: str
    actor: Caller
    verb: str
    session: str = ""
    run: str = ""
    outcome: str = "ok"
    detail: str = ""


# ---------------------------------------------------------------------------------------------------------------- the rules


def target(name: str, found: SessionEntry | None, starting: bool) -> SessionEntry | None:
    """The session a `tell` speaks to: `found` (by name, uuid or prefix; an archived one is woken), or None for a new one. Creation is
    explicit, so a typo never starts a session: a new session needs start options, and start options are for a new session only (a
    name whose session is archived is free again)."""
    if not name:
        raise invalid("NAME", "donnez un nom (--name), ou de quoi démarrer une session (--create)")
    if found is not None and not (starting and found.archived and found.name == name):
        if starting:
            raise invalid("EXISTS", f"{name!r} existe déjà : les options de démarrage ne valent qu'à la création")
        return found
    if not starting:
        raise not_found("UNKNOWN", f"pas de session {name!r} : donnez de quoi la démarrer (--create, --cwd, --model…)")
    if not valid_name(name):
        raise invalid("NAME", f"nom invalide {name!r} : minuscules, chiffres, . _ - (64 au plus)")
    return None


def may_annotate(entry: SessionEntry, caller: Caller) -> bool:
    """Who may retitle a session: the Director, its owner (a session), the session itself; not another session, not the engine."""
    if caller.kind == "director":
        return True
    return caller.kind == "session" and (caller.ref == entry.id or (entry.owner.kind == "session" and entry.owner.ref == caller.ref))


def archive(entry: SessionEntry, at: str, reason: str = "") -> SessionEntry:
    """The session archived. Idempotent: an archived session keeps its first archiving."""
    return entry if entry.archived else replace(entry, archived_at=at, archived_reason=reason)


def rollup(runs: Sequence[Run]) -> tuple[SessionStatus, str | None, float]:
    """(status, ended_at, cost) of a session from its runs: the status and the end are the latest run's; the cost is the sum.
    No run yet: `held`, no end, no cost."""
    if not runs:
        return "held", None, 0.0
    last = max(runs, key=lambda r: r.n)
    return last.status, last.ended_at if last.status in ENDED else None, round(sum(r.cost_usd or 0.0 for r in runs), 6)


def settled(alive: bool, exit_code: int | None, error: bool) -> RunStatus:
    """The status of a run from what was observed of its process: alive → running; gone with no exit code → lost;
    exit 0 and no error in its result → done; else failed."""
    if alive:
        return "running"
    if exit_code is None:
        return "lost"
    return "done" if exit_code == 0 and not error else "failed"
