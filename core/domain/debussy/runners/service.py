"""service: `Runners`, the register of the places where runs happen (ADR 0106). The Hub's runner is its first row (`HUB`, `director = ''`:
the shared work); a Director's machine joins under its login, and a Director has one live runner at a time."""

from __future__ import annotations

import builtins
import secrets
import sqlite3
import uuid
from collections.abc import Callable
from pathlib import Path

from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.runners.model import HUB, PROTOCOL, absent, beats, digest, may_cancel, next_offset, proves, renews, well_formed
from debussy.runners.store import RunnerStore
from debussy.runners.views import Joined, Order, Report, RunnerView, Taken

HEARD = "heard"  # under the module's folder: a file per runner, the stamp of its last beat


class Runners:
    def __init__(self, ledger: Ledger, folder: Path, *, clock: Callable[[], str] = now):
        """`folder`: where the module keeps what it streams (`<runtime>/runners`). `clock`: the stamp of a join."""
        self._ledger, self._store, self._clock, self._lock = ledger, RunnerStore(ledger), clock, ledger.lock
        self.folder = folder

    def list(self) -> list[RunnerView]:
        """Every runner of the register, the Hub's included, those retired too."""
        with self._lock:
            at = self._clock()
            return [
                RunnerView.model_validate({**dict(r), "seen_at": self._heard(str(r["id"]), r), "absent": self._absent(r, at)})
                for r in self._store.all()
            ]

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

    def proves(self, id: str, token: str) -> bool:
        """Whether `token` is the one the live runner `id` holds: the one check of a runner's token, which the gateway's door makes."""
        with self._lock:
            row = self._store.get(id)
        return row is not None and not row["retired_at"] and bool(id) and proves(str(row["token_hash"]), token)

    def absent(self, id: str, at: str) -> str:
        """Why no work is to be sent to the runner `id` at `at` (`''` when it may): retired, or unheard past the delay, with since when."""
        with self._lock:
            row = self._store.get(id)
            if row is None:
                raise not_found("RUNNER", f"atelier {id!r} inconnu")
            return self._absent(row, at)

    def order(self, runner: str, kind: str, body: str, ref: str) -> Order:
        """Write an order for `runner`. REFUSED `ABSENT` for a runner that is absent (the barrier and this write are not under one lock),
        INVALID for a kind that is not `<family>.<verb>`."""
        if not well_formed(kind):
            raise invalid("ORDER", f"la sorte {kind!r} ne dit pas <famille>.<verbe>")
        with self._lock, self._ledger.transaction():
            at = self._clock()
            why = self.absent(runner, at)
            if why:
                raise refused("ABSENT", f"atelier absent : {why}")
            return self._view(self._order(self._store.add_order(runner, kind, body, ref, at)))

    def cancel(self, order: int) -> Order:
        """Cancel an order, before its take only."""
        with self._lock, self._ledger.transaction():
            row = self._order(order)
            if not may_cancel(str(row["taken_at"]), str(row["cancelled_at"]), str(row["ended_at"])):
                raise refused("TAKEN", f"l'ordre {order} est déjà pris, fini ou annulé : il ne s'annule plus")
            self._store.cancel(order, self._clock())
            return self._view(self._order(order))

    def pending(self, runner: str, after: int) -> builtins.list[Order]:
        """The orders of `runner` after the id `after`, in the order they were given, those cancelled or ended left out. Asking is hearing
        the runner: the stamp of a beat is kept once per beat at most, in a file, so that a beat moves no mark of the ledger; the ledger
        itself is written when a runner not noticed present is heard (it comes back: the console reads again)."""
        with self._lock, self._ledger.transaction():
            row = self._store.get(runner)
            at = self._clock()
            if row is not None and not row["retired_at"]:
                if beats(self._heard(runner, row), at):
                    self._hear(runner, at)
                if not row["seen_at"]:
                    self._store.seen(runner, at)
            return [self._view(r) for r in self._store.pending(runner, after)]

    def sweep(self) -> int:
        """The pass: a runner noticed present and now unheard past the delay is noticed silent (its row's `seen_at` emptied), once, which
        moves the ledger's mark. Returns how many fell silent."""
        with self._lock, self._ledger.transaction():
            at, fell = self._clock(), 0
            for row in self._store.all():
                id = str(row["id"])
                if id != HUB and not row["retired_at"] and row["seen_at"] and self.absent(id, at):
                    self._store.seen(id, "")
                    fell += 1
            return fell

    def take(self, runner: str, order: int, former: str = "") -> Taken:
        """The runner takes an order: once. A secret is minted and only its hash kept. A runner back from a restart presents the secret of
        its former take and takes it again under a new one: the former proves nothing then. One that lost the answer of its take has no
        former to present: its token, proved at the door, is enough to take its own order again; a wrong former is still refused."""
        secret = secrets.token_urlsafe(32)
        with self._lock, self._ledger.transaction():
            row = self._of(runner, order)
            kept = row["secret_hash"]
            if row["cancelled_at"] or row["ended_at"] or (row["taken_at"] and former and not proves(str(kept or ""), former)):
                raise refused("TAKEN", f"l'ordre {order} n'est plus à prendre")
            self._store.take(order, self._clock(), digest(secret))
            return Taken(order=self._view(self._order(order)), secret=secret)

    def taken_with(self, secret: str) -> Order | None:
        """The order a secret of a take proves, as long as it is neither ended nor cancelled."""
        with self._lock:
            row = self._store.with_secret(digest(secret))
        return None if row is None else self._view(row)

    def report(self, runner: str, order: int, report: Report) -> Order:
        """The runner says its order ended: once, after its take."""
        with self._lock, self._ledger.transaction():
            row = self._of(runner, order)
            if not row["taken_at"] or row["ended_at"] or row["cancelled_at"]:
                raise refused("NOT_TAKEN", f"l'ordre {order} n'est pas pris, ou déjà fini")
            self._store.end(order, self._clock(), report.model_dump_json())
            return self._view(self._order(order))

    def stream(self, order: int) -> Path:
        """Where the stream of an order is kept: `<folder>/<order>.stream`."""
        return self.folder / f"{order}.stream"

    def push(self, runner: str, order: int, offset: int, data: bytes) -> int:
        """The runner pushes `data` of an order's stream at `offset`: kept once (the same push again changes nothing), a gap refused with
        the offset expected. Returns the size now kept."""
        with self._lock:
            self._of(runner, order)
        path = self.stream(order)
        size = path.stat().st_size if path.exists() else 0
        tail = b""
        if 0 <= offset <= size and path.exists():
            with path.open("rb") as f:
                f.seek(offset)
                tail = f.read(len(data))
        end = next_offset(size, offset, data, tail)
        if end is None:
            raise refused("OFFSET", f"offset {offset} refusé, attendu {size}")
        if end > size:
            self.folder.mkdir(parents=True, exist_ok=True)
            with path.open("ab") as f:
                f.write(data[size - offset :])
        return end

    def orders_of(self, ref: str) -> builtins.list[Order]:
        """The orders written under `ref`, in the order they were given."""
        with self._lock:
            return [self._view(r) for r in self._store.of_ref(ref)]

    def _absent(self, row: sqlite3.Row, at: str) -> str:
        id = str(row["id"])
        return absent(id, str(row["joined_at"]), self._heard(id, row), str(row["retired_at"]), at)

    def _heard(self, id: str, row: sqlite3.Row) -> str:
        """When the runner was last heard: the stamp of its last beat, else what its row says."""
        try:
            return (self.folder / HEARD / id).read_text().strip()
        except OSError:
            return str(row["seen_at"])

    def _hear(self, id: str, at: str) -> None:
        """Keep the stamp of a beat, whole or not at all (written aside, then put in place)."""
        (self.folder / HEARD).mkdir(parents=True, exist_ok=True)
        kept = self.folder / HEARD / id
        aside = kept.with_name(f"{id}.tmp")
        aside.write_text(at)
        aside.replace(kept)

    def _order(self, id: int) -> sqlite3.Row:
        row = self._store.order(id)
        if row is None:
            raise not_found("ORDER", f"ordre {id} inconnu")
        return row

    def _of(self, runner: str, order: int) -> sqlite3.Row:
        row = self._order(order)
        if row["runner"] != runner:
            raise not_found("ORDER", f"l'ordre {order} n'est pas de l'atelier {runner!r}")
        return row

    @staticmethod
    def _view(row: sqlite3.Row) -> Order:
        data = dict(row)
        data["report"] = Report.model_validate_json(data["report"]) if data["report"] else None
        return Order.model_validate(data)
