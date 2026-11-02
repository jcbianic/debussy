# Working on the Guildery itself

**Director, 2026-10-08.** While the file `operating/NO_IMPROVE` exists
(« auto-amélioration en pause (operating/NO_IMPROVE) » + the file's first line,
its motif), **no self-improvement of the Guildery runs, in any way**: no change
to the Guildery's own code, prompts, configuration or docs is made (no
`improve-<id>`, no fix, no proposal). Only the Director lifts it, by the
« Auto-amélioration » switch in the console's État panel or by deleting the file.

**Director, 2026-10-02.** Every change to the Guildery's own code, prompts,
configuration or docs (a feature, a fix, an applied improvement proposal
`improve-<id>`) is made in a **git worktree** and **merged into `main`** once
done. The checkout at `$GUILDERY_HOME` is the live Guildery: the systemd units,
the tick and the console run from it, so nothing is edited there directly.

Not concerned: what the running Guildery writes as part of its job (journal,
`bridge/` messages, `bridge/asks.md`, `memory/`, the norms a department
stewards, `operating/release-priorities.json`): in place, as its prompts say.
The product repo (inklyne) has its own flow (`norms/L5-quality.md`).

**Director, 2026-11-02.** Worktrees live in **`.worktrees/`, inside the
Guildery's folder** (`$GUILDERY_HOME/.worktrees/<slug>`, git-ignored), never as
siblings of the home. One per task, removed once its branch is landed (`bin/land`
does it) or abandoned: a finished branch leaves no folder behind, only its
commits. `git worktree list` is the inventory; clean up what no running process
uses (`git worktree remove`, never `--force` on uncommitted work). The same goes
for every repository the Guildery works on.

## Procedure
1. **Worktree**, inside the home's `.worktrees/`, one per task:
   `git -C "$GUILDERY_HOME" worktree add .worktrees/<slug> -b <slug> main`.
2. **Work and commit there.** Scripts run from the worktree resolve
   `GUILDERY_HOME` to it (`guildery.conf`): an empty runtime and bridge, a safe
   place for smoke tests that never reaches the live Guildery. `gh` still
   writes to the real GitHub. To stop a test run or a script of yours, kill
   its PID; never `pkill -f` on a pattern other runs share (`unittest`,
   `bin/test`, `discover -s tests`): it kills their runs too, `bin/land`'s
   included.
3. **Land it: `bin/land <slug>`** (from the home or the worktree; the home is
   always the main checkout, and the judge always the home's `bin/land`: run
   from a worktree, it hands over to it). One landing at a time (`runtime/land.lock`, 5 min
   wait at most); it rebases the branch on `main` in its worktree, refuses it
   if it deletes or renames a file under `tests/`, checks the
   files the branch touches (`bash -n` on shell and `guildery.conf`,
   `python3 -m py_compile`, `node --check` on `bridge/console/*.js` and
   `bin/lib/*.mjs`, `jq empty` on `*.json`), runs `bin/test` (the tests under
   `tests/`, hermetic, whatever the branch touches; fewer tests than at the
   last landing refuses it too), fast-forwards `main`,
   setting aside only the touched files the home has modified (the home's
   other uncommitted changes, another task's or the Director's, are never
   touched), restarts `guildery-console` (`bin/console`, `bin/lib/`,
   `bridge/console/`) or `guildery-responder` (`bin/responder`) and checks they
   are active, then removes the worktree and the branch. The tick,
   `bin/converse` and the other `bin/` scripts pick the change up at their next
   run. Each run is a `land.ok` / `land.refused` event in `memory/log/events/`.
   The checks are a floor: your own smoke test is still required. Exit codes:
   - `0` landed and cleaned up.
   - `1` refused before anything (no branch or worktree, uncommitted work in the
     worktree, the home not on a clean `main`, nothing to land, lock timeout,
     `bin/test` killed by a signal twice: a signal is rerun once, never a `3`):
     fix the cause, rerun.
   - `2` the rebase conflicts: aborted, files listed. The session that wrote
     the change resolves it in its worktree (`git rebase main`) and reruns.
   - `3` a check or `bin/test` failed, a test file was deleted or renamed, or
     `bin/test` ran fewer tests than at the last landing: nothing merged; fix
     in the worktree (restore the tests), commit, rerun.
   - `4` the home's uncommitted changes conflict with the branch: nothing
     merged (or, if the pop after the merge still conflicts, the stash is
     left): tell the Director.
   - `5` a service was not active after the restart: the landing is reverted by
     a new commit and the service restarted; worktree and branch stay. To land
     again: rebase, revert the revert, fix, rerun.

   `bin/land` never resets or forces; on `1`–`4` before the merge, `main` and
   the home are left as found.

One commit message line per change, like the log: what changed and why.
