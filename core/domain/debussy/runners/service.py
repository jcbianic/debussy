"""service: `Runners`, the register of the places where runs happen (ADR 0106). The Hub's runner is its first row (`HUB`, `director = ''`:
the shared work); a Director's machine joins under its login, and a Director has one live runner at a time."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Callable
from pathlib import Path

from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.runners.model import HUB, PROTOCOL, digest, renews
from debussy.runners.store import RunnerStore
from debussy.runners.views import Joined, RunnerView


class Runners:
    def __init__(self, ledger: Ledger, folder: Path, *, clock: Callable[[], str] = now):
        """`folder`: where the module keeps what it streams (`<runtime>/runners`). `clock`: the stamp of a join."""
        self._ledger, self._store, self._clock, self._lock = ledger, RunnerStore(ledger), clock, ledger.lock
        self.folder = folder

    def list(self) -> list[RunnerView]:
        """Every runner of the register, the Hub's included, those retired too."""
        with self._lock:
            return [RunnerView.model_validate(dict(r)) for r in self._store.all()]

    def of(self, director: str) -> str:
        """The id of the runner a Director works at: their live one, else the Hub's."""
        with self._lock:
            row = self._store.live_of(director) if director else None
            return HUB if row is None else str(row["id"])

    def usable(self, id: str) -> None:
        """Whether work may be born at the runner `id`: the Hub's always; an unknown one is NOT_FOUND, a retired one REFUSED `RETIRED`."""
        if id == HUB:
            return
        with self._lock:
            row = self._store.get(id)
        if row is None:
            raise not_found("RUNNER", f"atelier {id!r} inconnu")
        if row["retired_at"]:
            raise refused("RETIRED", f"l'atelier {row['name']!r} est retiré : rien ne naît chez un atelier retiré")

    def join(self, director: str, name: str, *, protocol: int = PROTOCOL, id: str = "", token: str = "") -> Joined:
        """A machine joins for `director`. From the folder of a runner it has (`id` and `token` presented) the token is renewed and the id
        kept; from any other folder the runner is new, and the one the Director had is retired."""
        if not director or not name:
            raise invalid("RUNNER", "un atelier se rejoint sous le login d'un Directeur, avec le nom de sa machine")
        if protocol != PROTOCOL:
            raise refused("PROTOCOL", f"l'atelier parle le protocole {protocol}, le siège le {PROTOCOL}")
        secret = secrets.token_urlsafe(32)
        with self._lock, self._ledger.transaction():
            held = self._store.live_of(director)
            if held is not None and renews(str(held["id"]), str(held["token_hash"]), id, token):
                self._store.renew(str(held["id"]), name, protocol, digest(secret))
                return Joined(id=str(held["id"]), token=secret)
            at = self._clock()
            if held is not None:
                self._store.retire(str(held["id"]), at)
            fresh = uuid.uuid4().hex
            self._store.add(fresh, director, name, at, protocol, digest(secret))
            return Joined(id=fresh, token=secret)
