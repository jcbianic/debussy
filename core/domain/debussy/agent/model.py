"""model: the words and the pure rules of the Agent brick. Nothing here touches a file, a process or the ledger.

An **agent** is a role held for an owner, played by sessions (ADR 0028). Its **owner** is who it works for, given at its birth and never
changed: the Director, another agent (it is then a **delegation**: a session of that agent asks it, to an agent below its own in the
line, `under`), or something of a brick above, which Agent keeps as an opaque
`<kind>:<ref>` and never reads, as Session does (ADR 0016). Its sessions are owned by `assignment:<id>`; the one it holds in its role
(`Sessions.held`: the newest not archived, else the newest) is its **current session**, told what is said to the agent. It is archived
when all its sessions are.

A **version of an agent** is what it was when an assignment was born: its instructions and its permissions (`fingerprint`, ADR 0042
D2); its versions are its assignments grouped by it (`versions`), and what changes from one agent to another, `changed`. A **proposal**
is a new version of an agent's file, as a learning proposes it for the Director to decide (`ProposalEntry`, ADR 0042 D8).

The agents of a post **compare** on its assignments (ADR 0042, D9): each assignment's cost is its tree's, its delegations included, and
its duration the time a run of its tree went (`worked`); what a brick above says of each owner's work (its outcome, the Director's
interventions) is added, and they are tallied by agent and by version, always with their number (`tally`)."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from math import isqrt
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


def talk_name(id: str, n: int = 1) -> str:
    """The name of the `n`th conversation with the agent `id` (ADR 0050): `talk-<id>`, `talk-<id>.2`…"""
    return f"talk-{id}" if n == 1 else f"talk-{id}.{n}"


def is_talk(name: str, id: str) -> bool:
    """Whether an assignment named `name` is a conversation with the agent `id`."""
    return name == talk_name(id) or (name.startswith(f"{talk_name(id)}.") and name[len(talk_name(id)) + 1 :].isdigit())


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
    threshold: int = 0  # its post's threshold, in percent of its sessions' window, as its birth gave it; 0: none (ADR 0042, D6)
    relief: bool = False  # its post relieves it at its threshold (ADR 0042, D5): what waits on its full session is held for that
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
    "brief",
    "skills",
    "allowed_tools",
    "disallowed_tools",
)  # what makes a version of an agent: its instructions, its brief, its permissions
TEXTS = VERSIONED[:2]  # those that are texts
PERMISSIONS = VERSIONED[2:]  # the lists among them


def fingerprint(agent: str, args: str = "") -> str:
    """The version of the agent an assignment was born of (ADR 0042, D2): a fingerprint of its instructions and its permissions (its
    skills, the tools it has, those it never has), read from the agent it kept (`AssignmentEntry.agent`, `Agent.kept`). Its persona, its
    face, its model, its effort and the way its file is written make none: the instructions are read without their margins, a list in
    any order, unwritten (all the tools) apart from empty. An assignment born before it kept its agent is read from its words for Claude
    Code (`args`): its permissions exactly, from its definition (`--agents`), its instructions as they were added to its system prompt
    (`--append-system-prompt`), its persona's name and personality first when it had any; one adopted before any declaration (`''`) is
    of the version of one born of an agent declared nowhere."""
    kept = _versioned(agent, args)
    return hashlib.sha256(json.dumps(kept, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()[:FINGERPRINT]


def changed(before: str, after: str) -> list[str]:
    """What makes a version (`VERSIONED`) that differs from the agent `before` to the agent `after` (each kept whole, `Agent.kept`),
    read as `fingerprint` reads them: none, the same version."""
    a, b = _versioned(before), _versioned(after)
    return [k for k in VERSIONED if a.get(k) != b.get(k)]


def _versioned(agent: str, args: str = "") -> dict[str, Any]:
    """What makes the version of an agent kept whole (`agent`), else of its words for Claude Code (`args`), each read as it counts."""
    words: dict[str, Any] = json.loads(agent) if agent else _from_claude_code(json.loads(args) if args else [])
    kept = {k: (words.get(k) or "").strip() if k in TEXTS else _set(words.get(k)) for k in VERSIONED}
    return {k: v for k, v in kept.items() if k != "brief" or v}  # an agent with no brief keeps the version it had before there was one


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
class ProposalEntry:
    """A new version of an agent's file, as a learning proposes it (ADR 0042, D8): the file whole and why, for the Director to decide."""

    agent: str  # the agent it would change, by id
    assignment: int  # the learning that proposes it: an assignment owned by `agent:<agent>`
    proposed_at: str
    file: str  # `agents/<agent>.toml` as it would be, whole
    why: str
    base: str = ""  # the file it was proposed over, as it was written then; '' when there was none
    decision: str = ""  # "": the Director has not decided; accepted | refused
    decided_at: str = ""
    id: int | None = None  # the ledger's, None before it is added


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


