"""model: the words and the pure rules of the Agent brick. Nothing here touches a file, a process or the ledger.

An **agent** is a role held for an owner, played by sessions (ADR 0028). Its **owner** is who it works for, given at its birth and never
changed: the Director, another agent (it is then a **sub-agent**), or something of a brick above, which Agent keeps as an opaque
`<kind>:<ref>` and never reads, as Session does (ADR 0016). Its sessions are owned by `assignment:<id>`; the one it holds in its role
(`Sessions.held`: the newest not archived, else the newest) is its **current session**, told what is said to the agent. It is archived
when all its sessions are.

A **version of an agent** is what it was when an assignment was born: its instructions and its permissions (`fingerprint`, ADR 0042
D2); its versions are its assignments grouped by it (`versions`).

The agents of a post **compare** on its assignments (ADR 0042, D9): each assignment's cost is its tree's, its delegations included, and
its duration the time a run of its tree went (`worked`); what a brick above says of each owner's work (its outcome, the Director's
interventions) is added, and they are tallied by agent and by version, always with their number (`tally`)."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import instant
from debussy.kernel.errors import invalid, not_found, refused

KIND = re.compile(r"[a-z][a-z0-9-]{0,31}")
NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")  # a session's: the agent's current session bears its name
NOT_OWNERS = ("engine", "session", "external")  # a caller; one of an agent's own sessions; a session outside Debussy's model
FINGERPRINT = 12  # the hexadecimal digits a version's fingerprint keeps


@dataclass(frozen=True)
class Owner:
    """Who an agent works for: the Director (`ref` empty), an agent (`ref` its id), or something of a brick above, as it was given."""

    kind: str = "director"
    ref: str = ""


def parse_owner(text: str) -> Owner:
    """`director`, `assignment:<id>`, or `<kind>:<ref>` of a brick above (`ticket:12`)."""
    kind, _, ref = text.strip().partition(":")
    if KIND.fullmatch(kind) is None or kind in NOT_OWNERS or (kind == "director") != (ref == ""):
        raise invalid("OWNER", f"owner invalide {text!r} : director, assignment:<id> ou <kind>:<ref> d'une autre brique")
    return Owner(kind, ref)


def checked_role(role: str) -> str:
    if KIND.fullmatch(role) is None:
        raise invalid("ROLE", f"rôle invalide {role!r} : un mot en minuscules (lead)")
    return role


def checked_agent(id: str) -> str:
    """The id of a declared agent, as a read names it: the word its file is named after."""
    if KIND.fullmatch(id) is None:
        raise invalid("AGENT", f"agent invalide {id!r} : un mot en minuscules (lead)")
    return id


@dataclass(frozen=True)
class AssignmentEntry:
    """An agent as the ledger holds it: what it was born with. Its sessions say the rest (`Listed`)."""

    name: str
    born_at: str
    role: str
    owner: Owner = Owner()
    requester: Caller = DIRECTOR
    title: str = ""
    model: str = ""
    effort: str = ""
    cwd: str = ""
    brief: str = ""  # what its first session is told before the first message: what it works on (its role says what it is)
    args: str = ""  # its role in Claude Code's words (`Agent.args`), a JSON list, given to each session it starts
    agent: str = ""  # the agent it was born of, whole (`Agent.kept`), a JSON object; '' when born before it was kept
    id: int | None = None  # the ledger's, None before it is added


@dataclass(frozen=True)
class Listed:
    """An agent as a read shows it: what it was born with, and what its sessions say of it."""

    entry: AssignmentEntry
    sessions: int = 0
    live: int = 0  # its sessions not archived
    cost_usd: float = 0.0
    owner_name: str = ""  # an agent owner's name

    @property
    def archived(self) -> bool:
        return self.sessions > 0 and self.live == 0


def target(name: str, found: Listed | None, owner: Owner | None) -> Listed | None:
    """The agent a `tell` speaks to: `found` (by name or key), or None for an agent to be born. Without a birth (`owner` None) the agent
    must exist, archived or not (a message wakes it). With one, the agent of that name not archived is told if it is that owner's, in
    the role it was born with whatever role the birth names now (a post draws one at each birth: ADR 0032 D3, 0042 D3), and refused if
    it is another owner's; an archived one frees its name, as a session does."""
    if owner is None:
        if not name:
            raise invalid("NAME", "donnez le nom d'un agent, ou de quoi le faire naître")
        if found is None:
            raise not_found("UNKNOWN", f"pas d'agent {name!r}")
        return found
    if found is not None and not found.archived and found.entry.name == name:
        if found.entry.owner != owner:
            raise refused("EXISTS", f"l'agent {name!r} existe déjà, pour un autre owner")
        return found
    if name and NAME.fullmatch(name) is None:
        raise invalid("NAME", f"nom invalide {name!r} : minuscules, chiffres, . _ - (64 au plus)")
    return None


class Played(Protocol):
    """A session as an agent's pick reads it: its role, whether it is archived."""

    @property
    def role(self) -> str: ...
    @property
    def archived(self) -> bool: ...


