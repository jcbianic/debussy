"""relations: who worked on a card, with whom, and what they said, read in one place. It touches no file, no process, no ledger: it is
handed what the registry holds of the card's missions (`Member`: their sessions, runs and the messages their sessions received) and
the lines of its journal, and returns the brick's view (`CardRelations`).

    parties      the Director; the card's missions (its assignments), each with its depth
                 (its handler at 0, a delegation at 1, 2…), one party whatever its number of sessions; the stewards of its board
                 that exchanged with them (one party per post and agent, its runs those of its work on the card, `steward_runs`); and any other sender (the engine, a session of no card), by its key and its name
    messages     what each session of each mission received, put on the parties of its sender and its receiver; a line of the
                 journal signed by a session of a party goes from that party to the Director (a `deposit` when it deposits an
                 artifact: its type and version, which the party's `artifacts` group). A message between two sessions of one
                 mission (a relief at the context threshold) says nothing between parties and is left out; so are the messages of the
                 sessions given to the card by hand (`ignored`: they belong to no party)
    exchanges    one per pair of parties that spoke; `a` is the Director if it is one, else the owner of the other, else the `other`
                 party, else the one that entered first; ranged by first message
    entered      the delegations, numbered by the order of their first exchange
    by           what set a run off: the sender of the first message it read, not the last one received before it
    off handler  `lateral`: a message of a mission to anyone but its parent and delegates; the steward of a board is not off the handler, nor
                 the parent card's and the sub-cards' sessions (`kin`: a split's `tell`, ADR 0109)
    states       a step function: `running` during a run; `idle` between two runs or while a delegation of its own runs; then, after
                 its last run, `done`, `failed` (that run failed or was lost) or `archived` (all its sessions are)"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from debussy.card.views import (
    CardConnector,
    CardInstruments,
    CardRelations,
    CardSkill,
    CardTool,
    CardToolCall,
    CardToolCount,
    RelationArtifact,
    RelationExchange,
    RelationMessage,
    RelationMission,
    RelationParty,
    RelationRun,
    RelationState,
)
from debussy.kernel.caller import is_director

DIRECTOR_KEY = "director"
DIRECTOR_NAME = "Directeur"
FAILED = ("failed", "lost")


@dataclass(frozen=True)
class Run:
    """A run of a session: its id (what a message names as the one that read it), its number in the session, its status, its times."""

    id: str
    session: str
    n: int
    status: str
    started_at: str
    ended_at: str | None = None
    cost_usd: float | None = None  # none when the run does not say


@dataclass(frozen=True)
class Said:
    """A message a session received: its place (`id`), when, who sent it (a session's id, `director`, `engine:sweep`) and its name, what
    it says (`preamble` apart from `text`), and the run of the receiving session that read it (`run`: empty while it waits)."""

    id: int
    at: str
    sender: str
    sender_name: str
    to: str
    text: str
    preamble: str = ""
    run: str = ""


@dataclass(frozen=True)
class Sent:
    """A message a session sent: its place (`id`), when, the session it went to (`to`) and its name, and what it says."""

    id: int
    at: str
    to: str
    to_name: str
    text: str
    preamble: str = ""
    session: str = ""  # the session that sent it


@dataclass(frozen=True)
class Member:
    """A mission of the card, an assignment: its key and name, who owns it (`owner`, `owner_name`), its depth, who it is (`agent`, `persona`), its
    sessions (ids), what they cost together, their runs and the messages they received; `title` is its newest session's, `born_at`
    when it was given."""

    key: str
    name: str
    owner: str
    owner_name: str
    depth: int
    agent: str = ""
    persona: str = ""
    has_face: bool = False
    archived: bool = False
    sessions: Sequence[str] = ()
    cost_usd: float = 0.0
    runs: Sequence[Run] = ()
    received: Sequence[Said] = ()
    sent: Sequence[Sent] = ()
    title: str = ""
    born_at: str = ""
    post: str = ""  # a steward's: `stage:<state>` or `watch`
    post_name: str = ""
    whole_received: Sequence[Said] | None = None  # a steward's, beyond the card's window: what decides whether its run is shared
    whole_sent: Sequence[Sent] | None = None


@dataclass(frozen=True)
class Line:
    """A line of the card's journal written by a session: its place, when, the session that signed it, its kind (`label`: the board's
    word for it) and its text."""

    id: int
    at: str
    session: str
    kind: str
    text: str
    label: str = ""
    artifact: str = ""  # the type, on a line that deposits one
    version: int = 0  # the version of that type it joins or opens (`artifact.versions`, the rule)


@dataclass(frozen=True)
class _Said:
    id: str
    at: str
    kind: str
    sender: str
    to: str
    preamble: str
    text: str
    label: str
    run: str  # the run of `to` that read it, as `Run.id`
    order: tuple[int, int]
    artifact: str = ""
    version: int = 0


def relations(
    card: int,
    start: str,
    end: str,
    live: bool,
    members: Sequence[Member],
    lines: Iterable[Line] = (),
    ignored: Collection[str] = (),
    stewards: Sequence[Member] = (),
    kin: Collection[str] = (),
) -> CardRelations:
    """The card's relations. `members`: its missions (assignments), the card's own first (the oldest is its handler), then the delegations;
    `lines`: its journal, those written by a session; `ignored`: the sessions that are no party's (given by hand, and their sub-sessions);
    `stewards`: the stewards of the card's board that exchanged with it, one `Member` per assignment (owner `board:<id>`), what they
    received and sent read within the card's window. What a steward exchanged with anything but a session of the card only says whether
    its run is shared (`steward_runs`): it makes no party and no message. `kin`: the sessions of the missions of the card's parent card
    and of its sub-cards, to which a message is no signal (ADR 0109)."""
    assignments = members
    members, missions, also = _group(assignments)
    inside = {s for m in members for s in m.sessions} | set(ignored)
    board, board_runs = _stewards(stewards, inside)
    of = {s: m for m in members for s in m.sessions}
    steward = {m.key for m in board}
    mine = set(of)  # the sessions of the card's parties: all a steward brings to it is what it exchanged with these
    of |= {s: m for m in board for s in m.sessions}
    owner = {m.key: m.owner for m in members}
    names = {DIRECTOR_KEY: DIRECTOR_NAME, **{m.key: m.name for m in (*members, *board)}}
    other: dict[str, tuple[str, str]] = {}  # the parties that are none of the above, by key: their name

    def party(sender: str, name: str) -> str | None:
        """The key of the party that sent a message, none when it belongs to no party."""
        if is_director(sender):
            return DIRECTOR_KEY
        if sender in of:
            return of[sender].key
        if sender in ignored:
            return None
        other.setdefault(sender, (sender, name))
        return sender

    said: list[_Said] = []
    for m in members:
        for x in m.received:
            if (a := party(x.sender, x.sender_name)) is not None and a != m.key:
                said.append(_Said(f"m{x.id}", x.at, "message", a, m.key, x.preamble, x.text, "", x.run, (0, x.id)))
    for m in board:
        for x in m.received:
            if x.sender in mine:
                said.append(_Said(f"m{x.id}", x.at, "message", of[x.sender].key, m.key, x.preamble, x.text, "", x.run, (0, x.id)))
    for m in members:
        for y in m.sent:
            if y.to in of or y.to in ignored:  # to a party, it is among what its party received
                continue
            other.setdefault(y.to, (y.to, y.to_name))
            said.append(_Said(f"m{y.id}", y.at, "message", m.key, y.to, y.preamble, y.text, "", "", (0, y.id)))
    for ln in lines:
        session = ln.session
        if session in of:
            how = "deposit" if ln.artifact else "journal"
            said.append(
                _Said(
                    f"j{ln.id}",
                    ln.at,
                    how,
                    of[session].key,
                    DIRECTOR_KEY,
                    "",
                    ln.text,
                    ln.label or ln.kind,
                    "",
                    (1, ln.id),
                    ln.artifact,
                    ln.version,
                )
            )
    said.sort(key=lambda s: (s.at, s.order))
    names |= {k: v[1] for k, v in other.items()}

    first: dict[str, str] = {}
    for s in said:
        first.setdefault(s.sender, s.at)
        first.setdefault(s.to, s.at)

    runs = {r.id: (m, r) for m in (*members, *board) for r in m.runs}
    by = {}  # a run's trigger: the first message it read
    for s in said:
        if s.run and s.run not in by:
            by[s.run] = s.sender
    for m in members:
        for x in m.received:  # a message between two sessions of one assignment sets a run off too, in its own name
            if x.run and x.run not in by and (a := party(x.sender, x.sender_name)) is not None:
                by[x.run] = a

    def lateral(s: _Said) -> bool:
        """A message a mission of the card sent to anyone but its parent party and its own delegates (the Director too): a signal."""
        return (
            s.kind == "message"
            and s.sender in owner
            and s.to != owner[s.sender]
            and owner.get(s.to) != s.sender
            and s.to not in kin  # the parent card and the sub-cards of a split write to each other (ADR 0109)
            and s.to not in steward  # a steward of the board is a party of the card, not the outside
        )

    messages = [
        RelationMessage(
            id=s.id,
            at=s.at,
            kind=s.kind,  # type: ignore[arg-type]
            artifact=s.artifact,
            version=s.version,
            sender=s.sender,
            sender_name=names[s.sender],
            to=s.to,
            to_name=names[s.to],
            preamble=s.preamble,
            text=s.text,
            label=s.label,
            delivered_at=runs[s.run][1].started_at if s.run in runs else None,
            run=runs[s.run][1].n if s.run in runs else None,
            lateral=lateral(s),
        )
        for s in said
    ]

    delegations = sorted((m for m in members if m.depth > 0), key=lambda m: (m.key not in first, first.get(m.key, ""), m.key))
    entry = {m.key: i for i, m in enumerate((m for m in delegations if m.key in first), 1)}
    cards = [m for m in members if m.depth == 0]
    members_in_order = [*cards, *delegations]
    kind: dict[str, str] = {
        DIRECTOR_KEY: "director",
        **{m.key: "assignment" for m in members},
        **dict.fromkeys(steward, "steward"),
        **dict.fromkeys(other, "other"),
    }

    parties = [
        RelationParty(key=DIRECTOR_KEY, name=DIRECTOR_NAME, kind="director", first_at=first.get(DIRECTOR_KEY, "")),
        *(
            _party(
                m,
                entry.get(m.key, 0),
                first.get(m.key, ""),
                by,
                names,
                _states(m, [c for c in members if c.owner == m.key]),
                _artifacts(s for s in said if s.kind == "deposit" and s.sender == m.key),
                [_mission(a, _states(a, [c for c in assignments if c.owner == a.key])) for a in missions[m.key]],
                also[m.key],
            )
            for m in members_in_order
        ),
        *(
            _steward_party(m, first.get(m.key, ""), by, names, board_runs[m.key], _states(m, []))
            for m in sorted(board, key=lambda m: (m.key not in first, first.get(m.key, ""), m.key))
        ),
        *(
            RelationParty(key=k, name=n, kind="other", first_at=first.get(k, ""))
            for k, n in sorted(other.values(), key=lambda v: (first.get(v[0], ""), v[0]))
        ),
    ]
    position = {p.key: i for i, p in enumerate(parties)}

    def above(x: str, y: str) -> tuple[str, str]:
        """The pair `x`, `y` as an exchange puts it: the one above first."""
        if is_director(x) or is_director(y):
            return (DIRECTOR_KEY, y if is_director(x) else x)
        if owner.get(y) == x:
            return (x, y)
        if owner.get(x) == y:
            return (y, x)
        if (kind[x] == "other") != (kind[y] == "other"):
            return (x, y) if kind[x] == "other" else (y, x)
        if (kind[x] == "steward") != (kind[y] == "steward"):
            return (y, x) if kind[x] == "steward" else (x, y)  # a steward is below the party of the card it spoke to
        return (x, y) if (first.get(x, ""), position[x]) <= (first.get(y, ""), position[y]) else (y, x)

    found: dict[tuple[str, str], list[_Said]] = {}
    for s in said:
        found.setdefault(above(s.sender, s.to), []).append(s)
    exchanges = [
        RelationExchange(
            a=a,
            a_name=names[a],
            b=b,
            b_name=names[b],
            messages=[s.id for s in talk],
            down=sum(1 for s in talk if s.sender == a),
            up=sum(1 for s in talk if s.sender == b),
            first_at=talk[0].at,
            last_at=talk[-1].at,
            lateral=sum(1 for s in talk if lateral(s)),
        )
        for (a, b), talk in found.items()
    ]
    root = cards[0] if cards else None
    return CardRelations(
        card=card,
        start=start,
        end=end,
        live=live,
        root=root.key if root else "",
        root_name=root.name if root else "",
        parties=parties,
        messages=messages,
        exchanges=exchanges,
    )


def steward_runs(steward: Member, card: Collection[str]) -> dict[str, bool]:
    """The runs of a steward of the board that are the card's, by run id, each with whether it is shared. THE rule, written once.
    `card`: the sessions of the card (its missions' and the given by hand). A run is the card's when it read a message a session of the
    card sent, or when the steward wrote to one of them while it ran (its session's run, `started_at <= at < ended_at`, an open run having no
    end). It is shared when it also read or wrote to a session outside the card: the Director and the engine (`engine:*`) never share."""
    card_runs: dict[str, bool] = {}
    for r in steward.runs:
        mine = [(x.sender, True) for x in (steward.received if steward.whole_received is None else steward.whole_received) if x.run == r.id]
        mine += [
            (y.to, False)
            for y in (steward.sent if steward.whole_sent is None else steward.whole_sent)
            if y.session == r.session and r.started_at <= y.at and (r.ended_at is None or y.at < r.ended_at)
        ]
        if any(who in card for who, _ in mine):
            card_runs[r.id] = any(who not in card and not is_director(who) and not who.startswith("engine:") for who, _ in mine)
    return card_runs


def _stewards(given: Sequence[Member], card: Collection[str]) -> tuple[list[Member], dict[str, int]]:
    """The stewards as parties: those of one post and one agent make one, under the key and the name of the oldest, its runs its card
    runs (`steward_runs`), its cost those of its card runs that are not shared (an unpriced run is not), and, by key, how many card runs
    are counted apart (shared or unpriced). Sharing is decided on all of a steward's messages (`whole_received`, `whole_sent`), the window only cuts
    those shown."""
    groups: dict[tuple[str, str], list[Member]] = {}
    for m in sorted(given, key=lambda m: (m.born_at, m.key)):
        groups.setdefault((m.post, m.agent), []).append(m)
    out, apart = [], {}
    for group in groups.values():
        one = _merge(group, {})
        shared = steward_runs(one, card)
        runs = [r for r in one.runs if r.id in shared]
        alone = [r for r in runs if not shared[r.id] and r.cost_usd is not None]
        out.append(replace(one, runs=runs, cost_usd=round(sum(r.cost_usd or 0.0 for r in alone), 6)))
        apart[one.key] = len(runs) - len(alone)
    return out, apart


def _steward_party(
    m: Member, first_at: str, by: Mapping[str, str], names: Mapping[str, str], apart: int, states: list[RelationState]
) -> RelationParty:
    """A steward as a party: a delegation's detail (`_party`), its post and the card runs counted apart."""
    done = {r.session for r in m.runs}
    one = replace(m, sessions=[s for s in m.sessions if s in done])  # the sessions that worked on the card
    return _party(one, 0, first_at, by, names, states, [], [], [], "steward").model_copy(
        update={"post": m.post, "post_name": m.post_name, "board_runs": apart}
    )


def _artifacts(deposits: Iterable[_Said]) -> list[RelationArtifact]:
    """A party's deposits by type, in the order of the first of each, each with the version of its last."""
    found: dict[str, list[_Said]] = {}
    for s in deposits:
        found.setdefault(s.artifact, []).append(s)
    return [RelationArtifact(type=t, label=d[-1].label, version=d[-1].version, deposits=[s.id for s in d]) for t, d in found.items()]


def _party(
    m: Member,
    entered: int,
    first_at: str,
    by: Mapping[str, str],
    names: Mapping[str, str],
    states: list[RelationState],
    artifacts: list[RelationArtifact],
    missions: list[RelationMission],
    also: list[str],
    kind: Literal["assignment", "steward"] = "assignment",
) -> RelationParty:
    runs = sorted((r for r in m.runs), key=lambda r: (r.started_at, r.session, r.n))
    return RelationParty(
        key=m.key,
        name=m.name,
        kind=kind,
        agent=m.agent,
        role=m.agent,
        persona=m.persona,
        has_face=m.has_face,
        owner=m.owner,
        owner_name=m.owner_name,
        depth=m.depth,
        entered=entered,
        first_at=first_at,
        sessions=len(m.sessions),
        cost_usd=m.cost_usd,
        runs=[
            RelationRun(
                session=r.session,
                n=r.n,
                status=r.status,
                started_at=r.started_at,
                ended_at=r.ended_at,
                by=by.get(r.id, ""),
                by_name=names.get(by.get(r.id, ""), ""),
            )
            for r in runs
        ],
        states=states,
        artifacts=artifacts,
        missions=missions,
        also=also,
    )


def _mission(m: Member, states: list[RelationState]) -> RelationMission:
    return RelationMission(key=m.key, name=m.name, title=m.title, sessions=list(m.sessions), first_at=m.born_at, states=states)


def party_of(assignments: Sequence[Member]) -> dict[str, str]:
    """The key of the party of each assignment, by its key: the oldest's of those of one agent under one parent party, top down (the
    order given is the age within a depth). An assignment with no agent is a party of its own."""
    party: dict[str, str] = {}
    found: dict[tuple[str, str, str], str] = {}  # (kind, agent, parent party) -> the key of its party
    for m in sorted(assignments, key=lambda m: m.depth):
        parent = party.get(m.owner, m.owner)
        group = ("agent", m.agent, parent) if m.agent else None
        party[m.key] = found.setdefault(group, m.key) if group else m.key
    return party


def _group(assignments: Sequence[Member]) -> tuple[list[Member], dict[str, list[Member]], dict[str, list[str]]]:
    """The assignments as parties: those of one agent under one parent party make one, top down (a delegate's parent is the party of its
    owner), under the key and the name of the oldest. Returns the parties (an assignment standing for each, in the order given), the
    missions of each by its key, and, by key, the other parties of the same agent."""
    party = party_of(assignments)
    missions: dict[str, list[Member]] = {}
    for m in assignments:
        missions.setdefault(party[m.key], []).append(m)
    parties = [_merge(missions[m.key], party) for m in assignments if party[m.key] == m.key]
    name = {p.key: p.name for p in parties}
    parties = [replace(p, owner_name=name.get(p.owner, p.owner_name)) for p in parties]
    same: dict[str, list[str]] = {}
    for p in parties:
        if p.agent:
            same.setdefault(p.agent, []).append(p.key)
    return parties, missions, {p.key: [k for k in same.get(p.agent, []) if k != p.key] for p in parties}


def _merge(missions: Sequence[Member], party: Mapping[str, str]) -> Member:
    """One assignment standing for a party: the oldest's key and name, all its sessions, cost, runs and messages."""
    first = missions[0]
    return replace(
        first,
        owner=party.get(first.owner, first.owner),
        persona=next((m.persona for m in missions if m.persona), ""),
        has_face=any(m.has_face for m in missions),
        archived=all(m.archived for m in missions),
        sessions=[s for m in missions for s in m.sessions],
        cost_usd=round(sum(m.cost_usd for m in missions), 6),
        runs=[r for m in missions for r in m.runs],
        received=[x for m in missions for x in m.received],
        sent=[x for m in missions for x in m.sent],
        whole_received=None
        if all(m.whole_received is None for m in missions)
        else [x for m in missions for x in m.whole_received or m.received],
        whole_sent=None if all(m.whole_sent is None for m in missions) else [x for m in missions for x in m.whole_sent or m.sent],
    )


def _going(runs: Iterable[Run], at: str) -> bool:
    return any(r.started_at <= at and (r.ended_at is None or at < r.ended_at) for r in runs)


def _states(m: Member, below: Sequence[Member]) -> list[RelationState]:
    """A party's states, a step function from its first run: `running` while one of its runs goes, `idle` between two runs or while a
    delegation it owns runs, and after its last run, how it ended."""
    if not m.runs:
        return []
    last = max(m.runs, key=lambda r: (r.started_at, r.session, r.n))
    ended = "archived" if m.archived else "failed" if last.status in FAILED else "done"
    theirs = [r for c in below for r in c.runs]
    began = min(r.started_at for r in m.runs)
    points = sorted({t for r in (*m.runs, *theirs) for t in (r.started_at, r.ended_at) if t and t >= began})
    out: list[RelationState] = []
    for at in points:
        if _going(m.runs, at):
            state = "running"
        elif _going(theirs, at) or any(r.started_at > at for r in m.runs):
            state = "idle"
        else:
            state = ended
        if not out or out[-1].state != state:
            out.append(RelationState(at=at, state=state))  # type: ignore[arg-type]
    return out


# ---- instruments: what a party used, added up over its sessions

_CD = re.compile(r"""cd\s+(?:"[^"]*"|'[^']*'|[^\s;&|]+)\s*(?:&&|;)""")
_ASSIGN = re.compile(r"""[A-Za-z_]\w*=(?:"[^"]*"|'[^']*'|[^\s;&|]*)""")
_WORD = re.compile(r"[^\s;&|()]+")


def command(line: str) -> str:
    """The program a `Bash` line runs: its first simple command only, past the `cd <dir>` that lead it (followed by `&&` or `;`), the
    `NAME=value` assignments, and any `(` or `{`; the program's name, not its path. `debussy` keeps its verb (`debussy run`)."""
    rest = line.strip()
    while True:
        rest = rest.lstrip("({;& \t\n")
        found = _CD.match(rest) or _ASSIGN.match(rest)
        if not found:
            break
        rest = rest[found.end() :]
    word = _WORD.match(rest)
    if not word:
        return ""
    name = word.group().rsplit("/", 1)[-1] if not word.group().endswith("/") else ""
    if name == "debussy":
        verb = _WORD.match(rest[word.end() :].lstrip())
        if verb and verb.group().isalpha():
            return f"debussy {verb.group()}"
    return name


@dataclass(frozen=True)
class Call:
    """A tool call of a session: dated by the start of its run (`at`), its run's number, the line it shows, and whether it went well."""

    at: str
    session: str
    run: int
    name: str
    arg: str = ""
    ok: bool = True
    server: str = ""  # the MCP server of the tool, empty for a tool of none (the Session brick reads the name, never this one)
    server_tool: str = ""
    timed: bool = True  # `at` is the call's own stamp, not the start of its run


FAILING = ("failed", "needs-auth")  # the statuses of an MCP server that does not serve


@dataclass(frozen=True)
class Used:
    """What one session of the party did, read from its trace: its calls in order, its skills (name, uses, the start of each run that
    activated it) and the MCP servers its latest `init` listed (name, status), `servers_read` saying an `init` was read at all.
    `readable` is false when its trace did not read: the rest is empty."""

    session: str
    readable: bool = True
    calls: Sequence[Call] = ()
    skills: Sequence[tuple[str, int, Sequence[str]]] = ()
    servers: Sequence[tuple[str, str]] = ()
    servers_read: bool = True
    at: str = ""  # when its latest run began: of two sessions naming a server, the later gives its status


def instruments(
    card: int, party: str, party_name: str, used: Iterable[Used], board_runs: int = 0, servers_of_board: bool = False
) -> CardInstruments:
    """What a party used on the card, its sessions added up: tools by name (`Bash` also by command), skills and connectors, most used
    first (ties by name). `board_runs` and `servers_of_board` are a steward's: its shared runs, not counted, and its servers said of the
    board (the status comes from the last `init` read among the runs kept)."""
    used = list(used)
    calls: dict[str, list[CardToolCall]] = {}
    served_calls: dict[str, dict[str, list[CardToolCall]]] = {}  # server -> its tool -> calls
    every = sorted((c for u in used for c in u.calls), key=lambda c: c.at)  # in time, a run's calls keeping their order
    for c in every:
        made = CardToolCall(at=c.at, session=c.session, run=c.run, arg=c.arg, ok=c.ok, command=command(c.arg) if c.name == "Bash" else "")
        if c.server:
            served_calls.setdefault(c.server, {}).setdefault(c.server_tool, []).append(made)
        else:
            calls.setdefault(c.name, []).append(made)
    tools = _tools(calls)
    skills: dict[str, tuple[int, list[str]]] = {}
    for u in used:
        for name, uses, at in u.skills:
            n, starts = skills.get(name, (0, []))
            skills[name] = (n + uses, [*starts, *at])
    status: dict[str, str] = {}
    for u in sorted(used, key=lambda u: u.at):  # the latest run to name a server gives its status
        status.update(u.servers)
    connectors = [
        CardConnector(
            name=name,
            status=status.get(name, ""),
            calls=sum(len(made) for made in served_calls.get(name, {}).values()),
            failing=status.get(name, "") in FAILING,
            tools=_tools(served_calls.get(name, {})),
        )
        for name in {*status, *served_calls}
    ]
    connectors.sort(key=lambda c: (c.calls == 0, -c.calls, c.name))
    readable = all(u.readable for u in used)
    mcp: Literal["used", "unused", "none", "unreadable"]
    if any(c.calls for c in connectors):
        mcp = "used"
    elif connectors:
        mcp = "unused"
    else:
        mcp = "none" if readable and all(u.servers_read for u in used) else "unreadable"
    return CardInstruments(
        card=card,
        party=party,
        party_name=party_name,
        readable=readable,
        tools=tools,
        skills=[CardSkill(name=n, uses=k, at=at) for n, (k, at) in sorted(skills.items(), key=lambda kv: (-kv[1][0], kv[0]))],
        connectors=connectors,
        mcp=mcp,
        mcp_timed=all(c.timed for c in every if c.server),
        board_runs=board_runs,
        servers_of_board=servers_of_board,
    )


def _tools(calls: dict[str, list[CardToolCall]]) -> list[CardTool]:
    """The tools of some calls by name, the most used first (ties by name), `Bash` also by command."""
    return [
        CardTool(
            name=name,
            uses=len(made),
            commands=[CardToolCount(name=n, uses=k) for n, k in _most(Counter(c.command for c in made if c.command))],
            calls=made,
        )
        for name, made in sorted(calls.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]


def _most(counts: Counter[str]) -> list[tuple[str, int]]:
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
