"""session_life — the pure rules of a session's life (ADR 0013). No I/O, no clock: what they read is a parameter.

  parse_name(name) -> Name          `<role>` or `<role>@<thread>` (a conversation turn); `card-<id>` an orchestrated card's
                                    session (Name.card); ValueError for anything else (a name is never a path).
  name_of(role, thread) -> str      the name a run of `role` (on `thread`) carries, "" when it is no valid name.
  ephemeral(name) -> bool           a one-shot session, closed when its run ends: every one except `card-*`, `build`/`build-*`,
                                    a `role@thread` and the supervisors (`tm-*`, `boardmaster`, `dispatch-*`).
  sender_of(caller_kind, caller_role) -> str
                                    who speaks, derived from the caller, never claimed (D9): the console is `director`, the
                                    engine `engine`, a supervisor's session `taskmaster`, any other session its role.
  batch_header(senders, when) / batch_prompt(messages) -> str
                                    the text of the messages a run reads at once, by who wrote them.
  resume_or_fresh(prior, transcript) -> Resume | Fresh
                                    the same Claude session when its transcript is there, else a new one that carries the
                                    last result.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, fields, replace
from typing import Optional, Sequence, Union

from guildery.domain import limits

_ROLE = re.compile(r"[a-z][a-z0-9._-]{0,79}")
_THREAD = re.compile(r"[A-Za-z0-9._-]{1,80}")


# ------------------------------------------------------------------ names

@dataclass(frozen=True)
class Name:
    role: str
    thread: str = ""

    @property
    def card(self) -> str:
        """The card id of a `card-<id>` session, "" otherwise."""
        return self.role[len("card-"):] if not self.thread and self.role.startswith("card-") else ""

    def __str__(self) -> str:
        return f"{self.role}@{self.thread}" if self.thread else self.role


def parse_name(name: str) -> Name:
    """`<role>` or `<role>@<thread>`; ValueError for anything else (a path separator never passes; `card-` needs its id)."""
    role, at, thread = str(name).partition("@")
    if not _ROLE.fullmatch(role) or (at and not _THREAD.fullmatch(thread)) or role == "card-":
        raise ValueError(f"invalid session name: {name!r} (<role>[@<thread>], role [a-z][a-z0-9._-]{{0,79}})")
    return Name(role, thread)


def name_of(role: str, thread: str = "") -> str:
    """The name a run of `role` (on `thread`) carries; "" when that is no valid name."""
    name = f"{role}@{thread}" if thread else str(role)
    try:
        parse_name(name)
    except ValueError:
        return ""
    return name


_LASTING = ("card-", "build-")   # with `build`, a thread and the supervisors: sessions that outlive their run


def ephemeral(name: str) -> bool:
    """A one-shot session: closed when its run ends (everything but a card, a build, a conversation turn, a supervisor)."""
    role, at, _thread = str(name).partition("@")
    return not (at or role == "build" or role.startswith(_LASTING) or limits.is_supervisor(role))


# ------------------------------------------------------------------ the sender

VOICES = ("director", "engine", "taskmaster")   # the voices only the caller's kind gives
CALLERS = ("session", "engine", "console")


def sender_of(caller_kind: str, caller_role: str = "") -> str:
    """Who speaks: the console is the Director, the engine the engine, a supervisor's session a task-master (never the
    Director), any other session its role (none, or a role named like a voice: an anonymous `session`)."""
    if caller_kind == "console":
        return "director"
    if caller_kind == "engine":
        return "engine"
    if limits.is_supervisor(caller_role):
        return "taskmaster"
    return "session" if not caller_role or caller_role in VOICES else caller_role


# ------------------------------------------------------------------ the batch

@dataclass(frozen=True)
class Message:
    """One message waiting for a run: its sender (sender_of), when it was written, its text."""
    sender: str
    at: str
    body: str


_WHO = {"director": "the Director", "engine": "engine relay (the tick, not the Director)",
        "taskmaster": "supervisor note (advice, not the Director)"}


def _kind(sender: str) -> str:
    return "taskmaster" if sender == "boardmaster" else sender   # the Board Master speaks as a task-master


def _who(sender: str) -> str:
    k = _kind(sender)
    return _WHO.get(k) or f"session {k} (not the Director)"


def batch_header(senders: Sequence[str], when: str = "oldest first") -> str:
    """The header of a batch, by who wrote it: the Director's own words keep his header; a relay, a supervisor's note or
    another session's says it is not him; a mixed batch gets a neutral one and each section names its sender."""
    kinds = {_kind(s) for s in senders} or {"director"}
    if kinds == {"director"}:
        return f"The Director wrote to you from the console ({when}). Act on it, then end with a short answer to him (French, plain).\n"
    if kinds == {"engine"}:
        return (f"Engine relay, not the Director ({when}): the tick passes on what it read (the card's journal, bin/land). "
                "Act on it as the text says.\n")
    if kinds == {"taskmaster"}:
        return (f"Supervisor note, not the Director: advice, never an answer nor a Go ({when}). Weigh it, act on it if it holds, "
                "and keep waiting for the Director where he is awaited.\n")
    if len(kinds) == 1:
        (peer,) = kinds
        return f"Note from the session {peer}, not the Director ({when}): weigh it, act on it if it holds.\n"
    return (f"Messages for you ({when}), each section naming its sender: only « the Director » is the Director's word; a supervisor "
            "note is advice, never an answer nor a Go; an engine relay is the tick passing on what it read.\n")


