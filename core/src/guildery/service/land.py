"""land: land one Guildery branch into main (AGENTS.md § Procedure), one at a time, under main's judge. The port of bin/land
(ported from the former bash script): the same steps, messages, events and exit codes.

    land = Land.open(home)
    code = land.land("improve-42")      # 0 landed · 1 refused before anything · 2 rebase conflict · 3 a check failed · 4 the
                                        # home's work clashes · 5 a unit inactive after the restart: reverted
    land.full_suite("improve-42", sha)  # step 8, started by a landing or by due(): the whole suite on main's tip
    land.due()                          # bin/land --due: starts it when the waiting landings are due (the tick calls it)
    land.status()                       # the last landing events, the lock, the suites waiting

The steps of `land(slug)`:
  1. lock runtime/land.lock, waiting LAND_LOCK_WAIT_S (300; 0: not at all) at most; then main aligned on origin/main (pulled; diverged or ahead of origin: 1)
  2. rebase the branch on main in its worktree (--reapply-cherry-picks: a landing reverted comes back); a conflict: aborted, the files listed (2). The branch then becomes ONE commit
     (`git commit-tree` of its tip's tree on main: the first subject, "(+N commits)", every subject in the body)
  3. syntax checks of the touched files (bash -n, compile, node --check, JSON); 3b. `bin/test --fast <touched files>` in the
     worktree, run again once if a signal killed it; its count is recorded in land.ok, never judged (the tests may evolve)
  3d. core/console2/ touched (its gateway and docs apart): `bin/console2 build` into core/console2/.output.new before the merge (3)
  4. land that one squash commit through origin (a PR GitHub squash-merges, then main is pulled) in the home, setting aside only the touched files the home has modified (clash: 4, nothing merged)
  5. the new build in place (the old kept as .output.old), the units that run the changed code restarted (responder,
     gateway, console2), LAND_SETTLE_S (3) later judged active; one inactive: the landing reverted through a PR too (origin/main, then pulled), the old
     build back, restarted again (5). A unit not running before the merge is neither restarted nor judged.
  6. the worktree removed, then the branch (update-ref -d at its tip: it is not merged, only squashed)  7. event land.ok / land.refused  8. a fast test run: the landing joins runtime/land-unverified.json; the whole suite runs once in the background on
     main's tip when LAND_FULL_BATCH (5) landings wait or the oldest has waited LAND_FULL_MAX_WAIT_S (1200 s), green empties the
     list, red keeps it (its suspects named in land.full_failed); LAND_FULL_SUITE=0: never

Never resets, never forces (`repository.checkout` refuses it). The ports: `git` (Checkout), `store` (events and locks),
`services` (the host's units), `sleep`, `monotonic`, `spawn` (the background suite), `env` (LAND_* settings).
"""
from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Mapping, Optional, TextIO

from guildery.repository.checkout import Checkout
from guildery.repository.git import Git
from guildery.repository.state_store import EVENTS_DIR, StateStore
from guildery.service import _land_batch as batch
from guildery.service import _land_deploy as deploy
from guildery.service._land_checks import check_files, failure_lines, one_line, tests_counted
from guildery.service._land_ctx import Landing, Refused, Services, busy, flat, held, run_merged
from guildery.service._land_full import run_full
from guildery.service._land_marker import Marker, active as active_landings
from guildery.service._land_merge import Stash, clashes, flat_clashes, touched_dirty
from guildery.service._land_remote import ship
from guildery.service._land_services import UnitsServices

__all__ = ["Land", "NotFound", "active_landings", "home_of"]


class NotFound(RuntimeError):
    """No main worktree: the message is the line for the caller."""


def home_of(tree: "Path | str") -> Path:
    """The repository's main worktree, whichever worktree `tree` is."""
    common = Checkout(tree).out("rev-parse", "--path-format=absolute", "--git-common-dir")
    if not common:
        raise NotFound(f"land: {tree} is not in a git repository")
    if not common.endswith("/.git"):
        raise NotFound(f"land: no main worktree at {common}")
    return Path(common[: -len("/.git")])


def _spawn_detached(home: Path, slug: str, sha: str) -> None:
    log = home / "runtime/land-full/runs.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "ab") as f:
        subprocess.Popen([str(home / "bin/land"), "--full-suite", slug, sha], stdin=subprocess.DEVNULL, stdout=f, stderr=f,
                         start_new_session=True, close_fds=True)


