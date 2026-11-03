#!/usr/bin/env bash
# build — start one builder: a worktree on a release branch + a builder session.
#   bin/build <issue#> <branch> <specialist> [--release release/<id>|auto/<YYYY-MM-DD>[-<n>] [--routine <objective id>]] [spawn opts…]
#   bin/build --deps <YYYY-MM> [spawn opts…]
#   bin/build 1902 1902-fix-continue-writing-owned frontend-dev --model slow --budget 10
# Effort (improve-2026-10-05-d5): without --effort in the spawn opts, from the
# issue's effort:* label against the console's BUILD_EFFORT (E) on
# low<medium<high<xhigh<max: effort:small one step below E, effort:medium or no
# label (gh failing included) E, effort:large/epic one step above, bounded to
# low and max. A --effort given here wins. Not for --deps.
# Delivery mode (DELIVERY_BASE set, guildery.conf): --release defaults to it, it
# alone is taken without the release/ prefix, no grill gate, and the Guildery
# only fetches origin/<base>: absent, exit 3, never created nor pushed.
# --release defaults to RELEASE_BRANCH. A release branch that doesn't exist yet
# is cut from origin/main and pushed (the Guildery owns release/*, README §5).
# Refused while the release's grill hasn't passed (bin/grill gate, Director
# 2026-10-02: the grill is required before anything is built on a release).
# auto/<date> (the reset day, norms/L5-quality.md § « Branches auto/<date> »),
# or auto/<date>-<n> once the lots before it are closed (proposal 2026-10-06-d14):
# cut from origin/main the same way, no grill gate (no product decision enters
# it). --routine <id> (auto/* only; governor.md § Drive, level 6): the objective
# of operating/routines.json the chantier serves; the builder may touch the
# files under AUTO_PATHS plus that objective's scope (`paths`, Director
# 2026-10-05, ask 1908e8d7a7 B; bin/lib/auto_scope.py), the files bin/auto-merge
# takes. Without it, or with no scope, AUTO_PATHS only. An unknown id is refused.
# --deps <YYYY-MM> (norms/L5-quality.md § « Mises à jour de dépendances »): the
# open Dependabot frontend/backend PRs onto main, taken together on
# deps/<YYYY-MM> (cut from origin/main, or its pushed head on a relaunch), no
# grill gate, a PR to main labelled `deps` without milestone; session
# deps-<YYYY-MM>. The Director merges it.
# Where (proposal 2026-10-22-d3): operating/workers.json `build.where`, `cloud`
# or `local` (absent or another value: local). In the cloud, the worktree is
# only the launch point: its branch is pushed (on a relaunch, and before the
# review, it follows what the cloud session pushed, fast-forward only:
# bin/lib/follow-origin.sh), and `bin/guildery spawn --cloud`
# starts the session in Claude Code's cloud from it, which clones the branch
# from GitHub; the prompt carries norms/L5-quality.md, which it can't reach.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
. "$here/lib/follow-origin.sh"
where=$(jq -r '.build.where // "local"' "$WORKERS_FILE" 2>/dev/null) || where=local
case $where in cloud|local) ;; *) echo "operating/workers.json build.where: « $where » unknown, local" >&2; where=local ;; esac
cloud_opts=(); [ "$where" = local ] || cloud_opts=(--cloud)

# The branch the cloud session clones, on GitHub at the worktree's head.
cloud_branch() { # worktree branch
  local rc=0 err
  err=$(follow_origin "$1" "$2" 2>&1) || rc=$?
  case $rc in
    0) ;;
    2) git -C "$1" push -q -u origin "$2" ;;
    *) echo "$err: not launched in the cloud" >&2; exit 5 ;;
  esac
  echo "where: cloud ($2 on origin)" >&2
}
# The prompt's end in the cloud: where it runs, and the norms it can't read there.
cloud_tail() {
  printf -- '\n- Where: **cloud** (Claude Code cloud session): the section « En cloud » above replaces every step that names `$GUILDERY_HOME` or its tools; `norms/L5-quality.md` follows.\n\n## norms/L5-quality.md (the Guildery'"'"'s, unreachable from the cloud)\n\n'
  cat "$GUILDERY_HOME/norms/L5-quality.md"
}

