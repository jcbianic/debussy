"""model: the words and the pure rules of the Lane brick. Nothing here touches a file, a process or the ledger.

A **lane** is a body of work on one board that lands as one (ADR 0024). The core keeps its **id** (which names its branch), **board** and
**type** (both fixed when it is opened), **title**, **brief**, **destination** (the trunk, the default branch of its board's repository,
or another lane of that board, one level only), **branch** (`<prefix>/<id>`, named once), **state** (a word its board declares for its
lanes) and **journal** (append-only, each line typed and signed). A lane is never destroyed: it is **archived**, and its state no longer
changes (`movable`). Opening and archiving a lane are the Director's acts (`director_only`), and so is choosing its cards (`joined`, `left`): a right that guards an honest party
against a mistake, never Debussy against a hostile one (ADR 0018)."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid, not_found, refused

ID_MAX = 40
# A lane's id: `lane:<id>` as an owner, and a branch's name once prefixed. It starts with a lowercase letter, a digit or `_`: not `.`
# (git refuses a branch component that starts with one), not `-` (a command line would take it for an option).
ID = re.compile(rf"[a-z0-9_][a-z0-9._-]{{0,{ID_MAX - 1}}}")


@dataclass(frozen=True)
class LaneEntry:
    """A lane as the ledger holds it. `destination` is the id of the lane it lands in; empty: the trunk. `branch` is named at the
    opening and kept: a board that later declares another prefix for its type does not rename it. `archived_at`: when it was
    archived (None: it is not)."""

    id: str
    board: str
    type: str
    title: str
    created_at: str
    brief: str = ""
    destination: str = ""
    branch: str = ""
    state: str = ""
    archived_at: str | None = None


@dataclass(frozen=True)
class Entry:
    """One line of a lane's journal: when, who (declared, never proven), what kind, its text. `id` is its place in the journal."""

    lane: str
    at: str
    actor: Caller
    kind: str  # `opened`, `state` (text: the state entered), `archived` (text: why); the core's others come with their verbs (ADR 0024, D2)
    text: str = ""
    id: int | None = None


# ---------------------------------------------------------------------------------------------------------------- the rules


def key(text: str) -> str:
    """A lane's id from what a caller typed. Anything else answers to no lane."""
    if not ID.fullmatch(text):
        raise not_found("UNKNOWN", f"pas de lane {text!r}")
    return text


def checked_id(text: str) -> str:
    """A new lane's id, or refused. It names a branch (`<prefix>/<id>`), so git's rules are its own: `1.8.0` is an id, `1..8`, `1.8.`
    and `1.8.0.lock` are not."""
    if not ID.fullmatch(text):
        raise invalid(
            "ID",
            f"id de lane invalide {text!r} : minuscules, chiffres, . _ - ({ID_MAX} au plus), d'abord une minuscule, un chiffre ou _ ;"
            " il nomme une branche",
        )
    if ".." in text or text.endswith((".", ".lock")):
        raise invalid(
            "ID", f"id de lane invalide {text!r} : il nomme une branche, qui ne contient pas « .. » ni ne finit par « . » ou « .lock »"
        )
    return text


def branch(prefix: str, id: str) -> str:
    """The branch of a lane in its board's repository, named once: `<prefix>/<id>` (its lane type's prefix, `lane` by default)."""
    return f"{prefix}/{id}"


def landing_refused(board: str, lane: LaneEntry) -> str:
    """Why `lane` cannot be where a lane of `board` lands (empty: it can): it must be of the same board, not archived, and itself land in
    the trunk, one level only. The one rule of a destination, for opening a lane and for offering the lanes that may be one."""
    if lane.board != board:
        return f"la lane {lane.id} est du board {lane.board}, pas du board {board} : une lane atterrit dans le tronc ou dans une lane de son board"
    if lane.archived_at is not None:
        return f"la lane {lane.id} est archivée : une lane n'atterrit pas dans une lane archivée"
    if lane.destination:
        return f"la lane {lane.id} atterrit déjà dans la lane {lane.destination} : une lane n'atterrit que dans le tronc ou dans une lane qui y atterrit (un niveau)"
    return ""


