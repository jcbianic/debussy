"""runtime: the Debussy that runs for an instance on this host (ADR 0064; a module, not a brick: it names none, nor the instance,
which reads it). Its version, the versions its channel offers, the instance's mode on this machine (`SCHEMA_V1`), its restart and
update cycle. Nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`, `debussy.schema`, the
instance's module):

    from debussy.runtime import Runtime, wire
    runtime = wire(ledger, settings)        # `Debussy.runtime`, wired by `debussy.build`
    runtime.about()                         # RuntimeView: Debussy's version, its checkout and commit, the mode here (`dev`)
    runtime.set_dev(dev, caller, checkout=) # the instance runs here as a dev instance, from a checkout, or in production
    runtime.updates(fresh=False)            # UpdateCheck: the versions above the running one (the gateway checks at start and every 6 h)
    runtime.last()                          # the last check that answered, or None
    runtime.phase(); runtime.restart(); runtime.update(version)
                                            # where the cycle is; a restart or an update asked of the `debussy start` that runs
    runtime.repin(sync, version=None)       # an installed Debussy's update: the ledger copied, the instance's pin moved to `version` (default:
                                            # the newest its channel offers), `sync` run; all undone if `sync` fails
    runtime.publish(version)                # once up on the new version: its pin committed and pushed (the module Git), never merged
    Cycle(folder)                           # the cycle's files, the half `debussy start` runs: take, fail, settle, phase
    runs_from(settings)                     # the checkout the instance runs from here, read from the ledger's file without migrating
                                            # it (any Debussy reads it): what `debussy` hands a dev instance's commands over to
    upstream(settings)                      # Debussy's repository, where its versions are published, and that a new instance pins

Behind it: update.py (the versions: tags of Debussy's repository, or commits of its checkout), pin.py (the version the instance's
pyproject.toml pins, read and moved: pure), cycle.py (the restart and update cycle: its files and their order, and an update's stages),
backup.py (the ledger kept before an update), store.py (the mode on this machine, in the ledger), service.py (`Runtime`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from debussy.git import publish_pin
from debussy.git import run as run_git
from debussy.kernel.clock import now
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.service import Restart, Runtime
from debussy.runtime.store import SCHEMA_V1, read_runs_from
from debussy.runtime.update import UPSTREAM, By, UpdateCheck, Updates, commits, releases, remote_tags


def upstream(settings: Settings) -> str:
    return settings.env.get("DEBUSSY_UPSTREAM") or UPSTREAM


def wire(
    ledger: Ledger,
    settings: Settings,
    *,
    tags: Callable[[str], Iterable[str]] = remote_tags,
    git: Callable[..., str] = run_git,
    clock: Callable[[], str] = now,
    running: str = "",
    publish: Callable[[Path, str], Literal["pushed", "unchanged", "none"]] = publish_pin,
) -> Runtime:
    """The runtime on the ledger (the mode on this machine) and the settings: the instance's channel, Debussy's repository (`tags`
    reads its versions: `git ls-remote` here, any list in the tests; `git` reads the commits a dev instance's checkout has to take: a
    debt that goes with the dev mode, ADR 0064 D2), the cycle's files in the runtime's folder. `running`: the version updates are counted from
    (default: Debussy's own, its package's; the tests fix one, so that they do not move with each version). `publish` commits and pushes
    the pin of the instance's repository (the module Git's)."""
    channel = settings.instance.channel if settings.instance else "stable"
    updates: dict[By, Updates] = {
        "tag": Updates(releases(upstream(settings), running=running or debussy_version(), channel=channel, tags=tags), clock=clock),
        "commit": Updates(commits(settings.home, channel=channel, git=git), clock=clock),
    }
    pyproject = settings.instance.folder / "pyproject.toml" if settings.instance else None
    cycle = Cycle(settings.runtime, clock=clock)
    return Runtime(ledger, settings.home, updates, cycle, pyproject=pyproject, backups=settings.runtime / "backups", publish=publish)


def runs_from(settings: Settings) -> Path | None:
    """The checkout of Debussy the instance runs from on this machine (a dev instance); None: production, or Debussy runs bare."""
    return None if settings.instance is None else read_runs_from(settings.ledger)


__all__ = [
    "SCHEMA_V1",
    "UPSTREAM",
    "Cycle",
    "Phase",
    "Restart",
    "Runtime",
    "UpdateCheck",
    "runs_from",
    "upstream",
    "wire",
]