def held[S: Played](sessions: Sequence[S], role: str) -> S | None:
    """An agent's current session among its sessions read newest first: the pick `Sessions.held` makes (the one in its role not
    archived, else the newest archived), for a page that has already read them."""
    mine = [s for s in sessions if s.role == role]
    return next((s for s in mine if not s.archived), mine[0] if mine else None)


VERSIONED = (
    "instructions",
    "skills",
    "allowed_tools",
    "disallowed_tools",
)  # what makes a version of an agent: its instructions, its permissions


def fingerprint(agent: str, args: str = "") -> str:
    """The version of the agent an assignment was born of (ADR 0042, D2): a fingerprint of its instructions and its permissions (its
    skills, the tools it has, those it never has), read from the agent it kept (`AssignmentEntry.agent`, `Agent.kept`). Its persona, its
    face, its model, its effort and the way its file is written make none: the instructions are read without their margins, a list in
    any order, unwritten (all the tools) apart from empty. An assignment born before it kept its agent is read from its words for Claude
    Code (`args`): its permissions exactly, from its definition (`--agents`), its instructions as they were added to its system prompt
    (`--append-system-prompt`), its persona's name and personality first when it had any; one adopted before any declaration (`''`) is
    of the version of one born of an agent declared nowhere."""
    words: dict[str, Any] = json.loads(agent) if agent else _from_claude_code(json.loads(args) if args else [])
    kept = {k: (words.get(k) or "").strip() if k == "instructions" else _set(words.get(k)) for k in VERSIONED}
    return hashlib.sha256(json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:FINGERPRINT]


def _set(names: list[str] | None) -> list[str] | None:
    return None if names is None else sorted(set(names))


def _from_claude_code(args: list[str]) -> dict[str, Any]:
    """What an agent's words for Claude Code (`Agent.args`) say of what makes its version."""
    after = {a: args[n + 1] for n, a in enumerate(args[:-1]) if a in ("--agents", "--append-system-prompt")}
    defined: dict[str, Any] = next(iter(json.loads(after["--agents"]).values()), {}) if "--agents" in after else {}
    return {
        "instructions": after.get("--append-system-prompt", ""),
        "skills": defined.get("skills"),
        "allowed_tools": defined.get("tools"),
        "disallowed_tools": defined.get("disallowedTools"),
    }


@dataclass(frozen=True)
class Version:
    """A version of an agent and the assignments born of it, newest first."""

    number: int  # 1: the first it was born of
    fingerprint: str
    assignments: tuple[Listed, ...]

    @property
    def since(self) -> str:
        """When the first assignment of it was born."""
        return self.assignments[-1].entry.born_at

    @property
    def cost_usd(self) -> float:
        return sum(a.cost_usd for a in self.assignments)


def versions(assignments: Sequence[Listed]) -> list[Version]:
    """An agent's versions, from its assignments read newest first: grouped by the fingerprint of the agent each was born of, numbered in the
    order the first of each was born (an agent changed back to what it was is that version again), the newest first."""
    born: dict[str, list[Listed]] = {}
    for a in reversed(assignments):
        born.setdefault(fingerprint(a.entry.agent, a.entry.args), []).append(a)
    found = [Version(n, f, tuple(reversed(mine))) for n, (f, mine) in enumerate(born.items(), 1)]
    return found[::-1]


def worked(runs: Sequence[tuple[str, str | None]], now: str) -> int:
    """The seconds during which at least one of these runs (`(started_at, ended_at)`, None while it goes, then up to `now`) was going:
    the duration of an assignment's work, the runs of its tree's sessions, which may overlap, counted once. Neither a wait for the
    Director nor a rest between two runs counts."""
    spans = sorted((instant(start).timestamp(), instant(end or now).timestamp()) for start, end in runs)
    total, reached = 0.0, float("-inf")
    for start, end in spans:
        if end > reached:
            total += end - max(start, reached)
            reached = end
    return int(total)


@dataclass(frozen=True)
class Done:
    """An assignment of a post as its comparison reads it: its agent and version, its tree's cost and duration, and what the brick
    above says of its owner's work (its outcome, "" until it ended; the Director's interventions)."""

    agent: str
    version: int
    cost_usd: float
    work_s: int
    outcome: str = ""
    interventions: int = 0


@dataclass(frozen=True)
class Tally:
    """Assignments tallied: how many, how many ended and how (by outcome), and over those that ended, the mean of their cost, their
    duration and the Director's interventions (0 when none ended)."""

    assignments: int
    finished: int
    outcomes: dict[str, int]
    cost_usd: float
    work_s: int
    interventions: float


def tally(done: Sequence[Done]) -> Tally:
    """Assignments tallied: the work under way is counted, never measured, so that the agents compare at equal work (D9)."""
    ended = [x for x in done if x.outcome]
    n = len(ended) or 1
    return Tally(
        assignments=len(done),
        finished=len(ended),
        outcomes=dict(sorted(Counter(x.outcome for x in ended).items())),
        cost_usd=round(sum(x.cost_usd for x in ended) / n, 4),
        work_s=round(sum(x.work_s for x in ended) / n),
        interventions=round(sum(x.interventions for x in ended) / n, 1),
    )
