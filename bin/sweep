#!/usr/bin/env bash
# sweep — bash-only pass over open PRs on every release/* branch (ADR 0009 D25
# extension), run by each tick. Four jobs, each once per trigger:
#  1. Size box: when a PR's head moves, bin/pr-size rewrites the app-code size
#     box in its body (Director 2026-09-27: every PR shows the app code it adds).
#  2. Stalls: "review posts blockers -> someone fixes them" used to happen only
#     if a governor run noticed (2026-09-26 overnight gap, see memory/journal).
#     A needs-fixes review with no follow-up session since becomes one governor
#     mailbox message. Pushed commits with no review since: sweep starts
#     bin/pr-review itself (improve 2026-10-19-d2), and mails the governor only
#     when it is refused, with the refusal. A review "blocked by base" (gate red
#     outside the diff, improve 2026-10-03-d32) is no stall: no builder to
#     relaunch; one message once the base's head is no longer the reviewed one.
#     Commits that only rebase the reviewed head (every commit `=` to git
#     range-diff, base change touching none of the PR's files) are no stall
#     either: sweep carries the review over in a new comment (improve
#     2026-10-05-d16); ci-fast is never carried, the new head needs its own.
#     Except a stack floor turned root (runtime/review-floor/pr<N>, left by
#     bin/pr-review, and the base now the release, proposal 2026-10-28-d1):
#     its review requested no ci-fast, so sweep starts bin/pr-review instead,
#     whose review requests it; sweep itself never requests one.
#  3. Ready: a PR whose latest Guildery review says ready for Director becomes
#     one governor message, so the Director hears about it without asking. If it
#     is still draft (a resumed builder doesn't redo builder.md step 5), sweep
#     takes it out of draft and relabels it pr:ready-for-review first
#     (improve 2026-10-03-d20). A PR labelled status:blocked is held: neither
#     promoted nor announced, until the label goes (improve 2026-10-24-d1).
#  4. Tidy: a PR onto release/<v> (stacked ones included) without a milestone
#     gets the milestone <v> if it exists, and a PR merged into release/* sheds
#     its pr:ready-for-review / pr:in-progress / pr:planning labels (builder.md
#     step 5 sets them, nothing removed them at merge) and gets <v> too: the
#     straighten passes kept catching these up (improve 2026-10-06-d21). No
#     session, no LLM; a failed gh call is logged and retried next pass.
# The governor decides what to do; apart from that one promotion, the tidy and
# the review start of an unreviewed PR, this script only detects and flags.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
# An instance with no product repository yet (INKLYNE_REPO empty in its
# instance.conf): nothing to sweep, no gh call (as bin/observe).
[ -n "$INKLYNE_REPO" ] || exit 0
# Delivery mode (DELIVERY_BASE, guildery.conf): the product repository is the
# product's own flow; sweep would label, comment, promote and tidy it. It writes
# nothing on GitHub, and exits before its stamp.
if [ -n "$DELIVERY_BASE" ]; then echo "delivery mode: sweep skipped"; exit 0; fi

# GitHub GraphQL quota (5000 points/h): followup ticks fire at every session end,
# so at most one pass per SWEEP_MIN_INTERVAL_MIN minutes (improve 2026-10-03-d2).
# The stamp is touched before any gh call, so a pass failing on quota is not
# retried at every tick.
stamp="$RUNTIME/sweep.last"
if [ -e "$stamp" ] &&
   [ $(( $(date +%s) - $(stat -c %Y "$stamp") )) -lt $(( SWEEP_MIN_INTERVAL_MIN * 60 )) ]; then
  exit 0
fi
mkdir -p "$RUNTIME" && touch "$stamp"

flagged_dir="$RUNTIME/sweep-flagged"
size_dir="$RUNTIME/pr-size"
mkdir -p "$flagged_dir" "$size_dir" "$MAILBOXES/governor"

epoch() { date -d "$1" +%s 2>/dev/null || echo 0; }
mail() { # pr kind → path of a new governor message
  printf '%s/%s-sweep-pr%s-%s.md' "$MAILBOXES/governor" "$(date -u +%Y%m%dT%H%M%S)" "$1" "$2"
}

