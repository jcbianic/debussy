"""update: is a newer Debussy published, and (later) taking it (ADR 0015 D4, D7). Not a brick: it acts on what runs, not in it.

A version of Debussy is a tag `vX.Y.Z` of its repository. `check` reads the published ones (`git ls-remote`, nothing is fetched into
any checkout) and compares them, as numbers, with the version that runs (its package's):

    updates = wire(settings)
    updates.check()      # UpdateCheck(running="0.1.0", latest="0.3.0", behind=["0.2.0", "0.3.0"], …); NOT_FOUND when unreachable

The repository is read through one function, `tags(url) -> versions`: `remote_tags` on this machine, any list in the tests.

DEBUSSY_UPSTREAM   Debussy's repository, where its versions are published (default: UPSTREAM)"""

from __future__ import annotations

import re
import subprocess
from collections.abc import Callable, Iterable

from pydantic import BaseModel, computed_field

from debussy.kernel.clock import now
from debussy.kernel.errors import not_found
from debussy.kernel.instance import debussy_version
from debussy.kernel.settings import Settings

UPSTREAM = "https://github.com/jcbianic/debussy.git"
TIMEOUT = 20.0
RELEASE = re.compile(r"refs/tags/v(\d+\.\d+\.\d+)$")


class UpdateCheck(BaseModel):
    running: str
    latest: str | None  # the highest version published; None: none yet
    behind: list[str]  # the versions published above the running one, oldest first
    source: str
    checked_at: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def up_to_date(self) -> bool:
        return not self.behind


def key(v: str) -> tuple[int, ...]:
    return tuple(int(n) for n in v.split("."))


def parse_tags(ls_remote: str) -> list[str]:
    """The release versions in `git ls-remote --tags` output (`<sha>\trefs/tags/vX.Y.Z`), in its order; other tags are not releases."""
    return [m.group(1) for line in ls_remote.splitlines() if (m := RELEASE.search(line.strip()))]


def remote_tags(url: str) -> list[str]:
    try:
        r = subprocess.run(["git", "ls-remote", "--tags", "--refs", url], capture_output=True, text=True, timeout=TIMEOUT, check=False)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise not_found("UPSTREAM", f"{url}: {e}") from None
    if r.returncode != 0:
        raise not_found("UPSTREAM", f"{url}: {(r.stderr.strip().splitlines() or ['git ls-remote failed'])[-1]}")
    return parse_tags(r.stdout)


class Updates:
    def __init__(self, source: str, *, running: str, tags: Callable[[str], Iterable[str]] = remote_tags, clock: Callable[[], str] = now):
        self.source, self.running = source, running
        self._tags, self._clock = tags, clock

    def check(self) -> UpdateCheck:
        published = sorted(set(self._tags(self.source)), key=key)
        behind = [v for v in published if key(v) > key(self.running)]
        latest = published[-1] if published else None
        return UpdateCheck(running=self.running, latest=latest, behind=behind, source=self.source, checked_at=self._clock())


def wire(settings: Settings) -> Updates:
    return Updates(settings.env.get("DEBUSSY_UPSTREAM") or UPSTREAM, running=debussy_version())