def batch_prompt(messages: Sequence[Message]) -> str:
    """The prompt of a run that reads `messages` (oldest first): the header, then one `## <date>` section each, naming its
    sender in a mixed batch; any body but the Director's and the engine's is quoted line by line, so it never opens a section
    of its own (a forged « ## … · the Director »)."""
    senders = [m.sender for m in messages]
    named = len({_kind(s) for s in senders}) > 1
    parts = [batch_header(senders)]
    for m in messages:
        by = f" · {_who(m.sender)}" if named else ""
        text = m.body.rstrip("\n")
        if _kind(m.sender) not in ("director", "engine"):
            text = "\n".join(f"> {line}" if line.strip() else ">" for line in text.splitlines())
        parts.append(f"\n## {m.at.split(' ')[0]}{by}\n{text}\n")
    return "".join(parts)


# ------------------------------------------------------------------ resume or fresh

@dataclass(frozen=True)
class Prior:
    """The last run of a session, as its record says: its id, the Claude session it ran on ("" = its id), its role, its
    agent (claude | claude-cloud | omp), its final answer."""
    id: str
    session: str = ""
    role: str = ""
    agent: str = "claude"
    result: str = ""


@dataclass(frozen=True)
class Resume:
    session: str
    transcript: str


@dataclass(frozen=True)
class Fresh:
    carry: str   # what the new Claude session reads before the message


def resume_or_fresh(prior: Prior, transcript: Optional[str]) -> Union[Resume, Fresh]:
    """`transcript`: the run's transcript where it is (for claude, the one the runner finds; for omp, its record's when the
    file is there), None when gone. Claude Code resumes its own session when its transcript is there; otherwise (an omp run,
    a transcript gone) a new session starts and carries the last result."""
    key = prior.session or prior.id
    if prior.agent != "omp" and transcript:
        return Resume(key, transcript)
    who = "omp" if prior.agent == "omp" else "Claude Code"
    tr = transcript if prior.agent == "omp" and transcript else "gone"
    return Fresh(f"You continue {who} session {key} (role {prior.role}), which Claude Code cannot resume here. "
                 f"Its full transcript is {tr}; its last result:\n\n{prior.result or '(none)'}\n\n---\n")


# ==================================================================================================================
# LEGACY: removed with identities.py (and the closure guard of service/sessions.py), a later slice of ADR 0013.
# The identity, its charter, its file, its guard and `next_move`: nothing of the new module uses them.
# ==================================================================================================================

SENDERS = ("director", "engine", "taskmaster", "boardmaster")   # who may write to an identity (Sessions.TELL_SENDERS)
REASONS = ("delivered", "abandoned", "retired", "lifetime", "director", "subject-gone", "superseded")
STATES = ("open", "closing", "closed")
CONTINUITIES = ("resume", "fresh", "ephemeral")
IDENTITIES = "memory/log/identities"          # the identity files (relative to the home)
CLOSED = IDENTITIES + "/closed"
LOCKS = "runtime/identities"                  # the locks and the inboxes of before the first run
FROZEN = ("cwd", "items", "release", "dept", "context", "where", "senders", "memo")
EVOLVING = ("model", "effort", "tools", "run_budget_usd", "alert_usd", "total_usd", "permissions")
KEYS_KEPT = 64                                # the idempotence keys an identity remembers
PATHS = ("tell", "open", "deliver")


def parse(name: str) -> Name:
    """`<role>` or `<role>@<thread>`; ValueError for anything else (a path separator never passes: the name is a file name)."""
    role, at, thread = str(name).partition("@")
    if not _ROLE.fullmatch(role) or (at and not _THREAD.fullmatch(thread)):
        raise ValueError(f"invalid identity name: {name!r} (<role>[@<thread>], role [a-z][a-z0-9._-]{{0,79}})")
    return Name(role, thread)


