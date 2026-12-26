"""reading: `Reading`, an assignment as the brick shows it: found by its key or its owner, with its sessions, its threshold, its owner's name, the
chain of owners above it and what stands below it. Private to the brick.

    Reading(store, lock, sessions, declarations, places=, relief=)
  read inside the lock of their caller, which goes on with what they said:
    .need(key)                    the assignment of a name or a key; NOT_FOUND for none
    .chain(a)                     the agents of the chain of owners that ends at it, and the root where the climb stops
    .around(found)                the sessions of many, by owner, and the names of who asked for them
  take the lock themselves, whether their caller holds it or not:
    .view(a)                      one as it is read (`AssignmentView`), what that asks read for it alone
    .owner(text), .owners(texts)  the owner a request names, kept by its id
    .owned(owners, archived=)     what each owner has: its assignments and their sessions
    .below(owners)                these owners, then the assignments they hold and the delegations below, down the chain
    .at_rest(owner, role)         whether a delegation waits on nothing
  ask the bricks above, so never under the lock:
    .named(views, names)          views with each owner, place and thread by the name the brick above gives it; `.owner_names(owners)`, those names
  read nothing of the ledger:
    .shown(a, names, current, personas)   an assignment as it is read, of what its caller read for all it shows
    .threshold(a, current)        the share of its window at which its sessions give way"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from debussy.agent import model as d
from debussy.agent.declarations import Declarations
from debussy.agent.model import Listed
from debussy.agent.store import AssignmentStore
from debussy.agent.views import AssignmentView, Owned
from debussy.kernel.caller import Owner, is_director, key
from debussy.kernel.errors import not_found
from debussy.kernel.instance import Relief as ReliefRules
from debussy.session import Sessions, SessionView

RETIRE_DEPTH = 8  # how far below an owner its assignments' delegations are followed

_GOING = ("starting", "running")


class Reading:
    def __init__(
        self,
        store: AssignmentStore,
        lock: Any,
        sessions: Sessions,
        declarations: Declarations,
        *,
        places: Callable[[Sequence[str]], Mapping[str, str]],
        relief: ReliefRules,
    ):
        """`lock`: the ledger's; `places`: what the owners of a conversation held elsewhere, and its thread, are called by the bricks above (never
        asked under the lock); `relief`: the instance's thresholds."""
        self._store, self._lock, self._sessions, self._declarations = store, lock, sessions, declarations
        self._places, self._relief = places, relief

    def need(self, key: str) -> Listed:
        a = self._store.assignment(key.strip())
        if a is None:
            raise not_found("UNKNOWN", f"pas d'agent {key!r}")
        return a

    def owner(self, text: str) -> Owner:
        """The owner a request names; an agent owner by `assignment:<id>` or by its name, kept by its id."""
        o = d.parse_owner(text)
        if o.kind != "assignment":
            return o
        with self._lock:
            found = self._store.assignment(o.ref) or self._store.assignment(f"assignment:{o.ref}")
        if found is None:
            raise not_found("OWNER", f"pas d'agent {o.ref!r} pour owner")
        return Owner("assignment", str(found.entry.id))

    def owners(self, texts: Iterable[str]) -> dict[str, Owner]:
        """`owner` of each of `texts`, an agent owner by its id checked in one read for them all; one by its name, or that names no
        agent, read as `owner` reads it."""
        parsed = {t: d.parse_owner(t) for t in texts}
        refs = [o.ref for o in parsed.values() if o.kind == "assignment"]
        with self._lock:
            names, ids = self._store.bearing(refs) if refs else (set(), set())
        found = {}
        for t, o in parsed.items():
            if o.kind == "assignment" and o.ref not in names and o.ref.isdigit() and int(o.ref) in ids:
                found[t] = Owner("assignment", str(int(o.ref)))
            else:
                found[t] = self.owner(t)
        return found

    def view(self, a: Listed) -> AssignmentView:
        r = a.entry.requester
        names = self._sessions.names([key(r)])
        return self.shown(a, names, self._sessions.held(d.own(a), a.entry.role), self._declarations.names([a.entry.role]))

    def shown(self, a: Listed, names: Mapping[str, str], current: SessionView | None, personas: Mapping[str, str]) -> AssignmentView:
        """An assignment as it is read; `personas`: what a person reads of its agents, `Declarations.names` asked once by the caller for all it
        shows (each ask `stat`s the instance's agents' files)."""
        return AssignmentView.of(a, names, current, self._due(a, current), personas[a.entry.role])

    def around(self, found: Sequence[Listed]) -> tuple[dict[str, list[SessionView]], dict[str, str]]:
        """The sessions of the assignments `found`, by owner, and the names of who asked for one; under the lock of its caller."""
        sessions = self._sessions.find(owners=[d.own(a) for a in found], archived=None) if found else []
        asked = [key(a.entry.requester) for a in found]
        of: dict[str, list[SessionView]] = {}
        for s in sessions:
            of.setdefault(s.owner, []).append(s)
        return of, self._sessions.names(asked) if asked else {}

    def threshold(self, a: Listed, current: SessionView | None) -> float:
        """The threshold of `a`'s sessions as a share of their window, read for the model of its current session (`Relief.of`), or of the assignment's."""
        e = a.entry
        model = (
            current.context.model
            if current is not None and current.context is not None and current.context.model
            else (current.model if current is not None else e.model)
        )
        return self._relief.of(model, e.threshold) / 100

    def _due(self, a: Listed, current: SessionView | None) -> bool:
        """Whether `a`'s current session reached its threshold and no run of it is going: its next run starts a new session, or
        waits for its relief (never one going: ADR 0042, D5)."""
        if current is None or current.context is None or current.live:
            return False
        share = current.context.share
        return share is not None and share >= self.threshold(a, current)

    def named[V: AssignmentView](self, views: Sequence[V], names: Mapping[str, str] | None = None) -> list[V]:
        """These views, each owner shown by the name the brick above gives it (`names`, or one ask of the port for them all), a delegation
        with what it works for in the end, a thread with what its owner calls what it holds."""
        with self._lock:
            above = self._store.above([v.id for v in views if v.owner.startswith("assignment:")])
        ends = {id: end for id, (_, end) in above.items() if end.kind != "assignment"}
        asked = [key(e) for e in ends.values()] + ([v.owner for v in views] if names is None else [])
        asked += [f"{v.owner}#{v.thread}" for v in views if ":" in v.thread]
        names = {**self.owner_names(asked), **(names or {})}
        shown = []
        for v in views:
            end = key(ends[v.id]) if v.id in ends else ""
            place = {"place": end, "place_name": names.get(end, "")} if end in names or is_director(end) else {}
            told = {"owner_name": names.get(v.owner, v.owner_name), "thread_name": names.get(f"{v.owner}#{v.thread}", "")}
            shown.append(v.model_copy(update=told | place))
        return shown

    def owner_names(self, owners: Iterable[str]) -> dict[str, str]:
        """What the brick above says of these owners (its port, asked once for all of them, never under the lock): those the Director, an
        agent or a session owns need no ask, and an owner the port does not know is left out, so it keeps its key."""
        asked = sorted({o for o in owners if not is_director(o) and not o.startswith("assignment:")})
        return {k: v for k, v in self._places(asked).items() if v} if asked else {}

    def owned(self, owners: Iterable[str], *, archived: bool | None = None) -> dict[str, Owned]:
        """What each of `owners` has through its assignments and all their sessions (`Assignments.owned_by`, which says it): two reads of the
        ledger whatever the number of owners."""
        parsed = self.owners(owners)
        with self._lock:
            found = self._store.listed(owners=list(parsed.values()), archived=archived) if parsed else []
            of, names = self.around(found)
        by: dict[Owner, list[Listed]] = {}
        for a in found:
            by.setdefault(a.entry.owner, []).append(a)
        result = {}
        personas = self._declarations.names({a.entry.role for a in found})  # once for every owner: each ask `stat`s the agents' files
        for text, o in parsed.items():
            mine = by.get(o, [])
            assignments = [self.shown(a, names, d.held(of.get(d.own(a), []), a.entry.role), personas) for a in mine]
            theirs = [s for a in mine for s in of.get(d.own(a), [])]
            result[text] = Owned(assignments=assignments, sessions=sorted(theirs, key=lambda s: s.started_at, reverse=True))
        return result

    def chain(self, held: Listed) -> tuple[list[str], str]:
        """Inside the lock: the agents of the chain of owners that ends at `held`, from the furthest owner to `held`'s own: each
        `assignment:<id>` owner followed up, a set of those seen guarding a loop that cannot be written; and the root, the owner
        (`director`, a brick above's…) where the climb stops."""
        chain, seen, at = [held.entry.role], {held.entry.id}, held
        while True:
            owner = at.entry.owner
            found = self._store.listed(id=int(owner.ref)) if owner.kind == "assignment" and owner.ref.isdigit() else []
            if not found or found[0].entry.id in seen:
                return chain[::-1], f"{owner.kind}:{owner.ref}" if owner.ref else owner.kind
            at = found[0]
            seen.add(at.entry.id)
            chain.append(at.entry.role)

    def below(self, owners: Sequence[str]) -> list[str]:
        """These owners, then the assignments they hold and the delegations below those, down the chain (`RETIRE_DEPTH`)."""
        keys = list(dict.fromkeys(owners))
        level = keys
        for _ in range(RETIRE_DEPTH):
            owned = self.owned(level)
            level = [a.key for o in level for a in owned[o].assignments if a.key not in keys]
            if not level:
                break
            keys += level
        return keys

    def at_rest(self, owner: str, role: str) -> bool:
        """Whether the delegation `owner` (`assignment:<id>`) holds in `role` waits on nothing: its current session has no message
        pending and is not `starting` or `running` again, and none of the delegations it owns has a session `starting` or `running`.
        A session `held` by a barrier is no run going: a consultation blocked by a barrier reports all the same."""
        current = self._sessions.held(owner, role)
        if current is not None and (current.pending > 0 or current.status in _GOING):
            return False
        return not any(s.status in _GOING for s in self.owned([owner])[owner].sessions)
