"""hub: what a runner asks of its Hub (ADR 0106, D1), a port, and `HubInMemory`, its adapter when the runner lives in the Hub's own process.

    pending(after, wait)   the orders of this runner after the id `after`, in the order they were given (`wait`: seconds a remote adapter may hold the answer; none in memory)
    take(order, former)    take an order, once: it comes with the secret of its take; `former`, the secret of a take it lost, takes it again
    report(order, report)  say an order ended
    push(order, offset, data)  push a piece of the order's stream at `offset`: the size kept
    file(key)              the bytes of a file by its key of place, and their ETag: what a told file is fetched by

`HubInMemory` is the adapter the tests and the Hub's own runner use: it speaks to `Runners` directly. The HTTP one (`HubHttp`) comes with the door."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path
from typing import Protocol

from debussy.kernel.errors import invalid, not_found
from debussy.runners.service import Runners
from debussy.runners.views import Order, Report, Taken


class Hub(Protocol):
    def pending(self, after: int, wait: float) -> list[Order]: ...
    def take(self, order: int, former: str = "") -> Taken: ...
    def report(self, order: int, report: Report) -> None: ...
    def push(self, order: int, offset: int, data: bytes) -> int: ...
    def file(self, key: str) -> tuple[bytes, str]: ...


class HubInMemory:
    def __init__(self, runners: Runners, runner_id: str, roots: Mapping[str, Path]):
        """`runner_id`: the runner this Hub is seen by. `roots`: where each root of a key is on the Hub's machine."""
        self._runners, self._id, self._roots = runners, runner_id, dict(roots)

    def pending(self, after: int, wait: float) -> list[Order]:
        return self._runners.pending(self._id, after)

    def take(self, order: int, former: str = "") -> Taken:
        return self._runners.take(self._id, order, former)

    def report(self, order: int, report: Report) -> None:
        self._runners.report(self._id, order, report)

    def push(self, order: int, offset: int, data: bytes) -> int:
        return self._runners.push(self._id, order, offset, data)

    def file(self, key: str) -> tuple[bytes, str]:
        root, _, rel = key.partition(":")
        if root not in self._roots or not rel or rel.startswith("/") or ".." in rel.split("/"):
            raise invalid("PLACE", f"clé {key!r} : une racine connue et un chemin relatif sont attendus")
        path = self._roots[root] / rel
        if not path.is_file():
            raise not_found("FILE", f"fichier {key!r} inconnu")
        data = path.read_bytes()
        return data, hashlib.sha256(data).hexdigest()
