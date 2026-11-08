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
siblings of the home. One per task, removed once its branch is delivered (step 4)
or abandoned: a finished branch leaves no folder behind, only its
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
1. **Worktree**, inside the home's `.worktrees/`, one per task:
   `git -C "$GUILDERY_HOME" worktree add .worktrees/<slug> -b <slug> main`.
2. **Work and commit there.** Scripts run from the worktree resolve
   `GUILDERY_HOME` to it (`guildery.conf`): an empty runtime and bridge, a safe
   place for smoke tests that never reaches the live Guildery. `gh` still
   writes to the real GitHub. To stop a test run or a script of yours, kill
   its PID; never `pkill -f` on a pattern other runs share (`unittest`,
   `bin/test`, `discover -s tests`): it kills their runs too, a delivery's
   included.
3. **Test it**: `bin/test` in the worktree (`bin/test --fast` while iterating; the full suite before delivering when `core/` is
   touched widely). The tests may evolve: deleting or renaming one is fine. Your own smoke test is still required.
4. **Deliver it yourself** (2026-11-08: `bin/land` is gone; merging is done by agents, not by a deterministic lander). In the worktree,
   `git rebase main` (resolve conflicts: `main` wins unless the change's point lives in that file), rerun the tests; then, with the
   home on a clean `main`: `git -C "$GUILDERY_HOME" merge --ff-only <slug>` (if `main` moved meanwhile, rebase again and retry;
   never force, never reset); `git -C "$GUILDERY_HOME" push origin main` when the home has an origin; when `core/console2/` changed, `bin/console2 build` in the worktree before merging (a failed build
   is a red test) and, after the merge, `bin/console2 rebuild` from the home (it swaps `.output`, the old build stays `.output.old`); restart the units that run the changed code with `bin/lib/svc restart <unit>` (`guildery-gateway` and
   `guildery-console2` for the console v2 and `bin/lib/`) and check them with
   `bin/lib/svc is-active --quiet <unit>`; then `git -C "$GUILDERY_HOME" worktree remove .worktrees/<slug>` and
   `git -C "$GUILDERY_HOME" branch -d <slug>`. The tick, `bin/converse` and the other `bin/` scripts pick the change up at their
   next run. A card's own agent does exactly this for an `improve-<id>` card and ends with `bin/guildery card <id> delivered <ref>`.
   If a step cannot be settled (a conflict, red tests), stop and tell the Director; the worktree and branch stay.

One commit message line per change, like the log: what changed and why.

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues of `jcbianic/guildery`, via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

The five default triage labels (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `docs/GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