@dataclass(frozen=True)
class Place:
    """An agent in the line of the agents (ADR 0042, D7): the chief it reports to, those who report to it, and why the chief its file
    writes is not followed (`broken`: `unknown`, no such agent; `cycle`, its chain comes back to it). A broken link is read and flagged,
    never refused: it is a matter between files, and one file's change must not make another unreadable; the agent then heads a line."""

    reports_to: str = ""  # its chief, followed; empty when it heads a line
    reports: tuple[str, ...] = ()  # who reports to it, by id
    written: str = ""  # the chief its file writes
    broken: str = ""


def line(chiefs: Mapping[str, str]) -> dict[str, Place]:
    """The line of the agents `chiefs` names (each agent's id, the chief it writes or empty), each agent's place in it."""

    def looped(id: str) -> bool:
        seen, at = {id}, chiefs[id]
        while at in chiefs and at not in seen:
            seen.add(at)
            at = chiefs[at]
        return at == id

    broken = {id: "unknown" if c not in chiefs else "cycle" if looped(id) else "" for id, c in chiefs.items() if c}
    followed = {id: c for id, c in chiefs.items() if c and not broken[id]}
    return {
        id: Place(
            reports_to=followed.get(id, ""),
            reports=tuple(sorted(x for x, c in followed.items() if c == id)),
            written=chiefs[id],
            broken=broken.get(id, ""),
        )
        for id in chiefs
    }


def reported(name: str, agent: str, n: int, status: str, result: str) -> str:
    """What the owner of a delegation is told when one of its runs ends (ADR 0028, « Ce qui suit », 2): which, how, the end of its
    result, and where to read it all."""
    lines = [f"La délégation {name} ({agent}) a fini son run {n} : {status}."]
    if result:
        lines += ["", result]
    lines += ["", f"Tout ce qu'elle a fait : `debussy session show --name {name}`."]
    return "\n".join(lines)


def under(places: Mapping[str, Place], chief: str) -> list[str]:
    """Every agent below `chief` in the line (`line`'s places), directly or further down, depth first and by id: those it may delegate
    to (ADR 0042, D7). A broken link is not followed: an agent whose chief is unknown or loops heads its own line."""
    found: list[str] = []

    def walk(id: str) -> None:
        for x in places[id].reports if id in places else ():
            found.append(x)
            walk(x)

    walk(chief)
    return found


def _forest(ids: Sequence[str], chief: Mapping[str, str]) -> list[tuple[str, int]]:
    """`ids` as a forest, each under its `chief` when it is one of them: depth first, heads and siblings by id, each with its depth."""
    under: dict[str, list[str]] = {}
    for id in sorted(ids):
        under.setdefault(chief.get(id, "") if chief.get(id, "") in ids else "", []).append(id)
    found: list[tuple[str, int]] = []

    def walk(id: str, depth: int) -> None:
        found.append((id, depth))
        for x in under.get(id, []):
            walk(x, depth + 1)

    for head in under.get("", []):
        walk(head, 0)
    return found


def tree(places: Mapping[str, Place]) -> list[tuple[str, int]]:
    """The line of the agents as a tree (`line`'s places): each agent under its chief, heads and siblings by id, with its depth."""
    return _forest(list(places), {id: p.reports_to for id, p in places.items()})


def departments(places: Mapping[str, Place], department: Mapping[str, str]) -> list[tuple[str, list[tuple[str, int]]]]:
    """The agents by department (the label each bears, `department`), by name, those without one last; each department a tree of its
    own line: an agent whose chief is in another department heads it."""
    groups: dict[str, list[str]] = {}
    for id in places:
        groups.setdefault(department.get(id, ""), []).append(id)
    chiefs = {id: p.reports_to for id, p in places.items()}
    return [(name, _forest(groups[name], chiefs)) for name in sorted(groups, key=lambda n: (n == "", n))]


DEFAULT_DAYS = 30  # the window of an agent's costs when none is asked: the last 30 days, a point a day
BINS = 10  # the most bars of a histogram


def window(since: str | None, until: str | None, today: str) -> tuple[str, str]:
    """The days (`YYYY-MM-DD`, both included) a read of costs covers: `until` (by default `today`), and `since` (by default `DEFAULT_DAYS`
    days up to `until`; "" from the first session: the first day is then ""). INVALID when a day is none or `since` is after `until`."""
    try:
        last = instant(until).date() if until else instant(today).date()
        first = instant(since).date() if since else last - timedelta(days=DEFAULT_DAYS - 1)
    except ValueError as e:
        raise invalid("WINDOW", f"fenêtre invalide : un jour AAAA-MM-JJ, pas {since or until!r}") from e
    if since != "" and first > last:
        raise invalid("WINDOW", f"fenêtre invalide : {first} est après {last}")
    return ("" if since == "" else first.isoformat()), last.isoformat()


def within(at: str, first: str, last: str) -> bool:
    """Whether the stamp falls on a day of the window (`first` "": from the beginning)."""
    day = instant(at).date().isoformat()
    return (not first or day >= first) and day <= last


@dataclass(frozen=True)
class Bin:
    """A bar of a histogram: from `low` up to `high` (included in the last bar only), and how many values fall in."""

    low: float
    high: float
    count: int


