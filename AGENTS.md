# Working on the Guildery itself

**Director, 2026-10-02.** Every change to the Guildery's own code, prompts,
configuration or docs (a feature, a fix, an applied improvement proposal
`improve-<id>`) is made in a **git worktree** and **merged into `main`** once
done. The checkout at `$GUILDERY_HOME` is the live Guildery: the systemd units,
the tick and the console run from it, so nothing is edited there directly.

Not concerned: what the running Guildery writes as part of its job (journal,
`bridge/` messages, `bridge/asks.md`, `memory/`, the norms a department
stewards, `operating/release-priorities.json`): in place, as its prompts say.
The product repo (inklyne) has its own flow (`norms/L5-quality.md`).

## Procedure
1. **Worktree**, a sibling of the home, one per task:
   `git -C "$GUILDERY_HOME" worktree add ../guildery-<slug> -b <slug> main`.
2. **Work and commit there.** Scripts run from the worktree resolve
   `GUILDERY_HOME` to it (`guildery.conf`): an empty runtime and bridge, a safe
   place for smoke tests that never reaches the live Guildery. `gh` still
   writes to the real GitHub.
3. **Land it: `bin/land <slug>`** (from the home or the worktree; the home is
   always the main checkout, and the judge always the home's `bin/land`: run
   from a worktree, it hands over to it). One landing at a time (`runtime/land.lock`, 5 min
   wait at most); it rebases the branch on `main` in its worktree, holds it if
   it touches a path of `operating/protected-paths` (the list as it is in
   `main`) or deletes or renames a file under `tests/`, checks the
   files the branch touches (`bash -n` on shell and `guildery.conf`,
   `python3 -m py_compile`, `node --check` on `bridge/console/*.js` and
   `bin/lib/*.mjs`, `jq empty` on `*.json`), runs `bin/test` (the tests under
   `tests/`, hermetic, whatever the branch touches; fewer tests than at the
   last landing holds it too), fast-forwards `main`,
   setting aside only the touched files the home has modified (the home's
   other uncommitted changes, another task's or the Director's, are never
   touched), restarts `guildery-console` (`bin/console`, `bin/lib/`,
   `bridge/console/`) or `guildery-responder` (`bin/responder`) and checks they
   are active, then removes the worktree and the branch. The tick,
   `bin/converse` and the other `bin/` scripts pick the change up at their next
   run. Each run is a `land.ok` / `land.refused` / `land.held` event in `memory/log/events/`.
   The checks are a floor: your own smoke test is still required. Exit codes:
   - `0` landed and cleaned up.
   - `1` refused before anything (no branch or worktree, uncommitted work in the
     worktree, the home not on a clean `main`, nothing to land, lock timeout):
     fix the cause, rerun.
   - `2` the rebase conflicts: aborted, files listed. The session that wrote
     the change resolves it in its worktree (`git rebase main`) and reruns.
   - `3` a check or `bin/test` failed: nothing merged; fix in the worktree,
     commit, rerun.
   - `4` the home's uncommitted changes conflict with the branch: nothing
     merged (or, if the pop after the merge still conflicts, the stash is
     left): tell the Director.
   - `5` a service was not active after the restart: the landing is reverted by
     a new commit and the service restarted; worktree and branch stay. To land
     again: rebase, revert the revert, fix, rerun.
   - `6` protected: held, nothing merged. Only the Director lifts it, after
     reading the diff: `bin/land --approve <slug>` from a terminal, which
     approves that exact diff (its patch-id); the next `bin/land <slug>` lands
     it (`land.approved`). A new commit needs a new approval. Don't work
     around it: tell the Director.

   `bin/land` never resets or forces; on `1`–`4` before the merge and on `6`,
   `main` and the home are left as found.

One commit message line per change, like the log: what changed and why.
