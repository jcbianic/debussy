"""instance: what Debussy does for the instance it runs for (ADR 0015). Not a brick: every brick runs for the instance, which owns
no table; its definition (`debussy.toml`, read by `Settings`) is in the kernel (`debussy.kernel.instance`). Everything else is here,
and nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`):

    from debussy.instance import Keeper, wire, create
    keeper = wire(settings, sessions)         # `Debussy.instance`, wired by `debussy.build`
    keeper.about()                            # which Debussy runs, for which instance
    keeper.check()                            # the versions of Debussy above the running one: its published tags, or, for a dev
                                              # instance (`dev = true`), the commits its checkout's branch holds and it does not
    keeper.known()                            # the last check (the gateway checks at start and every 6 h), or one now
    keeper.state(); keeper.tell(text, caller); keeper.restart(caller)
                                              # the instance's session (role `instance`) and the restart (`<runtime>/RESTART`)
    create(folder, name, product, settings, dev=False)
                                              # a new instance: its debussy.toml, a pyproject.toml that pins this Debussy
    about(definition, checkout)               # what `keeper.about()` says, without a ledger (`debussy instance show`)
    restart_file(runtime)                     # the file `debussy start` watches to restart
    keeper.update(caller)                     # the Director asks the `debussy start` that runs to update Debussy and restart
    update_file(runtime)                      # the file `debussy start` watches to update (pull, sync), then run the new code

Behind it: scaffold.py (a new instance's files), update.py (the versions: tags of Debussy's repository, or commits of its
checkout), upkeep.py (the instance's
session and its restart), service.py (`Keeper`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path

from debussy.instance.scaffold import Created
from debussy.instance.scaffold import init as _init
from debussy.instance.service import About, Keeper, about
from debussy.instance.update import UPSTREAM, UpdateCheck, Updates, commits, releases, remote_tags, run_git
from debussy.instance.upkeep import ROLE, Restart, Upkeep, UpkeepState, restart_file, update_file
from debussy.kernel.clock import now
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.session import Sessions


def upstream(settings: Settings) -> str:
    return settings.env.get("DEBUSSY_UPSTREAM") or UPSTREAM


def wire(
    settings: Settings,
    sessions: Sessions,
    *,
    tags: Callable[[str], Iterable[str]] = remote_tags,
    git: Callable[..., str] = run_git,
    clock: Callable[[], str] = now,
    running: str = "",
) -> Keeper:
    """The instance's module on the settings: its definition, Debussy's repository (`tags` reads its versions: `git ls-remote` here,
    any list in the tests; for a dev instance, `git` reads the commits of Debussy's checkout), the instance's sessions. `running`: the
    version updates are counted from (default: Debussy's own, its package's; the tests fix one, so that they do not move with each
    version)."""
    if settings.instance is not None and settings.instance.dev:
        look = commits(settings.home, git=git)
    else:
        look = releases(upstream(settings), running=running or debussy_version(), tags=tags)
    updates = Updates(look, clock=clock)
    upkeep = Upkeep(sessions, settings.instance, settings.runtime, clock=clock)
    return Keeper(settings.instance, settings.home, updates, upkeep)


def create(folder: Path, name: str, product: str, settings: Settings, *, dev: bool = False) -> Created:
    """A new instance in `folder`, pinned to the Debussy that runs: its published version, or with `dev` its checkout."""
    return _init(folder, name, product, debussy=debussy_version(), upstream=upstream(settings), checkout=settings.home if dev else None)


__all__ = [
    "ROLE",
    "UPSTREAM",
    "About",
    "Created",
    "Keeper",
    "Restart",
    "UpdateCheck",
    "UpkeepState",
    "about",
    "create",
    "restart_file",
    "update_file",
    "upstream",
    "wire",
]
