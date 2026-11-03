"""The whole suite on a landed commit, in the background (service.land step 8): never a revert, the Director decides."""
from __future__ import annotations

import time
from pathlib import Path
from typing import Callable

from guildery.repository import command
from guildery.service._land_checks import failure_lines, one_line, tests_counted
from guildery.service._land_ctx import Landing, held, run_merged


def run_full(ld: Landing, sha: str, monotonic: Callable[[], float] = time.monotonic) -> None:
    """Run bin/test (everything) in a detached worktree `.worktrees/land-full-<sha>`, one run at a time (runtime/land-full.lock,
    never the landing's lock), its log in runtime/land-full/. Event land.full_ok, or land.full_failed and the Director told."""
    home = ld.home
    short = ld.git.out("rev-parse", "--short", sha)
    ld.commits = short or sha
    ld.landed = True
    dirp = home / ".worktrees" / f"land-full-{sha[:12]}"
    (home / "runtime/land-full").mkdir(parents=True, exist_ok=True)
    log = home / "runtime/land-full" / f"{ld.slug}-{sha[:12]}.log"

    def alert(reason: str, detail: str) -> None:
        ld.event("land.full_failed", reason, detail)
        notify = home / "bin/notify"
        if notify.is_file():
            command.run([str(notify), f"bin/land {ld.slug} : la suite complète a échoué après le landing ({sha[:7]}, "
                                      f"déjà dans main, rien n'est annulé) : {detail}"])

    # one whole suite at a time: two at once on the same cores only slow both
    with held(ld.store, "runtime/land-full.lock", 7200, ld.sleep, monotonic) as got:
        if not got:
            alert("lock", f"runtime/land-full.lock held for 2 h: the whole suite not run on {sha[:12]}")
            return
        import shutil
        shutil.rmtree(dirp, ignore_errors=True)
        ld.git.run("worktree", "prune")
        added = ld.git.run("worktree", "add", "-q", "--detach", str(dirp), sha)
        if added.code:
            alert("worktree", "no worktree for the whole suite: " + one_line((added.out + added.err).strip(), 300))
            return
        rc, out, t0 = 0, "", monotonic()
        for attempt in (1, 2):
            t0 = monotonic()
            rc, out = run_merged([str(dirp / "bin/test")], dirp, {**ld.env, "GUILDERY_TEST_PRIORITY": "full"})
            log.write_text(out)
            if not (rc > 128 and attempt == 1):
                break
        ms = int((monotonic() - t0) * 1000)
        ld.checks = [f"tests: {tests_counted(out)} ({ms // 1000}.{ms % 1000 // 100} s, full)"]
        # Its own throwaway checkout: what the tests left in it (builds, deps) is nobody's work.
        ld.git.drop_throwaway(dirp)
        if rc == 0:
            ld.event("land.full_ok")
            return
        alert("test", f"bin/test exit {rc}: {one_line(failure_lines(out, full=True), 400)}; log {log}")
