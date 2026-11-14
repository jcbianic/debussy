"""service: `Keeper`, the instance as Debussy acts on it from its edges. One object for the console, the gateway and the CLI; behind
it, the instance's versions (`update`), its upkeep (`upkeep`: its session, its restart) and its mode on this machine (`store`).

    about()             which Debussy runs (its version, the checkout it runs from and its commit, whether the console may update
                        it), for which instance (None: bare), its state's folder, read once: what runs does not change under a
                        process; the instance's mode on this machine (`dev`: the checkout it runs from, or None), read
                        each time from the ledger; and how its extensions loaded (ADR 0057)
    set_dev(dev, caller, checkout=)
                        the instance runs on this machine as a dev instance, from `checkout` (default: the one this Debussy runs
                        from), or (False) in production: every `debussy` command for it then runs Debussy from that checkout
                        (`debussy_cli.relay`), and its updates are that checkout's commits; else the pin's, its published versions.
                        The Director's alone, kept in the ledger, applied at once (no restart)
    check()             the versions of Debussy above the running one, checked now (and kept): its published tags, or for a dev
                        instance the commits of its checkout's branch
    known()             the last check of that kind, or one now when none is known (the gateway checks on its own, at start and every 6 h)
    state()             the instance's sessions, the definition as its file says it now and what a restart would
                        change, a restart asked and how the last one went, the pause, the Product's last check, and what waits for the
                        Director (`attention`, computed from all of it and the last update check: nothing here touches the network)
    product()           whether the Product answers, checked now (`git ls-remote`, a few seconds) and kept for `state`
    icon()              the file of the instance's icon (`icon` in its definition), inside its folder
    favicon()           the favicon drawn from that icon (an SVG: the icon on a white tile)
    set_icon(content)   the Director's new icon, from the console: written over the declared one when of the same kind, else beside
                        it (or `icon.<kind>` when none is declared) and named in `debussy.toml`, which a restart then applies
    start(text, caller) a new session of the instance, its first message the brief and the text
    posts()             the Instance Master's post, each agent that holds it, its weight, its share and the one on duty (ADR 0042):
                        what the Organisation and an agent's page show
    shortcuts()         the console's shortcuts the instance chooses, as its file says them now (read at each ask: no restart)
    set_shortcuts(chosen)
                        the Director's shortcuts, written in `debussy.toml` (its `[shortcuts]` tables), as the file now says them
    start_shortcuts(text, commands, caller)
                        a new session of the instance on its shortcuts: told their grammar, the console's commands and their keys
    verify()            after an update, a new session of the instance told to check that the boards and their cards came up whole
    restart(caller)     ask the `debussy start` that runs to restart
    update(caller)      ask the `debussy start` that runs to update Debussy's checkout (pull, sync) and restart on the new code; the
                        Director's alone; refused to an installed Debussy, which an update moves to another published version"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from pydantic import computed_field

from debussy.agent import AgentPost
from debussy.instance import icon as icons
from debussy.instance import shortcuts as keys
from debussy.instance.attention import attention
from debussy.instance.product import ProductCheck, reach, remote_head
from debussy.instance.shortcuts import ConsoleCommand, Shortcuts
from debussy.instance.store import InstanceStore
from debussy.instance.update import By, UpdateCheck, Updates, head, run_git
from debussy.instance.upkeep import Restart, Upkeep, UpkeepState
from debussy.kernel.caller import DIRECTOR, Caller
from debussy.kernel.clock import now
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.extension import Extension
from debussy.kernel.instance import FILE, Instance, debussy_version, read
from debussy.kernel.sqlite import Ledger
from debussy.kernel.views import View
from debussy.session import Told


class About(View):
    """What runs: Debussy's version, and the instance it runs for (None: Debussy runs bare, as for its own tests), in which mode."""

    debussy: str
    checkout: Path | None = None  # Debussy runs from this checkout (a dev instance, or Debussy's own work); None: installed
    commit: str | None = None  # the commit of that checkout (its short hash); None: installed, or git does not answer there
    instance: Instance | None
    runtime: Path | None = None  # the instance's state (its Data: the ledger, the runs' files), out of its repository
    claude_dir: Path | None = None  # Claude Code's folder for this instance: its login (one account per instance) and its transcripts
    dev: Path | None = None  # the instance runs on this machine as a dev instance, from this checkout of Debussy (its mode, in the
    # ledger, not in its definition); None: in production
    extensions: tuple[Extension, ...] = ()  # the extensions the instance declares, and how each loaded (loaded, off, absent, failed: why)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def updatable(self) -> bool:
        """The console may update this Debussy (`Keeper.update`): it runs for an instance, from a checkout."""
        return self.instance is not None and self.checkout is not None


