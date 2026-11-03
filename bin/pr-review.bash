#!/usr/bin/env bash
# pr-review — start one reviewer session on a builder's PR, in its worktree.
#   bin/pr-review <pr#> [spawn opts…]
# The worktree first follows origin/<branch>, fast-forward only
# (bin/lib/follow-origin.sh): a cloud builder pushed commits the worktree, left
# at the launch commit, lacks. Diverged from it, or the fetch failed: refused
# (exit 5 or 2), the worktree untouched.
# A stack floor (proposal 2026-10-28-d1): the base is the head of an open PR,
# so the head is rewritten when that one merges. "This run" says so (no ci-fast
# requested, reviewer.md) and runtime/review-floor/pr<N> holds the PR below,
# for bin/sweep to start a real review, not a carry-over, once the base is the
# release; any other review removes it. auto/* is no floor (its batch has its
# PR, bin/auto-merge wants the head's ci-fast), nor is anything when gh fails.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
. "$here/lib/follow-origin.sh"

pr=${1:?PR number required}; shift
read -r branch base < <(gh -R "$INKLYNE_REPO" pr view "$pr" --json headRefName,baseRefName --jq '"\(.headRefName) \(.baseRefName)"')
floor=""
case $base in
  auto/*) ;;
  *) floor=$(gh -R "$INKLYNE_REPO" pr list --state open --head "$base" --json number \
       --jq '.[0].number // empty' 2>/dev/null) || floor="" ;;
esac
floor_marker="$RUNTIME/review-floor/pr$pr"
if [ -n "$floor" ]; then
  mkdir -p "${floor_marker%/*}" && echo "$floor" > "$floor_marker"
else
  rm -f "$floor_marker"
fi
issue=${branch%%-*}
wt="$INKLYNE_DIR/.claude/worktrees/$branch"
[ -d "$wt" ] || { echo "no worktree for $branch at $wt" >&2; exit 1; }
git -C "$wt" fetch -q origin "$base"
err=$(follow_origin "$wt" "$branch" 2>&1) || { rc=$?; echo "$err: not reviewed" >&2; exit "$rc"; }

prompt=$(mktemp)
trap 'rm -f "$prompt"' EXIT
{
  printf 'Review inklyne PR #%s (%s)\n\n' "$pr" "$branch"
  cat "$(prompt_path reviewer)"
  printf '\n## This run\n- GUILDERY_HOME: %s\n- PR: #%s (%s)\n- Issue: #%s\n- Branch: %s (worktree: %s)\n- Release branch: %s\n' \
    "$GUILDERY_HOME" "$pr" "$INKLYNE_REPO" "$issue" "$branch" "$wt" "$base"
  [ -z "$floor" ] || printf -- '- Stack floor: base %s is the head of open PR #%s\n' "$base" "$floor"
} > "$prompt"

scope=(--item "pr-$pr" --release "$base" --dept qa)
[[ $issue =~ ^[0-9]+$ ]] && scope+=(--item "issue-$issue")
"$here/guildery" spawn "review-$pr" "${scope[@]}" --cwd "$wt" --prompt-file "$prompt" "$@"
