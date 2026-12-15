"""service: `Runtime`, the Debussy that runs for an instance on this host (ADR 0064): what runs, the versions its channel offers, the
and its restart and update asked of the `debussy start` that runs.

    about()               what runs: Debussy's version, the checkout it runs from and its commit, the version the instance pins (read
                          once: what runs does not change under a process), and the ledger's schema version (`ledger`, read each time, another Debussy may have migrated the file) beside
                          the one this code reads up to (`reads`)
    serve()               the Debussy that runs says so in the ledger (its root, version, commit, the time): `build.init_ledger` calls it,
                          at each start and restart, so a session's CLI can tell whether it is this one (`debussy.runtime.own`)
    updates(fresh=False)  the versions of Debussy above the running one, as its channel counts them (its published
                          tags): the last check, or one now when `fresh` or none is known
    last()                the last check that answered, or None: nothing here touches the network
    phase()               where the restart and update cycle is (`cycle.Phase`)
    stamp()               where the cycle's files stand, by `stat` alone: what the instance's stamp holds of them, so that the console
                          reads the phase again when it may have moved (ADR 0087, amended)
    restart()             ask the `debussy start` that runs to restart
    update(version=None, agreed=False)
                          ask it to update Debussy and restart on the new code: its pin moved to `version`, one its channel offers above the running one (BAD_VERSION), by
                          default the newest (`agreed`: the version a merge pinned, taken as it is: the merge was the agreement); REFUSED from a checkout (FROM_CHECKOUT, ADR 0064 D2), to an installed Debussy with no pin (NO_PIN), or up to date (UP_TO_DATE). The
                          version rides on the request, and on the cycle's record for the console to show
    pin()                 the version the instance's pyproject.toml pins now (`about().pinned` is read once): None when it pins no tag
    follow(sync)          an installed Debussy's update to the pin a merge moved: the ledger copied, `sync` run; the pin is not written
    repin(folder, lock, version=None)
                          an installed Debussy's update, first step: the instance's pin moved to `version` (default: the newest its channel
                          offers, or the one that runs: a way out) in the `pyproject.toml` of `folder`, the draft's (ADR 0064 D4 amended, card 331), and its lock made by
                          `lock(folder)`, which the caller provides; a lock that fails puts both files back as they were. Nothing is
                          committed or pushed here: the draft is published, then the alignment follows the pin

Who may ask a restart or an update is the instance's to say: the runtime names no one (ADR 0064 D1, D7)."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable
from pathlib import Path

from pydantic import Field

from debussy.kernel.clock import now
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.instance import debussy_build, debussy_version
from debussy.kernel.sqlite import Ledger
from debussy.kernel.views import View
from debussy.runtime import backup
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.notes import UpdateNotes, parse, select, version
from debussy.runtime.pin import CLI, NOT_PINNED, pinned, pins, repinned
from debussy.runtime.store import Engine, RuntimeStore
from debussy.runtime.update import UpdateCheck, Updates, head, key


def lived(pid: int) -> bool:
    """Whether the process `pid` lives (a signal 0: it sends nothing)."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _discordant(text: str) -> list[str]:
    found = pins(text)
    return sorted(name for name, tag in found.items() if name != CLI and tag != found.get(CLI))


class RuntimeView(View):
    """What runs on this host for the instance."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (Debussy's own work: its tests); None: installed
    commit: str | None = None  # the commit of that checkout (its short hash); None: installed, or git does not answer there
    pinned: str | None = None  # the version of Debussy the instance pins (its pyproject.toml's tag); None: no tag, or no instance
    discordant: list[str] = Field(
        default_factory=list
    )  # the `debussy-*` sources whose tag differs from `debussy-cli`'s: a pin that did not move whole
    ledger: int = (
        0  # the schema version of the ledger's file now: above `reads`, a newer Debussy migrated it; below, an older copy replaced it
    )
    reads: int = 0  # the schema version this code reads up to


class Restart(View):
    asked_at: str


class Repin(View):
    """The instance's pin moved: from `before` to `after`."""

    before: str
    after: str


