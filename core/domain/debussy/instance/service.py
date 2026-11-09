"""service: `Keeper`, the instance as Debussy acts on it from its edges. One object for the console, the gateway and the CLI; behind
it, the instance's versions (`update`) and its upkeep (`upkeep`: its session, its restart).

    about()             which Debussy runs (its version, the checkout it runs from and its commit, whether the console may update
                        it), for which instance (None: bare), its state's folder; read once: what runs does not change under a process
    check()             the versions of Debussy published above the running one, checked now (and kept)
    known()             the last check, or one now when none is known (the gateway checks on its own, at start and every 6 h)
    state()             the instance's sessions, the definition as its file says it now and what a restart would
                        change, a restart asked and how the last one went, the pause, the Product's last check, and what waits for the
                        Director (`attention`, computed from all of it and the last update check: nothing here touches the network)
    product()           whether the Product answers, checked now (`git ls-remote`, a few seconds) and kept for `state`
    icon()              the file of the instance's icon (`icon` in its definition), inside its folder
    favicon()           the favicon drawn from that icon (an SVG: the icon on a white tile)
    set_icon(content)   the Director's new icon, from the console: written over the declared one when of the same kind, else beside
                        it (or `icon.<kind>` when none is declared) and named in `debussy.toml`, which a restart then applies
    start(text, caller) a new session of the instance, its first message the brief and the text
    shortcuts()         the console's shortcuts the instance chooses, as its file says them now (read at each ask: no restart)
    set_shortcuts(chosen)
                        the Director's shortcuts, written in `debussy.toml` (its `[shortcuts]` tables), as the file now says them
    start_shortcuts(text, commands, caller)
                        a new session of the instance on its shortcuts: told their grammar, the console's commands and their keys
    restart(caller)     ask the `debussy start` that runs to restart
    update(caller)      ask the `debussy start` that runs to update Debussy's checkout (pull, sync) and restart on the new code; the
                        Director's alone; refused to an installed Debussy, which an update moves to another published version"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from pydantic import computed_field

from debussy.instance import icon as icons
from debussy.instance import shortcuts as keys
from debussy.instance.attention import attention
from debussy.instance.product import ProductCheck, reach, remote_head
from debussy.instance.shortcuts import ConsoleCommand, Shortcuts
from debussy.instance.update import UpdateCheck, Updates, head, run_git
from debussy.instance.upkeep import Restart, Upkeep, UpkeepState
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import not_found, refused
from debussy.kernel.instance import FILE, Instance, debussy_version, read
from debussy.kernel.views import View
from debussy.session import Told


class About(View):
    """What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests)."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    commit: str | None = None  # the commit of that checkout (its short hash); None: installed, or git does not answer there
    instance: Instance | None
    runtime: Path | None = None  # the instance's state (its Data: the ledger, the runs' files), out of its repository

    @computed_field  # type: ignore[prop-decorator]
    @property
    def updatable(self) -> bool:
        """The console may update this Debussy (`Keeper.update`): it runs for an instance, from a checkout."""
        return self.instance is not None and self.checkout is not None


def about(
    instance: Instance | None, checkout: Path | None = None, runtime: Path | None = None, *, git: Callable[..., str] = run_git
) -> About:
    return About(debussy=debussy_version(), checkout=checkout, commit=head(checkout, git=git), instance=instance, runtime=runtime)


def chosen_shortcuts(instance: Instance | None) -> Shortcuts:
    """The console's shortcuts the instance chooses, as its file says them now; none when Debussy runs bare."""
    return keys.read(instance.folder) if instance is not None else Shortcuts()


class Keeper:
    def __init__(
        self,
        definition: Instance | None,
        checkout: Path | None,
        updates: Updates,
        upkeep: Upkeep,
        *,
        runtime: Path | None = None,
        ls: Callable[[str], str] = remote_head,
        git: Callable[..., str] = run_git,
        clock: Callable[[], str] = now,
    ):
        self.definition, self._checkout, self._updates, self._upkeep = definition, checkout, updates, upkeep
        self._runtime, self._ls, self._git, self._clock = runtime, ls, git, clock
        self._product: ProductCheck | None = None  # the Product's last check
        self._about: About | None = None  # what runs, read once

    def about(self) -> About:
        if self._about is None:
            self._about = about(self.definition, self._checkout, self._runtime, git=self._git)
        return self._about

    def check(self) -> UpdateCheck:
        return self._updates.check()

    def known(self) -> UpdateCheck:
        return self._updates.known()

    def state(self) -> UpkeepState:
        st = self._upkeep.state()
        waits = attention(
            instance=self.definition,
            updatable=self.about().updatable,
            problem=st.problem,
            changed=st.changes,
            sessions=st.sessions,
            cycle=st.phase,
            paused=st.paused,
            update=self._updates.last,
            product=self._product,
        )
        return st.model_copy(update={"product": self._product, "attention": waits})

    def product(self) -> ProductCheck:
        i = self._need()
        if i.product is None:
            raise not_found("NO_PRODUCT", "l'instance n'a pas de Product (product = \"owner/name\" dans debussy.toml)")
        self._product = reach(i.product, at=self._clock(), ls=self._ls)
        return self._product

    def icon(self) -> Path:
        i = self._need()
        if i.icon is None:
            raise not_found("NO_ICON", "l'instance ne déclare pas d'icône (icon dans debussy.toml)")
        folder = i.folder.resolve()
        path = (folder / i.icon).resolve()
        if not path.is_relative_to(folder) or not path.is_file():
            raise not_found("NO_ICON", f"{i.icon}: aucun fichier de ce nom dans le dossier de l'instance")
        return path

    def favicon(self) -> str:
        return icons.favicon(self.icon().read_bytes())

    def set_icon(self, content: bytes) -> Instance:
        """The definition as its file says it once the icon is written; INVALID for what is no image, or while the file does not read."""
        folder = self._need().folder
        suffix = icons.checked(content)
        name = icons.target(read(folder).icon, suffix)
        text = icons.with_icon((folder / FILE).read_text(), name)
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()):
            raise refused("ICON_OUTSIDE", f"{name} : hors du dossier de l'instance")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        (folder / FILE).write_text(text)
        return read(folder)

    def start(self, text: str = "", caller: Caller = DIRECTOR) -> Told:
        return self._upkeep.start(text, caller)

    def shortcuts(self) -> Shortcuts:
        return chosen_shortcuts(self.definition)

    def set_shortcuts(self, chosen: dict[str, list[str]]) -> Shortcuts:
        return keys.write(self._need().folder, chosen)

    def start_shortcuts(self, text: str, commands: list[ConsoleCommand], caller: Caller = DIRECTOR) -> Told:
        subject = keys.brief(commands, keys.read(self._need().folder))
        return self._upkeep.start(text, caller, subject=subject, topic="Les raccourcis clavier")

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        return self._upkeep.restart(caller)

    def _need(self) -> Instance:
        if self.definition is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        return self.definition

    def update(self, caller: Caller = DIRECTOR) -> Restart:
        if self.definition is not None and self._checkout is None:
            raise refused("INSTALLED", "Debussy est installé, pas tiré d'un checkout : sa mise à jour change la version épinglée (à venir)")
        return self._upkeep.update(caller)
