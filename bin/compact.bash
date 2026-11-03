#!/usr/bin/env bash
# compact — turn the event log (bin/observe) into reviews the Guildery learns from.
#   compact daily  [YYYY-MM-DD]   that day (default today, Paris) → memory/log/daily/<day>.md
#   compact weekly [YYYY-MM-DD]   the 7 days ending there (default today)
#                                 → memory/log/weekly/<day>.md + memory/log/proposals/<day>.json
#   compact production [YYYY-MM-DD]   the production analyst on the 7 days ending
#                                 there (default today) → memory/log/production/<day>-p<n>.md
#                                 + memory/log/proposals/<day>-p<n>.json (n: the first free
#                                 that day, so a manual run never overwrites the scheduled one)
# Timers: daily 23:40 Paris, weekly Thursday 23:55 (after that day's daily),
# production every night at 00:30 (after both: the day just ended is whole),
# run or skipped by its cadence (operating/production.json, below); production
# also on demand (console › Analytics, POST /api/production/run, with an
# optional note in $RUNTIME/compact/production-note.txt).
# The numbers are computed in Python (observe stats, lib/ux.py stats for the
# console usage); the model only reads them, the raw events and the journals,
# and writes prose. Weekly proposals are never applied here: they join the
# Auto-amélioration board, the Director answers them in the console (Go / Pas
# maintenant / Recadrer / Fermer; a reframe goes to AIOps) and the governor
# applies a Go (governor.md § Improvements). The prompt also lists the whole
# board (proposals of the last 35 days, all sources) to avoid re-proposing.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
LOGDIR="$GUILDERY_HOME/memory/log"
mode=${1:?usage: compact daily|weekly|production [YYYY-MM-DD]}
day=${2:-$(TZ=Europe/Paris date +%F)}
mkdir -p "$LOGDIR/daily" "$LOGDIR/weekly" "$LOGDIR/production" "$LOGDIR/proposals" "$RUNTIME/compact"

"$here/observe" || true   # flush what happened since the last tick

# Purge the Director's console attachments (bin/console): uploads never sent
# after a day, a message's files after ATTACH_KEEP_DAYS unless the message is
# still waiting for its turn. The message keeps naming the (gone) path.
attach="$INBOX/attachments"
find "$attach/.staging" -mindepth 1 -maxdepth 1 -type d -mmin +1440 -exec rm -rf {} + 2>/dev/null || true
{ find "$attach" -mindepth 1 -maxdepth 1 -type d -name 'console-*' -mtime +"${ATTACH_KEEP_DAYS:-30}" 2>/dev/null || true; } |
while read -r d; do
  grep -qsx "message_id: ${d##*/}" "$INBOX"/*.md "$INBOX"/to-*/*.md && continue
  rm -rf "$d" && echo "$(date -Iseconds) compact purged ${d#"$GUILDERY_HOME"/}" >> "$LOGS/compact.log"
done

# Purge the verification queue's answers and run logs (bin/verify, bin/testrun)
# after VERIFY_KEEP_DAYS: results/*.json and logs/*.log only, never current.json
# nor queue/ (a run in progress, requests waiting their turn).
purged=$(for sub in results:json logs:log; do
  find "$RUNTIME/verify/${sub%%:*}" -mindepth 1 -maxdepth 1 -type f -name "*.${sub#*:}" \
    -mmin +$(( ${VERIFY_KEEP_DAYS:-30} * 1440 )) -print -delete 2>/dev/null || true
done | wc -l)
if [ "$purged" -gt 0 ]; then
  echo "$(date -Iseconds) compact purged $purged verify results/logs older than ${VERIFY_KEEP_DAYS:-30} days" >> "$LOGS/compact.log"
fi

