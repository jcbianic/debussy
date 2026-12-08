"""model: what an intake is and what may be done to it. Pure.

An intake is an idea (or, later, an issue) taken into the plan before any card is born. Its sorting is one of five kept states: *raw*,
*unclear*, *ready* (needs a board, a type and a brief), *dropped* (needs a reason) and *merged* (into another intake, never itself, a
dropped one or a merged one). Everything else about it is computed, never kept.

A `PlanChange` is one decision of the plan, a variant per way of deciding (`triaged`, `dropped`, `merged`, `placed`, `attached`, `blocked`, `filed`, `delivered`, `addressed`). None of them names a
card, so that undoing a decision never undoes an arming: the type says it. Applying one gives the intake it makes, or a refusal; the
`PlanChange` that undoes it is `restoring(before)`."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import ConfigDict

from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.views import View

TRIAGES = ("raw", "unclear", "ready", "dropped", "merged")


@dataclass(frozen=True)
class Intake:
    id: int
    source: str  # `idea`, or `issue:<owner/name>#<n>`
    title: str
    brief: str
    created_at: str
    created_by: str  # a party's key
    board: str = ""
    grp: str = ""
    type: str = ""
    triage: str = "raw"
    reason: str = ""
    done_by: int | None = None  # the card that did the work of a dropped intake
    merged_into: int | None = None
    card: int | None = None  # the card it was armed into: only arming writes it
    horizon: str = ""  # its own, kept only while it has no feature: a feature gives its own (`feature`)
    seq: int = 0
    feature: int | None = None
    addressee: str = ""  # the login of the Director its card is born in the name of; empty: whoever arms it (card 424)


@dataclass(frozen=True)
class Feature:
    """Intakes gathered under a destination: what is true once they are finished. It keeps its own horizon, and its intakes take it."""

    id: int
    title: str
    destination: str
    horizon: str = ""  # its own, kept only while it is in no release: a release gives its own
    seq: int = 0
    release: int | None = None


@dataclass(frozen=True)
class Release:
    """Features gathered for a delivery: ordered, with an indicative date, in a horizon. *Ready* is computed from its intakes; *delivered*
    is the Director's act, and from then the composition is frozen."""

    id: int
    name: str
    date: str = ""
    horizon: str = ""
    seq: int = 0
    delivered_at: str = ""
    delivered_by: str = ""


def release_key(n: int) -> str:
    return f"release:{n}"


def release_number(text: str) -> int:
    """The number a release's key says, or NOT_FOUND."""
    kind, _, n = text.partition(":")
    if kind != "release" or not n.isdigit():
        raise not_found("NOT_FOUND", f"pas de release {text!r}")
    return int(n)


def feature_key(n: int) -> str:
    return f"feature:{n}"


def feature_number(text: str) -> int:
    """The number a feature's key says, or NOT_FOUND."""
    kind, _, n = text.partition(":")
    if kind != "feature" or not n.isdigit():
        raise not_found("NOT_FOUND", f"pas de feature {text!r}")
    return int(n)


def intake_key(n: int) -> str:
    return f"intake:{n}"


def number(text: str) -> int:
    """The number an intake's key says, or NOT_FOUND."""
    kind, _, n = text.partition(":")
    if kind != "intake" or not n.isdigit():
        raise not_found("NOT_FOUND", f"pas d'entrée {text!r}")
    return int(n)


def name_of(party: str) -> str:
    """A party's key as a person reads it: a named Director by their login, any other by its key."""
    return party.removeprefix("director:")


