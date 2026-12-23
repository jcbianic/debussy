"""digest: what a scope did over some UTC days, counted, pure. Given the lines of a window as a person reads them, the last line of each
owner before it, and the waits the readers say, it says per day how many lines (by hour, weight, role), which owners moved, were judged,
ended, and how long they were waited on; per owner cited by a day or a wait its names and its waits; and the waits open now. No I/O: the clock is given."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence

from debussy.journal.views import Digest, DigestDay, DigestOwner, Ended, Line, Wait, Waiting
from debussy.kernel import clock


def compute(lines: Sequence[Line], before: Mapping[str, Line], waits: Iterable[Wait], days: Sequence[str], now: str) -> Digest:
    """The digest of `lines` (the window's, in the order of their places) over `days` (most recent first), given `before` (each owner's
    last line before the window) and the `waits` its readers say, as they say them. A line with no state moves nothing: an owner moved
    when a line of the day has a state other than the last it had (none: the first it enters); it ended at the first line of the day
    in an end state it was not in."""
    waits = list(waits)
    held: dict[str, tuple[str, str]] = {o: (x.state, x.state_end) for o, x in before.items() if x.state}
    perday = {d: _Day() for d in days}
    named: dict[str, Line] = {}
    for x in lines:
        named.setdefault(x.owner, x)
        d = perday.get(x.at[:10])
        if d is None:
            continue
        d.count(x)
        if x.state and x.state != held.get(x.owner, ("", ""))[0]:
            d.moved.setdefault(x.owner)
        if x.state and x.state_end and not held.get(x.owner, ("", ""))[1]:
            d.ended.setdefault(x.owner, (x.owner_name, x.state_end))
        if x.state:
            held[x.owner] = (x.state, x.state_end)
    for w in waits:
        d = perday.get(w.start[:10])
        if d is not None:
            d.waited.append(_seconds(w, now))
    seen = {w.owner: before[w.owner] for w in waits if w.owner not in named and w.owner in before}
    waited_on: dict[str, list[Wait]] = {}
    for w in waits:
        waited_on.setdefault(w.owner, []).append(w)
    cited = {o for d in perday.values() for o in (*d.moved, *d.green, *d.not_green, *d.ended)} | waited_on.keys()
    owners = [
        DigestOwner(owner=o, owner_name=x.owner_name, parent=x.parent, parent_name=x.parent_name, waits=waited_on.get(o, []))
        for o, x in {**named, **seen}.items()
        if o in cited
    ]
    opened = [
        Waiting(
            owner=w.owner, owner_name=(n.owner_name if (n := named.get(w.owner) or seen.get(w.owner)) else ""), since=w.start, what=w.what
        )
        for w in waits
        if w.open
    ]
    return Digest(days=[perday[d].view(d) for d in days], owners=owners, waiting_now=opened)


class _Day:
    def __init__(self) -> None:
        self.hours = [0] * 24
        self.facts = self.traces = 0
        self.roles: dict[str, int] = {}
        self.moved: dict[str, None] = {}
        self.green: dict[str, None] = {}
        self.not_green: dict[str, None] = {}
        self.ended: dict[str, tuple[str, str]] = {}
        self.waited: list[int] = []

    def count(self, x: Line) -> None:
        self.hours[int(x.at[11:13])] += 1
        if x.weight == "fact":
            self.facts += 1
        else:
            self.traces += 1
        self.roles[x.role] = self.roles.get(x.role, 0) + 1
        if x.tone == "green":
            self.green.setdefault(x.owner)
        elif x.tone == "not_green":
            self.not_green.setdefault(x.owner)

    def view(self, day: str) -> DigestDay:
        return DigestDay(
            day=day,
            hours=self.hours,
            facts=self.facts,
            traces=self.traces,
            roles=self.roles,
            moved=list(self.moved),
            green=list(self.green),
            not_green=list(self.not_green),
            ended=[Ended(owner=o, owner_name=n, end=e) for o, (n, e) in self.ended.items()],  # type: ignore[arg-type]
            waits=len(self.waited),
            longest=max(self.waited, default=0),
        )


def _seconds(w: Wait, now: str) -> int:
    return max(0, int(clock.seconds(w.start, now if w.open else w.end)))