def checked_destination(board: str, to: str, lookup: Callable[[str], LaneEntry | None]) -> str:
    """Where a lane of `board` lands, from the id the caller named (`to`; `lookup` finds a lane by its id): empty for the trunk (no
    lane is looked for), else the id of a lane that can be a destination (`landing_refused`). A lane there is none of: not found."""
    if not to:
        return ""
    found = lookup(to)
    if found is None:
        raise not_found("DESTINATION", f"pas de lane {to!r} : une lane atterrit dans le tronc ou dans une lane de son board")
    if why := landing_refused(board, found):
        raise refused("DESTINATION", why)
    return found.id


def movable(lane: LaneEntry) -> None:
    """A lane's state changes while it is not archived (ADR 0024, D6): an archived one is refused."""
    if lane.archived_at is not None:
        raise refused("ARCHIVED", f"la lane {lane.id} est archivée : son état ne change plus")


def director_only(caller: Caller, act: str) -> None:
    """A lane's perimeter is the Director's (ADR 0024, D6): a session that asks for `act` is refused."""
    if caller.kind == "session":
        raise refused("DIRECTOR_ONLY", f"seul le Directeur {act}")


def checked_cards(cards: Sequence[int]) -> list[int]:
    """The cards a caller named, each once and in order; none is an invalid request."""
    if not cards:
        raise invalid("CARDS", "précisez au moins une carte")
    return list(dict.fromkeys(cards))


def joinable(lane: LaneEntry) -> None:
    """An archived lane takes no card (ADR 0024, D6); it keeps those it holds until they leave."""
    if lane.archived_at is not None:
        raise refused("ARCHIVED", f"la lane {lane.id} est archivée : aucune carte n'y entre plus")


def entering(lane: LaneEntry, card: int, board: str, archived: bool, elsewhere: str, move: bool) -> None:
    """Whether card `card`, of `board` (`archived`: it is), may join `lane`: of the lane's board, not archived, and in no other lane not
    archived (`elsewhere` is its id) unless `move`, which takes it out of there by the same act."""
    if board != lane.board:
        raise refused(
            "BOARD",
            f"la carte {card} est du board {board or 'aucun'}, pas du board {lane.board} : une lane ne tient que les cartes de son board",
        )
    if archived:
        raise refused("ARCHIVED", f"la carte {card} est archivée : elle n'entre pas dans une lane")
    if elsewhere and elsewhere != lane.id and not move:
        raise refused(
            "IN_LANE",
            f"la carte {card} est déjà dans la lane {elsewhere} : une carte n'est que dans une lane à la fois, déplacez-la pour qu'elle quitte l'autre",
        )


def joined_text(lane: LaneEntry, card: int, title: str, from_lane: str) -> str:
    """What the card's orchestrator is told when its card joins `lane` (ADR 0024, D8): only the facts the core guarantees (where the card
    is, its branch's start and its PR's target now, how to read the lane). Who merges, when and on what validation is the instance's: its
    instructions to its agents say it; `from_lane` is the lane the card leaves by the same act."""
    moved = f" Elle quitte la lane {from_lane}." if from_lane else ""
    return (
        f"Ta carte {card} « {title} » entre dans la lane {lane.id} « {lane.title} ».{moved} Sa branche de départ et la cible de sa PR sont"
        f" désormais `{lane.branch}`, et non plus la branche par défaut du dépôt. Relis la lane : `debussy lane show --id {lane.id}`."
    )


def left_text(lane: LaneEntry, card: int, title: str) -> str:
    """What the card's orchestrator is told when its card leaves `lane` (ADR 0024, D8): the facts only, as for `joined_text`."""
    return (
        f"Ta carte {card} « {title} » sort de la lane {lane.id}. Sa branche de départ et la cible de sa PR sont de nouveau la branche par"
        f" défaut du dépôt. Relis la lane : `debussy lane show --id {lane.id}`."
    )