@dataclass(frozen=True)
class Distribution:
    """How the cost of a session spreads: its count, mean, median and p90 (0 when none), and a histogram of equal bars from the least to the most."""

    count: int
    mean_usd: float
    median_usd: float
    p90_usd: float
    histogram: tuple[Bin, ...]


def quantile(ordered: Sequence[float], q: float) -> float:
    """The `q` quantile (0..1) of values in order, between its two nearest ones (the median of 1, 1, 2, 5 is 1.5)."""
    at = (len(ordered) - 1) * q
    low = int(at)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (at - low)


def distribution(values: Sequence[float]) -> Distribution:
    """The distribution of `values`: its bars are as many as the root of their number, at most `BINS`, their bounds computed here, and
    their counts sum to the number of values."""
    if not values:
        return Distribution(0, 0.0, 0.0, 0.0, ())
    ordered = sorted(values)
    low, high = ordered[0], ordered[-1]
    n = max(1, min(BINS, isqrt(len(ordered)))) if high > low else 1
    width = (high - low) / n
    counts = [0] * n
    for v in ordered:
        counts[min(int((v - low) / width), n - 1) if width else 0] += 1
    return Distribution(
        count=len(ordered),
        mean_usd=round(sum(ordered) / len(ordered), 4),
        median_usd=round(quantile(ordered, 0.5), 4),
        p90_usd=round(quantile(ordered, 0.9), 4),
        histogram=tuple(Bin(round(low + i * width, 4), round(low + (i + 1) * width, 4), c) for i, c in enumerate(counts)),
    )


@dataclass(frozen=True)
class Day:
    """A point of the series: the sessions that started on `day`, and what they cost."""

    day: str
    sessions: int
    cost_usd: float


def series(points: Sequence[tuple[str, float]], first: str, last: str) -> list[Day]:
    """The sessions (`(started_at, cost)`) day by day from `first` ("": the first session's day) to `last`, a point for every day,
    an empty one included, so that a line has no gap."""
    spent: dict[date, list[float]] = {}
    for at, cost in points:
        spent.setdefault(instant(at).date(), []).append(cost)
    if not spent:
        return []
    start = instant(first).date() if first else min(spent)
    end = instant(last).date()
    days = (end - start).days + 1
    return [
        Day(day=(day := start + timedelta(days=i)).isoformat(), sessions=len(got := spent.get(day, [])), cost_usd=round(sum(got), 4))
        for i in range(days)
    ]


@dataclass(frozen=True)
class Delegated:
    """What the delegations given to one agent cost: how many, their trees' cost together, the mean, and the share of what the agent that
    gave them cost in all (its own sessions and its delegations)."""

    agent: str
    count: int
    cost_usd: float
    mean_usd: float
    share: float


def delegated(trees: Sequence[tuple[str, float]], own_usd: float) -> list[Delegated]:
    """The delegations (`(role, cost of its tree)`) by agent, the dearest first. A tree holds what the delegation delegated in its turn,
    so the cost of a delegation is its tree's and a delegation below it is never added again; `own_usd` (the giver's sessions alone) is
    the rest of the whole the share is read from."""
    whole = own_usd + sum(cost for _, cost in trees)
    by: dict[str, list[float]] = {}
    for role, cost in trees:
        by.setdefault(role, []).append(cost)
    rows = [
        Delegated(role, len(c), round(sum(c), 4), round(sum(c) / len(c), 4), round(sum(c) / whole, 4) if whole else 0.0)
        for role, c in by.items()
    ]
    return sorted(rows, key=lambda x: (-x.cost_usd, x.agent))


RESOLVED = "success"  # how the brick above says an owner's work ended well (its `OwnerWork.outcome`); any other word is a work not resolved


@dataclass(frozen=True)
class Pile:
    """A bar of the runs' histogram: the assignments that took `runs` runs."""

    runs: int
    count: int


@dataclass(frozen=True)
class Runs:
    """How many runs it takes to solve a task: over the assignments resolved, their number, the mean and the median of their runs and a
    bar for each number of runs from the least to the most; the others told apart, never averaged: those not resolved (they ended
    otherwise) and those under way."""

    resolved: int
    mean: float
    median: float
    histogram: tuple[Pile, ...]
    unresolved: int
    under_way: int


def runs_to_solve(assignments: Sequence[tuple[str, int]]) -> Runs:
    """The runs of whole assignments (`(outcome, runs)`, "" while under way), measured on those resolved alone: the work under way
    is counted, never measured, so that agents compare at equal work, and a run lost or stopped is a run, it cost."""
    solved = sorted(n for o, n in assignments if o == RESOLVED)
    counts = Counter(solved)
    return Runs(
        resolved=len(solved),
        mean=round(sum(solved) / len(solved), 4) if solved else 0.0,
        median=round(quantile(solved, 0.5), 4) if solved else 0.0,
        histogram=tuple(Pile(n, counts[n]) for n in range(solved[0], solved[-1] + 1)) if solved else (),
        unresolved=sum(1 for o, _ in assignments if o and o != RESOLVED),
        under_way=sum(1 for o, _ in assignments if not o),
    )
