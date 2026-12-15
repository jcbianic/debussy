"""runtime: the Debussy that runs for an instance on this host (ADR 0064; a module, not a brick: it names none, nor the instance,
which reads it). Its version, the versions its channel offers, its restart and
update cycle. Nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`, `debussy.schema`, the
instance's module):

    from debussy.runtime import Runtime, wire
    runtime = wire(ledger, settings)        # `Debussy.runtime`, wired by `debussy.build`
    runtime.about()                         # RuntimeView: Debussy's version, its checkout and commit, the ledger's
                                            # version now (`ledger`) and the one this code reads up to (`reads`)
    runtime.updates(fresh=False)            # UpdateCheck: the versions above the running one (the gateway checks at start and every 6 h)
    runtime.last()                          # the last check that answered, or None
    runtime.notes(since=None, until=None)   # UpdateNotes: what the versions in `since < v <= until` ask of the instance (default: the running one
                                            # to the newest of its channel), from the package's notes.toml (notes.py); `partial` says what is not readable
    runtime.taker()                         # whether something takes the requests: the `debussy start` DEBUSSY_START_PID names lives (True when none is named)
    runtime.phase(); runtime.restart(); runtime.update(version)
                                            # where the cycle is; a restart or an update asked of the `debussy start` that runs
    runtime.stamp()                         # where the cycle's files stand, by `stat` alone: what the instance's stamp holds of them
    runtime.repin(folder, lock, version=None)
                                            # an installed Debussy's update, first step: the pin moved to `version` (default: the newest its
                                            # channel offers) in the `pyproject.toml` of `folder` (the draft's), its lock made by `lock(folder)`;
                                            # undone if `lock` fails. The draft is then published and the alignment follows the pin
    runtime.follow(sync)                    # the pin a merge moved: the ledger copied, `sync` run
    Cycle(folder)                           # the cycle's files, the half `debussy start` runs: take, fail, settle, phase
    runtime.serve()                         # this Debussy inscribed in the ledger as its engine (root, version, commit): `init_ledger` does it
    own(settings, code)                     # refused (NOT_ITS_DEBUSSY) a session whose CLI, `code`, is not under the root of the engine the
                                            # ledger names, version equal or not; read as a plain file, never migrating: the Director is free
    upstream(settings)                      # Debussy's repository, where its versions are published, and that a new instance pins

Behind it: notes.py (the notes a version ships: a file of the package, filtered by version), update.py (the versions: tags of Debussy's repository), pin.py (the version the instance's
pyproject.toml pins, read and moved: pure), cycle.py (the restart and update cycle: its files and their order, and an update's stages),
backup.py (the ledger kept before an update), lock.py (the lock of a pin moved in the draft: `uv lock`), store.py (the engine that serves the ledger, in it: SCHEMA_V2; SCHEMA_V3 drops the former mode table), service.py (`Runtime`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)
DEBUSSY_START_PID  the pid of the `debussy start` that launched the gateway (`stack.commands` gives it): its loop takes the requests"""

from __future__ import annotations

from collections.abc import Callable, Iterable

from debussy.kernel.clock import now
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.lock import locked
from debussy.runtime.notes import UpdateNotes, shipped_text, tag_reader
from debussy.runtime.service import Restart, Runtime, lived
from debussy.runtime.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3
from debussy.runtime.update import UPSTREAM, UpdateCheck, Updates, releases, remote_tags


def upstream(settings: Settings) -> str:
    return settings.env.get("DEBUSSY_UPSTREAM") or UPSTREAM


def wire(
    ledger: Ledger,
    settings: Settings,
    *,
    tags: Callable[[str], Iterable[str]] = remote_tags,
    clock: Callable[[], str] = now,
    running: str = "",
    notes: Callable[[], str] = shipped_text,
    notes_at: Callable[[str], str] | None = None,
    alive: Callable[[int], bool] = lived,
) -> Runtime:
    """The runtime on the ledger and the settings: the instance's channel, Debussy's repository (`tags`
    reads its versions: `git ls-remote` here, any list in the tests), the cycle's files in the runtime's folder. `running`: the version updates are counted from
    (default: Debussy's own, its package's; the tests fix one, so that they do not move with each version). `notes`: the text of the
    notes file (`notes.toml` of the package here, any text in the tests); `notes_at(version)`: the same file at the tag of a version above the
    one that runs (the upstream's, through the module Git, here; None in the tests that read none). `alive(pid)`: whether a process lives
    (`os.kill(pid, 0)` here; the tests play it), asked of the `start` that DEBUSSY_START_PID names."""
    channel = settings.instance.channel if settings.instance else "stable"
    updates = Updates(releases(upstream(settings), running=running or debussy_version(), channel=channel, tags=tags), clock=clock)
    pyproject = settings.instance.folder / "pyproject.toml" if settings.instance else None
    cycle = Cycle(settings.runtime, clock=clock)
    return Runtime(
        ledger,
        settings.home,
        updates,
        cycle,
        pyproject=pyproject,
        backups=settings.runtime / "backups",
        clock=clock,
        notes=notes,
        notes_at=notes_at
        if notes_at is not None
        else tag_reader(upstream(settings), settings.runtime / "notes-cache")
        if tags is remote_tags
        else None,
        running=running or debussy_version(),
        start=int(pid) if (pid := settings.env.get("DEBUSSY_START_PID", "")).isdigit() else None,
        alive=alive,
    )


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "UPSTREAM",
    "Cycle",
    "Phase",
    "Restart",
    "Runtime",
    "UpdateCheck",
    "UpdateNotes",
    "locked",
    "upstream",
    "wire",
]
