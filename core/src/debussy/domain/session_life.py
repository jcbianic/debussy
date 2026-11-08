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
