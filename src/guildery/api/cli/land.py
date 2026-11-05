"""bin/land's entry point: land one Guildery branch into main, one at a time (the work is `guildery.service.land.Land`; the
steps, the messages and the exit codes are bin/land.bash's, kept for a way back).

  bin/land <slug>                 the branch <slug> and its worktree (.worktrees/<slug>, found by branch name)
  bin/land --restamp <slug>       keep the Director's validation across a change made after it (a rebase, a fix): rewrites
                                  runtime/land.valid/<slug> with the branch's current patch id; refuses a branch he never validated
  bin/land --status               the last landing events, the lock, the whole suites running
  bin/land --full-suite <slug> <sha>   step 8, started by a landing or by --due, never by hand
  bin/land --due                  start the whole suite if 5 landings (LAND_FULL_BATCH) wait or the oldest waits 20 min
                                  (LAND_FULL_MAX_WAIT_S): idempotent, for the tick or a cron

The home is the repository's main worktree, whichever worktree this runs from; the judge is always the home's bin/land: run
from anywhere else, this hands over to it (before importing anything of the package, so a branch that broke the package
still lands). Exit 0 landed; 1 refused before anything; 2 rebase conflict; 3 a check, bin/test
or the console v2 build failed; 4 the home's changes clash; 5 a unit inactive after the restart: reverted.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Callable, Mapping, Optional, Sequence


def _main_worktree(tree: Path) -> Optional[Path]:
    p = subprocess.run(["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL)
    common = p.stdout.strip()
    return Path(common[: -len("/.git")]) if p.returncode == 0 and common.endswith("/.git") else None


def _restamp(home: Path, slug: str) -> int:
    """The validation is the branch's patch id; a conflict-resolving rebase or a fix changes it and sends the card back to « À valider ».
    The governor, who owns the landing queue, re-stamps it after his own commit. Never creates a validation."""
    valid = home / "runtime/land.valid" / slug
    if not valid.is_file():
        print(f"land --restamp: {slug} was not validated by the Director: nothing to keep", file=sys.stderr)
        return 1
    diff = subprocess.run(["git", "-C", str(home), "diff", f"main...{slug}"], capture_output=True, text=True, stdin=subprocess.DEVNULL)
    pid = subprocess.run(["git", "-C", str(home), "patch-id", "--stable"], input=diff.stdout, capture_output=True, text=True).stdout.split()
    if diff.returncode != 0 or not pid:
        print(f"land --restamp: no change on {slug} against main", file=sys.stderr)
        return 1
    valid.write_text(pid[0] + "\n")
    print(f"land --restamp: {slug} stays validated at patch {pid[0][:12]}")
    return 0


def main(argv: Sequence[str], *, home: "Path | str", land=None, execv: Callable[[str, list], None] = os.execv,
         environ: "Optional[Mapping[str, str]]" = None) -> int:
    """`environ`: the caller's environment (default: this process's), for the guard: a supervisor's session lands nothing."""
    args = list(argv)
    full = args[:1] == ["--full-suite"] and len(args) == 3
    restamp = args[:1] == ["--restamp"] and len(args) == 2
    status = args == ["--status"]
    due = args == ["--due"]
    slug = args[1] if full or restamp else ("" if status or due else (args[0] if args else ""))
    if not (full or status or due or restamp) and (len(args) != 1 or not slug):
        print("usage: bin/land <slug>", file=sys.stderr)
        return 1
    tree = Path(home)
    main_tree = _main_worktree(tree)
    if main_tree is None:
        print(f"land: no main worktree for {tree}", file=sys.stderr)
        return 1
    # The judge is main's: a branch never lands under its own bin/land.
    if land is None and main_tree.resolve() != tree.resolve():
        judge = main_tree / "bin/land"
        if not (judge.is_file() and os.access(judge, os.X_OK)):
            print(f"land: no executable bin/land in the home {main_tree}", file=sys.stderr)
            return 1
        sys.stdout.flush()
        sys.stderr.flush()
        execv(str(judge), [str(judge), *args])
        return 1   # only when execv is a test's
    # A supervisor (tm-*, boardmaster, dispatch-*) lands nothing: judged here, by the home's code, after the handover (nothing of
    # the package is imported before it), --status alone stays readable. A cheap guard, not a sandbox: a supervisor has Bash.
    if not status:
        from guildery.service.switches import supervisor_caller, tree_settings
        env = os.environ if environ is None else environ
        who = supervisor_caller(main_tree, env, tree_settings(main_tree, env))
        if who:
            print(f"land: refused, {who} is a supervisor: landing is the tick's and the Director's, never a supervisor's", file=sys.stderr)
            return 1
    if land is None:
        from guildery.service.land import Land
        land = Land(main_tree)
    if restamp:
        return _restamp(main_tree, slug)
    if status:
        import json
        print(json.dumps(land.status(), ensure_ascii=False, indent=1, default=str))
        return 0
    if due:
        return land.due()
    return land.full_suite(slug, args[2]) if full else land.land(slug)