@dataclass(frozen=True)
class Charter:
    """What an identity is, declared by its caller at the first send. Frozen fields: fixed then; evolving ones: the last value
    given is the one the next runs take."""
    cwd: str = ""
    items: tuple[str, ...] = ()
    release: str = ""
    dept: str = ""
    context: str = ""
    board: str = ""   # the product board the runs work for (limits.board_of): NO_IMPROVE holds only the Guildery's
    where: str = "local"
    senders: tuple[str, ...] = SENDERS
    memo: str = ""
    model: str = ""
    effort: str = ""
    tools: Optional[str] = None
    run_budget_usd: Optional[float] = None
    alert_usd: Optional[float] = None
    total_usd: Optional[float] = None
    permissions: Optional[dict] = None   # Claude Code's permissions of its runs (Sessions.open `permissions`: deny, additionalDirectories)


@dataclass(frozen=True)
class Closure:
    at: str
    by: str
    reason: str
    note: str = ""


@dataclass(frozen=True)
class Generation:
    n: int
    session: str
    from_run: str = ""
    at: str = ""
    why: str = ""


@dataclass(frozen=True)
class Identity:
    name: str
    role: str
    thread: str
    state: str
    created_at: str
    created_by: str
    charter: Charter
    keys: tuple[str, ...] = ()
    closing: Optional[Closure] = None
    closed: Optional[Closure] = None
    lineage: tuple[Generation, ...] = ()
    adopted: bool = False


# ------------------------------------------------------------------ the file

def closure_doc(c: Optional[Closure]) -> Optional[dict]:
    return None if c is None else {"at": c.at, "by": c.by, "reason": c.reason, "note": c.note}


def _closure(doc: object) -> Optional[Closure]:
    if not isinstance(doc, dict):
        return None
    if not all(isinstance(doc.get(k), str) for k in ("at", "by", "reason")):
        raise ValueError("closure")
    return Closure(doc["at"], doc["by"], doc["reason"], str(doc.get("note") or ""))


def charter_of(doc: object) -> Charter:
    """A charter from its document: unknown keys dropped, lists as tuples, a wrong type a ValueError."""
    doc = doc if isinstance(doc, dict) else {}
    kw = {}
    for f in fields(Charter):
        if f.name not in doc:
            continue
        v = doc[f.name]
        if f.name in ("items", "senders"):
            if not isinstance(v, (list, tuple)) or not all(isinstance(x, str) for x in v):
                raise ValueError(f.name)
            v = tuple(v)
        elif f.name in ("run_budget_usd", "alert_usd", "total_usd"):
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
                raise ValueError(f.name)
        elif f.name == "tools":
            if v is not None and not isinstance(v, str):
                raise ValueError(f.name)
        elif f.name == "permissions":
            if v is not None and not isinstance(v, dict):
                raise ValueError(f.name)
        elif not isinstance(v, str):
            raise ValueError(f.name)
        kw[f.name] = v
    return Charter(**kw)


def charter_doc(c: Charter) -> dict:
    """The charter as written: only what differs from the defaults."""
    out = {}
    for f in fields(Charter):
        v = getattr(c, f.name)
        if v != f.default:
            out[f.name] = list(v) if isinstance(v, tuple) else v
    return out


def identity_of(doc: object) -> Optional[Identity]:
    """The identity file read; None when it is not one (unreadable: the caller fails closed, as for a closed identity)."""
    if not isinstance(doc, dict) or doc.get("v") != 1:
        return None
    try:
        name = parse(doc.get("name") or "")
        if doc.get("state") not in STATES:
            return None
        keys = doc.get("keys") or []
        lineage = doc.get("lineage") or []
        if not isinstance(keys, list) or not isinstance(lineage, list):
            return None
        gens = tuple(Generation(int(g["n"]), str(g.get("session") or ""), str(g.get("from_run") or ""), str(g.get("at") or ""),
                                str(g.get("why") or "")) for g in lineage)
        return Identity(name=doc["name"], role=name.role, thread=name.thread, state=doc["state"],
                        created_at=str(doc.get("created_at") or ""), created_by=str(doc.get("created_by") or ""),
                        charter=charter_of(doc.get("charter")), keys=tuple(str(k) for k in keys),
                        closing=_closure(doc.get("closing")), closed=_closure(doc.get("closed")), lineage=gens,
                        adopted=doc.get("adopted") is True)
    except (ValueError, KeyError, TypeError):
        return None


def doc_of(i: Identity) -> dict:
    return {"v": 1, "name": i.name, "role": i.role, "thread": i.thread, "state": i.state, "created_at": i.created_at,
            "created_by": i.created_by, "adopted": i.adopted, "charter": charter_doc(i.charter), "keys": list(i.keys),
            "closing": closure_doc(i.closing), "closed": closure_doc(i.closed),
            "lineage": [{"n": g.n, "session": g.session, "from_run": g.from_run, "at": g.at, "why": g.why} for g in i.lineage]}


