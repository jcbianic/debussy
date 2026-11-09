"""instance: what Debussy does for the instance it runs for (ADR 0015). Not a brick: every brick runs for the instance, which owns
no table; its definition (`debussy.toml`, read by `Settings`) is in the kernel (`debussy.kernel.instance`). Everything else is here,
and nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`):

    from debussy.instance import Keeper, wire, create
    keeper = wire(settings, sessions, agents)  # `Debussy.instance`, wired by `debussy.build`
    keeper.about()                            # which Debussy runs (its version; from a checkout, its commit), for which instance
    keeper.check()                            # the versions of Debussy above the running one: its published tags, or, for a dev
                                              # instance (`dev = true`), the commits its checkout's branch holds and it does not
    keeper.known()                            # the last check (the gateway checks at start and every 6 h), or one now
    keeper.state(); keeper.start(text, caller); keeper.restart(caller)
                                              # the instance's subjects (agents of role `instance`, under its master), the restart (`<runtime>/RESTART`);
                                              # the state also says what waits for the Director (`attention`)
    keeper.product()                          # whether the Product answers, checked now
    keeper.icon()                             # the file of the instance's icon
    keeper.favicon()                          # the favicon drawn from it (an SVG)
    keeper.set_icon(content)                  # the Director's new icon, written in the instance's folder and named in debussy.toml
    keeper.shortcuts(); keeper.set_shortcuts(chosen); keeper.start_shortcuts(text, commands, caller)
                                              # the console's shortcuts the instance chooses (`[shortcuts]` in debussy.toml, read at
                                              # each ask: no restart), written by the Director, or edited by a session of the instance
    chosen_shortcuts(definition)              # what `keeper.shortcuts()` says, without a ledger (`debussy instance show`)
    Cycle(runtime)                            # the restart and update cycle `debussy start` and the Upkeep share, which owns its files
                                              # (RESTART, UPDATE, RESTARTED): ask, take, fail, settle, and `phase()`, which the state carries
    create(folder, name, product, settings, dev=False, git_init=False)
                                              # a new instance: its debussy.toml, a pyproject.toml that pins this Debussy, a repository
                                              # (a new or empty folder; else if `git_init`); `entries(folder)` counts what it holds,
                                              # `inside_checkout(folder, settings)` says where `create` refuses
    about(definition, checkout)               # what `keeper.about()` says, without a ledger (`debussy instance show`)
    keeper.update(caller)                     # the Director asks the `debussy start` that runs to update Debussy and restart

Behind it: scaffold.py (a new instance's files), icon.py (its icon as the console changes it, the favicon drawn from it), update.py (the versions: tags of Debussy's repository, or commits of its
checkout), product.py (the Product answers or not), shortcuts.py (the console's shortcuts the instance chooses: their grammar, their tables), cycle.py (the restart and update cycle: its files and their order), upkeep.py (the instance's sessions and its restart), attention.py (what waits for the
Director, pure), service.py (`Keeper`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from debussy.agent import Agents
from debussy.instance.attention import Attention, Change
from debussy.instance.cycle import Cycle, Phase
from debussy.instance.product import ProductCheck, remote_head
from debussy.instance.scaffold import Created
from debussy.instance.scaffold import entries as _entries
from debussy.instance.scaffold import in_checkout as _in_checkout
from debussy.instance.scaffold import init as _init
from debussy.instance.service import About, Keeper, about, chosen_shortcuts
from debussy.instance.shortcuts import ConsoleCommand, Shortcuts
from debussy.instance.update import UPSTREAM, UpdateCheck, Updates, commits, releases, remote_tags, run_git
from debussy.instance.upkeep import (
    ROLE,
    Restart,
    Upkeep,
    UpkeepState,
)
from debussy.kernel.clock import now
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.session import Sessions


def upstream(settings: Settings) -> str:
    return settings.env.get("DEBUSSY_UPSTREAM") or UPSTREAM


def wire(
    settings: Settings,
    sessions: Sessions,
    agents: Agents,
    *,
    tags: Callable[[str], Iterable[str]] = remote_tags,
    git: Callable[..., str] = run_git,
    ls: Callable[[str], str] = remote_head,
    clock: Callable[[], str] = now,
    running: str = "",
) -> Keeper:
    """The instance's module on the settings: its definition, Debussy's repository (`tags` reads its versions: `git ls-remote` here,
    any list in the tests; `git` reads Debussy's checkout: the commit that runs, and for a dev instance the commits to take; `ls` asks
    the Product for its head), the instance's sessions and agents. `running`: the version updates are counted from (default: Debussy's own, its
    package's; the tests fix one, so that they do not move with each version)."""
    if settings.instance is not None and settings.instance.dev:
        look = commits(settings.home, git=git)
    else:
        look = releases(upstream(settings), running=running or debussy_version(), tags=tags)
    updates = Updates(look, clock=clock)
    upkeep = Upkeep(sessions, agents, settings.instance, settings.runtime, clock=clock, paused=settings.paused)
    return Keeper(settings.instance, settings.home, updates, upkeep, runtime=settings.runtime, ls=ls, git=git, clock=clock)


def create(folder: Path, name: str, product: str, settings: Settings, *, dev: bool = False, git_init: bool = False) -> Created:
    """A new instance in `folder`, pinned to the Debussy that runs: its published version, or with `dev` its checkout, and a
    repository when the folder was new or empty, or `git_init`. Refused in Debussy's checkout (INVALID `IN_CHECKOUT`); a dev
    instance needs one (NOT_FOUND `NO_CHECKOUT`)."""
    return _init(
        folder, name, product, debussy=debussy_version(), upstream=upstream(settings), home=settings.home, dev=dev, git_init=git_init
    )


def inside_checkout(folder: Path, settings: Settings) -> bool:
    """Whether `folder` is in Debussy's checkout: what a caller asks before offering to create an instance there (`create` refuses it)."""
    return _in_checkout(folder, settings.home)


def entries(folder: Path) -> int:
    """How many entries a folder holds (0 when it does not exist): what a caller asks before offering `git_init`."""
    return _entries(folder)


__all__ = [
    "ROLE",
    "UPSTREAM",
    "About",
    "Attention",
    "Change",
    "ConsoleCommand",
    "Created",
    "Cycle",
    "Keeper",
    "Phase",
    "ProductCheck",
    "Restart",
    "Shortcuts",
    "UpdateCheck",
    "UpkeepState",
    "about",
    "chosen_shortcuts",
    "create",
    "entries",
    "inside_checkout",
    "upstream",
    "wire",
]
