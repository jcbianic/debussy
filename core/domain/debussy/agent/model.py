"""model: the words and the pure rules of the Agent brick. Nothing here touches a file, a process or the ledger.

An **agent** is a role held for an owner, played by sessions (ADR 0028). Its **owner** is who it works for, given at its birth and never
changed: the Director, another agent (it is then a **delegation**: a session of that agent asks it, of any agent declared that is not already in
the chain of owners above it, ADR 0071), or something of a brick above, which Agent keeps as an opaque
`<kind>:<ref>` and never reads, as Session does (ADR 0016). Its sessions are owned by `assignment:<id>`; the one it holds in its role
(`Sessions.held`: the newest not archived, else the newest) is its **current session**, told what is said to the agent. It is archived
when all its sessions are.

A **version of an agent** is what it was when an assignment was born: its instructions and its permissions (`fingerprint`, ADR 0042
D2); its versions are its assignments grouped by it (`versions`), and what changes from one agent to another, `changed`."""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from math import isqrt
from typing import Any, NamedTuple, Protocol

from debussy.agent import conversation
from debussy.kernel.caller import DIRECTOR, KIND, OF_THE_DIRECTOR, Caller, Owner, is_director
from debussy.kernel.clock import instant
from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import ServerSeen, SessionView

NAME = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}")  # a session's: the agent's current session bears its name
NOT_OWNERS = ("engine", "session", "external")  # a caller; one of an agent's own sessions; a session outside Debussy's model
FINGERPRINT = 12  # the hexadecimal digits a version's fingerprint keeps


def parse_owner(text: str) -> Owner:
    """Who an agent works for: `director`, an agent's assignment (`assignment:<id>`), or `<kind>:<ref>` of a brick above (`ticket:12`),
    as it was given."""
    kind, _, ref = text.strip().partition(":")
    if KIND.fullmatch(kind) is None or kind in NOT_OWNERS or is_director(kind) != (ref == ""):
        raise invalid("OWNER", f"owner invalide {text!r} : director, assignment:<id> ou <kind>:<ref> d'une autre brique")
    return Owner(kind, ref)


OWN_THREADS = {
    "talk": "conversation",
    "about": "à propos de {}",
    "commit": "commit",
}  # the threads Agent gives its own conversations (ADR 0050)


def said(thread: str, words: Mapping[str, str], agents: Mapping[str, str]) -> str:
    """What a person reads of the thread an assignment was born with: its kind's word (`words`, the owners' and `OWN_THREADS`), `{}` filled
    by what follows the colon, an agent's id (`about:<id>`) by its name (`agents`). An empty or unknown thread says nothing, never itself."""
    kind, _, rest = thread.partition(":")
    word = words.get(kind) if kind else None
    if word is None:
        return ""
    if kind == "about":
        rest = agents.get(rest, "")
        if not rest:
            return ""
    return word.format(rest).strip()


def label(agent: str, held: str = "", where: str = "") -> str:
    """A session's label: `<agent> · <what it holds> · <where>`, a part left empty gone."""
    return " · ".join(p for p in (agent, held, where) if p)


def talk_name(id: str, n: int = 1) -> str:
    """The name of the `n`th conversation with the agent `id` (ADR 0050): `talk-<id>`, `talk-<id>.2`…"""
    return conversation.name("talk", id, n)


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
    owner: Owner = OF_THE_DIRECTOR
    requester: Caller = DIRECTOR
    title: str = ""
    model: str = ""
    effort: str = ""
    cwd: str = ""
    brief: str = ""  # what its first session is told before the first message: what it works on (its role says what it is)
    args: str = ""  # of before the kit: the words its starter gave a harness (a JSON list): read for those rows, no longer written
    kit: str = ""  # what it was given to run on at its birth (`Kit`), as JSON: the fallback of a launch that cannot work it out again
    agent: str = ""  # the agent it was born of, whole (`Agent.kept`), a JSON object; '' when born before it was kept
    threshold: int = 0  # its post's threshold, in percent of its sessions' window, as its birth gave it; 0: none (ADR 0042, D6)
    relief: bool = False  # its post relieves it at its threshold (ADR 0042, D5): what waits on its full session is held for that
    thread: str = (
        ""  # what its owner gave it to hold (ADR 0076, H6): `steward`, `stage:<state>`, `task:<n>`, `talk`, `about:<agent>`; '' for none
    )
    read_only: bool = False  # born read-only (`Birth.read_only`, ADR 0079): every launch of its sessions loses the tools that write
    runner: str = ""  # the runner it was born at, for good (ADR 0106): its sessions work there; empty: the Hub's
    outcome: str = ""  # how it was closed (ADR 0092): '', `done` or `dropped`; read only while it is archived (`AssignmentView`)
    id: int | None = None  # the ledger's, None before it is added