class Runtime:
    def __init__(
        self,
        ledger: Ledger,
        checkout: Path | None,
        updates: Updates,
        cycle: Cycle,
        *,
        pyproject: Path | None = None,
        backups: Path = Path("backups"),
        clock: Callable[[], str] = now,
        notes: Callable[[], str] = lambda: "",
        notes_at: Callable[[str], str] | None = None,
        running: str = "",
        start: int | None = None,
        alive: Callable[[int], bool] = lived,
    ):
        """`pyproject`: the instance's `pyproject.toml`, where it pins Debussy; None: Debussy runs for no instance (its own tests): it
        has no mode, and nothing to update. `backups`: where the ledger is kept before an update."""
        self._store, self._lock, self._ledger = RuntimeStore(ledger), ledger.lock, ledger
        self._backups, self._clock = backups, clock
        self._checkout, self._updates, self._cycle, self._pyproject = checkout, updates, cycle, pyproject
        self._bare = pyproject is None
        self._about: RuntimeView | None = None
        self._notes, self._notes_at, self._running = notes, notes_at, running or debussy_version()
        self._start, self._alive = start, alive

    def about(self) -> RuntimeView:
        if self._about is None:
            self._about = RuntimeView(
                debussy=self._running,
                checkout=self._checkout,
                commit=head(self._checkout),
                pinned=pinned(self._pin_file()),
                discordant=_discordant(self._pin_file()),
                reads=self._ledger.latest,
            )
        return self._about.model_copy(update={"ledger": self._ledger.version})

    def pin(self) -> str | None:
        """The version the instance's `pyproject.toml` pins now (`about().pinned` is read once, for what runs): None when it pins no tag."""
        return pinned(self._pin_file())

    def serve(self) -> None:
        """Inscribe this Debussy as the ledger's engine: its code's root (the checkout, or the environment it is installed in), its
        version and commit. A restart or an update writes it again; the root of an update in place does not move."""
        root = (self._checkout or Path(sys.prefix)).resolve()
        engine = Engine(root, *debussy_build(), self._clock())
        with self._lock, self._store.transaction():
            self._store.set_engine(engine)

    def updates(self, fresh: bool = False) -> UpdateCheck:
        return self._updates.check() if fresh else self._updates.known()

    def last(self) -> UpdateCheck | None:
        return self._updates.last

    def notes(self, since: str | None = None, until: str | None = None) -> UpdateNotes:
        """What the versions above `since` (default: the running one) and up to `until` (default: the newest of the channel, the running one
        when it does not answer) ask of the instance. The notes are the package's up to the running version; above it they are read in the file of the
        tag of `until` (`notes_at`), and `partial` says what could not be read."""
        running = version(self._running)
        start = version(since) if since else running
        if until:
            end = version(until)
        else:
            try:
                end = max(
                    self._updates.known().latest or running, running, key=key
                )  # a running version above the channel's newest is its own end
            except DomainError:
                end = running
        text, unread = self._notes(), ""
        if key(end) > key(running):  # a version above the one that runs: its notes are in its tag's file, not in this package
            try:
                if self._notes_at is None:
                    raise not_found("NO_READER", "aucune lecture de tag")
                text = self._notes_at(end)
            except DomainError as e:
                unread = f"les notes au-dessus de {running} ne se lisent pas au tag de {end} ({e.why}) : lues jusqu'à {running}, pas jusqu'à {end}"
        found = select(parse(text), start, end)
        return UpdateNotes(running=running, since=start, until=end, notes=found, partial=unread)

    def taker(self) -> bool:
        """Whether something takes the requests (update, restart, publication): the `debussy start` that launched this gateway lives. True when
        none is named (the CLI at a terminal, a gateway started by hand: the CLI decides alone)."""
        return self._start is None or self._alive(self._start)

    def phase(self) -> Phase:
        return self._cycle.phase()

    def stamp(self) -> str:
        return self._cycle._stamp()

    def restart(self) -> Restart:
        return Restart(asked_at=self._cycle._ask("restart"))

    def update(self, version: str | None = None, *, agreed: bool = False) -> Restart:
        if self._checkout is not None:
            raise refused("FROM_CHECKOUT", "ce Debussy tourne depuis un checkout : il ne se met pas à jour (ADR 0064 D2)")
        if self._bare:
            return Restart(asked_at=self._cycle._ask("update"))
        if pinned(self._pin_file()) is None:
            raise refused("NO_PIN", NOT_PINNED)
        target = version.removeprefix("v") if agreed and version else self._target(version)  # a merge was the agreement: no channel check
        return Restart(asked_at=self._cycle._ask("update", target))

    def repin(self, folder: Path, lock: Callable[[Path], object], version: str | None = None) -> Repin:
        if self._checkout is not None:
            raise refused("FROM_CHECKOUT", "ce Debussy tourne depuis un checkout : il ne se met pas à jour (ADR 0064 D2)")
        if self._pyproject is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        if pinned(self._pin_file()) is None:
            raise refused("NO_PIN", NOT_PINNED)
        after = (
            version.removeprefix("v") if version and version.removeprefix("v") == self._updates.known().running else self._target(version)
        )
        file, locked = folder / self._pyproject.name, folder / "uv.lock"
        text = file.read_text()
        if (before := pinned(text)) is None:
            raise refused("NO_PIN", NOT_PINNED)
        lock_before = locked.read_bytes() if locked.exists() else None
        file.write_text(repinned(text, after))
        try:
            lock(folder)
        except BaseException:  # a lock that fails, an interrupt: the draft as it was, nothing to publish
            file.write_text(text)
            if lock_before is None:
                locked.unlink(missing_ok=True)
            else:
                locked.write_bytes(lock_before)
            raise
        return Repin(before=before, after=after)

    def follow(self, sync: Callable[[], object]) -> str:
        """An installed Debussy's update when the pin was moved by a merge (ADR 0064 D5, card 331): the ledger copied, `sync` run, the version
        the pin says returned. The pin is followed as it is written: the merge was the agreement (no channel check), and the file is never
        written, so a `sync` that fails restores nothing. REFUSED `NO_PIN` when the pin is no tag (a commit has no version)."""
        if self._pyproject is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        if (version := pinned(self._pin_file())) is None:
            raise refused("NO_PIN", NOT_PINNED)
        with self._lock:
            backup.save(self._ledger.db, self._backups, debussy_version())
        self._about = None  # the pin it says is not the one it read
        sync()
        return version

    def _pin_file(self) -> str:
        """The instance's `pyproject.toml` as it is now; empty when there is none (no instance, or a file it does not have)."""
        try:
            return self._pyproject.read_text() if self._pyproject is not None else ""
        except OSError:
            return ""

    def _newest(self) -> str:
        """The newest version the channel offers above the running one, as the last check says it (or one now); UP_TO_DATE when none."""
        known = self._updates.known()
        if not known.behind or known.latest is None:
            raise refused("UP_TO_DATE", f"Debussy {known.running} est à jour : son canal n'offre rien au-dessus")
        return known.latest

    def _target(self, version: str | None) -> str:
        """The version an update goes to: `version` when the channel offers it above the running one (BAD_VERSION), else the newest."""
        if not version:
            return self._newest()
        wanted = version.removeprefix("v")
        offered = self._updates.known().behind
        if wanted not in offered:
            raise invalid("BAD_VERSION", f"{wanted} : le canal offre {', '.join(offered) or 'rien'}, au-dessus de la version qui tourne")
        return wanted