def with_key(i: Identity, key: str) -> Identity:
    """`key` remembered (the last KEYS_KEPT)."""
    return i if not key or key in i.keys else replace(i, keys=(i.keys + (key,))[-KEYS_KEPT:])


# ------------------------------------------------------------------ the guard

def wake_refusal(identity: Optional[Identity], path: str, *, unreadable: bool = False) -> Optional[str]:
    """Why `path` (tell: write a message; open: a new run or a resume; deliver: the delivery of a run's end) may not wake this
    identity, None when it may. open: everything passes; closing: tell refused, open and deliver pass (the drain); closed and
    unreadable: everything refused. No identity (no file): everything passes."""
    if path not in PATHS:
        raise ValueError(f"path: one of {'|'.join(PATHS)}")
    if unreadable:
        return "refusing to wake: session à l'état illisible (memory/log/identities/), on échoue fermé"
    if identity is None or identity.state == "open":
        return None
    if identity.state == "closing" and path != "tell":
        return None
    c = identity.closed or identity.closing
    said = f" ({c.reason}, {c.at} par {c.by})" if c else ""
    what = "fermée" if identity.state == "closed" else "en fermeture"
    return f"refusing to wake {identity.name}: session {what}{said}"


# ------------------------------------------------------------------ the charter

def charter_faults(stored: Charter, given: Charter) -> list[str]:
    """The frozen fields that `given` sets otherwise than `stored` (items and senders compared as sorted sets)."""
    out = []
    for name in FROZEN:
        a, b = getattr(stored, name), getattr(given, name)
        if name in ("items", "senders"):
            a, b = sorted(set(a)), sorted(set(b))
        if a != b:
            out.append(name)
    return out


def merged(stored: Charter, given: Charter) -> Charter:
    """The stored charter with the evolving fields `given` sets (a field left at its default keeps the stored value)."""
    defaults = Charter()
    return replace(stored, **{n: getattr(given, n) for n in EVOLVING if getattr(given, n) != getattr(defaults, n)})


# ------------------------------------------------------------------ the rule and the next move

@dataclass(frozen=True)
class Rule:
    """One entry of the lifetime table (slice 1: its continuity only)."""
    key: str
    continuity: str = "fresh"


DEFAULT = Rule("", "fresh")
DEFAULTS = {"card": Rule("card", continuity="resume")}


def rule_for(rules: dict, name: str) -> Rule:
    """The rule whose key is the role or a prefix of it followed by « - » (the longest wins); else DEFAULT. Slice 1: role keys
    only (a thread's keys come with the table, slice 3)."""
    try:
        role = parse(name).role
    except ValueError:
        return DEFAULT
    best = None
    for key, rule in rules.items():
        if key and (role == key or role.startswith(key + "-")) and (best is None or len(key) > len(best.key)):
            best = rule
    return best or DEFAULT


@dataclass(frozen=True)
class RunFacts:
    """What a run says, read by the service from its record."""
    id: str
    status: str
    session: str
    started_at: str
    ended_at: Optional[str] = None
    cost_usd: float = 0.0
    context_tokens: int = 0
    transcript_bytes: int = 0


@dataclass(frozen=True)
class Move:
    kind: str           # start | resume | relieve | wait | nothing | finalize | stop-stray
    session: str = ""
    why: str = ""


def last_run(runs: Sequence[RunFacts]) -> Optional[RunFacts]:
    """The latest run; within the same second (instants are written to the second) a running one is the later: a resume starts
    as its run ends."""
    return max(runs, key=lambda r: (r.started_at, r.status == "running", r.id)) if runs else None


def next_move(identity: Optional[Identity], runs: Sequence[RunFacts], pending: int, rule: Rule, now: str, *,
              fresh: bool = False, unreadable: bool = False) -> Move:
    """The identity's next turn, given its runs (any order), the messages accepted and not delivered, its rule. `identity` None:
    no file yet (a new or an adopted identity: open). Slice 1: a `stopped` last run is idle (the parity of Control.deliver);
    no relief (slice 3)."""
    last = last_run(runs)
    going = last is not None and last.status == "running"
    state = identity.state if identity is not None else "open"
    if unreadable or state == "closed":
        return Move("stop-stray", why="closed" if not unreadable else "unreadable") if going else Move("nothing")
    if going:
        return Move("wait")
    if pending <= 0:
        return Move("finalize") if state == "closing" else Move("nothing")
    if last is None:
        return Move("start", why="start")
    if fresh or rule.continuity != "resume":
        return Move("start", why="fresh" if fresh else rule.continuity)
    return Move("resume", session=last.session or last.id)

