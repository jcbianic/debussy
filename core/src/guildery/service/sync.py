"""sync: push the Guildery's main to origin (proposal 2026-10-05-d1), every 6 h by guildery-sync.timer, by hand to push now.

  run()   under the landings' lock (runtime/land.lock, waited for `wait` seconds at most: never a push mid-landing), fetch
          origin's main; when it is not an ancestor of main (the remote diverged, or main is behind it) write nothing but the
          event sync.refused and tell the Director; when there is nothing to push do nothing; else push main (and only main,
          never forced, never a pull, merge or rebase: improve-* branches and the home's uncommitted work stay here) and
          record sync.ok (commits pushed, old, new).
          A lock timeout, a failed fetch or push is sync.failed (step, code, first line of stderr) and the Director is told;
          the next pass catches up. It never raises: the outcome is the Result.

The repository (`git`), the files (`store`, the lock) and the events (`ledger`) are the ports; `tell` sends a line to the
Director; `sleep` and `monotonic` are injected so a test never waits.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Callable

from pathlib import Path

from guildery.repository.git import Git, GitError
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger
from guildery.service.notify import Notify

LOCK = "runtime/land.lock"
POLL_S = 0.2


@dataclass(frozen=True)
class Result:
    """`kind`: ok (pushed), current (nothing to push), refused (diverged), failed. `message`: the line for the caller
    (stdout for ok, stderr for the others; "" for current)."""
    kind: str
    message: str = ""


class NotFound(RuntimeError):
    """The home has no main worktree to push from: the message is the line for the caller (git's own words when it failed)."""

    def __init__(self, message: str):
        super().__init__(message)


class Sync:
    @classmethod
    def open(cls, home: Path | str, tell: Callable[[str], None] | None = None) -> "Sync":
        """The real thing for the repository `home` is a worktree of: the pushes and events are the MAIN worktree's, whichever
        worktree this runs from (`NotFound` when there is none); the Director is told through bin/notify unless `tell` says."""
        try:
            common = Git(home).read("rev-parse", "--path-format=absolute", "--git-common-dir")
        except GitError as e:
            raise NotFound(e.stderr.strip()) from e
        if not common.endswith("/.git"):
            raise NotFound(f"sync: no main worktree at {common}")
        main = Path(common[: -len("/.git")])
        settings, store = Settings.load(main), StateStore(main)

        def notify(text: str) -> None:
            try:
                (tell or Notify.open(main).send)(text)
            except Exception:   # a notice never fails the sync
                pass

        return cls(Git(main), store, Ledger(store, settings, home=main), notify, wait=settings.number("SYNC_LOCK_WAIT_S", 300))

    def __init__(self, git: Git, store: StateStore, ledger: Ledger, tell: Callable[[str], None], *, wait: float = 300,
                 sleep: Callable[[float], None] = time.sleep, monotonic: Callable[[], float] = time.monotonic):
        self._git, self._store, self._ledger, self._tell = git, store, ledger, tell
        self._wait, self._sleep, self._monotonic = wait, sleep, monotonic

    def run(self) -> Result:
        deadline = self._monotonic() + self._wait
        while True:
            with self._store.lock(LOCK, wait=False) as held:
                if held:
                    return self._locked()
            if self._monotonic() >= deadline:
                return self._fail(1, "lock", f"runtime/land.lock held for {self._wait:g}s by a landing")
            self._sleep(POLL_S)

    def _locked(self) -> Result:
        g = self._git
        try:
            g.fetch("+refs/heads/main:refs/remotes/origin/main")
        except GitError as e:
            return self._fail(e.returncode, "fetch", e.stderr or str(e))
        try:
            old = g.read("rev-parse", "refs/remotes/origin/main")
        except GitError:
            return self._fail(1, "fetch", "no refs/remotes/origin/main after the fetch")
        try:
            new = g.read("rev-parse", "refs/heads/main")
        except GitError:
            return self._fail(1, "main", "no local main")
        ahead, behind = int(g.read("rev-list", "--count", f"{old}..{new}")), int(g.read("rev-list", "--count", f"{new}..{old}"))
        try:
            g.read("merge-base", "--is-ancestor", old, new)
        except GitError:
            # The remote moved on its own: never force, never pull; the Director reconciles.
            self._ledger.record("sync.refused", reason="diverged", ahead=ahead, behind=behind, old=old, new=new)
            self._tell(f"bin/sync : origin/main a divergé de main (main : {ahead} devant, {behind} derrière) — rien poussé, "
                       "jamais de force. À réconcilier à la main dans la home (git fetch, puis rebase ou merge, puis bin/sync).")
            return Result("refused", f"sync: refused: origin/main diverged from main ({ahead} ahead, {behind} behind); nothing pushed")
        if ahead <= 0:
            return Result("current")
        refusal = g.push("refs/heads/main", "main", expect=None)
        if refusal is not None:
            return self._fail(getattr(refusal, "returncode", 1), "push", str(refusal))
        self._ledger.record("sync.ok", commits=ahead, old=old, new=new)
        return Result("ok", f"sync: pushed {ahead} commit(s) to origin/main, {old[:7]} → {new[:7]}")

    def _fail(self, code: int, step: str, stderr: str) -> Result:
        line = next((x for x in stderr.splitlines() if x.strip()), "")[:300]
        self._ledger.record("sync.failed", step=step, code=code, stderr=line)
        self._tell(f"bin/sync : main non poussé vers origin ({step} échoué, code {code}) : {line} — rien de perdu, "
                   "le passage suivant (toutes les 6 h) rattrape.")
        return Result("failed", f"sync: {step} failed ({code}): {line}")
