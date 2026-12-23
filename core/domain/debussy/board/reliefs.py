"""reliefs: the pure rules of what a board's stewards show (card 410, T4; ADR 0065 amended): a steward's status and whether it waits for the
Director, the agents at work, how a task steward's notice stands, how a stage steward's cards stand under each of its reliefs, and what a relief
is told of what its former one kept. Moved from Card, which names no steward any more; the view that reads them is `stewards.py`'s."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, Protocol

from debussy.board.model import post_of
from debussy.journal import Entry
from debussy.kernel.caller import is_director


@dataclass(frozen=True)
class Cause:
    """Why a steward is relieved (ADR 0042, D5): `cards` that entered `state` since its birth, or the Director's `reason`; with neither,
    its context is full."""

    cards: int = 0
    state: str = ""
    reason: str = ""


class Played(Protocol):
    """A session as `steward_status` reads it."""

    @property
    def status(self) -> str: ...

    @property
    def tree_active(self) -> int: ...


class Seat(Protocol):
    """An assignment of a steward (`Assignments.owned`), as `steward_status` and `at_work` read it."""

    @property
    def role(self) -> str: ...

    @property
    def current(self) -> Played | None: ...


def _working(a: Seat) -> bool:
    """Whether an assignment is at work: its current session is held, starting or running, or has a tree at work."""
    return bool(a.current and (a.current.status in ("held", "starting", "running") or a.current.tree_active))


def at_work(seats: Sequence[Seat]) -> list[str]:
    """The agents (by id, once each, in the order of `seats`) with an assignment at work, by the rule `steward_status` calls `running`."""
    return list(dict.fromkeys(a.role for a in seats if _working(a)))


LINE_MAX = 4000
HANDLED = 20


def task_outcome(said: str, current: str | None, asked: bool) -> Literal["lifted", "raised", "ongoing"]:
    """How a task steward's notice stands: `raised` when the Director was asked (a card that asks no more stands still: its stop is
    his now); else `lifted` when the stop it said (`said`, empty for a line that did not carry it) is no more the card's (`current`: the
    stamp of the stop the card is at now, None when it is at none); else `ongoing`."""
    if asked:
        return "raised"
    return "lifted" if current is None or (said and said != current) else "ongoing"


def stage_outcome(state: str, entered: str, moves: Sequence[tuple[str, str]]) -> tuple[Literal["left", "still"], str, str]:
    """Whether a card told to the steward of `state` at its entry (`entered`) left it, to which state and when: read from the card's
    moves, each (when, state entered), in order. The first move after that entry is the way out; none: still there, nothing to say. The
    entry is found by its own move when the card has it, as stamps have the second's resolution: a move of the same second that came
    before it is not a way out."""
    own = max((i for i, m in enumerate(moves) if m == (entered, state)), default=-1)
    after = list(moves[own + 1 :]) if own >= 0 else [m for m in moves if m[0] > entered or (m[0] == entered and m[1] != state)]
    return ("left", after[0][1], after[0][0]) if after else ("still", "", "")


def stage_way(states: Sequence[str], state: str, to: str) -> Literal["forward", "back", ""]:
    """The way a card leaves the state `state` for `to`, by the order of the cycle's `states`: `forward` to a later one, `back` to an
    earlier one, empty for a state the board does not declare (or none, or the same)."""
    if state not in states or to not in states or to == state:
        return ""
    return "forward" if states.index(to) > states.index(state) else "back"


@dataclass(frozen=True)
class Staged:
    """A notice of a stage steward, as `reliefs` reads it: a `staged` line, or an entry of `card_told` that has none (`assignment` empty)."""

    card: int
    at: str
    assignment: str
    entered: str
    relief: bool = False


@dataclass(frozen=True)
class Spell:
    """A card in the hands of a relief, and how it stands there (`stage_outcome`, but for a card passed to the next relief)."""

    card: int
    at: str
    outcome: Literal["left", "still"]
    to: str = ""
    way: Literal["forward", "back", ""] = ""
    came_from: int = 0
    passed_to: int = 0


@dataclass(frozen=True)
class Hands:
    """A relief of a stage steward and the cards it had in hand; `assignment` and `n` empty and 0 for the cards told before the lines."""

    assignment: str
    n: int
    born_at: str
    ended_at: str
    live: bool
    spells: tuple[Spell, ...]


def reliefs(
    agents: Sequence[Any],
    notices: Sequence[Staged],
    moves: Mapping[int, Sequence[tuple[str, str]]],
    states: Sequence[str],
    state: str,
    legacy: Sequence[Staged] = (),
) -> tuple[list[Hands], int]:
    """The reliefs of the stage steward of `state` and under each the cards it had in hand, the most recent first, the unknown one
    (the notices of no known assignment) last; and how many reliefs are older than the window the `notices` are (the last `HANDLED`
    lines, oldest first: when it is full, the reliefs that ended before its oldest one are counted, not drawn; else none is). `agents`: the post's assignments, archived
    ones too, each with `id`, `key`, `born_at`, `archived`, `thread`. `legacy`: the notices of before the lines, of no known assignment:
    the unknown relief's, and they do not move the window.

    A notice is the hands of its assignment, or, held for its relief, of the next one born; a card still in the state when a relief
    is born is in the hands of both, passed from one to the next, until the state is left (`moves`, each card's, in order)."""
    born = sorted(agents, key=lambda a: a.id)
    place = {a.key: i for i, a in enumerate(born)}
    rank = {a.key: relief_rank(born, a.key) for a in born}
    spells: dict[str, list[Spell]] = {a.key: [] for a in born}
    unknown: list[Spell] = []
    for x in sorted([*legacy, *notices], key=lambda x: (x.at, x.card)):
        out, to, left = stage_outcome(state, x.entered, moves.get(x.card, ()))
        i = place.get(x.assignment)
        if i is None:
            unknown.append(Spell(x.card, x.at, out, to, stage_way(states, state, to) if to else ""))
            continue
        i = min(i + 1, len(born) - 1) if x.relief else i
        chain = [i]
        while chain[-1] + 1 < len(born) and (not left or born[chain[-1] + 1].born_at < left):
            chain.append(chain[-1] + 1)
        for k, j in enumerate(chain):
            last = k == len(chain) - 1
            spells[born[j].key].append(
                Spell(
                    card=x.card,
                    at=x.at if k == 0 else born[j].born_at,
                    outcome=out if last else "still",
                    to=to if last else "",
                    way=stage_way(states, state, to) if last and to else "",
                    came_from=rank[born[chain[k - 1]].key] if k else 0,
                    passed_to=0 if last else rank[born[chain[k + 1]].key],
                )
            )
    since = notices[0].at if len(notices) >= HANDLED else ""  # a window not full cut nothing: every relief is drawn
    made, hidden = [], 0
    for i, a in enumerate(born):
        ended = born[i + 1].born_at if i + 1 < len(born) else ""
        if since and ended and ended <= since:
            hidden += 1
            continue
        made.append(Hands(a.key, rank[a.key], a.born_at, ended, not a.archived, tuple(spells[a.key])))
    made.reverse()
    if unknown:
        made.append(Hands("", 0, "", "", False, tuple(unknown)))
    return made, hidden


class Heard(Protocol):
    """What a session says of whom it speaks to (`SessionState`): it waits for whoever sent it the last message it was given."""

    @property
    def awaits(self) -> bool: ...

    @property
    def heard(self) -> str: ...


def awaits_director(session: Heard | None) -> bool:
    """Whether a steward's current session waits for the Director: its last run ended on something said, no message is left for it, and
    the last it was given came from him (it is not the engine's notice, which nobody answers). The fact behind the pastille of a
    stage's mark: no card asks, nothing is counted."""
    return session is not None and session.awaits and is_director(session.heard)


def steward_status(agents: Sequence[Seat]) -> Literal["unborn", "idle", "running", "failed"]:
    """Where a steward is, from its assignments, the newest first: `unborn` with none; `running` when a current session is held, starting
    or running, or has a tree at work; else `failed` when the newest one's session failed or was lost; else `idle`."""
    if not agents:
        return "unborn"
    if any(_working(a) for a in agents):
        return "running"
    last = agents[0].current
    return "failed" if last and last.status in ("failed", "lost") else "idle"


def relief_rank(agents: Sequence[Any], key: str) -> int:
    """The rank of the assignment `key` among the births of its post (same `post_of(thread)`, archived ones too): 1 for the first;
    0 when `key` is none of `agents`. `agents`: the post's board's assignments, as `Assignments.owned` gives them."""
    me = next((a for a in agents if a.key == key), None)
    if me is None:
        return 0
    return sum(1 for a in agents if post_of(a.thread) == post_of(me.thread) and a.id <= me.id)


def relief_text(board: str, name: str, kept: Sequence[tuple[int, str, str, str, int, int]], named: str = "") -> str:
    """What the relief of the steward `name` is told of what its former one kept: for each card (`kept`: its number, title, state, since
    when it stands still or entered its state, the try it is at and the tries, 0 for none), the data and where to read it, no order.
    Empty when it keeps none. `named`: the board's name, what the text says (its id when empty)."""
    if not kept:
        return f"{name} ne garde aucune carte du board {named or board}."
    lines = []
    for id, title, state, since, n, tries in kept:
        at = f"depuis {since}" if since else "à ce jour"
        try_ = f", essai {n}/{tries}" if n and tries else ""
        lines.append(f"- La carte {id} « {title} » est dans l'état `{state}` {at}{try_}. Relis-la : `debussy card show --id {id}`.")
    return f"{name} gardait ces cartes du board {named or board} :\n" + "\n".join(lines)


def signalled(e: Entry) -> tuple[str, int, str]:
    """What a `watch` line says of its notice: the task steward told, the try, the stop it said (`since`); empty, 0, empty for a line
    written before it carried them."""
    x = e.data
    return x.get("keeper", ""), int(x.get("try") or 0), x.get("since", "")


def staged(e: Entry) -> tuple[str, str, str, bool]:
    """What a `staged` line says of its notice: the assignment that received it (its key; empty when unknown), how it was told, the
    entry it announces (`state_at`) and whether it is held for the assignment's relief."""
    x = e.data
    return x.get("assignment", ""), x.get("outcome", ""), x.get("entered", ""), bool(x.get("relief"))