OUTCOMES = ("done", "dropped")


def checked_outcome(word: str) -> str:
    """The outcome a conversation is closed with: `done` or `dropped`, else INVALID (ADR 0092)."""
    if word not in OUTCOMES:
        raise invalid("OUTCOME", "une issue est « done » ou « dropped »")
    return word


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


class Handing(NamedTuple):
    """Whose turn it is in a conversation (`hand`): `who`, since when, and, when the Director has it, what was said to him."""

    who: str
    since: str
    said: str = ""


def hand(*, archived: bool, current: SessionView | None, working: bool, born_at: str) -> Handing:
    """Whose turn it is in a conversation, one word, the first of these that applies:
    `closed` (archived, since its current session was), `idle` (no session, since its birth), `failed` (its last run failed or was lost,
    and no message waits), `queued` (a barrier holds it: capacity, budget, pace, quota), `agent` (`working`, or a message waits),
    `director` (it spoke last, answering the Director: with what it said), else `idle` (at rest: it answered the engine or another
    session, so the Director owes it nothing). The one definition of « à qui la main »; `working` is `AssignmentView.working`."""
    if archived:
        return Handing("closed", (current.archived_at if current else None) or born_at)
    if current is None:
        return Handing("idle", born_at)
    if current.status in ("failed", "lost") and current.pending == 0:
        return Handing("failed", current.ended_at or current.started_at)
    if current.status == "held":
        return Handing("queued", current.pending_since or current.cut_at or current.started_at)
    if working or current.pending > 0:
        return Handing("agent", current.pending_since or current.started_at)
    since = current.ended_at or current.started_at
    if current.awaits and is_director(current.heard):
        return Handing("director", since, current.said)
    return Handing("idle", since)


class Placed(Protocol):
    """An assignment reached below an owner: how deep, who it is, whose delegation it is (empty at depth 0), and when it was born."""

    @property
    def depth(self) -> int: ...
    @property
    def key(self) -> str: ...
    @property
    def parent(self) -> str: ...
    @property
    def born_at(self) -> str: ...
    @property
    def id(self) -> int: ...


class Beneath(NamedTuple):
    """An assignment reached below an owner (`root`, as the caller wrote it), as `Assignments.reach` reads it: only what it shows."""

    root: str
    depth: int
    parent: str
    id: int
    name: str
    role: str
    born_at: str
    thread: str

    @property
    def key(self) -> str:
        return f"assignment:{self.id}"


def reached_order[P: Placed](found: Sequence[P]) -> list[P]:
    """The assignments reached below one owner, level by level: the owner's own newest first, then each level in the order of its
    parents, the siblings of a parent newest first (`born_at`, then `id`, both descending). Not the level's newest first: two parents
    whose children were born in turn keep their children apart, as the page and the pass have always read them."""
    by: dict[tuple[int, str], list[P]] = {}
    for a in found:
        by.setdefault((a.depth, a.parent), []).append(a)
    ordered: list[P] = []
    level = sorted(by.get((0, ""), []), key=lambda a: (a.born_at, a.id), reverse=True)
    depth = 0
    while level:
        ordered += level
        depth += 1
        level = [c for a in level for c in sorted(by.get((depth, a.key), []), key=lambda c: (c.born_at, c.id), reverse=True)]
    return ordered


VERSIONED = (
    "instructions",
    "brief",
    "skills",
    "allowed_tools",
    "disallowed_tools",
    "mcp",
)  # what makes a version of an agent: its instructions, its brief, its permissions (its MCP servers among them: ADR 0097, D9)
TEXTS = VERSIONED[:2]  # those that are texts
PERMISSIONS = VERSIONED[2:]  # the lists among them