class Land:
    @classmethod
    def open(cls, tree: "Path | str", **kw) -> "Land":
        """The landing door of the repository `tree` belongs to (its home is the main worktree)."""
        return cls(home_of(tree), **kw)

    def __init__(self, home: "Path | str", *, git: Optional[Checkout] = None, store: Optional[StateStore] = None,
                 services: "Optional[Callable[[], Services]]" = None, sleep: Callable[[float], None] = time.sleep,
                 monotonic: Callable[[], float] = time.monotonic, clock: Callable[[], float] = time.time, spawn: "Optional[Callable[[str, str], None]]" = None,
                 env: "Optional[Mapping[str, str]]" = None, out: Optional[TextIO] = None, err: Optional[TextIO] = None):
        import os
        self.home = Path(home)
        self._git = git or Checkout(self.home)
        self._store = store or StateStore(self.home)
        self._services = services or UnitsServices
        self._sleep, self._monotonic, self._clock = sleep, monotonic, clock
        self._spawn = spawn or (lambda slug, sha: _spawn_detached(self.home, slug, sha))
        self._env = dict(os.environ if env is None else env)
        self._out, self._err = out, err
        self._marker = None

    # ------------------------------------------------------------------ public

    def land(self, slug: str) -> int:
        ld = self._landing(slug)
        try:
            with Marker(self.home, slug) as self._marker:   # runtime/landing/<slug>: « queued » until the lock is held, then « running »
                return self._land(ld)
        except Refused as r:
            print(f"land {slug}: refused ({r.reason}): {r.message}", file=ld.err, flush=True)
            ld.event("land.refused", r.reason, r.message)
            return r.code

    def full_suite(self, slug: str, sha: str) -> int:
        """Step 8, the whole suite on the landed commit `sha` (started by a landing, never by hand). Always 0: the outcome is an event."""
        run_full(self._landing(slug), sha, self._monotonic)
        return 0

    def due(self) -> int:
        """`bin/land --due`, idempotent (the tick may call it every pass): starts the whole suite in the background when
        LAND_FULL_BATCH landings wait or the oldest has waited LAND_FULL_MAX_WAIT_S, and none runs. Always 0."""
        if self._env.get("LAND_FULL_SUITE", "1") != "0":
            ld = self._landing("batch")
            if self._start_full_if_due(ld):
                ld.say("a whole suite is due: it runs in the background (runtime/land-full/, event land.full_ok or land.full_failed)")
        return 0

    def status(self) -> dict:
        """What is going on: `lock` (a landing holds runtime/land.lock), `last` (the last land.ok / land.refused / land.full_*
        events, one each), `full_suites` (the worktrees of whole suites still running)."""
        last: dict = {}
        for day in sorted((self.home / EVENTS_DIR).glob("*.jsonl")):
            for line in day.read_text(errors="replace").splitlines():
                if '"land.' in line:
                    try:
                        ev = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(ev, dict) and str(ev.get("kind", "")).startswith("land."):
                        last[ev["kind"]] = ev
        with self._store.lock("runtime/land.lock", wait=False) as free:
            pass
        return {"lock": not free, "last": last, "unverified": batch.load(self._store),
                "full_suites": sorted(p.name for p in (self.home / ".worktrees").glob("land-full-*"))}

    # ----------------------------------------------------------------- private

    def _landing(self, slug: str) -> Landing:
        return Landing(slug=slug, home=self.home, store=self._store, git=self._git, services=self._services, sleep=self._sleep,
                       env=self._env, out=self._out or sys.stdout, err=self._err or sys.stderr)

    def _land(self, ld: Landing) -> int:
        slug, home, g = ld.slug, self.home, self._git
        if not (slug and slug != "main" and g.ok("check-ref-format", "--branch", slug)):
            raise ld.refuse(1, "usage", f"not a landable branch name: {slug}")
        if not g.ok("rev-parse", "-q", "--verify", f"refs/heads/{slug}"):
            raise ld.refuse(1, "usage", f"no branch {slug}")

        # 1. One landing at a time.
        raw = self._env.get("LAND_LOCK_WAIT_S", "300")
        wait = int(raw) if raw.lstrip("-").isdigit() else 0
        with held(self._store, "runtime/land.lock", max(wait, 0), self._sleep, self._monotonic) as got:
            if not got:
                raise ld.refuse(1, "lock", f"another landing held runtime/land.lock for {wait}s; rerun later")
            self._marker.running()
            with contextlib.ExitStack() as stack:   # released on every way out of the landing
                return self._locked(ld, stack)

    def _locked(self, ld: Landing, stack: contextlib.ExitStack) -> int:
        slug, home, g = ld.slug, self.home, self._git
        wt = self._worktree_of(slug)
        if wt is None:
            raise ld.refuse(1, "worktree", f"branch {slug} has no worktree")
        if wt.resolve() == home.resolve():
            raise ld.refuse(1, "worktree", f"branch {slug} is checked out in the home")
        if g.out("symbolic-ref", "-q", "--short", "HEAD") != "main":
            raise ld.refuse(1, "home", "the home is not on main")
        w = ld.git_of(wt)
        if busy(g):
            raise ld.refuse(1, "home", "the home has a merge, rebase, revert or conflict in progress")
        if busy(w):
            raise ld.refuse(1, "worktree", f"{wt} has a merge, rebase, revert or conflict in progress")
        # main must be origin/main before the rebase: what another instance landed is pulled, a local lead is refused.
        why = Git(home, exe=g.exe).follow("main")
        if not why and g.out("rev-parse", "main") != g.out("rev-parse", "origin/main"):
            why = "main is ahead of origin/main"
        if why:
            raise ld.refuse(4 if "fast-forward" in why else 1, "origin", f"{why}; main must equal origin/main before a landing (bin/sync)")
        dirty_wt = w.out("status", "--porcelain", "--untracked-files=all")
        if dirty_wt:
            raise ld.refuse(1, "worktree", f"uncommitted changes in {wt} (commit them): {flat(dirty_wt)}")
        old = g.out("rev-parse", "main")
        if g.ok("merge-base", "--is-ancestor", slug, "main"):
            raise ld.refuse(1, "nothing", f"no commit of {slug} is missing from main")

        # 2. Rebase on main, in the worktree.
        a = w.run("rebase", "--reapply-cherry-picks", "main")   # a patch landed, then reverted, comes back; the plain rebase drops it
        if a.code:
            conflicted = w.out("diff", "--name-only", "--diff-filter=U")
            if busy(w):
                w.run("rebase", "--abort")
            conflicted = conflicted or (a.out + a.err).rstrip("\n")
            ld.raw_err(conflicted)
            raise ld.refuse(2, "conflict", f"rebase on main conflicts in: {flat(conflicted)}; resolve in {wt} "
                                           f"(git rebase --reapply-cherry-picks main), commit, rerun bin/land {slug}")
        if g.ok("diff", "--quiet", "main", slug):
            raise ld.refuse(1, "nothing", f"{slug} changes nothing against main once rebased (its commits cancel out)")
        tip = g.out("rev-parse", f"refs/heads/{slug}")
        subjects = [x for x in g.out("log", "--reverse", "--format=%s", f"{old}..{tip}").split("\n") if x]
        # The branch lands as ONE commit on main: the tip's tree on top of `old` (git merge --squash would refuse a staged
        # index of the home and sweep it in).
        n = len(subjects)
        sq = g.out("commit-tree", f"{tip}^{{tree}}", "-p", old, "-m", subjects[0] + (f" (+{n - 1} commits)" if n > 1 else ""),
                   *(["-m", "\n".join(subjects)] if n > 1 else []))
        if not sq:
            raise ld.refuse(1, "merge", f"could not make the squash commit of {slug}")
        new = sq
        ld.commits = g.out("log", "--reverse", "--format=%h", f"{old}..{new}")
        ld.files = g.out("diff", "--name-only", "--no-renames", old, new)
        files = [f for f in ld.files.split("\n") if f]
        ld.say(f"rebased on main, {n} commit(s) squashed into one, {len(files)} file(s)")

        # 3. Checks on the touched files, as they will land.
        passed, failed = check_files(wt, files)
        ld.checks += passed
        if failed:
            text = "".join(f"{x}\n" for x in failed)
            ld.raw_err(text)
            raise ld.refuse(3, "check", flat(text))
        ld.say(f"checks ok ({len(ld.checks)} file(s))")

        # 3b. The Guildery's tests on the tree as it will land, whatever the branch touches.
        fast = self._run_tests(ld, wt, files)

        # The console v2's build lock (bin/console2 rebuild holds it too): taken before 3d, held through 5, nothing merged if busy.
        if deploy.touches_console(files) and not stack.enter_context(self._store.lock(deploy.BUILD_LOCK, wait=False)):
            raise ld.refuse(1, "build-lock", f"a console v2 build holds {deploy.BUILD_LOCK}; nothing merged, rerun later")

        # 3d. The console v2's production build, before the merge.
        built = False
        if deploy.needs_build(files):
            exe = wt / "bin/console2"
            if not (exe.is_file() and exe.stat().st_mode & 0o111):
                raise ld.refuse(3, "build", f"bin/console2 missing or not executable in {wt}; nothing merged")
            failure = deploy.build_console2(ld, wt)
            if failure is not None:
                raise ld.refuse(3, "build", f"the console v2's build failed, nothing merged: {failure}")
            built = True
            ld.checks.append("console2 build")
            ld.say("console2 build ok")

        # 3c. The services that run the changed code, as they are before the merge.
        svc = self._services()
        units, down = deploy.split_running(svc, deploy.units_for(files, built))
        units = list(units)

        # 4. Fast-forward main in the home, setting aside only the touched files it has modified.
        dirty, clash = touched_dirty(g, files)
        clash += clashes(g, old, new, dirty)
        if clash:
            ld.raw_err("".join(c + "\n" for c in clash))
            raise ld.refuse(4, "stash", f"the home's uncommitted changes conflict with {slug} in: {flat_clashes(clash)}; "
                                        "nothing merged, tell the Director")
        stash = Stash(g)
        if dirty:
            why = stash.push(slug, dirty)
            if why:
                raise ld.refuse(1, "stash", why)
            ld.say(f"stashed the home's changes on {' '.join(dirty)}")
        try:
            new = ship(ld, sq, subjects[0] + (f" (+{n - 1} commits)" if n > 1 else ""))   # GitHub's squash commit, not sq
            if why := Git(home, exe=g.exe).follow("main"):
                raise ld.refuse(4, "pull", f"landed on origin (PR merged) but the home could not pull it: {why}")
        except Refused:
            if not stash.pop(ld.warn):
                raise ld.refuse(4, "stash-pop", f"the landing was refused and the stash pop conflicted; stash {stash.sha} left")
            raise
        ld.commits = g.out("log", "-1", "--format=%h", new)
        ld.landed = True
        ld.say(f"main {old[:7]} → {new[:7]}")

        # 5. The new build in place, what runs the changed code restarted, then judged.
        swapfail = ""
        if built and not deploy.put_build(home, wt):
            swapfail = "the console v2's build could not be put in place"
        if units or swapfail:
            inactive = deploy.restart(ld, svc, units)
            ld.restarted = list(units)
            if inactive or swapfail:
                why = swapfail
                if inactive:
                    why = (why + "; " if why else "") + f"{flat(chr(10).join(inactive))} inactive after restart"
                # The stash still holds the home's changes: the touched files are as landed, so the revert is clean.
                revert = deploy.revert_landing(ld, wt, new, why)
                if revert:
                    ld.landed = False
                    if follow := Git(home, exe=g.exe).follow("main"):
                        ld.warn(f"the revert is on origin but the home could not pull it: {follow}")
                    if built:
                        deploy.undo_build(home)
                    still = deploy.restart(ld, svc, units)
                    if not stash.pop(ld.warn):
                        raise ld.refuse(4, "stash-pop", f"{why}; reverted by {revert}, but the stash pop conflicted; "
                                                        f"stash {stash.sha} left")
                    raise ld.refuse(5, "inactive", f"{why}; reverted by {revert}, restarted again"
                                                   + (f", still inactive: {flat(chr(10).join(still))}" if still else "")
                                                   + f". To land again: in {wt}, git rebase --reapply-cherry-picks main, fix, "
                                                     f"commit, rerun bin/land {slug}")
                raise ld.refuse(5, "inactive", f"{why}; the revert of {old}..{new} FAILED, it is not on origin: main "
                                               f"still holds the landing; the home (git status) and the stash {stash.sha or '(none)'} need the Director")
            if units:
                ld.say(f"restarted {' '.join(units)}, active")
        if down:
            ld.say(f"{' '.join(down)} not running before the merge: neither restarted nor judged, restart by hand "
                   "(bin/responder, bin/gateway, bin/console2)")
        if not stash.pop(ld.warn):
            raise ld.refuse(4, "stash-pop", f"landed, but the stash pop conflicted; stash {stash.sha} left, the home's files "
                                            "need the Director")

        # 6. Clean up.
        cleanup = ""
        a = g.run("worktree", "remove", str(wt))
        if a.code:
            cleanup += f"worktree remove: {(a.out + a.err).strip()}; "
        if not a.code:   # branch -d refuses a squashed branch and -D forces: the ref goes if it is still at the tip we squashed
            a = g.run("update-ref", "-d", f"refs/heads/{slug}", tip)
            if a.code:
                cleanup += f"update-ref -d: {(a.out + a.err).strip()}; "
        if cleanup:
            cleanup = f"cleanup left: {cleanup}"
            ld.warn(cleanup)

        # 7. Record it.
        ld.event("land.ok", "", cleanup)
        ld.say(f"landed {flat(ld.commits)}")

        # 8. A fast test run: the landing waits for a whole suite, started by this landing when it makes one due.
        if fast and self._env.get("LAND_FULL_SUITE", "1") != "0":
            if batch.update(self._store, lambda es: [*es, {"slug": slug, "sha": new, "landed_at": self._clock()}],
                            self._sleep, self._monotonic) is None:
                ld.warn("could not record the landing in runtime/land-unverified.json (lock): runtime/land-unverified.lock")
            elif self._start_full_if_due(ld):
                ld.say("the whole suite runs in the background (runtime/land-full/, event land.full_ok or land.full_failed)")
            else:
                ld.say("the whole suite waits for more landings (runtime/land-unverified.json)")
        return 0

    def _start_full_if_due(self, ld: Landing) -> bool:
        """Spawn the whole suite on main's tip if the waiting landings make one due and none runs now (the lock check is a
        courtesy: a duplicate that gets through finds nothing waiting and stops)."""
        size, wait = batch.thresholds(self._env)
        entries = batch.peek(self._store, self._sleep, self._monotonic)
        if not entries or not batch.is_due(entries, self._clock(), size, wait):
            return False
        with self._store.lock(batch.FULL_LOCK, wait=False) as free:
            if not free:
                return False
        (self.home / "runtime/land-full").mkdir(parents=True, exist_ok=True)
        self._spawn(entries[-1].get("slug", ld.slug), self._git.out("rev-parse", "main") or entries[-1]["sha"])
        return True

    def _worktree_of(self, slug: str) -> Optional[Path]:
        path = None
        for line in self._git.out("worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                path = line[9:]
            elif line == f"branch refs/heads/{slug}" and path:
                return Path(path)
        return None

    def _run_tests(self, ld: Landing, wt: Path, files: "list[str]") -> bool:
        """3b: `bin/test --fast <files>` in the worktree (hermetic: no live home, no network, no service). Killed by a signal
        (exit > 128: another run's `pkill`): run once more, killed again refused 1. Returns whether it was a fast run; the count goes to the land.ok checks."""
        exe = wt / "bin/test"
        if not (exe.is_file() and exe.stat().st_mode & 0o111):
            raise ld.refuse(3, "test", f"bin/test missing or not executable in {wt}; nothing merged")
        rc, out, t0 = 0, "", 0.0
        for attempt in (1, 2):
            t0 = self._monotonic()
            rc, out = run_merged([str(exe), "--fast", *files], wt, {**self._env, "GUILDERY_TEST_PRIORITY": "land"})
            if not (rc > 128 and attempt == 1):
                break
            ld.warn(f"bin/test killed by a signal (exit {rc}), running it again")
        if rc > 128:
            ld.raw_err(out)
            raise ld.refuse(1, "signal", f"bin/test interrupted by a signal twice (exit {rc}), nothing merged; rerun bin/land {ld.slug}")
        if rc != 0:
            ld.raw_err(out)
            raise ld.refuse(3, "test", f"bin/test failed, nothing merged: {one_line(failure_lines(out), 400)}")
        ms = int((self._monotonic() - t0) * 1000)
        secs = f"{ms // 1000}.{ms % 1000 // 100} s"
        n = tests_counted(out)
        fast = any(ln.startswith("bin/test: fast run") for ln in out.splitlines())
        ld.checks.append(f"tests: {n} ({secs}{', fast' if fast else ''})")
        ld.say(f"tests ok ({n} in {secs}{', fast: the whole suite after the merge' if fast else ''})")
        return fast
