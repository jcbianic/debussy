# follow-origin.sh — sourced by bin/build, bin/guildery and bin/pr-review: a
# builder's worktree brought to what was pushed on its branch.
#   follow_origin <worktree> <branch>
# Fetches <branch> from origin, then fast-forwards the worktree to
# origin/<branch>, only that (improve-2026-10-23-g1): a cloud builder commits
# on origin only, and the review, the verify queue (the worktree's HEAD) and
# bin/release-merge (green on the PR's head exactly) read the worktree. At
# origin/<branch> or ahead of it (a local builder's commits not pushed yet):
# left as is. Never resets, never forces.
# Returns 0 at origin/<branch> or ahead of it; 2 the fetch failed (no <branch>
# on origin, or no network); 5 the worktree and origin/<branch> have diverged
# (commits origin lacks, and origin has others: rebased and force-pushed
# elsewhere) or the fast-forward was refused (uncommitted changes in its way):
# the worktree untouched. Why on stderr, one line ending on the cause: the
# caller appends what it does not do.
follow_origin() {
  local wt=$1 branch=$2 out
  git -C "$wt" fetch -q origin "$branch" 2>/dev/null || { echo "$branch: cannot fetch it from origin" >&2; return 2; }
  git -C "$wt" merge-base --is-ancestor "origin/$branch" HEAD && return 0
  if ! git -C "$wt" merge-base --is-ancestor HEAD "origin/$branch"; then
    echo "$branch: the worktree and origin/$branch have diverged" >&2; return 5
  fi
  out=$(git -C "$wt" merge -q --ff-only "origin/$branch" 2>&1) ||
    { echo "$branch: fast-forward to origin/$branch refused ($(tr '\n' ' ' <<<"$out" | cut -c1-300))" >&2; return 5; }
}
