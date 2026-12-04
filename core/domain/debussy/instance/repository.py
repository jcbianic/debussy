"""repository: where the instance's folder stands against the branch it follows, kept for the console (card 343). Behind `Keeper.repository`.

    InstanceRepository   what a read says: `state` (none | detached | untracked | gone | tracked), the commit, the branch and its
                         upstream, how far behind and ahead, the tracked files modified, the commits to pull (`incoming`), the command
                         that pulls (the module Git's, as it came), and `gap`: behind, ahead, both, or empty: the one rule of the
                         header's pill, written here. Modified files never make a gap.
    Watch(folder, look=position, fetch=…, clock=now)
        .read(fresh)     the folder's position now (a local reading each time); with `fresh` a fetch first, at most one a minute
        .last()          the last position read, from memory: what the attention reads, so `/instance/upkeep` touches no git

A fetch that fails keeps the figures (the remote refs did not move) and says that it failed, and when. All git is the module Git's: this
file receives `look` and `fetch` and runs nothing (`test_the_instance_s_repository_is_read_by_the_module_git_alone`)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from pydantic import Field, computed_field

from debussy.git import Position, position, refresh
from debussy.kernel.clock import now, seconds
from debussy.kernel.views import View

FETCH_EVERY = 60.0  # seconds: a fetch asked sooner than this after the last try is not made

State = Literal["none", "detached", "untracked", "gone", "tracked"]


class Incoming(View):
    commit: str
    subject: str
    when: str


class InstanceRepository(View):
    state: State = "none"
    folder: str = ""
    commit: str = ""
    branch: str = ""
    upstream: str = ""
    behind: int = 0
    ahead: int = 0
    modified: int = 0
    incoming: list[Incoming] = Field(default_factory=list)
    command: str = ""  # the command that pulls, composed by the module Git; the console copies it
    fetched_at: str = ""  # the last fetch that worked (git's FETCH_HEAD)
    checked_at: str = ""  # the last try, worked or not
    failed: str = ""  # why the last try failed; empty when it worked
    read_at: str = ""

    @computed_field  # type: ignore[prop-decorator]
    @property
    def gap(self) -> Literal["", "behind", "ahead", "both"]:
        if self.state != "tracked":
            return ""
        return "both" if self.behind and self.ahead else "behind" if self.behind else "ahead" if self.ahead else ""


def followed(folder: Path) -> bool:
    """The remote refs of the branch the folder follows, fetched without pruning: only remote refs move."""
    return refresh(folder, prune=False, remote=None)


def _state(p: Position) -> State:
    if not p.answered:
        return "none"
    if not p.branch:
        return "detached"
    if not p.upstream:
        return "untracked"
    return "gone" if p.gone else "tracked"


class Watch:
    def __init__(
        self,
        folder: Path,
        *,
        look: Callable[[Path], Position] = position,
        fetch: Callable[[Path], bool] = followed,
        clock: Callable[[], str] = now,
    ):
        self._folder, self._look, self._fetch, self._clock = folder, look, fetch, clock
        self._lock = threading.Lock()
        self._tried, self._failed = "", ""
        self._last = InstanceRepository(folder=str(folder))

    def last(self) -> InstanceRepository:
        return self._last

    def read(self, fresh: bool = False) -> InstanceRepository:
        at = self._clock()
        p = self._look(self._folder)
        if fresh and p.upstream:
            with self._lock:  # decided under the lock, done outside it: a fetch that hangs blocks no other reader
                due = not self._tried or seconds(self._tried, at) >= FETCH_EVERY
                if due:
                    self._tried = at
            if due:
                failed = "" if self._fetch(self._folder) else "the remote did not answer"
                with self._lock:
                    self._failed = failed
                p = self._look(self._folder)
        with self._lock:
            self._last = InstanceRepository(
                state=_state(p),
                folder=str(self._folder),
                commit=p.commit,
                branch=p.branch,
                upstream=p.upstream,
                behind=p.behind,
                ahead=p.ahead,
                modified=p.modified,
                incoming=[Incoming(commit=i.commit, subject=i.subject, when=i.when) for i in p.incoming],
                command=p.pull,
                fetched_at=p.fetched,
                checked_at=self._tried,
                failed=self._failed,
                read_at=at,
            )
            return self._last
