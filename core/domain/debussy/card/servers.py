"""servers: `Servers`, the servers of the cards (ADR 0097), what `Cards.servers` is. Card's part of a server is a rule, not a process:
which artifact type of the card's type is a server and what its board declares of it, its last deposit (the commit one looks at), the
folder of the card's worktree it runs in, how far that folder is from the deposit, that the Director alone launches and stops, and the
card each server of the instance serves. The process, its port, its record and the ceiling are the module Chantier's, called with the
ledger's lock released: it reads the disk and the ports.

    read(key, type)                 the server of an artifact type of a card, as it is now (a free read; `off` when never launched)
    switch(key, type, on, caller)   launched (`on`) or told to end, the Director's alone; as it is after
    live()                          the servers that live in the instance, the oldest first, each with its card
    halt()                          every server of the instance told to end (`stop`): the gateway going down"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from contextlib import suppress
from dataclasses import asdict
from typing import Any

from debussy.artifact import FORMS, Artifact
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.model import CardEntry
from debussy.card.reading import Reading
from debussy.card.views import DriftView, LiveServer, ServersView, ServerView
from debussy.card.workplace import Workplace, folder
from debussy.cycle import ArtifactTypeView, Cycles, Facts
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.worksite import Server, Worksites


class Servers:
    def __init__(
        self,
        lock: Any,
        worksite: Worksites,
        reading: Reading,
        boards: Boards,
        workplace: Workplace,
        *,
        cycle_for: Callable[[str], Cycles],
    ):
        """The objects `Cards` holds: `reading`, a card and its deposits, asked under the lock; `boards`, `workplace` and `worksite`, the
        repositories of its board, the runner it works at and its folder, asked with the lock released."""
        self._lock, self._worksite, self._reading, self._boards = lock, worksite, reading, boards
        self._workplace, self._cycle_for = workplace, cycle_for

    def read(self, key: str, type: str) -> ServerView:
        """The server of the artifact `type` as it is now (a free read): its process and its port are looked at, and a transition
        (up, failed, lost) is written as it is read; `off` when it was never launched. With what its board declares, its last deposit
        and the drift of the worktree from it, whatever the state."""
        c, a, deposited = self._declared(key, type, live=False)
        return self._view(c, a, deposited, self._worksite.server(str(c.id), a.id))

    def switch(self, key: str, type: str, on: bool, caller: Caller = DIRECTOR) -> ServerView:
        """The server of the artifact `type` launched on the card's worksite (`on`), or told to end, the Director's alone. Launched: the
        command its board declares, in its `cwd` of the repository's work folder, at a port the OS gives, on 127.0.0.1; refused on a
        card that is archived; `NOT_DEPOSITED` until the agent has deposited it; not found without a worksite or a folder
        (`SERVER_CWD`); one that is `starting` or `up` is given back, never a second. Told to end (the group, then killed after a
        grace): `off`, `manual`; a server that is not running stays as it is. Either way refused on a card on no board or whose `type`
        is no server of its type; and `AT_RUNNER` for a card that works at a runner (the server comes there with card 226's T6c)."""
        d.director_only(caller, "lancer un serveur" if on else "arrêter un serveur")
        if on and (at := self._workplace.named(key)):
            raise refused(
                "AT_RUNNER", f"la carte {key} travaille à l'atelier {at} : le serveur de carte n'y est pas encore (carte 226, T6c)"
            )
        c, a, deposited = self._declared(key, type, live=on)
        if not on:
            found = self._worksite.stop(str(c.id), a.id)
            return self._view(c, a, deposited, next((s for s in found if s.name == a.id), Server(a.id)))
        if deposited is None:
            raise refused(
                "NOT_DEPOSITED",
                f"« {a.label} » n'est pas déposé : l'agent dépose « prêt à regarder » (un commit) avant qu'on lance le serveur",
            )
        return self._view(c, a, deposited, self._worksite.serve(str(c.id), a.id, a.run, self._at(c, a), within=a.ready or None))

    def live(self) -> ServersView:
        """The servers that live in the instance, the oldest first, each with its card's number and title and its type's label: what
        the ceiling counts and what a refusal `SERVERS` is read against."""
        return self._named(self._worksite.servers())

    def halt(self) -> ServersView:
        """Every server of the instance told to end, `stop` (the gateway going down: `debussy stop`, a restart, an update); the servers
        that were stopped, as they are. What a gateway that fell leaves is the pass's."""
        live = {(key, s.name) for key, s in self._worksite.servers()}
        keys = dict.fromkeys(k for k, _ in live)
        return self._named([(k, s) for k in keys for s in self._worksite.stop(k, why="stop") if (k, s.name) in live])

    def _card(self, key: str, live: bool) -> CardEntry:
        """The card of a key, refused when archived if asked `live`. The lock held."""
        return self._reading.live(key) if live else self._reading.need(key)

    def _declared(self, key: str, type: str, live: bool) -> tuple[CardEntry, ArtifactTypeView, Artifact | None]:
        """The card, its artifact type `type` (of the form `server`), and the last deposit of it (None: none), read under the lock."""
        with self._lock:
            c = self._card(key, live)
            if not c.board:
                raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de serveur (son board en déclare les types)")
            a = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), type)
            if FORMS[a.form].recipe != "serves":
                raise invalid("SERVER", f"« {a.label} » n'est pas un serveur : le board le déclare de la forme {a.form}")
            held = [x for _, x in sorted(self._reading.held(c.id).items()) if x.deposit.type == a.id]
        return c, a, held[-1] if held else None

    def _at(self, c: CardEntry, a: ArtifactTypeView) -> str:
        """Where a server of type `a` runs, relative to the card's folder: its repository's work folder (`work` for one with no id) and its
        `cwd`. Not found `SERVER_CWD` when the board no longer declares the repository; the Chantier checks that the folder is there."""
        ids = [r.id for r in self._boards.repositories(c.board)]
        if self._worksite.open(str(c.id), ids) is None:
            raise not_found("WORKSITE", f"carte {c.id} : pas de dossier de travail, rien n'y tourne")
        if a.repository and a.repository not in ids:
            raise not_found("SERVER_CWD", f"« {a.label} » tourne dans le dépôt {a.repository!r}, que le board ne déclare plus")
        work = (a.repository or ids[0] if ids else a.repository) or "work"
        return f"{work}/{a.cwd}" if a.cwd else work

    def _view(self, c: CardEntry, a: ArtifactTypeView, deposited: Artifact | None, s: Server) -> ServerView:
        """The server as the Chantier reads it, with what Card knows of it: its deposit, its declaration, its drift."""
        commit = deposited.deposit.commit if deposited else ""
        path = deposited.deposit.path if deposited else ""
        return ServerView(**asdict(s), commit=commit, path=path, run=list(a.run), cwd=a.cwd, drift=self._drift(c, a, commit))

    def _drift(self, c: CardEntry, a: ArtifactTypeView, commit: str) -> DriftView | None:
        """How far the card's worktree (the repository's work folder, its root, not the `cwd`) is from the `commit` deposited; None
        with no deposit, no worksite or no worktree there. Read by the module Git: never with the lock."""
        work = folder(self._worksite, self._boards, c, a)[1] if commit else None
        found = self._worksite.drift(work, commit) if work else None
        return DriftView(**asdict(found), deposited=commit[:7]) if found else None

    def _named(self, found: Sequence[tuple[str, Server]]) -> ServersView:
        """Servers of the Chantier with the card each serves, read under the lock (a card gone, a type no longer declared, is named by
        what is left: the number, the type's id)."""
        out = []
        for key, s in found:
            title, label = "", s.name
            with self._lock, suppress(DomainError):
                c = self._card(key, False)
                title = c.title
                if c.board:
                    label = self._cycle_for(c.board).cards.artifact(Facts(type=c.type), s.name).label
            out.append(LiveServer.model_validate({**asdict(s), "card": int(key), "title": title, "type": s.name, "label": label}))
        return ServersView(servers=out)
