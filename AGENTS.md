# Working on the Guildery itself

**Director, 2026-10-08.** While the file `operating/NO_IMPROVE` exists
(« auto-amélioration en pause (operating/NO_IMPROVE) » + the file's first line,
its motif), **no self-improvement of the Guildery runs, in any way** (the pause concerns the Guildery's own cards; the Inklyne cards go on): no change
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
stewards, `instance/guildery/operating/release-priorities.json`): in place, as its prompts say.
The product repo (inklyne) has its own flow (`instance/guildery/norms/L5-quality.md`).

**Director, 2026-11-02.** Worktrees live in **`.worktrees/`, inside the
Guildery's folder** (`$GUILDERY_HOME/.worktrees/<slug>`, git-ignored), never as
siblings of the home. One per task, removed once its branch is landed (`bin/land`
does it) or abandoned: a finished branch leaves no folder behind, only its
commits. `git worktree list` is the inventory; clean up what no running process
uses (`git worktree remove`, never `--force` on uncommitted work). The same goes
for every repository the Guildery works on.

**Director, 2026-11-03 — the console.** Improvements concern the **console
v2** (`core/console2/` and its gateway, `core/console2/gateway/`, `bin/console2`,
`bin/gateway`); `theme: console` and `kind: ux` mean the v2.

## Layout (2026-11-07)
- `core/` the engine: `bin/` (commands; also reachable as `bin/<name>` at the root), `src/`, `tests/`, `console2/`, `ops/`, `prompts/` (the engine's role prompts), `etc/` (its JSON: model policy, proofs, pipeline, workflows, layers, modules…), `pyproject.toml`.
- `extensions/` voice, vpn, schedule: one folder each (entry points, data, `src/guildery_<name>/` with its gateway routes in `gateway.py`, `tests/`, `docs/`); core names none of them (`docs/operating/extensions.md`). The console's TS/Vue relays are still in `core/console2/`.
- `instance/<id>/` one instance's configuration (`instance.conf`, `departments/`, `norms/`, `constitution.md`, `operating/` overrides and its prompts…), and its git-ignored `data/` and `clones/` (`bin/data-move`).
- `docs/` the glossary (`docs/GLOSSARY.md`, not a root file), `docs/adr/`, `docs/operating/` (architecture, runtime…).
- At the root: `guildery.conf`, `README.md`, this file, and the link `bin`. A host also has git-ignored `runtime/`, `memory/`, `bridge/`, `operating/` (flags) until `bin/data-move` has moved the data.
Run the tests from `core/` (`bin/test` does it).

## Procedure
**Git policy: `docs/agents/git.md`**, read before any worktree, commit, rebase or merge (worktree setup with env and dependencies, commit scope and message format, rebase-only updates, squash-merged PR with title and description). The steps below are its short form.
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
   wait at most); it rebases the branch on `main` in its worktree, checks the
   files the branch touches (`bash -n` on shell and `guildery.conf`,
   `python3 -m py_compile`, `node --check` on `bin/lib/*.mjs`, `jq empty` on `*.json`), runs `bin/test` (the tests under
   `tests/`, hermetic, whatever the branch touches; the tests may evolve: deleting
   or renaming one is fine, the count is recorded in `land.ok`, not judged), squashes the rebased branch into ONE commit, pushed to a fresh branch
   `land/<slug>-<sha7>` on origin, opens a PR and squash-merges it on GitHub
   (the merge retried 3 times), then pulls `main` (fast-forward) in the home,
   setting aside only the touched files the home has modified (the home's
   other uncommitted changes, another task's or the Director's, are never
   touched); under the lock it first aligns `main` on `origin/main`, and a fresh
   instance's home must equal `origin/main` (`bin/sync`) before its first landing, puts the console v2's build in place when `core/console2/` was touched
   (built before the merge, `bin/console2 build`), restarts the units that run
   the changed code (`guildery-gateway` and `guildery-console2` for the console
   v2 and `bin/lib/`) and checks they are active,
   then removes the worktree and the branch. The tick,
   `bin/converse` and the other `bin/` scripts pick the change up at their next
   run. Each run is a `land.ok` / `land.refused` event in `memory/log/events/`.
   The checks are a floor: your own smoke test is still required. Exit codes:
   - `0` landed and cleaned up.
   - `1` refused before anything (no branch or worktree, uncommitted work in the
     worktree, the home not on a clean `main`, nothing to land, lock timeout,
     GitHub unreachable or no origin (no local fallback), `main` diverged from
     or ahead of origin (`main ahead of origin: bin/sync`), a merge GitHub
     refuses (PR closed, branch deleted),
     `bin/test` killed by a signal twice: a signal is rerun once, never a `3`):
     fix the cause, rerun.
   - `2` the rebase conflicts: aborted, files listed. The session that wrote
     the change resolves it in its worktree (`git rebase --reapply-cherry-picks main`) and reruns.
   - `3` a check or `bin/test` failed, or the console v2's build did: nothing
     merged; fix in the worktree, commit, rerun.
   - `4` the home's uncommitted changes conflict with the branch: nothing
     merged (or, if the pop after the merge still conflicts, the stash is
     left), or merged on origin but the home cannot pull it (`pull`): tell the Director.
   - `5` a service was not active after the restart: the landing is reverted by
     a revert PR (worktree detached on `origin/main`, then `main` pulled; never a
     local commit) and the service restarted; worktree and branch stay. To land
     again: `git rebase --reapply-cherry-picks main`, fix, rerun. If the revert PR
     fails: still `5`, "not on origin: main still holds the landing".

   `bin/land` never resets or forces; on `1`–`4` before the merge, `main` and
   the home are left as found.

One commit message line per change, like the log: what changed and why.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/guildery`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
