"""service: `Runtime`, the Debussy that runs for an instance on this host (ADR 0064): what runs, the versions its channel offers, the
instance's mode on this machine, and its restart and update asked of the `debussy start` that runs.

    about()               what runs: Debussy's version, the checkout it runs from and its commit (read once: what runs does not change
                          under a process), and the instance's mode here (`dev`, read each time from the ledger)
    set_dev(dev, caller, checkout=)
                          the instance runs here as a dev instance, from `checkout` (default: the one this Debussy runs from), or (False)
                          in production. The Director's alone, kept in the ledger, applied at once (it goes, ADR 0064 D2)
    updates(fresh=False)  the versions of Debussy above the running one, as the mode counts them (its published tags, or a dev
                          instance's commits): the last check, or one now when `fresh` or none is known
    last()                the last check that answered, or None: nothing here touches the network
    phase()               where the restart and update cycle is (`cycle.Phase`)
    restart()             ask the `debussy start` that runs to restart
    update(version=None)  ask it to update Debussy and restart on the new code. A checkout updates by its commits (`version` is
                          invalid there); an installed Debussy updates to `version`, one its channel offers above the one that runs
                          (default: the last), by moving the pin its instance's repository holds (ADR 0064 D4): refused when there is
                          none to move (NOT_PINNED) or nothing to update to (UP_TO_DATE)
    repin(version)        the first step of an installed Debussy's update, which `debussy start` takes: the ledger copied (ADR 0064 D6),
                          the pin moved to `version`; a `Pin`, which puts it back (`undo`) when a later step fails
    publish(version)      its last step, once up on the new version: the pin committed and pushed through the module Git, what that
                          says returned; it raises what refused it, the cycle then saying so (`Cycle.pin_failed`)

Who may ask a restart or an update is the instance's to say: the runtime names no one (ADR 0064 D1, D7)."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from debussy.git import publish_pin
from debussy.git import run as run_git
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.instance import debussy_version
from debussy.kernel.sqlite import Ledger
from debussy.kernel.views import View
from debussy.runtime import backup, pin
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.pin import Pin
from debussy.runtime.store import RuntimeStore
from debussy.runtime.update import By, UpdateCheck, Updates, head


class RuntimeView(View):
    """What runs on this host for the instance."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    commit: str | None = None  # the commit of that checkout (its short hash); None: installed, or git does not answer there
    dev: Path | None = None  # the instance runs here as a dev instance, from this checkout of Debussy; None: in production


class Restart(View):
    asked_at: str


class Runtime:
    def __init__(
        self,
        ledger: Ledger,
        checkout: Path | None,
        updates: Mapping[By, Updates],
        cycle: Cycle,
        *,
        bare: bool = False,
        git: Callable[..., str] = run_git,
        folder: Path | None = None,
        backups: Path = Path("backups"),
        publish: Callable[[Path, str], str] = publish_pin,
    ):
        """`bare`: Debussy runs for no instance (its own tests): it has no mode, and nothing to update. `folder`: the instance's
        repository, where its pin is; `backups`: where the ledger is kept before an update; `publish`: how the pin is committed and pushed (the module Git's)."""
        self._store, self._lock, self._ledger = RuntimeStore(ledger), ledger.lock, ledger
        self._checkout, self._updates, self._cycle, self._bare, self._git = checkout, updates, cycle, bare, git
        self._folder, self._backups, self._publish = folder, backups, publish
        self._about: RuntimeView | None = None

    def about(self) -> RuntimeView:
        if self._about is None:
            self._about = RuntimeView(debussy=debussy_version(), checkout=self._checkout, commit=head(self._checkout, git=self._git))
        return self._about.model_copy(update={"dev": self._dev()})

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
        if self._bare:
            return Restart(asked_at=self._cycle.ask("update"))
        if self._checkout is not None:
            if version:
                raise invalid("BY_COMMITS", "ce Debussy tourne depuis un checkout : il se met à jour par ses commits, pas par une version")
            return Restart(asked_at=self._cycle.ask("update"))
        folder = self._need_folder()
        if pin.read(folder) is None:
            raise refused(
                "NOT_PINNED", f"{folder / 'pyproject.toml'} n'épingle pas debussy-cli par un tag : il n'y a pas de version à y changer"
            )
        offered = self.updates().behind
        if not offered:
            raise refused("UP_TO_DATE", "Debussy est à jour : le canal de l'instance n'offre rien au-dessus de la version qui tourne")
        target = (version or offered[-1]).removeprefix("v")
        if target not in offered:
            raise invalid("BAD_VERSION", f"{target} : le canal offre {', '.join(offered)}, au-dessus de la version qui tourne")
        return Restart(asked_at=self._cycle.ask("update", target))

    def repin(self, version: str) -> Pin:
        folder = self._need_folder()
        with self._lock:
            backup.save(self._ledger.db, self._backups, debussy_version())
        return pin.rewrite(folder, version)

    def publish(self, version: str) -> str:
        return self._publish(self._need_folder(), version)

    def _need_folder(self) -> Path:
        if self._folder is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml), donc aucune épingle")
        return self._folder

    def _dev(self) -> Path | None:
        if self._bare:  # Debussy runs for no instance: it has no mode
            return None
        with self._lock:
            return self._store.runs_from()

    def _now(self) -> Updates:
        """The updates as the mode counts them now: the commits of Debussy's checkout for a dev instance, else its tags."""
        return self._updates["tag" if self._dev() is None else "commit"]
