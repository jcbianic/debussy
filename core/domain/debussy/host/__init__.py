"""host: the Host brick, the machine a running Debussy runs on: its vital signs read now (the CPU, the memory, the swap, the disk of
the instance's state, each judged ok, warn or bad), and their history, a sample every 5 minutes kept 31 days. It names no other brick:
the runs going on it are Session's (its capacity), and a page that shows both reads both.

Its interface is this package, and nothing else may be imported from outside the brick (the CLI, the gateway, `debussy.build`,
another brick, an extension):

    from debussy.host import Host
    host.now()              # HostView: the machine read now, its measures and its level
    host.history("7d")      # HostHistory: the period's points (24h: every 5 min, 7d: every 30 min, 30d: hourly)
    host.sample()           # the engine's pass: a sample in each slot of 5 minutes, the oldest dropped

    wire(ledger, settings)  the brick on the ledger and on this machine, its disk the one of the instance's state
    SCHEMA_V1               its table, an entry of the one ledger's migrations (`debussy.schema`)

Behind it, the brick's own files: model.py (the measures, their limits, the history's buckets: pure), probe.py (the machine read:
/proc, `os`, `shutil`, and on macOS `sysctl` and `vm_stat`), store.py (its table), service.py (`Host`), views.py (what crosses the interface). Refusals are
`kernel.errors.DomainError`s."""

from __future__ import annotations

from functools import partial

from debussy.host.model import PERIODS, Period, Reading
from debussy.host.probe import read
from debussy.host.service import Host, Probe
from debussy.host.store import SCHEMA_V1
from debussy.host.views import HostHistory, HostView, MeasureView, PointView, Sampled
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger


def wire(ledger: Ledger, settings: Settings) -> Host:
    """The brick on the ledger and on this machine; the disk it measures is the one that holds the instance's state."""
    return Host(ledger, partial(read, settings.runtime))


__all__ = [
    "PERIODS",
    "SCHEMA_V1",
    "Host",
    "HostHistory",
    "HostView",
    "MeasureView",
    "Period",
    "PointView",
    "Probe",
    "Reading",
    "Sampled",
    "wire",
]
