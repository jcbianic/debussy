"""update: is a newer Debussy there to take (ADR 0015 D4, D7; ADR 0064). Behind `Runtime.updates`.

What a version is depends on the runtime's mode on this machine:

- a published version is a tag `vX.Y.Z` of Debussy's repository (`releases`): the published ones are read (`git ls-remote`, nothing
  is fetched into any checkout) and compared, as numbers, with the version that runs (its package's); a runtime on the `nightly`
  channel counts the nightlies too, tags `vX.Y.Z-nightly.N` (its package `X.Y.Z.devN`), each below its `X.Y.Z` (ADR 0015, C1, C2);
- a dev instance runs Debussy from its checkout (its mode on this machine, `Runtime.set_dev`; it goes, ADR 0064 D2), and a `git pull` there is its update
  (`commits`): the commits of the
  branch the checkout follows that it does not hold yet, fetched (`git fetch`: its remote branches only, never its work tree), oldest
  first, a version being a commit's short hash.

    updates = Updates(releases(source, running=debussy_version(), channel="stable"))     # or Updates(commits(checkout))
    updates.check()      # UpdateCheck(by="tag", running="0.1.0", latest="0.3.0", behind=["0.2.0", "0.3.0"], …); NOT_FOUND when unreachable
    tagged("0.2.0.dev3") # "0.2.0-nightly.3": a version of the package as its tag says it, the words every check speaks
    updates.last         # the last check that answered, kept (the gateway checks on its own, at start and then every few hours)
    updates.known()      # the last check, or one now when none is known
    head(checkout)       # the commit the checkout is at (its short hash, `debussy.git.head`), or None: what `RuntimeView.commit` says

The repository is read through one function: `tags(url) -> versions` (`remote_tags` on this machine); a dev instance's commits, through
`git(checkout, *args) -> output` (`run_git`, the module Git's: a debt that goes with the dev mode, ADR 0064 D2); any other in the tests."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Literal

from pydantic import computed_field

from debussy.git import head as git_head
from debussy.git import run as run_git
from debussy.git import tags as git_tags
from debussy.kernel.clock import now
from debussy.kernel.errors import not_found
from debussy.kernel.instance import Channel, tagged
from debussy.kernel.views import View

UPSTREAM = "https://github.com/jcbianic/debussy.git"
RELEASE = re.compile(r"v(\d+\.\d+\.\d+(?:-nightly\.\d+)?)")  # the tag of a published version, or of a nightly
# A version as its tag or its package says it; a checkout above its tag (`+2.g0fed43a`) counts as that tag: what it holds above, no tag has.
NUMBERS = re.compile(r"(\d+)\.(\d+)\.(\d+)(?:(?:-nightly\.|\.dev)(\d+))?(?:\+[0-9a-z.]+)?")

By = Literal["tag", "commit"]


class UpdateCheck(View):
    by: By  # what a version is: a published tag vX.Y.Z, or (a dev instance) a commit of the checkout's branch
    channel: Channel  # the tags the instance takes: the published versions (stable), or the nightlies too
    running: str
    latest: str | None  # the highest version published, or the head of the branch; None: none yet
    behind: list[str]  # the versions above the running one, oldest first
    source: str  # Debussy's repository, or the branch the checkout follows (`origin/v5`)
    checked_at: str

    @computed_field  # type: ignore[prop-decorator]
    @property
    def up_to_date(self) -> bool:
        return not self.behind


Look = Callable[[str], UpdateCheck]  # a check, made now, at the time it is given


def key(v: str) -> tuple[int, ...]:
    """A version's place: as numbers, a nightly `X.Y.Z-nightly.N` (or `X.Y.Z.devN`) below its `X.Y.Z`, above the one before."""
    m = NUMBERS.fullmatch(v)
    if m is None:
        raise ValueError(f"not a version: {v!r}")
    x, y, z, n = m.groups()
    return (int(x), int(y), int(z), 0, int(n)) if n is not None else (int(x), int(y), int(z), 1, 0)


def is_nightly(v: str) -> bool:
    return key(v)[3] == 0


def versions(tags: Iterable[str]) -> list[str]:
    """The versions among a repository's tags (`vX.Y.Z`, `vX.Y.Z-nightly.N`), in their order; other tags are none."""
    return [m.group(1) for t in tags if (m := RELEASE.fullmatch(t))]


def remote_tags(url: str) -> list[str]:
    """The versions Debussy's repository at `url` publishes, asked of it now (`debussy.git.tags`)."""
    return versions(git_tags(url))


def head(checkout: Path | None) -> str | None:
    """The short hash of the commit the checkout is at; None: no checkout (installed), or git does not answer there."""
    return None if checkout is None else git_head(checkout)


def releases(source: str, *, running: str, channel: Channel = "stable", tags: Callable[[str], Iterable[str]] = remote_tags) -> Look:
    """The tags of Debussy's repository `source` above the version that runs: its published versions `vX.Y.Z`, and on the `nightly`
    channel its nightlies too (ADR 0015, C1)."""
    running = tagged(running)

    def look(at: str) -> UpdateCheck:
        published = sorted({v for v in tags(source) if channel == "nightly" or not is_nightly(v)}, key=key)
        behind = [v for v in published if key(v) > key(running)]
        latest = published[-1] if published else None
        return UpdateCheck(by="tag", channel=channel, running=running, latest=latest, behind=behind, source=source, checked_at=at)

    return look


def commits(checkout: Path | None, *, channel: Channel = "stable", git: Callable[..., str] = run_git) -> Look:
    """The commits of the branch Debussy's checkout follows that it does not hold yet (what a `git pull` there would bring)."""

    def look(at: str) -> UpdateCheck:
        if checkout is None:
            raise not_found(
                "NO_CHECKOUT",
                "une instance de dev se met à jour par les commits du checkout de Debussy, et ce Debussy est installé : "
                "arrêtez-le et relancez-le (debussy stop, debussy start), il tournera depuis le checkout que nomme son registre",
            )
        branch = git(checkout, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}")
        git(checkout, "fetch", "--quiet")
        behind = git(checkout, "log", "--reverse", "--format=%h", "HEAD..@{upstream}").split()
        running, latest = git_head(checkout), git_head(checkout, "@{upstream}")
        if running is None or latest is None:
            raise not_found("UPSTREAM", f"{checkout}: git ne dit pas où en est le checkout")
        return UpdateCheck(by="commit", channel=channel, running=running, latest=latest, behind=behind, source=branch, checked_at=at)

    return look


class Updates:
    def __init__(self, look: Look, *, clock: Callable[[], str] = now):
        self._look, self._clock = look, clock
        self.last: UpdateCheck | None = None

    def check(self) -> UpdateCheck:
        self.last = self._look(self._clock())
        return self.last

    def known(self) -> UpdateCheck:
        return self.last or self.check()
