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
    taken(runtime, kind); failed(runtime, why); settled(runtime, debussy)
                                              # `debussy start` records how a restart or an update goes (`<runtime>/RESTARTED`),
    last_restart(runtime)                     # which the state reads
    create(folder, name, product, settings, dev=False)
                                              # a new instance: its debussy.toml, a pyproject.toml that pins this Debussy
    about(definition, checkout)               # what `keeper.about()` says, without a ledger (`debussy instance show`)
    restart_file(runtime)                     # the file `debussy start` watches to restart
    keeper.update(caller)                     # the Director asks the `debussy start` that runs to update Debussy and restart
    update_file(runtime)                      # the file `debussy start` watches to update (pull, sync), then run the new code

Behind it: scaffold.py (a new instance's files), icon.py (its icon as the console changes it, the favicon drawn from it), update.py (the versions: tags of Debussy's repository, or commits of its
checkout), product.py (the Product answers or not), upkeep.py (the instance's sessions and its restart), attention.py (what waits for the
Director, pure), service.py (`Keeper`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from debussy.agent import Agents
from debussy.instance.attention import Attention, Change
from debussy.instance.product import ProductCheck, remote_head
from debussy.instance.scaffold import Created
from debussy.instance.scaffold import init as _init
from debussy.instance.service import About, Keeper, about
from debussy.instance.update import UPSTREAM, UpdateCheck, Updates, commits, releases, remote_tags, run_git
from debussy.instance.upkeep import (
    ROLE,
    Restart,
    Restarted,
    Upkeep,
    UpkeepState,
    failed,
    last_restart,
    restart_file,
    settled,
    taken,
    update_file,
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


def create(folder: Path, name: str, product: str, settings: Settings, *, dev: bool = False) -> Created:
    """A new instance in `folder`, pinned to the Debussy that runs: its published version, or with `dev` its checkout."""
    return _init(folder, name, product, debussy=debussy_version(), upstream=upstream(settings), checkout=settings.home if dev else None)


__all__ = [
    "ROLE",
    "UPSTREAM",
    "About",
    "Attention",
    "Change",
    "Created",
    "Keeper",
    "ProductCheck",
    "Restart",
    "Restarted",
    "UpdateCheck",
    "UpkeepState",
    "about",
    "create",
    "failed",
    "last_restart",
    "restart_file",
    "settled",
    "taken",
    "update_file",
    "upstream",
    "wire",
]