# The head a PR's last review read, when its head now only rebases it (improve
# 2026-10-05-d16): the beforeCommit of the first force-push since the review,
# committed before it, the force-pushes after it chaining up to the head. It
# holds if git range-diff says `=` on every commit (no merge commit) and the base
# change brings nothing touching the PR's files (Director 2026-10-04). The old
# fork point is old~<commits now>, and must sit on the base as it was (the base
# now, or a head it was force-pushed from or to, BaseRefForcePushedEvent):
# otherwise a commit was dropped from the PR. Prints "old fork-old fork-new",
# else status 1 (nothing pushed since, a force-push missing, any git failure).
rebased_only() { # pr base head review_at
  local pr=$1 base=$2 new=$3 at=$4 tl old sha mb k o on_base="" out rd n_eq pr_files base_files
  local g=(git -C "$INKLYNE_DIR")
  tl=$(gh api graphql -F pr="$pr" -f owner="${INKLYNE_REPO%/*}" -f name="${INKLYNE_REPO#*/}" -f query='
query($owner:String!, $name:String!, $pr:Int!) { repository(owner:$owner, name:$name) { pullRequest(number:$pr) {
  timelineItems(itemTypes:[HEAD_REF_FORCE_PUSHED_EVENT, BASE_REF_FORCE_PUSHED_EVENT], last:100) { nodes {
    __typename ... on HeadRefForcePushedEvent { createdAt beforeCommit { oid committedDate } afterCommit { oid } }
    ... on BaseRefForcePushedEvent { beforeCommit { oid } afterCommit { oid } } } } } } }' 2>>"$LOGS/tick.log") || return 1
  old=$(jq -r --arg at "$at" --arg head "$new" '
      [.data.repository.pullRequest.timelineItems.nodes[]
       | select(.__typename == "HeadRefForcePushedEvent" and .createdAt > $at)] | sort_by(.createdAt) as $e
      | select(($e | length) > 0 and all($e[]; .beforeCommit != null and .afterCommit != null)
               and $e[0].beforeCommit.committedDate <= $at and $e[-1].afterCommit.oid == $head
               and all(range(1; $e | length); $e[.].beforeCommit.oid == $e[. - 1].afterCommit.oid))
      | $e[0].beforeCommit.oid' <<<"$tl") || return 1
  [ -n "$old" ] || return 1
  for sha in "$old" "$new"; do
    "${g[@]}" cat-file -e "$sha^{commit}" 2>/dev/null ||
      "${g[@]}" fetch -q origin "$sha" 2>>"$LOGS/tick.log" || return 1
  done
  "${g[@]}" fetch -q origin "+refs/heads/$base:refs/remotes/origin/$base" 2>>"$LOGS/tick.log" || return 1
  mb=$("${g[@]}" merge-base "$new" "origin/$base" 2>>"$LOGS/tick.log") || return 1
  k=$("${g[@]}" rev-list --count "$mb..$new") || return 1
  [ "$k" -gt 0 ] || return 1
  o=$("${g[@]}" rev-parse -q --verify "$old~$k^{commit}") || return 1
  out=$("${g[@]}" rev-list --merges "$mb..$new") && [ -z "$out" ] || return 1
  out=$("${g[@]}" rev-list --merges "$o..$old") && [ -z "$out" ] || return 1
  for sha in "origin/$base" $(jq -r '.data.repository.pullRequest.timelineItems.nodes[]
      | select(.__typename == "BaseRefForcePushedEvent") | .beforeCommit.oid, .afterCommit.oid | select(. != null)' <<<"$tl"); do
    "${g[@]}" cat-file -e "$sha^{commit}" 2>/dev/null ||
      "${g[@]}" fetch -q origin "$sha" 2>>"$LOGS/tick.log" || continue
    "${g[@]}" merge-base --is-ancestor "$o" "$sha" 2>/dev/null && { on_base=1; break; }
  done
  [ -n "$on_base" ] || return 1
  rd=$("${g[@]}" range-diff --no-color -s "$o..$old" "$mb..$new" 2>>"$LOGS/tick.log") || return 1
  n_eq=$(grep -cE '^ *[0-9]+: +[0-9a-f]+ = +[0-9]+: +[0-9a-f]+( |$)' <<<"$rd" || true)
  [ "$n_eq" -eq "$k" ] && [ "$(grep -c . <<<"$rd" || true)" -eq "$k" ] || return 1
  pr_files=$("${g[@]}" diff --name-only --no-renames "$o" "$old") || return 1
  out=$("${g[@]}" diff --name-only --no-renames "$mb" "$new") || return 1
  pr_files=$(printf '%s\n%s\n' "$pr_files" "$out" | sort -u)
  base_files=$("${g[@]}" diff --name-only --no-renames "$o" "$mb") || return 1
  base_files=$(sort -u <<<"$base_files")
  [ -z "$(comm -12 <(printf '%s\n' "$pr_files" | grep .) <(printf '%s\n' "$base_files" | grep .))" ] || return 1
  echo "$old $o $mb"
}

# Open milestones, read once per pass for the tidy (job 4): a release without
# one gets none set. On failure none is set this pass.
milestones=$(gh api "repos/$INKLYNE_REPO/milestones?state=open&per_page=100" --paginate \
    --jq '.[].title' 2>>"$LOGS/tick.log") || {
  milestones=""
  echo "$(date -Iseconds) sweep: milestone list failed, no milestone set this pass" >> "$LOGS/tick.log"
}
has_milestone() { [ -n "$1" ] && grep -qxF -- "$1" <<<"$milestones"; }

# PRs onto a release/* branch, then those stacked on them (base = the head of a
# PR already kept, improve 2026-10-03-d34), with the release/* branch at the
# bottom of its stack, the PR it stacks on and the milestone ("-" for a release
# PR or no milestone: tab is IFS whitespace, an empty field before labels would
# shift them).
gh pr list -R "$INKLYNE_REPO" --state open --limit 100 \
    --json number,headRefName,baseRefName,headRefOid,body,isDraft,labels,milestone \
    --jq 'def stacked($all): (map({key: .headRefName, value: {number, release}}) | from_entries) as $h
            | map(.number) as $kept
            | [$all[] | select($h[.baseRefName] != null and (.number as $n | $kept | any(. == $n) | not))
               | .parent = $h[.baseRefName].number | .release = $h[.baseRefName].release];
          . as $all
          | [.[] | select(.baseRefName | startswith("release/")) | .parent = "-" | .release = .baseRefName]
          | until(stacked($all) == []; . + stacked($all))
          | .[] | [.number, .headRefName, .baseRefName, .headRefOid,
             ((.body // "") | test("(^|\n)[ \t>*_#]*TL;?DR"; "i")),
             .isDraft, .release, .parent, (.milestone.title // "-"),
             ([.labels[].name] | join(","))] | @tsv' |
while IFS=$'\t' read -r pr branch base head has_tldr is_draft release parent milestone labels; do
  if [ "$(cat "$size_dir/pr$pr.sha" 2>/dev/null)" != "$head" ]; then
    if "$here/pr-size" "$pr" --update >/dev/null 2>>"$LOGS/tick.log"; then
      echo "$head" > "$size_dir/pr$pr.sha"
    else
      echo "$(date -Iseconds) sweep: pr-size $pr failed" >> "$LOGS/tick.log"
    fi
  fi

  # 4. Tidy: the release's milestone on a PR that has none.
  if [ "$milestone" = - ] && has_milestone "${release#release/}"; then
    if gh pr edit "$pr" -R "$INKLYNE_REPO" --milestone "${release#release/}" >/dev/null 2>>"$LOGS/tick.log"; then
      echo "$(date -Iseconds) sweep: PR $pr milestone ${release#release/} set" >> "$LOGS/tick.log"
    else
      echo "$(date -Iseconds) sweep: milestone ${release#release/} on PR $pr failed" >> "$LOGS/tick.log"
    fi
  fi

  wt="$INKLYNE_DIR/.claude/worktrees/$branch"
  [ -d "$wt" ] || continue   # not built via bin/build (e.g. Director's own session): not ours to chase

  last_commit_at=$(gh pr view "$pr" -R "$INKLYNE_REPO" --json commits \
    --jq '.commits[-1].committedDate // empty')
  [ -n "$last_commit_at" ] || continue   # no commits yet, nothing to chase

  last_review_json=$(gh pr view "$pr" -R "$INKLYNE_REPO" --json comments \
    --jq '[.comments[] | select(.body | test("^\\s*#*\\s*Guildery review"; "i"))] | last // empty')
  review_at=""; review_verdict="ready"; verdict_line=""; base_ref=""
  if [ -n "$last_review_json" ]; then
    review_at=$(jq -r '.createdAt' <<<"$last_review_json")
    review_body=$(jq -r '.body' <<<"$last_review_json")
    if grep -qi 'verdict.*needs fixes' <<<"$review_body"; then
      review_verdict="needs fixes"
    elif verdict_line=$(grep -i -m1 'verdict.*blocked by base' <<<"$review_body"); then
      review_verdict="blocked by base"   # "… @ <base head>, attend #N"
      base_ref=$(grep -oE '@[[:space:]`]*[0-9a-f]{7,40}' <<<"$verdict_line" | grep -oE '[0-9a-f]{7,40}' || true)
      base_ref=${base_ref%%$'\n'*}
    fi
  fi

  # Trigger = the newest unresolved step: commits with no review since them,
  # or a "needs fixes" review with no newer commit fixing it.
  trigger_at="" trigger_kind=""
  if [ -z "$review_at" ] || [ "$(epoch "$last_commit_at")" -gt "$(epoch "$review_at")" ]; then
    trigger_at="$last_commit_at"; trigger_kind="unreviewed commits"
  elif [ "$review_verdict" = "needs fixes" ]; then
    trigger_at="$review_at"; trigger_kind="needs-fixes review"
  fi
  if [ -z "$trigger_at" ] && [ "$review_verdict" = "blocked by base" ]; then
    # Nothing for a builder to fix. Marker pr<N>.base = "<review_at> <base head
    # the review saw> [mailed]"; a review naming no head takes the first seen.
    now_head=$(git -C "$INKLYNE_DIR" ls-remote origin "refs/heads/$base" 2>>"$LOGS/tick.log" | cut -f1) || now_head=""
    if [ -z "$now_head" ]; then
      echo "$(date -Iseconds) sweep: git ls-remote $base failed (PR $pr blocked by base)" >> "$LOGS/tick.log"
      continue
    fi
    marker="$flagged_dir/pr$pr.base"
    m_at="" m_ref="" m_mailed=""
    [ -f "$marker" ] && read -r m_at m_ref m_mailed < "$marker" || true
    [ "$m_at" = "$review_at" ] || { m_ref=${base_ref:-$now_head}; m_mailed=""; }
    if [ -z "$m_mailed" ] && [[ $now_head != "$m_ref"* ]]; then
      m_mailed=mailed
      {
        printf 'from: sweep\n\n'
        printf 'PR #%s (%s, onto %s) was blocked by its base: the Guildery review of %s UTC says « %s ».\n' \
          "$pr" "$branch" "$base" "$review_at" "$(tr -d '*`' <<<"$verdict_line" | sed 's/^[[:space:]>-]*//')"
        printf 'The base has moved since: %s is now @ %s (the review saw %s).\n' "$base" "${now_head:0:8}" "${m_ref:0:8}"
        printf 'base bougée : rebase + bin/verify + bin/pr-review #%s (rebase in %s, bin/verify request %s --wait, then bin/pr-review %s).\n' \
          "$pr" "$wt" "$pr" "$pr"
      } > "$(mail "$pr" base-moved)"
    fi
    echo "$review_at $m_ref $m_mailed" > "$marker"
    continue
  fi
  if [ -z "$trigger_at" ]; then
    # Ready for Director: tell him once per review.
    [ -n "$review_at" ] || continue
    # Held by the governor (status:blocked): no promotion, no mail; the marker
    # goes, so lifting the label announces it once (improve 2026-10-24-d1).
    case ",$labels," in *,status:blocked,*) rm -f "$flagged_dir/pr$pr.ready"; continue ;; esac
    marker="$flagged_dir/pr$pr.ready"
    [ -f "$marker" ] && [ "$(cat "$marker")" = "$review_at" ] && continue
    # Still draft: nothing pushed since a ready review, so draft means nothing
    # any more. On failure no marker, so the next pass retries.
    promoted="" still_draft=""
    if [ "$is_draft" = true ]; then
      if gh pr ready "$pr" -R "$INKLYNE_REPO" >/dev/null 2>>"$LOGS/tick.log"; then
        promoted=1
        relabel=(--add-label pr:ready-for-review)
        for l in pr:in-progress pr:planning; do
          case ",$labels," in *",$l,"*) relabel+=(--remove-label "$l") ;; esac
        done
        gh pr edit "$pr" -R "$INKLYNE_REPO" "${relabel[@]}" >/dev/null 2>>"$LOGS/tick.log" ||
          echo "$(date -Iseconds) sweep: relabel of PR $pr failed" >> "$LOGS/tick.log"
        echo "$(date -Iseconds) sweep: PR $pr out of draft (review $review_at, nothing pushed since)" >> "$LOGS/tick.log"
      else
        still_draft=1
        echo "$(date -Iseconds) sweep: gh pr ready $pr failed" >> "$LOGS/tick.log"
      fi
    fi
    [ -n "$still_draft" ] || echo "$review_at" > "$marker"
    {
      printf 'from: sweep\n\n'
      where="onto $base"
      [ "$parent" = - ] || where="stacked on #$parent: merge it after #$parent, then retarget it onto $release"
      printf 'PR #%s (%s, %s) is ready for the Director: the Guildery review of %s UTC says so and nothing was pushed since.\n' \
        "$pr" "$branch" "$where" "$review_at"
      [ -z "$promoted" ] || printf 'It was still draft: sweep took it out of draft (gh pr ready) and labelled it pr:ready-for-review.\n'
      [ -z "$still_draft" ] || printf 'It is still draft: gh pr ready failed in sweep. Promote it (gh pr ready %s, label pr:ready-for-review) before telling the Director.\n' "$pr"
      [ "$has_tldr" = true ] || printf 'Its body has no TL;DR yet: write one (what changes for the writer, plain words) with gh pr edit before telling him.\n'
      printf 'Tell the Director now (no reply_to): the TL;DR, the app-code size from the PR box, the link, and where to test it (bin/stack ls, once %s has it).\n' "$release"
    } > "$(mail "$pr" ready)"
    continue
  fi

  # A stack floor turned root: no carry-over, the real review below requests
  # its ci-fast. Once per head, as a tried carry-over (bin/pr-review removes
  # the marker, the next pass must not carry over either).
  if [ "$trigger_kind" = "unreviewed commits" ] && [ -n "$review_at" ] && [ "$parent" = - ] &&
     [ -f "$RUNTIME/review-floor/pr$pr" ]; then
    echo "$head" > "$flagged_dir/pr$pr.carry"
  fi

  # Commits that only rebase the reviewed head: the review is carried over, in a
  # comment the next pass reads as the latest review. Tried once per head
  # (pr<N>.carry); a review blocked by base is not carried (its base moved).
  if [ "$trigger_kind" = "unreviewed commits" ] && [ -n "$review_at" ] &&
     [ "$review_verdict" != "blocked by base" ] &&
     [ "$(cat "$flagged_dir/pr$pr.carry" 2>/dev/null)" != "$head" ]; then
    echo "$head" > "$flagged_dir/pr$pr.carry"
    carried_verdict=$(grep -i -m1 'verdict' <<<"$review_body" || true)
    if [ -n "$carried_verdict" ] && heads=$(rebased_only "$pr" "$base" "$head" "$review_at"); then
      read -r c_old c_from c_mb <<<"$heads"
      if {
           printf '## Guildery review (reconduite)\n%s\n\n' "$carried_verdict"
           printf 'Tête %s = %s à la range-diff (rebase seul), revue du %s reconduite.\n' "${head:0:8}" "${c_old:0:8}" "$review_at"
           printf 'La base passée de %s à %s ne touche aucun fichier de la PR. ' "${c_from:0:8}" "${c_mb:0:8}"
           printf 'ci-fast ne se reconduit pas : la tête %s a besoin de son propre run vert avant le merge.\n\n' "${head:0:8}"
           printf '<!-- guildery -->\n'
         } | gh pr comment "$pr" -R "$INKLYNE_REPO" --body-file - >/dev/null 2>>"$LOGS/tick.log"; then
        mkdir -p "$GUILDERY_HOME/memory/log/events"
        jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --argjson pr "$pr" --arg old "$c_old" --arg new "$head" \
          '{ts: $ts, kind: "review.carried", pr: $pr, old: $old, new: $new}' \
          >> "$GUILDERY_HOME/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
        echo "$(date -Iseconds) sweep: PR $pr review of $review_at carried over (${c_old:0:8} -> ${head:0:8}, rebase only)" >> "$LOGS/tick.log"
        continue
      fi
      echo "$(date -Iseconds) sweep: carried-review comment on PR $pr failed" >> "$LOGS/tick.log"
    fi
  fi

  # Already actioned: a session in this PR's worktree started after the trigger,
  # or one is still running there (a builder's own commits always postdate its
  # start), or a review-<pr> / build-<pr> start waits in runtime/spawn-queue/
  # with --cwd on the worktree. No marker in that case, so the next tick
  # re-checks once it ends.
  acted=""
  for f in "$SESSIONS"/*.json; do
    [ -e "$f" ] || continue
    st=$(jq -r --arg wt "$wt" 'select(.cwd == $wt) | .status' "$f")
    [ "$st" = "running" ] && { acted=1; break; }
    ts=$(jq -r --arg wt "$wt" 'select(.cwd == $wt) | .started_at' "$f")
    [ -n "$ts" ] && [ "$(epoch "$ts")" -gt "$(epoch "$trigger_at")" ] && { acted=1; break; }
  done
  if [ -z "$acted" ]; then
    for f in "$SPAWN_QUEUE_DIR"/*.json; do
      [ -e "$f" ] || continue
      jq -e --arg wt "$wt" --arg pr "$pr" '(.role == "review-\($pr)" or .role == "build-\($pr)")
          and ((.args // []) as $a | any(range(0; ($a | length) - 1); $a[.] == "--cwd" and ($a[. + 1] | rtrimstr("/")) == $wt))' \
        "$f" >/dev/null 2>&1 && { acted=1; break; }
    done
  fi
  [ -n "$acted" ] && continue

  # Flag once per trigger: skip if already flagged for this exact trigger_at.
  marker="$flagged_dir/pr$pr.flagged"
  [ -f "$marker" ] && [ "$(cat "$marker")" = "$trigger_at" ] && continue
  echo "$trigger_at" > "$marker"

  # Unreviewed commits: the review starts here, not at a governor wake. Started,
  # or queued (bin/guildery spawn exit 3 « en attente », the tick starts it): no
  # mail, one tick.log line and a review.sweep event. Any other failure: the
  # stalled mail below, with the refusal's last line. Once per trigger (the
  # marker above): a refusal is not retried, the governor has it.
  refusal=""
  if [ "$trigger_kind" = "unreviewed commits" ]; then
    rc=0; out=$("$here/pr-review" "$pr" </dev/null 2>&1) || rc=$?
    [ -z "$out" ] || printf '%s\n' "$out" >> "$LOGS/tick.log"
    if [ "$rc" = 0 ] || { [ "$rc" = 3 ] && grep -q 'en attente' <<<"$out"; }; then
      if [ "$rc" = 0 ]; then
        key=session val=$(tail -n 1 <<<"$out")
        what="review-$pr ${val:0:8}"
      else
        key=queued val=$(grep -oE 'spawn-queue/[^)[:space:]]+\.json' <<<"$out" | head -n 1 || true)
        val=${val#spawn-queue/}
        what="review-$pr en attente (runtime/spawn-queue/$val)"
      fi
      mkdir -p "$GUILDERY_HOME/memory/log/events"
      jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --argjson pr "$pr" --arg k "$key" --arg v "$val" \
        '{ts: $ts, kind: "review.sweep", pr: $pr, ($k): $v}' \
        >> "$GUILDERY_HOME/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
      echo "$(date -Iseconds) sweep: PR $pr unreviewed since $trigger_at: bin/pr-review $pr → $what" >> "$LOGS/tick.log"
      continue
    fi
    refusal=$(grep . <<<"$out" | tail -n 1 || true)
    refusal=${refusal:-exit $rc, no output}
  fi

  msg=$(mail "$pr" stalled)
  {
    printf 'from: sweep\n\n'
    printf 'PR #%s (%s) looks stalled: %s at %s UTC, nothing since (no session ' \
      "$pr" "$branch" "$trigger_kind" "$trigger_at"
    printf 'in its worktree since).\n'
    case "$trigger_kind" in
      "needs-fixes review")
        printf 'Last Guildery review said needs fixes. Spawn a follow-up builder on it (bin/guildery spawn build-%s --resume <prior id> --cwd %s -- "…the blockers…"), or bin/build if none ran yet.\n' "$pr" "$wt" ;;
      "unreviewed commits")
        printf 'No Guildery review posted since. sweep ran bin/pr-review %s, refused (exit %s): « %s ». Fix that cause, then run bin/pr-review %s.\n' \
          "$pr" "$rc" "$refusal" "$pr" ;;
    esac
  } > "$msg"
done

# 4. Tidy, merged side: PRs merged into release/* still carrying a pr:* state
#    label lose it, and get the release's milestone if they have none. One
#    gh pr list per label (several --label means all of them); a PR carrying
#    two shows up twice, with the same line.
for l in pr:ready-for-review pr:in-progress pr:planning; do
  gh pr list -R "$INKLYNE_REPO" --state merged --label "$l" --limit 100 \
      --json number,baseRefName,milestone,labels \
      --jq '.[] | select(.baseRefName | startswith("release/"))
            | [.number, .baseRefName, (.milestone.title // "-"), ([.labels[].name] | join(","))] | @tsv' \
      2>>"$LOGS/tick.log" ||
    echo "$(date -Iseconds) sweep: merged PR list for $l failed" >> "$LOGS/tick.log"
done | sort -u |
while IFS=$'\t' read -r pr base milestone labels; do
  tidy=() done_what=()
  for l in pr:ready-for-review pr:in-progress pr:planning; do
    case ",$labels," in *",$l,"*) tidy+=(--remove-label "$l"); done_what+=("-$l") ;; esac
  done
  if [ "$milestone" = - ] && has_milestone "${base#release/}"; then
    tidy+=(--milestone "${base#release/}"); done_what+=("milestone ${base#release/}")
  fi
  [ ${#tidy[@]} -gt 0 ] || continue
  if gh pr edit "$pr" -R "$INKLYNE_REPO" "${tidy[@]}" >/dev/null 2>>"$LOGS/tick.log"; then
    echo "$(date -Iseconds) sweep: merged PR $pr tidied (${done_what[*]})" >> "$LOGS/tick.log"
  else
    echo "$(date -Iseconds) sweep: tidying merged PR $pr failed (${done_what[*]})" >> "$LOGS/tick.log"
  fi
done

# 5. Director feedback on GitHub (Director 2026-10-01): reviews, inline review
#    comments and PR comments he leaves on any open PR become one governor
#    message per batch, verbatim. Everything runs as his account, so authorship
#    can't tell him from us: what the Guildery posts is a "Guildery review" or
#    carries the <!-- guildery --> marker, and anything else is his.
#    Marker pr<N>.feedback = the newest feedback already handed over.
owner=${INKLYNE_REPO%/*} name=${INKLYNE_REPO#*/}
gh api graphql -f owner="$owner" -f name="$name" -f query='
query($owner:String!, $name:String!) { repository(owner:$owner, name:$name) {
  pullRequests(states:OPEN, first:100) { nodes { number headRefName baseRefName
    reviews(last:30) { nodes { state submittedAt url body } }
    reviewThreads(last:50) { nodes { isResolved comments(last:20) { nodes { createdAt url path line originalLine body } } } }
    comments(last:50) { nodes { createdAt url body } } } } } }' \
  --jq '.data.repository.pullRequests.nodes[] | {number, head: .headRefName, base: .baseRefName, items: (
      [.reviews.nodes[] | select(.state != "COMMENTED" or (.body | length) > 0)
        | {at: .submittedAt, kind: "review", state, url, where: "", body}]
    + [.reviewThreads.nodes[] | .isResolved as $r | .comments.nodes[]
        | {at: .createdAt, kind: "inline comment", state: (if $r then "resolved" else "" end), url,
           where: "\(.path):\(.line // .originalLine // "")", body}]
    + [.comments.nodes[] | {at: .createdAt, kind: "comment", state: "", url, where: "", body}]
    | map(select((.body | test("^\\s*#*\\s*Guildery review"; "i") or contains("<!-- guildery -->")) | not))
    | sort_by(.at))} | select(.items | length > 0) | @json' |
while IFS= read -r pr_json; do
  pr=$(jq -r .number <<<"$pr_json")
  marker="$flagged_dir/pr$pr.feedback"
  seen=$(cat "$marker" 2>/dev/null || true)
  new=$(jq -c --arg seen "$seen" '.items | map(select(.at > $seen))' <<<"$pr_json")
  [ "$(jq length <<<"$new")" -gt 0 ] || continue
  jq -r '.[-1].at' <<<"$new" > "$marker"
  {
    printf 'from: sweep\n\n'
    jq -r '"The Director left feedback on GitHub on PR #\(.number) (\(.head), onto \(.base)):\n"' <<<"$pr_json"
    jq -r '.[] | "- \(.kind)\(if .state != "" then " (\(.state))" else "" end)\(if .where != "" then " on \(.where)" else "" end), \(.at) UTC, \(.url)\n"
                 + (.body | split("\n") | map("  > " + .) | join("\n")) + "\n"' <<<"$new"
    printf '\nTreat it as his word on this PR (see governor.md, Feedback left on GitHub).\n'
  } > "$(mail "$pr" feedback)"
done