def fingerprint(agent: str, args: str = "") -> str:
    """The version of the agent an assignment was born of (ADR 0042, D2): a fingerprint of its instructions and its permissions (its
    skills, the tools it has, those it never has), read from the agent it kept (`AssignmentEntry.agent`, `Agent.kept`). Its persona, its
    face, its model, its effort and the way its file is written make none: the instructions are read without their margins, a list in
    any order, unwritten (all the tools) apart from empty. An assignment born before it kept its agent is read from the words its starter gave
    Claude Code (`args`): its permissions exactly, from its definition (`--agents`), its instructions as they were added to its system prompt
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
    # an agent with no brief, or no key `mcp`, keeps the version it had before there was one
    return {k: v for k, v in kept.items() if (k != "brief" or v) and (k != "mcp" or v is not None)}


def _set(names: list[str] | None) -> list[str] | None:
    return None if names is None else sorted(set(names))


def _from_claude_code(args: list[str]) -> dict[str, Any]:
    """What the words a starter gave Claude Code before the kit (`args` of a row of before) say of what makes its version."""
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


def numbering(born: Sequence[tuple[str, str]]) -> dict[tuple[str, str], int]:
    """The version number of each `(agent, args)` an assignment kept (`AssignmentEntry.agent`, `args`), from those given in the order the
    first of each was born: the number `versions` gives, an agent changed back to what it was being that version again."""
    numbers: dict[str, int] = {}
    return {pair: numbers.setdefault(fingerprint(*pair), len(numbers) + 1) for pair in born}


@dataclass(frozen=True)
class Numbered:
    """A version of an agent as `numbered` counts it: no assignment, only how many were born of it, when the first was and what they cost."""

    number: int
    fingerprint: str
    since: str
    assignments: int
    cost_usd: float
    words: dict[str, Any]  # what makes it (`_versioned`), read from the agent the first of its assignments kept: instructions, permissions


def numbered(lineage: Sequence[tuple[str, str, int, str, float]]) -> list[Numbered]:
    """An agent's versions from what its assignments were born of (`Store.lineage`: `(agent, args, how many, first born, cost)` in the order
    the first of each was born): the numbers and the grouping `versions` makes, with no assignment loaded; the newest version first."""
    found: dict[str, list[Any]] = {}
    for agent, args, n, since, cost in lineage:
        kept = found.setdefault(fingerprint(agent, args), [since, 0, 0.0, _versioned(agent, args)])
        kept[0], kept[1], kept[2] = min(kept[0], since), kept[1] + n, kept[2] + cost
    return [Numbered(i, f, v[0], v[1], v[2], v[3]) for i, (f, v) in enumerate(found.items(), 1)][::-1]


def reported(name: str, agent: str, n: int, status: str, result: str) -> str:
    """What the owner of a delegation is told when one of its runs ends (ADR 0028, « Ce qui suit », 2): which, how, the end of its
    result, and where to read it all."""
    lines = [f"La délégation {name} ({agent}) a fini son run {n} : {status}."]
    if result:
        lines += ["", result]
    lines += ["", f"Tout ce qu'elle a fait : `debussy session show --name {name}`."]
    return "\n".join(lines)


def departments(department: Mapping[str, str], names: Mapping[str, str]) -> list[tuple[str, list[str]]]:
    """The agents (the keys of `names`, each its shown name) by department (the label each bears, `department`), by name, those without
    one last; the agents of each by shown name (case apart), then by id."""
    groups: dict[str, list[str]] = {}
    for id in names:
        groups.setdefault(department.get(id, ""), []).append(id)
    return [(name, sorted(groups[name], key=lambda id: (names[id].casefold(), id))) for name in sorted(groups, key=lambda n: (n == "", n))]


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


def partners(given: Mapping[str, int], received: Mapping[str, int], names: Mapping[str, str]) -> list[tuple[str, str, int, int]]:
    """The partners of an agent's delegations, one line each whichever way they went: `(agent, name, given, received)`, those with the
    most delegations first (given and received added), a tie by the name a person reads, then by the id."""
    rows = [(a, names.get(a, a), given.get(a, 0), received.get(a, 0)) for a in {*given, *received}]
    return sorted(rows, key=lambda r: (-(r[2] + r[3]), r[1], r[0]))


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


# The state of an agent's MCP connectors (ADR 0098, D10): one rule, over what Session kept of its ended runs of the last 30 days.
WORST_FIRST = (
    "failed",
    "undefined",
    "unknown",
    "connected",
    "unread",
)  # the order a page shows the states in; `undeclared` has its own list


@dataclass(frozen=True)
class Connector:
    """One server of an agent as the rule judges it: its `state` (`failed`, `undefined`, `unknown`, `connected`, `unread`, or `undeclared`
    for a leak), what `init` said in the run that judged it (`status`), its calls, and the last run that said anything of it."""

    server: str
    state: str
    status: str = ""
    ok: int = 0
    ko: int = 0
    session: str = ""
    n: int = 0
    at: str = ""
    pending: str = ""  # `next`: the key names it and the last run was not given it; `gone`: the last run was, the key dropped it


@dataclass(frozen=True)
class Connectors:
    """What the rule says of an agent: the servers it `declared` (None: it names none, its sessions get the account's), the `harness`, the
    `lines` shown worst first, the `leaks` (strict agent only), how many servers its runs `seen` and how many of them `idle` (no key only),
    the `suggested` servers to name (those called) and which of them `to_define`, the `problems` and why `mcp.toml` is `unreadable`, and
    the `detached` servers the last run was given that the key no longer names (`pending` is `gone`), until a run goes without them."""

    declared: list[str] | None
    harness: str
    lines: list[Connector]
    leaks: list[Connector]
    seen: int
    idle: int
    suggested: list[str]
    to_define: list[str]
    problems: int
    unreadable: str
    unread: bool = False  # its harness reads nothing of the connectors: nothing is judged, and it has not the account's either
    detached: list[Connector] = field(default_factory=list)

    @property
    def mode(self) -> str:
        """The key's mode (`model.mode`)."""
        return mode(self.declared, self.unread)


def mode(declared: Sequence[str] | None, unread: bool) -> str:
    """What an agent's key makes of its connectors: `unread` (its harness reads none of them), `account` (no key: its sessions get the
    account's), `none` (`mcp = []`: strict, no server) or `strict`."""
    return "unread" if unread else "account" if declared is None else "strict" if declared else "none"


def attachable(declared: Sequence[str] | None, defined: set[str]) -> list[str]:
    """The servers `mcp.toml` defines that a key `declared` does not name yet, sorted: what an attach offers."""
    return sorted(defined - set(declared or ()))


def _line(x: ServerSeen, state: str, pending: str = "") -> Connector:
    return Connector(x.server, state, x.status, x.ok, x.ko, x.session, x.n, x.at, pending)


def connectors(
    declared: Sequence[str] | None, defined: set[str], unreadable: str, harness: str, seen: Sequence[ServerSeen], unread: bool = False
) -> Connectors:
    """The state of an agent's connectors. `declared`: its `mcp` key (None: none); `defined`: the servers `mcp.toml` defines now;
    `unreadable`: why it defines none; `seen`: `Sessions.servers_seen` for the agent, by server and by whether its runs were given it.

    A run's verdict is `connected` (a call worked, or `init` said so) or `failed` (`init` said `failed` or `needs-auth`, no call worked);
    a failed call alone judges nothing. A server's state is the verdict of the last run that has one, else `unknown`; `undefined` wins
    over the history. An agent with a key counts the runs that were given the server alone, and a leak is a server seen without being
    given in its last strict run. An agent with no key shows the servers called or failed, and counts the others as idle. A harness that
    reads nothing of them (`unread`: it does not hold the kit's connectors) has its servers `unread`, no problem, no leak."""
    names = None if declared is None else list(declared)
    if unread:
        lines = [Connector(n, "unread") for n in names or ()]
        return Connectors(names, harness, sorted(lines, key=lambda c: c.server), [], 0, 0, [], [], 0, unreadable if names else "", True)
    if names is not None:
        given = {x.server: x for x in seen if x.given}
        lines = []
        for n in names:
            x = given.get(n)
            soon = "" if x is not None and x.last_given else "next"
            if n not in defined:
                lines.append(Connector(n, "undefined"))
            elif x is None:
                lines.append(Connector(n, "unknown", pending=soon))
            else:
                lines.append(_line(x, x.verdict or "unknown", soon))
        detached = [_line(x, x.verdict or "unknown", "gone") for x in given.values() if x.last_given and x.server not in names]
        leaks = [_line(x, "undeclared") for x in seen if x.given is False and x.latest]
        problems = sum(c.state in ("failed", "undefined") for c in lines) + len(leaks)
        return Connectors(
            names,
            harness,
            _worst(lines),
            sorted(leaks, key=lambda c: c.server),
            len(given),
            0,
            [],
            [],
            problems,
            unreadable if names else "",
            detached=sorted(detached, key=lambda c: c.server),
        )
    account = [x for x in seen if x.given is None]
    shown = [x for x in account if x.ok or x.verdict == "failed"]
    lines = [_line(x, "failed" if x.verdict == "failed" and not x.ok else "connected") for x in shown]
    called = sorted(x.server for x in account if x.ok)
    return Connectors(
        None,
        harness,
        _worst(lines),
        [],
        len(account),
        len(account) - len(shown),
        called,
        [n for n in called if n not in defined],
        sum(c.state == "failed" for c in lines),
        "",
    )


@dataclass(frozen=True)
class Keep:
    """A server `mcp.toml` defines, which a key would let the agent keep: its calls, whether it `called` it (the prefilled ones), the
    variables of its definition that `.env.local` does not give (`absent`, names)."""

    server: str
    ok: int
    ko: int
    called: bool
    absent: tuple[str, ...]
    kept: bool = False


@dataclass(frozen=True)
class Loss:
    """A connector of the account that the agent called or saw fail, which a key would take away: its calls, and whether it would
    have to be defined (`to_define`: called, `mcp.toml` does not define it)."""

    server: str
    ok: int
    ko: int
    to_define: bool


@dataclass(frozen=True)
class StrictPlan:
    """What the passage to strict does to an agent without a key: the `account`'s connectors its runs saw, what it `keeps`, what it
    `loses`, and how many of the account's it `never_called`."""

    account: int
    keeps: tuple[Keep, ...]
    loses: tuple[Loss, ...]
    never_called: int

    @property
    def lost(self) -> int:
        """How many of the account's connectors the key takes away: those called or failed that it does not name, and those never called."""
        return len(self.loses) + self.never_called

    @property
    def used(self) -> int:
        """Of those lost, how many were called in the window."""
        return sum(x.ok + x.ko > 0 for x in self.loses)


def strict_plan(found: Connectors, defined: Mapping[str, Sequence[str]], present: set[str], keep: Sequence[str] = ()) -> StrictPlan | None:
    """The plan of the passage to strict of an agent `found` judges, with `keep` as its key: None for one that has a key or whose harness
    reads nothing of the connectors. Every server `mcp.toml` defines is offered (`keeps`, `kept` for those of `keep`); `loses` is what
    the account's connectors the agent called or saw fail and `keep` does not name. `defined`: each server with the names of its
    variables; `present`: those `.env.local` gives."""
    if found.declared is not None or found.unread:
        return None
    calls = {c.server: c for c in found.lines}
    called = set(found.suggested)
    keeps = tuple(
        Keep(
            n,
            calls[n].ok if n in calls else 0,
            calls[n].ko if n in calls else 0,
            n in called,
            tuple(v for v in env if v not in present),
            n in keep,
        )
        for n, env in sorted(defined.items())
    )
    loses = tuple(Loss(c.server, c.ok, c.ko, c.server not in defined) for c in found.lines if c.server not in keep)
    return StrictPlan(found.seen, keeps, loses, found.idle)


def _worst(lines: Sequence[Connector]) -> list[Connector]:
    return sorted(lines, key=lambda c: (WORST_FIRST.index(c.state), c.server))


@dataclass(frozen=True)
class Trouble:
    """A server that is a problem, and the agents it is a problem for (ids, sorted), for the instance's attention."""

    server: str
    status: str
    agents: tuple[str, ...]


@dataclass(frozen=True)
class Troubles:
    """What is wrong with the connectors of a whole instance, `connectors` applied to each agent: the servers `failed`, `undeclared` (a
    leak) and `undefined`, the agents `unrestricted` (no key `mcp`, on a harness that has the account's connectors) and why `mcp.toml`
    is `unreadable` when it leaves a named server undefined."""

    failed: list[Trouble]
    undeclared: list[Trouble]
    undefined: list[Trouble]
    unrestricted: list[str]
    unreadable: str


@dataclass(frozen=True)
class Use:
    """One agent's use of a server: its `mode` (`strict`: it names the server; `account`: no key, its runs saw it; `unread`: its harness
    reads nothing of it; `leak`, a server its strict run was given without naming it), what the rule judged (`state`, `status`), its calls and
    the last run that said anything of it. `server` is set on `Catalogue.rows`, where the uses are not under their server."""

    agent: str
    mode: str
    state: str
    status: str = ""
    ok: int = 0
    ko: int = 0
    session: str = ""
    n: int = 0
    at: str = ""
    server: str = ""


@dataclass(frozen=True)
class Entry:
    """A server of the instance (defined or named): its worst `state`, its `uses` by agent, and its calls (their sum) and last run (the
    latest of its uses)."""

    server: str
    state: str
    defined: bool
    uses: tuple[Use, ...]
    ok: int
    ko: int
    session: str
    n: int
    at: str


@dataclass(frozen=True)
class Seen:
    """A connector the runs saw that the instance neither defines nor names: its `source` (`claude.ai` or `account`), its calls and the
    `agents` whose runs saw it."""

    server: str
    source: str
    ok: int
    ko: int
    agents: tuple[str, ...]
    at: str


@dataclass(frozen=True)
class Catalogue:
    """The instance's connectors: its `entries` (defined or named, worst first), what the runs `seen` of the others (most called first),
    and why `mcp.toml` is `unreadable`. `modes` (each agent's mode, by id) and `rows` (every line and leak of every agent, in agent
    order, a leak in the mode `leak`) are what `troubles` projects: the attention reads the catalogue, not the agents again."""

    entries: list[Entry]
    seen: list[Seen]
    unreadable: str
    modes: Mapping[str, str] = field(default_factory=dict)
    rows: tuple[Use, ...] = ()


@dataclass(frozen=True)
class Variable:
    name: str
    present: bool


def _source(server: str) -> str:
    return "claude.ai" if server.startswith("claude_ai_") else "account"


def _use(agent: str, mode: str, x: Connector) -> Use:
    return Use(agent, mode, x.state, x.status, x.ok, x.ko, x.session, x.n, x.at, x.server)


def catalogue(states: Mapping[str, Connectors], defined: set[str], unreadable: str) -> Catalogue:
    """The connectors of the instance, `connectors` of each agent (`states`, by id) gathered by server. The instance's section is the
    servers defined or named. A server named but not defined is `undefined`; else its state is the worst of the agents that name it, and,
    when none does, of the no-key agents' lines that saw it, `unknown` by default. The others (neither defined nor named), seen in a
    no-key agent's lines or leaked, are listed apart by calls, with their source."""
    named = {n for c in states.values() for n in c.declared or ()}
    modes = {id: mode(c.declared, c.unread) for id, c in states.items()}
    by_server: dict[str, list[Use]] = {}
    rows: list[Use] = []
    for id in sorted(states):
        c = states[id]
        for x in c.lines:
            by_server.setdefault(x.server, []).append(_use(id, modes[id], x))
        rows += [_use(id, modes[id], x) for x in c.lines]
        rows += [_use(id, "leak", x) for x in c.leaks]
    entries = []
    for server in sorted(defined | named):
        # named: the agents that name it; named by none: the no-key agents that saw it
        uses = [u for u in by_server.get(server, ()) if (u.mode != "account") == (server in named)]
        state = "undefined" if server not in defined else min((u.state for u in uses), key=WORST_FIRST.index, default="unknown")
        last = max(uses, key=lambda u: u.at, default=None)
        entries.append(
            Entry(
                server,
                state,
                server in defined,
                tuple(uses),
                sum(u.ok for u in uses),
                sum(u.ko for u in uses),
                last.session if last else "",
                last.n if last else 0,
                last.at if last else "",
            )
        )
    entries.sort(key=lambda e: (WORST_FIRST.index(e.state), e.server))
    others: dict[str, list[tuple[str, Connector]]] = {}
    for id in sorted(states):
        c = states[id]
        for x in (*(c.lines if c.declared is None and not c.unread else ()), *c.leaks):
            if x.server not in defined and x.server not in named and x.ok + x.ko > 0:  # only those a run called
                others.setdefault(x.server, []).append((id, x))
    seen = [
        Seen(
            server,
            _source(server),
            sum(x.ok for _, x in rows),
            sum(x.ko for _, x in rows),
            tuple(sorted({id for id, _ in rows})),
            max(x.at for _, x in rows),
        )
        for server, rows in others.items()
    ]
    seen.sort(key=lambda s: (-(s.ok + s.ko), s.server))
    return Catalogue(entries, seen, unreadable, modes, tuple(rows))


def troubles(found: Catalogue) -> Troubles:
    """The problems of the catalogue `found`. One trouble per server and kind, over every agent's lines and leaks (not only the ones the
    catalogue's states keep); Vibe reads nothing, so it has none. The agents `unrestricted` are those in the mode `account`."""
    kinds: dict[str, dict[str, list[str]]] = {"failed": {}, "undeclared": {}, "undefined": {}}
    said: dict[str, str] = {}  # what `init` said of a server, `needs-auth` first: it is the one that asks the Director for a login
    for u in found.rows:
        if u.state in kinds:
            kinds[u.state].setdefault(u.server, []).append(u.agent)
            if u.status and said.get(u.server) != "needs-auth":
                said[u.server] = u.status
    out = {k: [Trouble(s, said.get(s, k) if k == "failed" else k, tuple(a)) for s, a in sorted(v.items())] for k, v in kinds.items()}
    return Troubles(
        out["failed"],
        out["undeclared"],
        out["undefined"],
        [id for id in sorted(found.modes) if found.modes[id] == "account"],
        found.unreadable if out["undefined"] else "",
    )


def variables(env: Sequence[str], present: set[str]) -> list[Variable]:
    """The variables a server's definition names (`env`), each with whether `.env.local` gives it a value. Names only, never a value."""
    return [Variable(n, n in present) for n in env]


def needs_fix(state: str, absent: Sequence[str]) -> bool:
    """Whether a server is to fix: failed, undefined, or with a variable absent from `.env.local`."""
    return state in ("failed", "undefined") or bool(absent)


def to_fix(entries: Sequence[Entry], absent: Mapping[str, Sequence[str]]) -> int:
    """The servers of the instance to fix, each counted once (`needs_fix`; `absent`: the variables absent, by server)."""
    return sum(needs_fix(e.state, absent.get(e.server, ())) for e in entries)


def tally(entries: Sequence[Entry]) -> tuple[tuple[str, int], ...]:
    """How many servers are in each state, in the order the states are told (`WORST_FIRST`), the empty ones left out."""
    return tuple((s, n) for s in WORST_FIRST if (n := sum(e.state == s for e in entries)))


def agents_using(entries: Sequence[Entry]) -> int:
    """How many distinct agents use a server of the catalogue."""
    return len({u.agent for e in entries for u in e.uses})


UNCOMMITTED_BEFORE = "Ce fichier portait déjà des modifications qui ne viennent pas de cette écriture : elles partent dans ce commit."  # the line the core adds when the file was not clean before the Director wrote


def commit_state(clean: str | None, working: bool, ended: bool, refused: str) -> tuple[str, str]:
    """Where the commit of a file the Director wrote stands, as (state, why), from what is read: `clean`, the short id of the file's last
    commit when it holds nothing uncommitted (else None); `working`, the Instance Steward's thread on it has a run or a message waiting;
    `ended`, that thread's last run ended after the file was written; `refused`, why the steward could not be asked (empty: it was).
    `committed`, `committing`, `failed` (with why) or `written`, the file as the Director left it, nobody having asked or answered."""
    if clean is not None:
        return "committed", ""
    if working:
        return "committing", ""
    if refused:
        return "failed", refused
    if ended:
        return "failed", "l'Instance Steward a terminé sans commiter ce fichier"
    return "written", ""
