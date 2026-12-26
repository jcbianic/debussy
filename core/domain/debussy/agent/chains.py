"""chains: `Chains`, held as `Assignments.chains`: which sessions work for whom through the chains of owners, both ways, and what a person reads of
them. A session is played by an assignment, an assignment is held by an owner, and that owner may be an assignment again.

    .reach(owners, depth, labelled=)   down: what works for each owner, its assignments, the delegations below them and their sessions (`Reach`)
    .session_ids(owners, depth)        down: the ids of those sessions alone
    .roots(sessions)                   up: whom each of these sessions works for in the end
    .players(sessions, placed=)        up: the agent that plays each of these sessions (`Player`) and, `placed`, what it works for in the end
    .labels(owners)                    up: what a person reads of the sessions these assignments hold (`Called`)

Each reads the ledger in a number of statements that never grows with the owners nor the sessions, and holds the lock for none of what it asks
of the bricks above (`places`) and of the agents' files (a caller that holds it already still does)."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any

from debussy.agent import model as d
from debussy.agent.declarations import Declarations
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.views import Player, Reach, Reached
from debussy.kernel.caller import Called, is_director, key
from debussy.session import Sessions, SessionState


class Chains:
    def __init__(
        self,
        store: AssignmentStore,
        lock: Any,
        sessions: Sessions,
        declarations: Declarations,
        reading: Reading,
        *,
        places: Callable[[Sequence[str]], Mapping[str, str]],
        threads: Mapping[str, str],
    ):
        """`lock`: the ledger's; `places`: what the owners of a conversation held elsewhere, and its thread, are called by the bricks above (never
        asked under the lock); `threads`: the words of a thread, by its prefix."""
        self._store, self._lock, self._sessions = store, lock, sessions
        self._declarations, self._reading, self._places, self._threads = declarations, reading, places, threads
        self._busy = threading.local()

    def reach(self, owners: Sequence[str], depth: int, *, labelled: bool = True) -> dict[str, Reach]:
        """What works for each of `owners`, from the ledger alone (`Reach`): the sessions given to it by hand, its assignments and the
        delegations below them, down to `depth` levels (0 to `depth` - 1), their sessions as `Sessions.states` reads them, in a number of
        reads that depends on neither the owners nor the levels. The current session of an owner's own assignment carries its
        label (`labels`), the others their name: what a handler shows; not `labelled`, every session its name, for a caller that shows
        none (the engine's line: who works, who waits), which spares the read of the labels and of the agents' files."""
        parsed = self._reading.owners(dict.fromkeys(owners))
        with self._lock:
            found, links = self._store.reach(list(parsed.items()), depth) if parsed else ([], [])
        states = self._sessions.states({sid for _, _, sid in links})
        held: dict[tuple[str, int | None], list[SessionState]] = {}
        for root, aid, sid in links:
            held.setdefault((root, aid), []).append(states[sid])
        beneath: dict[str, list[d.Beneath]] = {o: [] for o in parsed}
        for x in found:
            beneath[x.root].append(x)  # grouped once: not a pass over `found` per owner
        own = {x.key for x in found if x.depth == 0}
        said = self.labels(sorted(own)) if own and labelled else {}  # one ask for every owner: only the sessions its own assignments hold
        result: dict[str, Reach] = {}
        for root, reaching in beneath.items():
            reached = []
            for a in d.reached_order(reaching):
                name, sessions = a.key, held.get((root, a.id), [])
                if a.depth == 0 and name in said and (current := d.held(sessions, a.role)) is not None:
                    shown = SessionState(**{**vars(current), "label": said[name].label})
                    sessions = [shown if s is current else s for s in sessions]
                reached.append(
                    Reached(
                        depth=a.depth,
                        key=name,
                        name=a.name,
                        role=a.role,
                        archived=bool(sessions) and all(s.archived for s in sessions),
                        id=a.id,
                        born_at=a.born_at,
                        parent=a.parent,
                        sessions=tuple(sessions),
                        thread=a.thread,
                    )
                )
            result[root] = Reach(direct=tuple(held.get((root, None), ())), assignments=tuple(reached))
        return result

    def session_ids(self, owners: Sequence[str], depth: int) -> dict[str, list[str]]:
        """The ids of the sessions each of `owners` reaches, as `reach` does (given by hand, its assignments', its delegations'), newest
        first, and nothing of them: one read, no `Sessions.states`, for a caller that goes on from the ids (the runs of many owners at once)."""
        parsed = self._reading.owners(dict.fromkeys(owners))
        with self._lock:
            links = self._store.below(list(parsed.items()), depth) if parsed else []
        found: dict[str, list[str]] = {o: [] for o in parsed}
        for root, sid in links:
            found[root].append(sid)
        return found

    def roots(self, sessions: Iterable[str]) -> dict[str, tuple[str, bool, str]]:
        """Whom each of these sessions (by id) works for in the end, whether an assignment born read-only is on the way (ADR 0079), and
        the thread of the last assignment on the way (what its owner gave it to hold; empty if none, an opaque word to Agent):
        the climb through its owners, a sub-session to the session above it, a session to the assignment that plays it, a delegation to
        the assignment that gave it, up to the first owner that is neither. A level of all the climbs per read, so the reads grow with
        the depth, never with the sessions; a session the ledger does not know, or whose chain is broken, is left out."""
        at = {s: s for s in dict.fromkeys(sessions)}
        seen = {s: {s} for s in at}
        talk = dict.fromkeys(at, False)
        held = dict.fromkeys(at, "")
        found: dict[str, tuple[str, bool, str]] = {}
        while at:
            states = self._sessions.states({p for p in at.values() if not p.startswith("assignment:")})
            ids = {int(p[11:]) for p in at.values() if p.startswith("assignment:") and p[11:].isdigit()}
            with self._lock:
                read = self._store.works_for(ids)
            for s, place in list(at.items()):
                if place.startswith("assignment:"):
                    e = read.get(int(place[11:])) if place[11:].isdigit() else None
                    owner = key(e.owner) if e is not None else None
                    talk[s] = talk[s] or bool(e and e.read_only)
                    held[s] = e.thread if e else held[s]
                else:
                    owner = states[place].owner if place in states else None
                if owner is None:
                    del at[s]
                elif owner in seen[s] or (
                    not owner.startswith("assignment:") and (":" in owner or is_director(owner) or owner == "external")
                ):
                    found[s] = (owner, talk[s], held[s])
                    del at[s]
                else:
                    seen[s].add(owner)
                    at[s] = owner
        return found

    def players(self, ids: Iterable[str], placed: bool = False) -> dict[str, Player]:
        """The agent that plays each of these sessions (`ids`), by session's id: a session no agent plays has no entry, archived ones are
        read too. One read of the sessions' states and one of the assignments, none when there is no id; then their files (`Declarations.personas`). `placed`:
        with what each works for in the end (`labels`), which costs the names of the places."""
        asked = set(ids)
        if not asked:
            return {}
        states = self._sessions.states(asked)
        held = {s.id: int(s.owner.removeprefix("assignment:")) for s in states.values() if s.owner.startswith("assignment:")}
        with self._lock:
            entries = self._store.works_for(set(held.values()))
        personas = self._declarations.personas(e.role for e in entries.values())
        called = self.labels([f"assignment:{n}" for n in held.values()]) if placed else {}
        return {
            id: Player(personas[entries[n].role], c.place if c else "", c.place_name if c else "")
            for id, n in held.items()
            if n in entries
            for c in [called.get(f"assignment:{n}")]
        }

    def labels(self, owners: Sequence[str]) -> dict[str, Called]:
        """What a person reads of the sessions each of these owners holds (`kernel.caller.Called`): their label, `<agent> · <what it holds> ·
        <where>` (`model.label`), the agent by its name, its thread by the words of its owners (`threads`), where by what `places` names; a
        delegation's by what it works for in the end (`model.placed`), the agent it was asked by apart (`for_name`), which the edges word.
        Worked out from what the assignment kept, never from a name; an owner that is not an assignment is left out. A read of the ledger
        and of the agents' files; it asks no verb that shows a party except through `places`, whose own reads may reach Session again: a
        read of labels that this very thread is making answers none (`_busy`), so the calculation never turns in a circle. The lock is not
        held while `places` is asked."""
        if getattr(self._busy, "on", False):
            return {}
        self._busy.on = True
        try:
            return self._labelled(owners)
        finally:
            self._busy.on = False

    def _labelled(self, owners: Sequence[str]) -> dict[str, Called]:
        with self._lock:  # two reads of `assignments` whatever the number of owners: the owners, then those above them
            asked = {o: int(o[11:]) for o in dict.fromkeys(owners) if o.startswith("assignment:") and o[11:].isdigit()}
            read = self._store.works_for({*asked.values()})
            found = {o: read[i] for o, i in asked.items() if i in read}
            above = self._store.above([asked[o] for o, e in found.items() if e.owner.kind == "assignment"])
        ends = {o: above[asked[o]][1] if asked[o] in above else e.owner for o, e in found.items()}
        placed = {key(p): p for p in ends.values() if p.kind != "assignment"}
        named = self._places([k for k, p in placed.items() if not is_director(p)]) if placed else {}
        agents = {e.role for e in found.values()} | {role for role, _ in above.values()}
        agents |= {e.thread.partition(":")[2] for e in found.values() if e.thread.startswith("about:")}
        who = self._declarations.names(agents)
        said: dict[str, Called] = {}
        for o, e in found.items():
            end, name = ends[o], named.get(key(ends[o]), "")
            asker = above.get(asked[o])
            where = d.placed(end, name, e.title) if e.owner.kind == "assignment" else name
            said[o] = Called(
                d.label(who[e.role], d.said(e.thread, self._threads, who), where),
                who[e.role],
                who[asker[0]] if asker else "",
                key(end) if name or is_director(end) else "",
                name,
            )
        return said