if [ "${1:-}" = --deps ]; then
  month=${2:?--deps needs YYYY-MM}; shift 2
  [[ $month =~ ^[0-9]{4}-(0[1-9]|1[0-2])$ ]] || { echo "bad --deps: $month (YYYY-MM)" >&2; exit 2; }
  branch="deps/$month"; wt="$INKLYNE_DIR/.claude/worktrees/$branch"
  lots=$(gh pr list -R "$INKLYNE_REPO" --state open --base main --author app/dependabot --limit 50 \
    --json number,title,headRefName,url \
    --jq '.[] | select(.headRefName | test("^dependabot/[^/]+/(frontend|backend)/")) | "- #\(.number) `\(.headRefName)`: \(.title) (\(.url))"') ||
    { echo "cannot list the Dependabot PRs (gh)" >&2; exit 3; }
  [ -n "$lots" ] || { echo "no open Dependabot frontend/backend PR onto main: nothing to build" >&2; exit 3; }
  git -C "$INKLYNE_DIR" fetch -q origin main
  if [ ! -d "$wt" ]; then
    if git -C "$INKLYNE_DIR" rev-parse -q --verify "refs/heads/$branch" >/dev/null; then
      git -C "$INKLYNE_DIR" worktree add -q "$wt" "$branch"
    elif git -C "$INKLYNE_DIR" fetch -q origin "$branch" 2>/dev/null; then
      git -C "$INKLYNE_DIR" worktree add -q -b "$branch" "$wt" "origin/$branch"
    else
      git -C "$INKLYNE_DIR" worktree add -q -b "$branch" "$wt" origin/main
      echo "cut $branch from origin/main" >&2
    fi
  fi
  [ "$where" = local ] || cloud_branch "$wt" "$branch"
  prompt=$(mktemp)
  trap 'rm -f "$prompt"' EXIT
  {
    printf 'Dependency update %s: the Dependabot lots of %s for inklyne\n\n' "$branch" "$month"
    cat "$(prompt_path builder)"
    printf '\n## This run: a dependency lot (overrides the steps above where they differ)\n'
    printf -- '- GUILDERY_HOME: %s\n- Branch: %s (worktree: %s), the PR head; base branch: `main`\n' \
      "$GUILDERY_HOME" "$branch" "$wt"
    printf -- '- No issue, no scope skill; specialists for the fixes: `frontend-dev`, `backend-dev` (builder step 3). The work is these Dependabot PRs onto main:\n%s\n' "$lots"
    cat <<EOF
- Rules: \`norms/L5-quality.md\` § « Mises à jour de dépendances ». Application code may change: the Director merges this PR, never \`bin/auto-merge\`.
1. **Take the bumps.** For each PR above, \`git fetch origin <head>\` and cherry-pick its commits (\`git cherry-pick origin/main..FETCH_HEAD\`): no merge commit (L5 Git flow). A lockfile conflict is resolved by regenerating it (\`yarn install\` in frontend/, \`uv lock\` in backend/) from the merged manifest, never by hand. Install both sides (\`yarn install --frozen-lockfile\`, \`uv sync\`).
2. **Draft PR at once**, so the queue can verify it and the tick knows the lot is taken: push, then \`gh pr create -R $INKLYNE_REPO --draft --base main --head $branch --label deps\` (create the label once if missing: \`gh label create deps -R $INKLYNE_REPO --description "Lot de mises à jour Dependabot"\`), no milestone. Title: \`⬆️(deps): lot Dependabot $month (frontend + backend)\`.
3. **Fix what breaks**, through the queue: commit, \`\$GUILDERY_HOME/bin/verify request <PR#> --wait\` (\`make ci-fast\`), read \`failures_tail\`, fix, again. Never weaken a test to make it pass (assertion removed, skip, longer timeout without cause): the review treats it as a blocker.
4. **Withdraw a bump** whose fix exceeds the L5 size caps (400 added lines, 15 files, lockfiles excluded: \`\$GUILDERY_HOME/bin/pr-size --local main\`), touches a protected path (auth, billing, migrations, infra, AI prompts) or needs a product decision: keep its previous version (manifest and lockfile), and open one issue for it without milestone (\`gh issue create -R $INKLYNE_REPO --label dept:tech --label type:chore\`: package, versions, what breaks, why it was withdrawn, the PR it came from).
5. **Full make ci before the review.** Once ci-fast is green, push, then \`\$GUILDERY_HOME/bin/verify deps $month --wait\`: \`make ci\` (E2E, migrations round-trip) on the pushed head of $branch in the queue's own worktree, behind any release's run. Foreground, with the longest bash timeout you have: it can take 2 h and more. If the wait is cut, the run goes on: \`bin/verify status\` shows it; while it is queued or running, \`bin/verify deps $month --wait\` again answers with the same run; once it has ended, read its \`runtime/verify/results/<id>.json\`. Exit 0 green; 1 red (\`failures_tail\`, \`checks_log\`: fix, ci-fast, push, run it again); 2 refused (push first); 3 not verified (stale: you pushed meanwhile; error: \`reason\`, not a test failure; run it again once, then say so in the PR and stop).
6. **Ready only on a green make ci** on the PR's head commit: PR body = TL;DR (internal: dependencies, no change for the writer unless a fix changes behaviour), the bumps taken (package, from → to, per side), the fixes made (file, why), the bumps withdrawn with their issue, the make ci result (status, commit sha, finished_at, result path), one line \`Remplace #N\` per Dependabot PR above. Then \`gh pr ready\`, label \`pr:ready-for-review\`. The Director merges it; Dependabot closes its own PRs once main has the versions. Never merge, never close a Dependabot PR.
EOF
    [ "$where" = local ] || cloud_tail
  } > "$prompt"
  "$here/guildery" spawn "deps-$month" --item "deps-$month" --dept tech \
    --cwd "$wt" --prompt-file "$prompt" "${cloud_opts[@]}" "$@"
  exit
fi

issue=${1:?issue number required}; branch=${2:?branch required}; specialist=${3:?specialist required}
shift 3
release=${DELIVERY_BASE:-$RELEASE_BRANCH}; routine=""; spawn_opts=()
while [ $# -gt 0 ]; do
  case $1 in
    --release) release=${2:?--release needs a branch}; shift 2 ;;
    --routine) routine=${2:?--routine needs an objective id}; shift 2 ;;
    *) spawn_opts+=("$1"); shift ;;
  esac
done
# Delivery mode (DELIVERY_BASE, guildery.conf): that branch, and only it, is taken as it is.
delivery=0; [ -z "$DELIVERY_BASE" ] || [ "$release" != "$DELIVERY_BASE" ] || delivery=1
# And nothing else: any other base would take the release train's path below, which cuts a
# release/* or auto/* branch from origin/main and PUSHES it to the product's repository.
if [ -n "$DELIVERY_BASE" ] && [ "$delivery" = 0 ]; then
  echo "delivery mode ($DELIVERY_BASE): refusing --release $release: the Guildery builds on the delivery base only, never cuts or pushes another branch" >&2
  exit 2
fi
if [ "$delivery" = 0 ]; then
  case $release in release/*|auto/*) ;; *) release="release/$release" ;; esac
  [[ $release =~ ^(release/.+|auto/[0-9]{4}-[0-9]{2}-[0-9]{2}(-[0-9]+)?)$ ]] || { echo "bad --release: $release (auto/<YYYY-MM-DD>[-<n>])" >&2; exit 2; }
fi
scope=""
if [ -n "$routine" ]; then
  [[ $release == auto/* ]] || { echo "--routine is for auto/<YYYY-MM-DD> only, not $release" >&2; exit 2; }
  scope=$(python3 "$here/lib/auto_scope.py" scope "$routine") || exit 2
fi
wt="$INKLYNE_DIR/.claude/worktrees/$branch"

if [[ $release != auto/* && $delivery = 0 ]]; then
  "$here/grill" gate "$release" || { echo "refusing to build #$issue on $release: its grill comes first" >&2; exit 4; }
fi

if [ "$delivery" = 1 ]; then
  # The delivery base is the product's: fetched, never created nor pushed.
  git -C "$INKLYNE_DIR" fetch -q origin "$release" 2>/dev/null ||
    { echo "delivery base $release: origin/$release is absent (fetch failed); the Guildery never creates or pushes it" >&2; exit 3; }
else
  git -C "$INKLYNE_DIR" fetch -q origin main
  if ! git -C "$INKLYNE_DIR" fetch -q origin "$release" 2>/dev/null; then
    git -C "$INKLYNE_DIR" push -q origin "origin/main:refs/heads/$release"
    git -C "$INKLYNE_DIR" fetch -q origin "$release"
    echo "cut $release from origin/main" >&2
  fi
fi
if [ ! -d "$wt" ]; then
  # A cloud relaunch takes up the branch its session pushed; anywhere else, a new branch off the release.
  base="origin/$release"
  if [ "$where" = cloud ] && git -C "$INKLYNE_DIR" fetch -q origin "$branch" 2>/dev/null; then base="origin/$branch"; fi
  git -C "$INKLYNE_DIR" worktree add -q -b "$branch" "$wt" "$base"
fi
[ "$where" = local ] || cloud_branch "$wt" "$branch"

has_effort=""
for o in "${spawn_opts[@]}"; do [ "$o" = --effort ] && has_effort=1; done
if [ -z "$has_effort" ] && [ "$where" = local ]; then   # the cloud runs on the account's own model and effort
  label=$(gh issue view "$issue" -R "$INKLYNE_REPO" --json labels \
    --jq '[.labels[].name | select(startswith("effort:"))][0] // ""' 2>/dev/null) || label=""
  levels=(low medium high xhigh max); e=""
  for k in "${!levels[@]}"; do [ "${levels[$k]}" = "$BUILD_EFFORT" ] && e=$k; done
  if [ -n "$e" ]; then
    case $label in
      effort:small) [ "$e" -gt 0 ] && e=$((e - 1)) ;;
      effort:large|effort:epic) [ "$e" -lt 4 ] && e=$((e + 1)) ;;
    esac
    spawn_opts+=(--effort "${levels[$e]}")
    echo "effort ${levels[$e]} (label ${label:-none}, réglage $BUILD_EFFORT)" >&2
  fi
fi

prompt=$(mktemp)
trap 'rm -f "$prompt"' EXIT
{
  printf 'Build inklyne #%s on %s (%s)\n\n' "$issue" "$branch" "$specialist"
  cat "$(prompt_path builder)"
  printf '\n## This run\n- GUILDERY_HOME: %s\n- Issue: #%s (%s)\n- Branch: %s (worktree: %s)\n- Release branch: %s\n- Specialist: %s\n' \
    "$GUILDERY_HOME" "$issue" "$INKLYNE_REPO" "$branch" "$wt" "$release" "$specialist"
  if [ "$delivery" = 1 ]; then
    printf -- '- Delivery base: `%s` (DELIVERY_BASE): the branch is cut from origin/%s and the PR targets it; no release, no milestone. Never push or merge into it.\n' "$release" "$release"
  fi
  if [[ $release == auto/* ]]; then
    printf -- '- Auto branch (norms/L5-quality.md § « Branches auto/<date> »): the PR targets `%s`, no milestone, label `auto`.' "$release"
    if [ -n "$routine" ]; then
      printf ' Objective `%s` (operating/routines.json).' "$routine"
    fi
    printf ' Touch only files under: %s (AUTO_PATHS)' "$AUTO_PATHS"
    if [ -n "$scope" ]; then
      printf ' and %s (the objective'"'"'s file scope, set by the Director)' "$scope"
    fi
    printf '; entries ending in `/` are directories, the others exact files. Never a protected path (auth, billing, migrations, infra, AI prompts), even inside them: bin/auto-merge refuses a PR with any file outside these or protected. '
    printf 'Never weaken a test to make it pass (assertion removed, skip). Only the test-factorisation routine may delete a test, when another covers the same lines with the same or stronger assertions, and then the PR body lists each deletion with its covering test and the coverage before/after (norms/L5-quality.md 2b). If the cause is in a file outside these, change nothing there: say so on the issue and stop (it becomes an issue for a release).\n'
  fi
  [ "$where" = local ] || cloud_tail
} > "$prompt"

"$here/guildery" spawn "build-$issue" --item "issue-$issue" --release "$release" --dept tech \
  --cwd "$wt" --prompt-file "$prompt" "${cloud_opts[@]}" "${spawn_opts[@]}"
