#!/usr/bin/env bash
# sync — push the Guildery's main to origin (proposal 2026-10-05-d1), every 6 h
# by guildery-sync.timer; by hand to push right away. (bin/push is Web Push.)
#   bin/sync
# The home is the repository's main worktree, whichever worktree this runs from.
#  1. lock runtime/land.lock (the landings' lock: never push mid-landing),
#     waiting SYNC_LOCK_WAIT_S (default 300) at most
#  2. git fetch origin main
#  3. origin/main not an ancestor of main (the remote diverged, or main is
#     behind it): nothing written, event sync.refused (reason diverged, ahead,
#     behind), one notify line to the Director
#  4. nothing to push: exit 0, no event
#  5. git push origin refs/heads/main:refs/heads/main: only main, never forced,
#     never a pull, merge or rebase (improve-* branches and the home's
#     uncommitted work stay here); event sync.ok (commits pushed, old, new)
# A lock timeout, a failed fetch or push: event sync.failed (code, first line of
# stderr) + notify; the next pass catches up.
# Events go to memory/log/events/<Paris day>.jsonl.
# Exit: 0 always, but 1 on usage (arguments, no main worktree).
set -uo pipefail

main() {
  local here home
  here=$(dirname "$(readlink -f "$0")")
  if [ $# -ne 0 ]; then echo "usage: bin/sync" >&2; exit 1; fi
  home=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir) || exit 1
  case $home in */.git) home=${home%/.git} ;; *) echo "sync: no main worktree at $home" >&2; exit 1 ;; esac

  event() { # kind, then a JSON object of fields
    mkdir -p "$home/memory/log/events"
    jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --arg kind "$1" --argjson f "$2" \
      '{ts: $ts, kind: $kind} + $f' >> "$home/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
  }
  tell() { "$here/notify" "$1" >/dev/null 2>&1 9>&- || true; }
  fail() { # code step stderr
    local line
    line=$(grep -m 1 . <<< "$3"); line=${line:0:300}
    echo "sync: $2 failed ($1): $line" >&2
    event sync.failed "$(jq -nc --arg step "$2" --argjson code "$1" --arg stderr "$line" \
      '{step: $step, code: $code, stderr: $stderr}')"
    tell "bin/sync : main non poussé vers origin ($2 échoué, code $1) : $line — rien de perdu, le passage suivant (toutes les 6 h) rattrape."
    exit 0
  }
  # git with the lock's fd closed, so a background `gc --auto` never holds it.
  g() { git -C "$home" "$@" 9>&-; }

  # 1. Never in the middle of a landing.
  local wait=${SYNC_LOCK_WAIT_S:-300}
  mkdir -p "$home/runtime"
  exec 9>>"$home/runtime/land.lock"
  flock -w "$wait" 9 || fail 1 lock "runtime/land.lock held for ${wait}s by a landing"

  # 2. Where origin is.
  local out
  out=$(g fetch -q origin +refs/heads/main:refs/remotes/origin/main 2>&1) || fail $? fetch "$out"
  local old new ahead behind
  old=$(g rev-parse refs/remotes/origin/main) || fail 1 fetch "no refs/remotes/origin/main after the fetch"
  new=$(g rev-parse refs/heads/main) || fail 1 main "no local main"
  ahead=$(g rev-list --count "$old..$new"); behind=$(g rev-list --count "$new..$old")

  # 3. The remote moved on its own: never force, never pull; the Director reconciles.
  if ! g merge-base --is-ancestor "$old" "$new"; then
    echo "sync: refused: origin/main diverged from main ($ahead ahead, $behind behind); nothing pushed" >&2
    event sync.refused "$(jq -nc --argjson a "$ahead" --argjson b "$behind" --arg o "$old" --arg n "$new" \
      '{reason: "diverged", ahead: $a, behind: $b, old: $o, new: $n}')"
    tell "bin/sync : origin/main a divergé de main (main : $ahead devant, $behind derrière) — rien poussé, jamais de force. À réconcilier à la main dans la home (git fetch, puis rebase ou merge, puis bin/sync)."
    exit 0
  fi

  # 4. Up to date.
  [ "$ahead" -gt 0 ] || exit 0

  # 5. Push main, only main, never forced.
  out=$(g push -q origin refs/heads/main:refs/heads/main 2>&1) || fail $? push "$out"
  event sync.ok "$(jq -nc --argjson c "$ahead" --arg o "$old" --arg n "$new" '{commits: $c, old: $o, new: $n}')"
  echo "sync: pushed $ahead commit(s) to origin/main, ${old:0:7} → ${new:0:7}"
}

main "$@"
