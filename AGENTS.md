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
3. **Merge into `main`**: `git rebase main` in the worktree, then in the home
   `git merge --ff-only <slug>`. The home may hold uncommitted changes (another
   task, the Director's): never discard them. If the merge refuses because a
   file it touches is modified there, stash only those files
   (`git stash push -- <files>`), merge, `git stash pop`; a conflict on the pop:
   stop, leave the stash, tell the Director.
4. **Reload what runs the changed code**: `systemctl --user restart
   guildery-console` for `bin/console`, `bin/lib/` or `bridge/console/`;
   `guildery-responder` for `bin/responder`. The tick, `bin/converse` and the
   other `bin/` scripts pick the change up at their next run.
5. **Clean up**: `git worktree remove ../guildery-<slug>`, `git branch -d <slug>`.

One commit message line per change, like the log: what changed and why.