class PlanChange(View):
    """One decision about an intake. Built by its constructors, one per variant; what a variant leaves out is kept as it is."""

    model_config = ConfigDict(frozen=True)

    kind: Literal["triaged", "dropped", "merged", "placed", "attached", "blocked", "filed", "delivered", "addressed"]
    triage: str = ""
    board: str | None = None
    type: str | None = None
    brief: str | None = None
    reason: str = ""
    done_by: int | None = None
    into: str = ""  # the key of the intake it is merged into
    horizon: str = ""
    after: str = ""  # the key of the intake (or feature) it follows in its horizon, `` the first place
    feature: str = ""  # the key of the feature it is attached to, `` none
    release: str = ""  # the key of the release a feature is filed in, `` none
    addressee: str = ""  # the login of the Director an intake is addressed to, `` nobody
    by: tuple[str, ...] = ()  # the keys of the intakes that block it: all of them, a decision replaces the set

    @classmethod
    def triaged(cls, triage: str, *, board: str | None = None, type: str | None = None, brief: str | None = None) -> PlanChange:
        return cls(kind="triaged", triage=triage, board=board, type=type, brief=brief)

    @classmethod
    def dropped(cls, reason: str, *, done_by: int | None = None) -> PlanChange:
        return cls(kind="dropped", reason=reason, done_by=done_by)

    @classmethod
    def merged(cls, into: str) -> PlanChange:
        return cls(kind="merged", into=into)

    @classmethod
    def placed(cls, horizon: str, *, after: str = "") -> PlanChange:
        return cls(kind="placed", horizon=horizon, after=after)

    @classmethod
    def attached(cls, feature: str, *, horizon: str = "", after: str = "") -> PlanChange:
        """Attached to `feature`, whose horizon it takes (its own is dropped); `feature` empty, detached, and it is put in `horizon` after `after`."""
        return cls(kind="attached", feature=feature, horizon=horizon, after=after)

    @classmethod
    def filed(cls, release: str, *, horizon: str = "", after: str = "") -> PlanChange:
        """A feature filed in `release`, whose horizon it takes (its own goes); `release` empty, taken out, and put in `horizon` after `after`."""
        return cls(kind="filed", release=release, horizon=horizon, after=after)

    @classmethod
    def addressed(cls, login: str) -> PlanChange:
        """Addressed to the Director `login`, in whose name its card will be born; empty, to nobody: whoever arms it."""
        return cls(kind="addressed", addressee=login)

    @classmethod
    def delivered(cls) -> PlanChange:
        """A release delivered: the Director's act alone, and it freezes the release's composition."""
        return cls(kind="delivered")

    @classmethod
    def blocked_by(cls, *keys: str) -> PlanChange:
        """Blocked by exactly these intakes (none: blocked by nothing): the set is replaced, so the change that undoes it is the same kind."""
        return cls(kind="blocked", by=tuple(keys))


def restoring(i: Intake) -> PlanChange:
    """The change that gives back `i` as it is: what `set` hands back to undo a triage decision."""
    if i.triage == "dropped":
        return PlanChange.dropped(i.reason, done_by=i.done_by)
    if i.triage == "merged" and i.merged_into is not None:
        return PlanChange.merged(intake_key(i.merged_into))
    return PlanChange.triaged(i.triage, board=i.board, type=i.type, brief=i.brief)


def position(n: int, horizon: str, order: list[int], key: Callable[[int], str] = intake_key) -> PlanChange:
    """The placement that gives `n` back its place among `order` (its horizon's intakes or features, in order)."""
    at = order.index(n)
    return PlanChange.placed(horizon, after=key(order[at - 1]) if at else "")


def applied(i: Intake, change: PlanChange, peers: dict[int, Intake]) -> Intake:
    """The intake `change` makes of `i`, or a refusal. `peers` holds the other intakes by number (a merge reads its target)."""
    if change.kind == "triaged":
        return _triaged(i, change)
    if change.kind == "dropped":
        if not (reason := change.reason.strip()):
            raise invalid("REASON", "écarter une entrée demande un motif")
        return replace(i, triage="dropped", reason=reason, done_by=change.done_by, merged_into=None)
    if change.kind == "merged":
        return _merged(i, number(change.into), peers)
    if change.kind == "addressed":
        return replace(i, addressee=change.addressee.strip())
    return i  # `placed`, `attached`, `blocked`, `filed` and `delivered` move the order, the container and the graph, which are the service's: it holds every intake of the horizon


def _triaged(i: Intake, change: PlanChange) -> Intake:
    if change.triage not in ("raw", "unclear", "ready"):
        raise invalid("TRIAGE", f"un tri se range à brut, à préciser ou prêt, pas à {change.triage!r}")
    board, kind, brief = _kept(change.board, i.board), _kept(change.type, i.type), _kept(change.brief, i.brief)
    if change.triage == "ready" and not (board and kind and brief):
        raise invalid("NOT_READY", "une entrée prête a un board, un type et un brief")
    return replace(i, triage=change.triage, board=board, type=kind, brief=brief, reason="", done_by=None, merged_into=None)


def _kept(new: str | None, old: str) -> str:
    return old if new is None else new.strip()


def _merged(i: Intake, into: int, peers: dict[int, Intake]) -> Intake:
    if into == i.id:
        raise invalid("MERGE_SELF", "une entrée ne se fusionne pas dans elle-même")
    if (target := peers.get(into)) is None:
        raise not_found("NOT_FOUND", f"pas d'entrée {intake_key(into)!r}")
    if target.triage == "dropped":
        raise refused("MERGE_INTO_DROPPED", "on ne fusionne pas dans une entrée écartée")
    if target.triage == "merged":
        raise refused("MERGE_INTO_MERGED", "on ne fusionne pas dans une entrée déjà fusionnée")
    return replace(i, triage="merged", merged_into=into, reason="", done_by=None)


def inserted(order: list[int], n: int, after: int | None) -> list[int]:
    """`order` with `n` placed after `after` (None: first), wherever it was."""
    rest = [x for x in order if x != n]
    at = 0 if after is None else rest.index(after) + 1
    return [*rest[:at], n, *rest[at:]]
