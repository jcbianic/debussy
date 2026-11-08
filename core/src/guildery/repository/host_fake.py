"""host_fake: a Host that runs nothing, for tests.

`up` is the set of units that are active; `start` adds a unit and `restart` keeps it (unless it is in `broken`, which
stays down after a restart); every call is recorded in `calls`. `metrics` answers `reading`.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from guildery.repository.host import Load, Metrics, stack_unit

IDLE = Metrics(name="fake", os="Fake 1", cores=4, cpu_percent=0.0, load=(0.0, 0.0, 0.0), mem_total=8 * 1024 ** 3,
               mem_available=4 * 1024 ** 3, swap_total=None, swap_free=None, disk_free=100 * 1024 ** 3)


class FakeHost:
    def __init__(self, up=(), broken=(), reading: Metrics = IDLE, load: Load = Load(0.0, 4), boot: Optional[datetime] = None):
        self.up, self.broken, self.reading, self._load, self.booted = set(up), set(broken), reading, load, boot
        self.calls: "list[tuple]" = []

    def start(self, unit: str) -> bool:
        self.calls.append(("start", unit))
        self.up.add(unit)
        return True

    def restart(self, *units: str, settle: float = 0) -> "list[str]":
        self.calls.append(("restart", units, settle))
        for u in units:
            (self.up.discard if u in self.broken else self.up.add)(u)
        return [u for u in units if u not in self.up]

    def state(self, unit: str) -> str:
        return "active" if unit in self.up else "inactive"

    def is_active(self, unit: str) -> bool:
        return unit in self.up

    def metrics(self) -> Metrics:
        return self.reading

    def load(self) -> Load:
        return self._load

    def boot_time(self) -> Optional[datetime]:
        return self.booted

    def stack_up(self, release: str) -> bool:
        return stack_unit(release) in self.up
