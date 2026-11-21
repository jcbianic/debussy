"""service: `Runtime`, the Debussy that runs for an instance on this host (ADR 0064): what runs, the versions its channel offers, the
instance's mode on this machine, and its restart and update asked of the `debussy start` that runs.

    about()               what runs: Debussy's version, the checkout it runs from and its commit, the version the instance pins (read
                          once: what runs does not change under a process), and the instance's mode here (`dev`, read each time from the
                          ledger), and the ledger's schema version (`ledger`, read each time, another Debussy may have migrated the file) beside
                          the one this code reads up to (`reads`)
    serve()               the Debussy that runs says so in the ledger (its root, version, commit, the time): `build.init_ledger` calls it,
                          at each start and restart, so a session's CLI can tell whether it is this one (`debussy.runtime.own`)
    set_dev(dev, caller, checkout=)
                          the instance runs here as a dev instance, from `checkout` (default: the one this Debussy runs from), or (False)
                          in production. The Director's alone, kept in the ledger, applied at once (it goes, ADR 0064 D2)
    updates(fresh=False)  the versions of Debussy above the running one, as the mode counts them (its published tags, or a dev
                          instance's commits): the last check, or one now when `fresh` or none is known
    last()                the last check that answered, or None: nothing here touches the network
    phase()               where the restart and update cycle is (`cycle.Phase`)
    restart()             ask the `debussy start` that runs to restart
    update(version=None)  ask it to update Debussy and restart on the new code: its checkout pulled (it has commits, no `version`: BY_COMMITS),
                          or, installed, its pin moved to `version`, one its channel offers above the running one (BAD_VERSION), by
                          default the newest; REFUSED to an installed Debussy with no pin (NO_PIN), or up to date (UP_TO_DATE). The
                          version rides on the request, and on the cycle's record for the console to show
    repin(sync, version=None)
                          an installed Debussy's update, first step: the ledger copied (ADR 0064 D6), the instance's pin moved to
                          `version` (default: the newest its channel offers), then `sync` run (its packages, `uv sync`, and whatever
                          else the caller prepares); whatever stops `sync`, the file is put back as it was and `sync` run again, so that
                          the pin and the packages stay one truth (ADR 0064 D3): before, after. A caller whose later step fails puts
                          the pin back with `repin(sync, before)`
    publish(version)      its last step, once up on the new version: the pin committed and pushed through the module Git, what that
                          says returned; it raises what refused it, the cycle then saying so (`Cycle.pin_failed`)

Who may ask a restart or an update is the instance's to say: the runtime names no one (ADR 0064 D1, D7)."""

from __future__ import annotations

import contextlib
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal

from debussy.git import publish_pin
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.instance import debussy_build, debussy_version
from debussy.kernel.sqlite import Ledger
from debussy.kernel.views import View
from debussy.runtime import backup
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.pin import NOT_PINNED, pinned, repinned
from debussy.runtime.store import Engine, RuntimeStore
from debussy.runtime.update import By, UpdateCheck, Updates, head


