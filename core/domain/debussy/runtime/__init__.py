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
    runtime.phase(); runtime.restart(); runtime.update(version)
                                            # where the cycle is; a restart or an update asked of the `debussy start` that runs
    runtime.repin(sync, version=None)       # an installed Debussy's update: the ledger copied, the instance's pin moved to `version` (default:
                                            # the newest its channel offers), `sync` run; all undone if `sync` fails
    runtime.publish(version)                # once up on the new version: its pin committed and pushed (the module Git), never merged
    Cycle(folder)                           # the cycle's files, the half `debussy start` runs: take, fail, settle, phase
    runtime.serve()                         # this Debussy inscribed in the ledger as its engine (root, version, commit): `init_ledger` does it
    own(settings, code)                     # refused (NOT_ITS_DEBUSSY) a session whose CLI, `code`, is not under the root of the engine the
                                            # ledger names, version equal or not; read as a plain file, never migrating: the Director is free
    upstream(settings)                      # Debussy's repository, where its versions are published, and that a new instance pins

Behind it: update.py (the versions: tags of Debussy's repository, or commits of its checkout), pin.py (the version the instance's
pyproject.toml pins, read and moved: pure), cycle.py (the restart and update cycle: its files and their order, and an update's stages),
backup.py (the ledger kept before an update), store.py (the engine that serves the ledger, in it: SCHEMA_V2; SCHEMA_V3 drops the former mode table), service.py (`Runtime`).

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from debussy.git import publish_pin
from debussy.git import run as run_git
from debussy.kernel.clock import now
from debussy.kernel.errors import refused
from debussy.kernel.instance import debussy_build, debussy_version
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.runtime.cycle import Cycle, Phase
from debussy.runtime.service import Restart, Runtime
from debussy.runtime.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, read_engine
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
    """The runtime on the ledger and the settings: the instance's channel, Debussy's repository (`tags`
    reads its versions: `git ls-remote` here, any list in the tests; `git` reads the commits of Debussy's checkout, a debt that goes with the update by commits), the cycle's files in the runtime's folder. `running`: the version updates are counted from
    (default: Debussy's own, its package's; the tests fix one, so that they do not move with each version). `publish` commits and pushes
    the pin of the instance's repository (the module Git's)."""
    channel = settings.instance.channel if settings.instance else "stable"
    updates: dict[By, Updates] = {
        "tag": Updates(releases(upstream(settings), running=running or debussy_version(), channel=channel, tags=tags), clock=clock),
        "commit": Updates(commits(settings.home, channel=channel, git=git), clock=clock),
    }
    pyproject = settings.instance.folder / "pyproject.toml" if settings.instance else None
    cycle = Cycle(settings.runtime, clock=clock)
    return Runtime(
        ledger, settings.home, updates, cycle, pyproject=pyproject, backups=settings.runtime / "backups", clock=clock, publish=publish
    )


def own(settings: Settings, code: Path) -> None:
    """Refused (NOT_ITS_DEBUSSY) when a session is declared (DEBUSSY_SESSION_ID), the ledger names its engine and `code`, a file of the
    Debussy that runs, is not under that engine's root: a branch's CLI shares a version with the instance's, not its code, and may not
    know the ledger. A guard against a mistake, never a boundary (ADR 0018). Passes without a session, an engine or a ledger."""
    if not settings.env.get("DEBUSSY_SESSION_ID") or (engine := read_engine(settings.ledger)) is None:
        return
    here = code.resolve()
    if engine.root.resolve() in here.parents:
        return
    mine, commit = debussy_build()
    named = f"{engine.version} ({engine.commit})" if engine.commit else engine.version
    this = f"{mine} ({commit})" if commit else mine
    raise refused(
        "NOT_ITS_DEBUSSY",
        f"ce CLI n'est pas le Debussy qui sert ce ledger : celui-ci est en version {this}, dans {here} ; "
        f"le ledger est servi par la version {named}, dans {engine.root}",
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
    "own",
    "upstream",
    "wire",
]
