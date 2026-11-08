# Git policy

How every change to this repository moves through git: **worktree → scoped commits → rebase → squash-merged PR**. `AGENTS.md` points here; `bin/land` enforces the last steps.

## 1. Worktree

One task, one worktree, inside the home's `.worktrees/` (git-ignored), branched from an up-to-date `main`. The home checkout is the live Guildery: nothing is edited there.

```bash
git -C "$GUILDERY_HOME" fetch origin main
git -C "$GUILDERY_HOME" worktree add .worktrees/<slug> -b <slug> origin/main
cd "$GUILDERY_HOME/.worktrees/<slug>"
```

`<slug>`: lowercase kebab-case, the change in 2-4 words (`git-policy`, `fix-board-sort`). The slug is the branch name and the argument of `bin/land`.

### Environment

- **Config**: `guildery.conf` resolves `GUILDERY_HOME` to the worktree, so scripts run there use the worktree's code.
- **Secrets**: they live outside the repo (`~/.config/guildery/secrets.env`) and are read from there by every tree; nothing to copy or link.
- **Runtime state**: `runtime/`, `memory/`, `bridge/`, `operating/` flags and `instance/*/data/` are git-ignored, so a worktree starts with them empty. That is the point: smoke tests never reach the live Guildery. Leave them empty; never symlink them to the home.
- **Caches**: `GUILDERY_CACHE` (uv, pnpm, npm, Playwright) is exported by `guildery.conf` and shared by all trees, so installs below are fast.

### Dependencies

Install only what the task touches, in the worktree (never symlink the home's `node_modules` or `.venv`):

| Touching | Run, from the worktree |
| --- | --- |
| `core/` Python | `cd core && uv sync` |
| `core/console2/` | `cd core/console2 && pnpm install --frozen-lockfile` |

`bin/test` (tests in `core/tests/`) needs nothing else. Remove the worktree when the branch lands (`bin/land` does it) or is abandoned (`git worktree remove .worktrees/<slug>`, never `--force` on uncommitted work).

## 2. Commits

**Scope**: one commit = one logical change that builds and passes the tests on its own. Split a refactor from the behaviour change that follows it; keep unrelated fixes in their own branch. Stage with `git add -p` or explicit paths, never `git add -A`.

**Message**: one line, the subject, in the log's style:

```
<area>: <what changed> because <why>
```

- `<area>` is the part touched (`core`, `console2`, `gateway`, `docs/agents`, `departments/ops`, `tests`).
- Imperative or descriptive present, no trailing period, a single line: what changed **and** why. The log reads `console2: AppSidebar resolves NuxtLink itself; resolveComponent in the .ts orchestrator is not transformed by Nuxt…`.
- The issue or PR number goes at the end in parentheses when there is one: `(#123)`.
- A body is for what the subject cannot hold (a decision, a trade-off), after a blank line.
- Keep the attribution trailers the session asks for (`Co-Authored-By`, `Claude-Session`) as the final lines.

**The first commit's subject becomes the PR title** (`bin/land` squashes the branch and uses it, adding `(+N commits)`). Write it as the summary of the whole branch; later commits are the details.

## 3. Update: rebase, always

Bring the branch up to date with `main` by **rebasing**. Never merge `main` into the branch, never `git pull` without `--rebase`.

```bash
git fetch origin main
git rebase --reapply-cherry-picks origin/main
```

- Conflicts: resolve in the worktree, `git add <files>`, `git rebase --continue`, rerun the tests.
- Rewriting your own unpublished branch is fine (`--force-with-lease` if it was pushed). Never rewrite history on someone else's branch or on `main`.
- `bin/land` rebases again before landing, so a green rebase now saves a refusal later.

## 4. Merge: through a PR, squash only

Nothing reaches `main` except as **one squash-merged PR**. No direct push to `main`, no merge commits, no rebase-merge.

**Land it**: `bin/land <slug>` runs the checks and tests, squashes the rebased branch into one commit, pushes `land/<slug>-<sha7>`, opens the PR, squash-merges it, pulls `main`, and removes the worktree. Exit codes and their fixes are in `AGENTS.md` (Procedure).

**PR title**: the squash commit's subject (see above), clear enough to read alone in `git log`: `<area>: <what and why>`.

**PR description**: answers four things, in the user's domain language (`docs/GLOSSARY.md`):

1. **What changed**: a short summary, a tree or diff sketch for structural changes.
2. **Why**: the problem or issue (`Closes #N`).
3. **Evidence**: tests run, before/after output or screenshot.
4. **Risk**: reversible or not, and what it touches.

Use the `pr` skill's template when writing a body by hand (a PR opened outside `bin/land`); in either case it ends with the attribution line the session asks for.

**After the merge**: the branch and worktree are gone; follow-up work restarts from the latest `main` in a new worktree.