class RuntimeView(View):
    """What runs on this host for the instance."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    commit: str | None = None  # the commit of that checkout (its short hash); None: installed, or git does not answer there
    dev: Path | None = None  # the instance runs here as a dev instance, from this checkout of Debussy; None: in production
    pinned: str | None = None  # the version of Debussy the instance pins (its pyproject.toml's tag); None: no tag, or no instance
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
        updates: Mapping[By, Updates],
        cycle: Cycle,
        *,
        pyproject: Path | None = None,
        backups: Path = Path("backups"),
        clock: Callable[[], str] = now,
        publish: Callable[[Path, str], Literal["pushed", "unchanged", "none"]] = publish_pin,
    ):
        """`pyproject`: the instance's `pyproject.toml`, where it pins Debussy; None: Debussy runs for no instance (its own tests): it
        has no mode, and nothing to update. `backups`: where the ledger is kept before an update; `publish`: how the pin is committed and
        pushed (the module Git's)."""
        self._store, self._lock, self._ledger = RuntimeStore(ledger), ledger.lock, ledger
        self._backups, self._publish, self._clock = backups, publish, clock
        self._checkout, self._updates, self._cycle, self._pyproject = checkout, updates, cycle, pyproject
        self._bare = pyproject is None
        self._about: RuntimeView | None = None

    def about(self) -> RuntimeView:
        if self._about is None:
            self._about = RuntimeView(
                debussy=debussy_version(),
                checkout=self._checkout,
                commit=head(self._checkout),
                pinned=pinned(self._pin_file()),
                reads=self._ledger.latest,
            )
        return self._about.model_copy(update={"dev": self._dev(), "ledger": self._ledger.version})

    def serve(self) -> None:
        """Inscribe this Debussy as the ledger's engine: its code's root (the checkout, or the environment it is installed in), its
        version and commit. A restart or an update writes it again; the root of an update in place does not move."""
        root = (self._checkout or Path(sys.prefix)).resolve()
        engine = Engine(root, *debussy_build(), self._clock())
        with self._lock, self._store.transaction():
            self._store.set_engine(engine)

    def set_dev(self, dev: bool, caller: Caller = DIRECTOR, *, checkout: Path | None = None) -> RuntimeView:
        if self._bare:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur change le mode de l'instance sur cette machine")
        at = None
        if dev:
            if (at := checkout or self._checkout) is None:
                raise not_found("NO_CHECKOUT", "ce Debussy est installé : une instance de dev tourne depuis un checkout, qu'il faut nommer")
            at = at.resolve()
            if not (at / "core" / "pyproject.toml").is_file():
                raise invalid("BAD_CHECKOUT", f"{at} : pas un checkout de Debussy (aucun core/pyproject.toml)")
        with self._lock, self._store.transaction():
            self._store.set_runs_from(at)
        return self.about()

    def updates(self, fresh: bool = False) -> UpdateCheck:
        return self._now().check() if fresh else self._now().known()

    def last(self) -> UpdateCheck | None:
        return self._now().last

    def phase(self) -> Phase:
        return self._cycle.phase()

    def restart(self) -> Restart:
        return Restart(asked_at=self._cycle.ask("restart"))

    def update(self, version: str | None = None) -> Restart:
        if self._checkout is not None:
            if version:
                raise invalid("BY_COMMITS", "ce Debussy tourne depuis un checkout : il se met à jour par ses commits, pas par une version")
            return Restart(asked_at=self._cycle.ask("update"))
        if self._bare:
            return Restart(asked_at=self._cycle.ask("update"))
        if pinned(self._pin_file()) is None:
            raise refused("NO_PIN", NOT_PINNED)
        return Restart(asked_at=self._cycle.ask("update", self._target(version)))

    def repin(self, sync: Callable[[], object], version: str | None = None) -> Repin:
        if self._pyproject is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        text = self._pin_file()
        if (before := pinned(text)) is None:
            raise refused("NO_PIN", NOT_PINNED)
        after = version or self._newest()
        with self._lock:
            backup.save(self._ledger.db, self._backups, debussy_version())
        self._pyproject.write_text(repinned(text, after))
        self._about = None  # the pin it says has moved
        try:
            sync()
        except BaseException:  # a step that fails, an interrupt: the pin and the packages back where they were
            self._pyproject.write_text(text)
            self._about = None
            with contextlib.suppress(Exception):
                sync()
            raise
        return Repin(before=before, after=after)

    def publish(self, version: str) -> Literal["pushed", "unchanged", "none"]:
        if self._pyproject is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml), donc aucune épingle")
        return self._publish(self._pyproject.parent, version)

    def _pin_file(self) -> str:
        """The instance's `pyproject.toml` as it is now; empty when there is none (no instance, or a file it does not have)."""
        try:
            return self._pyproject.read_text() if self._pyproject is not None else ""
        except OSError:
            return ""

    def _newest(self) -> str:
        """The newest version the channel offers above the running one, as the last check says it (or one now); UP_TO_DATE when none."""
        known = self._updates["tag"].known()
        if not known.behind or known.latest is None:
            raise refused("UP_TO_DATE", f"Debussy {known.running} est à jour : son canal n'offre rien au-dessus")
        return known.latest

    def _target(self, version: str | None) -> str:
        """The version an update goes to: `version` when the channel offers it above the running one (BAD_VERSION), else the newest."""
        if not version:
            return self._newest()
        wanted = version.removeprefix("v")
        offered = self._updates["tag"].known().behind
        if wanted not in offered:
            raise invalid("BAD_VERSION", f"{wanted} : le canal offre {', '.join(offered) or 'rien'}, au-dessus de la version qui tourne")
        return wanted

    def _dev(self) -> Path | None:
        if self._bare:  # Debussy runs for no instance: it has no mode
            return None
        with self._lock:
            return self._store.runs_from()

    def _now(self) -> Updates:
        """The updates as the mode counts them now: the commits of Debussy's checkout for a dev instance, else its tags."""
        return self._updates["tag" if self._dev() is None else "commit"]
