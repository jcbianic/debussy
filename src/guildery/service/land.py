"""land: land one Guildery branch into main (AGENTS.md § Procedure), one at a time, under main's judge. The port of bin/land
(bin/land.bash, kept for a way back): the same steps, messages, events and exit codes.

    land = Land.open(home)
    code = land.land("improve-42")      # 0 landed · 1 refused before anything · 2 rebase conflict · 3 a check failed · 4 the
                                        # home's work clashes · 5 a unit inactive after the restart: reverted
    land.full_suite("improve-42", sha)  # step 8, started by a landing: the whole suite on what landed
    land.status()                       # the last landing events, the lock, the suites waiting

The steps of `land(slug)`:
  1. lock runtime/land.lock, waiting LAND_LOCK_WAIT_S (300; 0: not at all) at most
  2. rebase the branch on main in its worktree; a conflict: aborted, the files listed (2)
  2b. refused (3) if the branch deletes or renames a file under tests/
  3. syntax checks of the touched files (bash -n, compile, node --check, JSON); 3b. `bin/test --fast <touched files>` in the
     worktree, run again once if a signal killed it; its count below the last land.ok's: refused (3)
  3d. console2/ touched (its gateway and docs apart): `bin/console2 build` into console2/.output.new before the merge (3)
  4. fast-forward main in the home, setting aside only the touched files the home has modified (clash: 4, nothing merged)
  5. the new build in place (the old kept as .output.old), the units that run the changed code restarted (console, responder,
     gateway, console2), LAND_SETTLE_S (3) later judged active; one inactive: the landing reverted by a new commit, the old
     build back, restarted again (5). A unit not running before the merge is neither restarted nor judged.
  6. the worktree and the branch removed  7. event land.ok / land.refused  8. a fast test run: the whole suite in the background

Never resets, never forces (`repository.checkout` refuses it). The ports: `git` (Checkout), `store` (events and locks),
`services` (the host's units), `sleep`, `monotonic`, `spawn` (the background suite), `env` (LAND_* settings).
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Mapping, Optional, TextIO

from guildery.repository.checkout import Checkout
from guildery.repository.state_store import EVENTS_DIR, StateStore
from guildery.service import _land_deploy as deploy
from guildery.service._land_checks import check_files, failure_lines, last_landed_count, one_line, tests_counted
from guildery.service._land_ctx import Landing, Refused, Services, busy, flat, held, run_merged
from guildery.service._land_full import run_full
from guildery.service._land_merge import Stash, clashes, flat_clashes, touched_dirty
from guildery.service._land_services import UnitsServices

__all__ = ["Land", "NotFound", "home_of"]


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
                 monotonic: Callable[[], float] = time.monotonic, spawn: "Optional[Callable[[str, str], None]]" = None,
                 env: "Optional[Mapping[str, str]]" = None, out: Optional[TextIO] = None, err: Optional[TextIO] = None):
        import os
        self.home = Path(home)
        self._git = git or Checkout(self.home)
        self._store = store or StateStore(self.home)
        self._services = services or UnitsServices
        self._sleep, self._monotonic = sleep, monotonic
        self._spawn = spawn or (lambda slug, sha: _spawn_detached(self.home, slug, sha))
        self._env = dict(os.environ if env is None else env)
        self._out, self._err = out, err

    # ------------------------------------------------------------------ public

    def land(self, slug: str) -> int:
        ld = self._landing(slug)
        try:
            return self._land(ld)
        except Refused as r:
            print(f"land {slug}: refused ({r.reason}): {r.message}", file=ld.err, flush=True)
            ld.event("land.refused", r.reason, r.message)
            return r.code

    def full_suite(self, slug: str, sha: str) -> int:
        """Step 8, the whole suite on the landed commit `sha` (started by a landing, never by hand). Always 0: the outcome is an event."""
        run_full(self._landing(slug), sha, self._monotonic)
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
        return {"lock": not free, "last": last,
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
            return self._locked(ld)

    def _locked(self, ld: Landing) -> int:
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
        dirty_wt = w.out("status", "--porcelain", "--untracked-files=all")
        if dirty_wt:
            raise ld.refuse(1, "worktree", f"uncommitted changes in {wt} (commit them): {flat(dirty_wt)}")
        old = g.out("rev-parse", "main")
        if g.ok("merge-base", "--is-ancestor", slug, "main"):
            raise ld.refuse(1, "nothing", f"no commit of {slug} is missing from main")

        # 2. Rebase on main, in the worktree.
        a = w.run("rebase", "main")
        if a.code:
            conflicted = w.out("diff", "--name-only", "--diff-filter=U")
            if busy(w):
                w.run("rebase", "--abort")
            conflicted = conflicted or (a.out + a.err).rstrip("\n")
            ld.raw_err(conflicted)
            raise ld.refuse(2, "conflict", f"rebase on main conflicts in: {flat(conflicted)}; resolve in {wt} "
                                           f"(git rebase main), commit, rerun bin/land {slug}")
        new = g.out("rev-parse", f"refs/heads/{slug}")
        ld.commits = g.out("log", "--reverse", "--format=%h", f"{old}..{new}")
        ld.files = g.out("diff", "--name-only", "--no-renames", old, new)
        files = [f for f in ld.files.split("\n") if f]
        ld.say(f"rebased on main, {len([c for c in ld.commits.split(chr(10)) if c])} commit(s), {len(files)} file(s)")

        # 2b. A test file gone: refused before any check, so the suite never shrinks by a deletion or a rename.
        gone = g.out("diff", "--name-only", "--no-renames", "--diff-filter=D", old, new, "--", "tests/")
        if gone:
            raise ld.refuse(3, "tests", f"deletes or renames under tests/: {flat(gone)}; nothing merged, keep or restore them")

        # 3. Checks on the touched files, as they will land.
        passed, failed = check_files(wt, files)
        ld.checks += passed
        if failed:
            text = "".join(f"{x}\n" for x in failed)
            ld.raw_err(text)
            raise ld.refuse(3, "check", flat(text))
        ld.say(f"checks ok ({len(ld.checks)} file(s))")

        # 3b. The Guildery's tests on the tree as it will land, whatever the branch touches.
        fast, n = self._run_tests(ld, wt, files)
        last = last_landed_count(home)
        if last is not None and n < last:
            raise ld.refuse(3, "tests", f"bin/test ran {n} tests, {last} at the last land.ok; nothing merged")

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
        merged = g.run("merge", "--ff-only", "-q", slug)
        if merged.code:
            text = (merged.out + merged.err).strip()
            if not stash.pop(ld.warn):
                raise ld.refuse(4, "stash-pop", f"the merge failed ({text}) and the stash pop conflicted; stash {stash.sha} left")
            raise ld.refuse(1, "merge", f"git merge --ff-only failed (main moved meanwhile? rerun): {text}")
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
                revert = deploy.revert_landing(ld, old, new, files, why)
                if revert:
                    ld.landed = False
                    if built:
                        deploy.undo_build(home)
                    still = deploy.restart(ld, svc, units)
                    if not stash.pop(ld.warn):
                        raise ld.refuse(4, "stash-pop", f"{why}; reverted by {revert}, but the stash pop conflicted; "
                                                        f"stash {stash.sha} left")
                    raise ld.refuse(5, "inactive", f"{why}; reverted by {revert}, restarted again"
                                                   + (f", still inactive: {flat(chr(10).join(still))}" if still else "")
                                                   + f". To land again: in {wt}, git rebase main, git revert {revert}, fix, "
                                                     f"commit, rerun bin/land {slug}")
                raise ld.refuse(5, "inactive", f"{why}; the revert of {old}..{new} FAILED, main still holds it: the home "
                                               f"(git status) and the stash {stash.sha or '(none)'} need the Director")
            if units:
                ld.say(f"restarted {' '.join(units)}, active")
        if down:
            ld.say(f"{' '.join(down)} not running before the merge: neither restarted nor judged, restart by hand "
                   "(bin/console, bin/responder, bin/gateway, bin/console2)")
        if not stash.pop(ld.warn):
            raise ld.refuse(4, "stash-pop", f"landed, but the stash pop conflicted; stash {stash.sha} left, the home's files "
                                            "need the Director")

        # 6. Clean up.
        cleanup = ""
        a = g.run("worktree", "remove", str(wt))
        if a.code:
            cleanup += f"worktree remove: {(a.out + a.err).strip()}; "
        a = g.run("branch", "-q", "-d", slug)
        if a.code:
            cleanup += f"branch -d: {(a.out + a.err).strip()}; "
        if cleanup:
            cleanup = f"cleanup left: {cleanup}"
            ld.warn(cleanup)

        # 7. Record it.
        ld.event("land.ok", "", cleanup)
        ld.say(f"landed {flat(ld.commits)}")

        # 8. A fast test run: the whole suite on what landed, in the background, in a session of its own.
        if fast and self._env.get("LAND_FULL_SUITE", "1") != "0":
            (home / "runtime/land-full").mkdir(parents=True, exist_ok=True)
            self._spawn(slug, new)
            ld.say("the whole suite runs in the background (runtime/land-full/, event land.full_ok or land.full_failed)")
        return 0

    def _worktree_of(self, slug: str) -> Optional[Path]:
        path = None
        for line in self._git.out("worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                path = line[9:]
            elif line == f"branch refs/heads/{slug}" and path:
                return Path(path)
        return None

    def _run_tests(self, ld: Landing, wt: Path, files: "list[str]") -> "tuple[bool, int]":
        """3b: `bin/test --fast <files>` in the worktree (hermetic: no live home, no network, no service). Killed by a signal
        (exit > 128: another run's `pkill`): run once more, killed again refused 1. Returns (fast run?, the suite's count)."""
        exe = wt / "bin/test"
        if not (exe.is_file() and exe.stat().st_mode & 0o111):
            raise ld.refuse(3, "test", f"bin/test missing or not executable in {wt}; nothing merged")
        rc, out, t0 = 0, "", 0.0
        for attempt in (1, 2):
            t0 = self._monotonic()
            rc, out = run_merged([str(exe), "--fast", *files], wt)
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
        return fast, n
