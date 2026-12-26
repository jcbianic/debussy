"""merges: `Merges`, one agent merged into another, what `Assignments.merges` is: what refuses it, what would move, and the move.

    merge(source, into, caller, apply=False)   the assignments of `source`, their sessions and the threads about it moved under `into`, its open
                              threads put aside first and its file deleted after (`AgentMerge`); not applied, the same said and nothing written

What stands in its way is read under the ledger's lock, before anything is put aside, and again in the transaction that moves. The posts it holds, the
documents it keeps and the putting aside are asked with the lock released."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from debussy.agent.declarations import Declarations
from debussy.agent.identity import AGENTS
from debussy.agent.reading import Reading
from debussy.agent.store import AssignmentStore
from debussy.agent.views import AgentMerge
from debussy.ids import Ids, is_issued
from debussy.journal import Entry, Journal
from debussy.kernel.caller import DIRECTOR, Caller, is_director
from debussy.kernel.draft import Gestures
from debussy.kernel.errors import invalid, not_found, refused
from debussy.session import Sessions


class _Preview(Exception):
    """Raised inside a merge's transaction to roll it back, carrying the view of what it did."""

    def __init__(self, merge: AgentMerge):
        super().__init__("preview")
        self.merge = merge


class Merges:
    def __init__(
        self,
        agents: Path | None,
        store: AssignmentStore,
        lock: Any,
        sessions: Sessions,
        ids: Ids,
        journal: Journal,
        gestures: Gestures,
        declarations: Declarations,
        reading: Reading,
        *,
        clock: Callable[[], str],
        archive: Callable[[str, Caller, str], object],
    ):
        """`lock`: the ledger's; `ids`: whether an id was emitted; `journal`: where what moved is written, under `into`; `gestures`: the draft the
        file of `source` is deleted in; `archive`: a thread put aside (`Assignments.archive`), with its caller and why, never asked under the lock."""
        self._agents, self._store, self._lock, self._sessions, self._ids = agents, store, lock, sessions, ids
        self._journal, self._w, self._declarations, self._reading = journal, gestures, declarations, reading
        self._clock, self._archive = clock, archive

    def merge(self, source: str, into: str, caller: Caller = DIRECTOR, apply: bool = False) -> AgentMerge:
        """The agent `source` merged into `into`: the open assignments of `source` that hold a thread, and the discussions
        about it, are put aside (`Assignments.archive`: no run is stopped); then, in one transaction, its assignments, their sessions, the threads
        `about:<source>`, take `into`, and a line `merged` is written on `agent:<into>` when
        something moved; then its file is deleted, if it has one. `assignments.agent`, the provenance, and the id in the registry stay.

        Refused, in this order, in both modes: to anyone but the Director (DIRECTOR_ONLY), the same agent twice (INVALID SAME), an unknown
        one (NOT_FOUND UNKNOWN), `into` with no file (NO_FILE), a `source` that is a template's word (TEMPLATE), then, in one refusal that
        lists them all under the code of the first, a run going or a message waiting (BUSY), a post held (POSTED), documents kept (OWNS); BUSY is checked again inside the transaction. Nothing is written when refused."""
        source, into = source.strip(), into.strip()
        self._merge_allowed(source, into, caller)
        fixed = self._fixed(source)  # what files and the bricks above say, read with the lock released
        names = self._declarations.names([source, into])
        with self._lock:
            self._mergeable(source)
            self._blocked(source, fixed)
            held = self._store.listed(role=source, archived=False)
            about = self._store.listed(thread=f"about:{source}", archived=False)
        put_aside = {a.entry.id: a for a in [*(a for a in held if a.entry.thread), *about]}
        retired = [self._reading.view(a) for a in put_aside.values()]
        if apply:
            for a in put_aside.values():
                self._archive(f"assignment:{a.entry.id}", caller, f"fusionné dans {into}")
        gone = self._w.at(self._agents) / f"{source}.toml" if self._agents is not None else None
        deleted = gone is not None and gone.is_file()
        try:
            with self._lock, self._store.transaction():
                self._mergeable(source)  # the facts again, under the write lock of the ledger
                self._blocked(source, fixed)
                free = [self._reading.view(a) for a in self._store.listed(role=source, archived=False) if not a.entry.thread]
                ids = self._store.merge(source, into)
                sessions = self._sessions.recast(source, into)
                if ids or sessions:
                    data = {"from": source, "assignments": str(len(ids)), "sessions": str(sessions)}
                    self._journal.write(
                        Entry(
                            owner=f"agent:{into}",
                            at=self._clock(),
                            actor=caller,
                            kind="merged",
                            data={**data, "retired": str(len(retired))},
                        )
                    )
                done = AgentMerge(
                    source=source,
                    source_name=names[source],
                    into=into,
                    into_name=names[into],
                    assignments=ids,
                    sessions=sessions,
                    retired=retired,
                    open=free,
                    file_deleted=deleted,
                    applied=apply,
                )
                if not apply:
                    raise _Preview(done)  # the transaction rolls back: the preview is the effect, undone
        except _Preview as p:
            return p.merge
        if gone is not None and deleted:
            with self._w.gesture(f"agent merge {source}", caller) as touched:
                gone.unlink()
                touched(f"{AGENTS}/{source}.toml")
        return done

    def _merge_allowed(self, source: str, into: str, caller: Caller) -> None:
        """The refusals of a merge that depend on the request and on nothing in flight: the caller, the two ids, the files."""
        if not is_director(caller):
            raise refused("DIRECTOR_ONLY", "seul le Directeur fusionne deux agents : une session ne le fait pas")
        if source == into:
            raise invalid("SAME", "fusionner un agent dans lui-même n'a pas de sens : donnez deux agents différents")
        with self._lock:
            self._mergeable(source)
            has_file = self._agents is not None and (self._agents / f"{into}.toml").is_file()
            if not has_file and not self._store.listed(role=into) and not self._ids.known(into, "agent"):
                raise not_found("UNKNOWN", f"pas d'agent {into!r} : l'instance ne le déclare pas, aucune affectation ne le joue")
        if not has_file:
            raise refused("NO_FILE", f"{into} n'a pas de fichier dans l'instance : l'agent qui reçoit en a un, créez-le avant de fusionner")
        if not is_issued(source):
            raise refused("TEMPLATE", f"{source} est le mot d'un modèle, pas l'id d'un agent : seul un agent de l'instance se fusionne")

    def _fixed(self, source: str) -> dict[str, str]:
        """The obstacles to merging `source` that files and the bricks above say: the posts it holds (POSTED), the documents it keeps (OWNS),
        each as a code and its sentence. A read outside the lock."""
        found: dict[str, str] = {}
        if posted := [f"{p.said()} ({p.scope_name})" for p in self._declarations.posts() if p.agent == source]:
            found["POSTED"] = f"il tient des postes : {', '.join(posted)} ; confiez-les à un autre agent"
        if kept := [k.path for k in self._declarations.kept(source)]:
            found["OWNS"] = f"il garde des documents : {', '.join(kept)} ; confiez-les à un autre agent"
        return found

    def _blocked(self, source: str, fixed: Mapping[str, str]) -> None:
        """Refused, once, with every obstacle to merging `source`, under the code of the first: BUSY (a run going or a message waiting, at
        `source`, under its threads or below), then those `fixed` says (POSTED), then OWNS. Under the lock."""
        found = dict(fixed)
        roots = [f"assignment:{a.entry.id}" for a in [*self._store.listed(role=source), *self._store.listed(thread=f"about:{source}")]]
        working = [
            a.entry.name for k in self._reading.below(roots) if not self._reading.at_rest(k, (a := self._reading.need(k)).entry.role)
        ]
        if working:
            found["BUSY"] = f"{', '.join(working)} travaille ou a un message en attente : attendez la fin de ses runs, ou arrêtez-les"
        if found:
            first = next(code for code in ("BUSY", "POSTED", "OWNS") if code in found)
            why = " ; ".join(found[code] for code in ("BUSY", "POSTED", "OWNS") if code in found)
            raise refused(first, f"{source} ne se fusionne pas encore : {why}")

    def _mergeable(self, source: str) -> None:
        """`source` is still something to merge: it has a file or an assignment. After a merge it has neither (NOT_FOUND). Under the lock."""
        has_file = self._agents is not None and (self._agents / f"{source}.toml").is_file()
        if not has_file and not self._store.listed(role=source):
            raise not_found("UNKNOWN", f"{source} n'a ni fichier ni affectation : il n'y a rien à fusionner")