def chosen_shortcuts(instance: Instance | None) -> Shortcuts:
    """The console's shortcuts the instance chooses, as its file says them now; none when Debussy runs bare."""
    return keys.read(instance.folder) if instance is not None else Shortcuts()


class Keeper:
    def __init__(
        self,
        ledger: Ledger,
        definition: Instance | None,
        checkout: Path | None,
        updates: Mapping[By, Updates],
        upkeep: Upkeep,
        *,
        runtime: Path | None = None,
        claude_dir: Path | None = None,
        ls: Callable[[str], str] = remote_head,
        git: Callable[..., str] = run_git,
        clock: Callable[[], str] = now,
        extensions: Callable[[], tuple[Extension, ...]] = lambda: (),
    ):
        self._extensions = extensions
        self.definition, self._checkout, self._updates, self._upkeep = definition, checkout, updates, upkeep
        self._store, self._lock = InstanceStore(ledger), ledger.lock
        self._runtime, self._claude_dir, self._ls, self._git, self._clock = runtime, claude_dir, ls, git, clock
        self._product: ProductCheck | None = None  # the Product's last check
        self._about: About | None = None  # what runs, read once

    def about(self) -> About:
        if self._about is None:
            self._about = About(
                debussy=debussy_version(),
                checkout=self._checkout,
                commit=head(self._checkout, git=self._git),
                instance=self.definition,
                runtime=self._runtime,
                claude_dir=self._claude_dir,
            )
        return self._about.model_copy(update={"dev": self._dev(), "extensions": self._extensions()})

    def set_dev(self, dev: bool, caller: Caller = DIRECTOR, *, checkout: Path | None = None) -> About:
        self._need()
        if caller.kind == "session":
            raise refused("DIRECTOR_ONLY", "seul le Directeur change le mode de l'instance sur cette machine")
        at = None
        if dev:
            if (at := checkout or self._checkout) is None:
                raise not_found(
                    "NO_CHECKOUT", "ce Debussy est installé : une instance de dev tourne depuis un checkout, nommez-le (--checkout)"
                )
            at = at.resolve()
            if not (at / "core" / "pyproject.toml").is_file():
                raise invalid("BAD_CHECKOUT", f"{at} : pas un checkout de Debussy (aucun core/pyproject.toml)")
        with self._lock, self._store.transaction():
            self._store.set_runs_from(at)
        return self.about()

    def check(self) -> UpdateCheck:
        return self._now().check()

    def known(self) -> UpdateCheck:
        return self._now().known()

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
            budget_held=st.budget_held,
            budget_recomputed=st.budget_recomputed,
            queue_held=st.queue_held,
            update=self._now().last,
            product=self._product,
            unfilled=self._upkeep.unfilled(),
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

    def verify(self) -> Told:
        return self._upkeep.verify()

    def posts(self) -> list[AgentPost]:
        return self._upkeep.posts()

    def shortcuts(self) -> Shortcuts:
        return chosen_shortcuts(self.definition)

    def set_shortcuts(self, chosen: dict[str, list[str]]) -> Shortcuts:
        return keys.write(self._need().folder, chosen)

    def start_shortcuts(self, text: str, commands: list[ConsoleCommand], caller: Caller = DIRECTOR) -> Told:
        subject = keys.brief(commands, keys.read(self._need().folder))
        return self._upkeep.start(text, caller, subject=subject, topic="Les raccourcis clavier")

    def restart(self, caller: Caller = DIRECTOR) -> Restart:
        return self._upkeep.restart(caller)

    def _dev(self) -> Path | None:
        if self.definition is None:  # bare, Debussy runs for no instance: it has no mode
            return None
        with self._lock:
            return self._store.runs_from()

    def _now(self) -> Updates:
        """The updates as the instance counts them now: the commits of Debussy's checkout for a dev instance, else its tags."""
        return self._updates["tag" if self._dev() is None else "commit"]

    def _need(self) -> Instance:
        if self.definition is None:
            raise not_found("NO_INSTANCE", "Debussy tourne nu : aucune instance n'est définie (debussy.toml)")
        return self.definition

    def update(self, caller: Caller = DIRECTOR) -> Restart:
        if self.definition is not None and self._checkout is None:
            raise refused("INSTALLED", "Debussy est installé, pas tiré d'un checkout : sa mise à jour change la version épinglée (à venir)")
        return self._upkeep.update(caller)