# Remove the inklyne builders' worktrees ($INKLYNE_DIR/.claude/worktrees, ~1.5 GB
# each with node_modules and .venv) whose PR is MERGED or CLOSED for more than
# WORKTREE_KEEP_HOURS (no PR of that branch still open), and only when clean: no
# tracked change, no unpushed commit (every commit on a remote ref, or HEAD the
# PR's head or behind it: a merged PR's remote branch is often deleted, leaving
# no upstream). Never a detached worktree, a branch without a PR, nor a live-*,
# release-*, deps-*, demo-*, constat-* or straighten-* worktree (a release
# branch has its PR). `git worktree remove` without --force: a refusal is logged
# and skipped. The local branch stays (bin/build recreates the worktree from
# it). One line per pass.
reap_worktrees() {
  local root="$INKLYNE_DIR/.claude/worktrees" prs p b rel oid st kb n=0 total=0
  [ -d "$root" ] || return 0
  local log="$LOGS/compact.log"
  prs=$(gh pr list -R "$INKLYNE_REPO" --state all --limit 1000 --json headRefName,headRefOid,state,mergedAt,closedAt |
    jq -r --argjson cut "$(( $(date +%s) - ${WORKTREE_KEEP_HOURS:-24} * 3600 ))" '
      group_by(.headRefName)[] | select(all(.state != "OPEN"))
      | map(.t = ((.mergedAt // .closedAt) | if . then fromdateiso8601 else null end)) | max_by(.t)
      | select(.t != null and .t < $cut) | "\(.headRefName)\t\(.headRefOid)"') ||
    { echo "$(date -Iseconds) compact worktrees skipped: cannot list the PRs of $INKLYNE_REPO" >> "$log"; return 0; }
  local -A gone=()
  while IFS=$'\t' read -r b oid; do [ -n "$b" ] && gone["$b"]=$oid; done <<< "$prs"
  while IFS=$'\t' read -r p b; do
    rel=${p#"$root"/}; oid=${gone[$b]:-}
    [ -n "$oid" ] && [ -d "$p" ] || continue
    [[ $rel =~ ^(live|release|deps|demo|constat|straighten)[-/] ]] && continue
    st=$(git -C "$p" status --porcelain -uno 2>&1) && [ -z "$st" ] ||
      { echo "$(date -Iseconds) compact worktree kept $rel: tracked changes" >> "$log"; continue; }
    st=$(git -C "$p" rev-list --count HEAD --not --remotes 2>/dev/null) || st=?
    [ "$st" = 0 ] || git -C "$p" merge-base --is-ancestor HEAD "$oid" 2>/dev/null ||
      { echo "$(date -Iseconds) compact worktree kept $rel: unpushed commits ($st)" >> "$log"; continue; }
    kb=$(du -sk "$p" 2>/dev/null | cut -f1) || kb=0
    if st=$(git -C "$INKLYNE_DIR" worktree remove "$p" 2>&1); then
      n=$((n + 1)); total=$((total + ${kb:-0}))
    else
      echo "$(date -Iseconds) compact worktree kept $rel: git refused: ${st//$'\n'/ }" >> "$log"
    fi
  done < <(git -C "$INKLYNE_DIR" worktree list --porcelain | awk -v root="$root/" '
    /^worktree / { p = substr($0, 10); b = "" }
    /^branch refs\/heads\// { b = substr($0, 19) }
    /^$/ { if (b != "" && index(p, root) == 1) print p "\t" b; p = ""; b = "" }
    END { if (b != "" && index(p, root) == 1) print p "\t" b }')
  git -C "$INKLYNE_DIR" worktree prune 2>/dev/null || true
  echo "$(date -Iseconds) compact removed $n inklyne worktrees (PR merged/closed > ${WORKTREE_KEEP_HOURS:-24} h), $(LC_ALL=C awk -v k="$total" 'BEGIN { printf "%.1f", k / 1048576 }') GB freed" >> "$log"
}
reap_worktrees || true

# Paused (operating/PAUSE), stopped by the weekly quota (runtime/quota.hardstop)
# or, for weekly and production, under operating/NO_IMPROVE:
# no session, no prompt; the purges above still ran. Exit 0: a skipped pass is
# not a failed unit. The next timer, after the Director resumes, does the work.
# The production analyst's timer pass also follows its cadence: operating/production.json
# {"every_days": N} (Analytics › Analyser la production), N in 0 1 2 3 7, 0 = off,
# the file absent or the value invalid = 1; it skips when off or when the last
# report is younger than N×24 h − 2 h (a pass a little early still runs).
# « Analyser maintenant » leaves runtime/compact/production-manual: consumed
# here, whatever happens next, it lifts the cadence check.
manual=""
if [ "$mode" = production ] && [ -e "$RUNTIME/compact/production-manual" ]; then
  manual=1; rm -f "$RUNTIME/compact/production-manual"
fi
cadence() { # → why the timer's production pass skips, or nothing
  local every last age
  every=$(jq -r '.every_days | numbers' "$GUILDERY_HOME/operating/production.json" 2>/dev/null) || every=""
  case $every in 0|1|2|3|7) ;; *) every=1 ;; esac
  [ "$every" = 0 ] && { echo "cadence (off)"; return; }
  last=$(find "$LOGDIR/production" -maxdepth 1 -name '*.md' -printf '%T@\n' 2>/dev/null | sort -n | tail -1)
  [ -n "$last" ] || return 0
  age=$(( $(date +%s) - ${last%.*} ))
  [ "$age" -lt $(( every * 86400 - 7200 )) ] &&
    echo "cadence (every $every day(s), last report $(( age / 3600 )) h ago)"
  return 0
}
skip=""; [ -f "$HARDSTOP_FILE" ] && skip="quota hard-stop"; [ -f "$PAUSE_FILE" ] && skip=paused
# operating/NO_IMPROVE (Director's directive 2026-10-08): weekly and production
# write the improvement proposals (memory/log/proposals/*.json), so they run no
# session; daily (a review, no proposal) is unchanged.
[ -z "$skip" ] && [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ] && { [ "$mode" = weekly ] || [ "$mode" = production ]; } &&
  skip="auto-amélioration en pause (operating/NO_IMPROVE)$(sed -n '/[^[:space:]]/{s/^[[:space:]]*//;s/[[:space:]]*$//;s/^/ : /;p;q}' "$GUILDERY_HOME/operating/NO_IMPROVE")"
[ -z "$skip" ] && [ "$mode" = production ] && [ -z "$manual" ] && skip=$(cadence)
if [ -n "$skip" ]; then
  echo "$(date -Iseconds) compact $mode $day skipped: $skip" >> "$LOGS/compact.log"
  echo "skipped: $skip"; exit 0
fi

events() { # day days → the raw events, oldest first, trimmed to fit a prompt
  local d=$1 n=$2 i
  for i in $(seq $((n - 1)) -1 0); do
    cat "$LOGDIR/events/$(date -d "$d -$i day" +%F).jsonl" 2>/dev/null || true
  done | jq -c 'del(.week_resets) | if .result then .result |= .[0:160] else . end' | tail -c 150000
}

board() { # the whole Auto-amélioration board: proposals of the last 35 days, all sources, and his answers
  local f
  for f in $(find "$LOGDIR/proposals" -maxdepth 1 -name '*.json' -mtime -35 2>/dev/null | sort || true); do
    jq -r '(.source // "retro") as $s | .proposals[]? | "- \(.id) [\($s)/\(.kind // "process")]: \(.title)"' "$f" 2>/dev/null || true
  done
  grep -rh -A3 '^proposal:' "$INBOX" "$INBOX/processed" 2>/dev/null | grep -E '^(proposal|answer):' | paste - - || true
}

latest() { # dir [except] → the newest .md there dated on or before $day (name order), or nothing
  find "$1" -maxdepth 1 -name '*.md' 2>/dev/null | sort |
    awk -v d="$day" -v x="${2:-}" '{ n = $0; sub(/.*\//, "", n) } substr(n, 1, 10) <= d && $0 != x { f = $0 } END { if (f) print f }'
}

prompt="$RUNTIME/compact/$mode-$day.prompt.md" tools=""   # tools: empty, all of omp's
case $mode in
  daily)
    out="memory/log/daily/$day.md"
    {
      cat "$(prompt_path compact-daily)"
      printf '\n## Day\n%s (Paris). Write `%s`.\n\n## Stats (computed, trust these numbers)\n```json\n' "$day" "$out"
      "$here/observe" stats "$day" 1
      printf '```\n\n## Governor journal for the day\n'
      cat "$GUILDERY_HOME/memory/journal/$day.md" 2>/dev/null || echo "(none)"
      printf '\n\n## Events (JSON lines, oldest first)\n```\n'
      events "$day" 1
      printf '```\n'
    } > "$prompt"
    # read and write only (what compact-daily.md asks): without bash it writes from
    # the inputs instead of recomputing the day until its cap (proposal 2026-10-22-2).
    model=default budget=2 tools=read,write ;;
  weekly)
    out="memory/log/weekly/$day.md"; props="memory/log/proposals/$day.json"
    {
      cat "$(prompt_path compact-weekly)"
      printf '\n## Week\n7 days ending %s (Paris). Write `%s` and `%s`.\n\n## Stats (computed, trust these numbers)\n```json\n' \
        "$day" "$out" "$props"
      "$here/observe" stats "$day" 7
      printf '```\n\n## Console usage (computed, trust these numbers)\n```json\n'
      ux=$(python3 "$here/lib/ux.py" stats "$day" 7 2>/dev/null) || ux='{}'
      printf '%s\n' "$ux"
      printf '```\n\n## Daily reviews\n'
      for i in 6 5 4 3 2 1 0; do
        f="$LOGDIR/daily/$(date -d "$day -$i day" +%F).md"
        [ -f "$f" ] && { printf '\n---\n'; cat "$f"; }
      done
      printf '\n\n## Earlier proposals and the Director'"'"'s answers\nThe whole board: every proposal file touched in the last 35 days, all sources.\n'
      board
      printf '\n## Events (JSON lines, oldest first, may be trimmed)\n```\n'
      events "$day" 7 | grep -v -e '"quota.sample"' -e '"host.sample"' || true
      printf '```\n'
    } > "$prompt"
    model=slow budget=5 ;;
  production)
    # The first n free that day: neither its report nor its prompt (written
    # below, before the session runs) exists yet.
    n=1
    while [ -e "$LOGDIR/production/$day-p$n.md" ] || [ -e "$RUNTIME/compact/production-$day-p$n.prompt.md" ]; do
      n=$((n + 1))
    done
    out="memory/log/production/$day-p$n.md"; props="memory/log/proposals/$day-p$n.json"
    prompt="$RUNTIME/compact/production-$day-p$n.prompt.md"
    note="$RUNTIME/compact/production-note.txt"
    {
      cat "$(prompt_path production-analyst)"
      printf '\n## Run\nPass %s of %s (Paris), on the 7 days ending that day. Write `%s` and `%s`; proposal ids `%s-p%s-<k>`.\n' \
        "$n" "$day" "$out" "$props" "$day" "$n"
      printf '\n## Production stats (computed by bin/lib/production.py, trust these numbers)\n```json\n'
      python3 "$here/lib/production.py" stats "$day" 7 2>/dev/null || echo '{}'
      printf '```\n\n## Note from the Director\n'
      if [ -s "$note" ]; then cat "$note"; else echo "(none: the scheduled pass)"; fi
      printf '\n\n## Last weekly retro\n'
      f=$(latest "$LOGDIR/weekly"); if [ -n "$f" ]; then cat "$f"; else echo "(none)"; fi
      printf '\n\n## Previous production report\n'
      f=$(latest "$LOGDIR/production" "$GUILDERY_HOME/$out"); if [ -n "$f" ]; then cat "$f"; else echo "(none)"; fi
      printf '\n\n## The board and the Director'"'"'s answers\nEvery proposal file touched in the last 35 days, all sources.\n'
      board
    } > "$prompt"
    rm -f "$note"   # read once: a later pass, scheduled or not, starts without it
    model=slow budget=3 ;;
  *) echo "usage: compact daily|weekly|production [YYYY-MM-DD]" >&2; exit 2 ;;
esac

# --force: a few dollars of reflection a day is part of the budget, not
# optional (a pause or the quota's hard stop is: skipped above).
id=$("$here/guildery" spawn "compact-$mode" --dept ops --force --model "$model" --budget "$budget" \
  ${tools:+--tools "$tools"} --prompt-file "$prompt")
echo "$(date -Iseconds) compact $mode $day → $out (session $id)" >> "$LOGS/compact.log"
echo "$id"
