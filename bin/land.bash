#!/usr/bin/env bash
# RETOUR ARRIÈRE : l'ancien bin/land en bash, gardé tel quel. Le port Python est src/guildery/service/land.py (lancé
# par bin/land). S'il a un défaut et bloque les atterrissages, à la main, depuis le home ou un worktree :
#     bin/land.bash <slug>
# Mêmes verrous (runtime/land.lock), mêmes événements land.ok / land.refused, mêmes codes de sortie ; il demande `flock`,
# `jq` et bash >= 5. Le « juge » est ici bin/land.bash DU HOME (il se passe la main, il ne se relance pas via bin/land),
# et la suite complète d'arrière-plan se relance par bin/land.bash aussi. Pour rétablir l'ancien bin/land pour tous :
# cp bin/land.bash bin/land (dans un worktree, puis atterrir par bin/land.bash <slug>).
# land — land one Guildery branch into main (AGENTS.md § Procedure), one at a time.
#   bin/land <slug>   the branch <slug> and its worktree (.worktrees/<slug>, found by branch name)
# The home is the repository's main worktree, whichever worktree this runs from;
# the judge is always the home's bin/land: run from anywhere else, it execs it.
#  1. lock runtime/land.lock, waiting LAND_LOCK_WAIT_S (default 300) at most
#  2. rebase the branch on main in its worktree; a conflict: abort, list the files
#  2b. refused (3) if the branch deletes or renames a file under tests/
#  3. checks on the files the branch touches: bash -n (shell, guildery.conf),
#     python3 -m py_compile (Python), node --check (bridge/console/*.js,
#     bin/lib/*.mjs), jq empty (*.json); then 3b. `bin/test --fast <touched files>` in the
#     worktree: the core and the tests those files touch (tests/impact.json; a path it does
#     not map: the whole suite) (hermetic: no live home, no network, no service);
#     killed by a signal (exit > 128): run once more, killed again: refused (1, signal);
#     the suite's count (`Suite N tests`, else the tests run) below the last land.ok's: refused (3)
#  3d. console2/ touched (its gateway console2/gateway/ and *.md apart): the console v2's
#     production build, bin/console2 build, in the branch's worktree, BEFORE the merge and
#     into console2/.output.new beside whatever serves (pnpm install --frozen-lockfile when
#     the lockfile asks): a build that fails is refused (3), nothing merged, no revert needed
#  4. ff-merge into main in the home; the touched files the home has modified
#     are stashed (those only), then popped. If they would conflict with the
#     branch, nothing is merged.
#  5. put the new build in place (console2/.output, the old one kept as .output.old), restart
#     guildery-console (bin/console, bin/lib/, bridge/console/), guildery-responder
#     (bin/responder), guildery-gateway (bin/gateway, console2/gateway/, and whatever restarts
#     guildery-console: the gateway runs bin/console in process) then guildery-console2
#     (bin/console2, a build, or the gateway restarted: it talks to it), wait LAND_SETTLE_S (default 3), then
#     is-active; inactive: revert the landed commits as one new commit, restart
#     again, the previous build put back. A unit not running before the merge (not installed
#     yet) is neither restarted nor judged. (The stash is popped after this step, so the
#     revert is always clean.)
#  6. remove the worktree and the branch
#  7. one event land.ok / land.refused in memory/log/events/<Paris day>.jsonl
#  8. the test run at 3b a fast one (`bin/test: fast run`): the whole suite on the landed
#     commit, in the background (bin/land --full-suite, its own session), in a detached
#     worktree .worktrees/land-full-<sha>, one such run at a time (runtime/land-full.lock,
#     never the landing's lock); its log in runtime/land-full/. Event land.full_ok, or
#     land.full_failed and the Director told (bin/notify): never a revert, he decides.
#     LAND_FULL_SUITE=0: none.
# Exit: 0 landed · 1 refused before anything (usage, no branch or worktree,
# uncommitted work in the worktree, home not on a clean main, nothing to land,
# lock timeout, main moved meanwhile, bin/test killed by a signal twice)
# · 2 rebase conflict: aborted, the worktree
# as it was; resolve in the worktree and rerun · 3 a check or bin/test failed, a
# test file deleted or renamed, fewer tests than the last landing, or the console v2's build
# failed: nothing merged
# · 4 the home's uncommitted changes conflict with the branch: nothing merged; or,
# if the pop after the merge still conflicts, the stash is left: tell the Director
# · 5 a service inactive after the restart (or the build not put in place): reverted by a new
# commit, the previous build back, restarted again
# Refusals 1–4 before the merge leave main and the home as found. Never
# resets, never forces; the worktree and the branch go only after a landing.
set -uo pipefail

main() {
  local here home slug mode=land full_sha=""
  local -a args=("$@")
  here=$(dirname "$(readlink -f "$0")")
  # bin/land --full-suite <slug> <sha>: step 8, started by a landing, never by hand.
  if [ "${1:-}" = --full-suite ] && [ $# -eq 3 ]; then mode=full; full_sha=$3; set -- "$2"; fi
  slug=${1:-}
  if [ $# -ne 1 ] || [ -z "$slug" ]; then echo "usage: bin/land <slug>" >&2; exit 1; fi
  home=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir) || exit 1
  case $home in */.git) home=${home%/.git} ;; *) echo "land: no main worktree at $home" >&2; exit 1 ;; esac
  # The judge is main's: a branch never lands under its own bin/land.
  if [ "$(readlink -f "$0")" != "$(readlink -f "$home/bin/land.bash")" ]; then
    [ -x "$home/bin/land.bash" ] || { echo "land: no executable bin/land.bash in the home $home" >&2; exit 1; }
    exec "$home/bin/land.bash" "${args[@]}"
  fi

  # Event fields, filled as the landing goes.
  local commits="" files="" checks="" restarted="" landed=false
  event() { # kind reason detail
    mkdir -p "$home/memory/log/events"
    jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --arg kind "$1" --arg slug "$slug" \
      --arg reason "$2" --arg detail "$3" --arg commits "$commits" --arg files "$files" \
      --arg checks "$checks" --arg restarted "$restarted" --argjson landed "$landed" '
      def lines: split("\n") | map(select(. != ""));
      {ts: $ts, kind: $kind, slug: $slug, commits: ($commits | lines), files: ($files | lines),
       checks: ($checks | lines), restarted: ($restarted | lines), landed: $landed}
      + (if $reason == "" then {} else {reason: $reason} end)
      + (if $detail == "" then {} else {detail: $detail} end)' \
      >> "$home/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
  }
  refuse() { # code reason message
    echo "land $slug: refused ($2): $3" >&2
    event land.refused "$2" "$3"
    exit "$1"
  }
  flat() { local s=${1//$'\n'/ }; echo "${s% }"; }
  full_suite() { # sha: step 8, the whole suite on the landed commit $sha, in the background
    local sha=$1 dir log rc=0 try out t0 ms n msg
    commits=$(git -C "$home" rev-parse --short "$sha" 2>/dev/null) || commits=$sha
    landed=true
    dir="$home/.worktrees/land-full-${sha:0:12}"
    mkdir -p "$home/runtime/land-full"
    log="$home/runtime/land-full/$slug-${sha:0:12}.log"
    alert() { # reason detail: the event, then the Director told (no revert: he decides)
      event land.full_failed "$1" "$2"
      [ ! -x "$home/bin/notify" ] || "$home/bin/notify" "bin/land $slug : la suite complète a échoué après le landing (${sha:0:7}, déjà dans main, rien n'est annulé) : $2" </dev/null >/dev/null 2>&1 8>&- || true
    }
    exec 8>>"$home/runtime/land-full.lock"
    flock -w 7200 8 || { alert lock "runtime/land-full.lock held for 2 h: the whole suite not run on ${sha:0:12}"; return; }   # one whole suite at a time: two at once on the same cores only slow both
    rm -rf "$dir"; git -C "$home" worktree prune 8>&- 2>/dev/null || true
    if ! out=$(git -C "$home" worktree add -q --detach "$dir" "$sha" 2>&1 8>&-); then
      alert worktree "no worktree for the whole suite: $(flat "${out:0:300}")"; return
    fi
    for try in 1 2; do
      t0=$(date +%s%N); rc=0
      (cd "$dir" && bin/test </dev/null >"$log" 2>&1 8>&-) || rc=$?
      [ "$rc" -gt 128 ] && [ "$try" = 1 ] || break
    done
    ms=$(( ($(date +%s%N) - t0) / 1000000 ))
    out=$(cat "$log")
    n=$(tests_counted <<< "$out")
    checks="tests: $n ($((ms / 1000)).$((ms % 1000 / 100)) s, full)"$'\n'
    # Its own throwaway checkout: what the tests left in it (builds, deps) is nobody's work.
    git -C "$home" worktree remove --force "$dir" 8>&- 2>/dev/null || { rm -rf "$dir"; git -C "$home" worktree prune 8>&- 2>/dev/null; }
    if [ "$rc" -eq 0 ]; then event land.full_ok "" ""; return; fi
    msg=$(grep -m 5 -E '^(FAIL|ERROR): |^not ok |^✖ |^bin/test: ' <<< "$out" | grep -v '^bin/test: [0-9]* of ') || msg=$(tail -n 3 <<< "$out")
    alert test "bin/test exit $rc: $(flat "${msg:0:400}"); log $log"
  }
  # The suite's count in a bin/test output: its `Suite N tests` (a fast run too), else the tests run.
  tests_counted() {
    awk '/^Suite [0-9]+ tests?$/ { s = $2 } /^Ran [0-9]+ tests? in / { n += $2 } /^(ℹ|#) tests [0-9]+$/ { n += $3 }
      END { print (s != "" ? s : n + 0) }'
  }
  [ "$mode" = full ] && { full_suite "$full_sha"; exit 0; }
  # git with the lock's fd closed, so a background `gc --auto` never holds it.
  g() { git -C "$1" "${@:2}" 9>&-; }
  busy() { # a merge, rebase, cherry-pick or revert in progress in worktree $1
    local p
    for p in MERGE_HEAD REVERT_HEAD CHERRY_PICK_HEAD sequencer rebase-merge rebase-apply; do
      [ -e "$(g "$1" rev-parse --path-format=absolute --git-path "$p")" ] && return 0
    done
    [ -n "$(g "$1" diff --name-only --diff-filter=U)" ]
  }

  [ "$slug" != main ] && g "$home" check-ref-format --branch "$slug" >/dev/null 2>&1 \
    || refuse 1 usage "not a landable branch name: $slug"
  g "$home" rev-parse -q --verify "refs/heads/$slug" >/dev/null || refuse 1 usage "no branch $slug"

  # 1. One landing at a time.
  local wait=${LAND_LOCK_WAIT_S:-300}
  mkdir -p "$home/runtime"
  exec 9>>"$home/runtime/land.lock"
  # -n for no wait: Homebrew's flock (macOS) refuses -w 0, which the tick passes.
  if [ "$wait" -gt 0 ] 2>/dev/null; then flock -w "$wait" 9; else flock -n 9; fi \
    || refuse 1 lock "another landing held runtime/land.lock for ${wait}s; rerun later"

  local wt
  wt=$(g "$home" worktree list --porcelain | awk -v b="branch refs/heads/$slug" '
    /^worktree / { p = substr($0, 10) } $0 == b { print p }')
  [ -n "$wt" ] || refuse 1 worktree "branch $slug has no worktree"
  [ "$wt" != "$home" ] || refuse 1 worktree "branch $slug is checked out in the home"
  [ "$(g "$home" symbolic-ref -q --short HEAD)" = main ] || refuse 1 home "the home is not on main"
  busy "$home" && refuse 1 home "the home has a merge, rebase, revert or conflict in progress"
  busy "$wt" && refuse 1 worktree "$wt has a merge, rebase, revert or conflict in progress"
  local dirty_wt
  dirty_wt=$(g "$wt" status --porcelain --untracked-files=all)
  [ -z "$dirty_wt" ] || refuse 1 worktree "uncommitted changes in $wt (commit them): $(flat "$dirty_wt")"

  local old
  old=$(g "$home" rev-parse main)
  g "$home" merge-base --is-ancestor "$slug" main && refuse 1 nothing "no commit of $slug is missing from main"

  # 2. Rebase on main, in the worktree.
  local out conflicted
  if ! out=$(g "$wt" rebase main 2>&1); then
    conflicted=$(g "$wt" diff --name-only --diff-filter=U)
    busy "$wt" && g "$wt" rebase --abort
    [ -n "$conflicted" ] || conflicted=$out
    echo "$conflicted" >&2
    refuse 2 conflict "rebase on main conflicts in: $(flat "$conflicted"); resolve in $wt (git rebase main), commit, rerun bin/land $slug"
  fi
  local new
  new=$(g "$home" rev-parse "refs/heads/$slug")
  commits=$(g "$home" log --reverse --format=%h "$old..$new")
  files=$(g "$home" diff --name-only --no-renames "$old" "$new")
  local -a fs=()
  [ -z "$files" ] || mapfile -t fs <<< "$files"
  echo "land $slug: rebased on main, $(grep -c . <<< "$commits") commit(s), ${#fs[@]} file(s)"

  # 2b. A test file gone: refused before any check, so the suite never shrinks by a
  # deletion or a rename.
  local f gone
  gone=$(g "$home" diff --name-only --no-renames --diff-filter=D "$old" "$new" -- tests/)
  [ -z "$gone" ] || refuse 3 tests "deletes or renames under tests/: $(flat "$gone"); nothing merged, keep or restore them"

  # 3. Checks on the touched files, as they will land.
  local first failed="" tool msg py
  # The py_compile judge is a Python >= 3.12 too (bin/lib/python312), never the Command Line Tools' 3.9.
  py=$("$home/bin/lib/python312") || refuse 1 python "no Python >= 3.12 on this machine: uv python install 3.12, then rerun"
  for f in "${fs[@]}"; do
    [ -f "$wt/$f" ] || continue   # deleted by the branch
    first=""; IFS= read -r first < "$wt/$f" || true
    tool=""
    case $f in
      *.json) tool=json ;;
      bridge/console/*.js|bin/lib/*.mjs) tool=node ;;
      *.py) tool=python ;;
      *.sh|guildery.conf) tool=bash ;;
      *) case $first in
           '#!'*python*) tool=python ;;
           '#!'*bash*|'#!'*/sh|'#!'*/sh' '*|'#!'*' sh'|'#!'*' sh '*) tool=bash ;;
         esac ;;
    esac
    case $tool in
      json) msg=$(jq empty "$wt/$f" 2>&1 </dev/null) && checks+="jq empty $f"$'\n' ;;
      node) msg=$(node --check "$wt/$f" 2>&1 9>&-) && checks+="node --check $f"$'\n' ;;
      python) msg=$("$py" -m py_compile "$wt/$f" 2>&1) && checks+="py_compile $f"$'\n' ;;
      bash) msg=$(bash -n "$wt/$f" 2>&1) && checks+="bash -n $f"$'\n' ;;
      *) continue ;;
    esac || failed+="$tool $f: ${msg:0:400}"$'\n'
  done
  [ -z "$failed" ] || { printf %s "$failed" >&2; refuse 3 check "$(flat "$failed")"; }
  echo "land $slug: checks ok ($(grep -c . <<< "$checks") file(s))"

  # 3b. The Guildery's tests on the tree as it will land, whatever the branch touches.
  # bin/test unsets GUILDERY_HOME and the tests make their own throwaway home.
  local t0 ms secs n
  [ -x "$wt/bin/test" ] || refuse 3 test "bin/test missing or not executable in $wt; nothing merged"
  # Killed by a signal (exit > 128: another run's `pkill -f`, not a failure): run once more;
  # killed again, refused 1 like `lock` (the tick retries it, no mail, no head frozen).
  local rc try
  for try in 1 2; do
    t0=$(date +%s%N); rc=0
    out=$(cd "$wt" && bin/test --fast ${fs[@]+"${fs[@]}"} </dev/null 2>&1 9>&-) || rc=$?
    [ "$rc" -gt 128 ] && [ "$try" = 1 ] || break
    echo "land $slug: bin/test killed by a signal (exit $rc), running it again" >&2
  done
  if [ "$rc" -gt 128 ]; then
    printf '%s\n' "$out" >&2
    refuse 1 signal "bin/test interrupted by a signal twice (exit $rc), nothing merged; rerun bin/land $slug"
  elif [ "$rc" -ne 0 ]; then
    printf '%s\n' "$out" >&2
    msg=$(grep -m 5 -E '^(FAIL|ERROR): |^not ok |^✖ ' <<< "$out") || msg=$(tail -n 3 <<< "$out")
    refuse 3 test "bin/test failed, nothing merged: $(flat "${msg:0:400}")"
  fi
  ms=$(( ($(date +%s%N) - t0) / 1000000 )); secs="$((ms / 1000)).$((ms % 1000 / 100)) s"
  n=$(tests_counted <<< "$out")
  local fast=false
  grep -q '^bin/test: fast run' <<< "$out" && fast=true
  checks+="tests: $n ($secs$($fast && echo ", fast"))"$'\n'
  echo "land $slug: tests ok ($n in $secs$($fast && echo ", fast: the whole suite after the merge"))"
  # Fewer tests than at the last landing: some were taken out, refused like 2b.
  local last
  last=$(cat "$home"/memory/log/events/*.jsonl 2>/dev/null | grep -F '"kind":"land.ok"' \
    | jq -Rr 'fromjson? | .checks[]? | select(test("^tests: [0-9]+")) | capture("^tests: (?<n>[0-9]+)").n' 2>/dev/null \
    | tail -n 1)
  [ -z "$last" ] || [ "$n" -ge "$last" ] || refuse 3 tests "bin/test ran $n tests, $last at the last land.ok; nothing merged"

  # 3d. The console v2's production build (console2/ but its gateway and its docs), in the
  # branch's worktree and into console2/.output.new: it only reaches what serves, after the
  # merge, at step 5. Built before the merge so that a failure refuses the landing (3) with
  # main untouched, and never in a unit's start (a slow start reads « activating » = a revert).
  local built=false
  if grep -vE '^console2/gateway/|\.md$' <<< "$files" | grep '^console2/' >/dev/null; then
    [ -x "$wt/bin/console2" ] || refuse 3 build "bin/console2 missing or not executable in $wt; nothing merged"
    if ! out=$("$wt/bin/console2" build </dev/null 2>&1 9>&-); then
      printf '%s\n' "$out" >&2
      refuse 3 build "the console v2's build failed, nothing merged: $(flat "$(tail -n 5 <<< "$out" | cut -c1-200)")"
    fi
    built=true
    checks+="console2 build"$'\n'
    echo "land $slug: console2 build ok"
  fi

  # 3c. The services that run the changed code, as they are before the merge. One not running
  # (macOS: the console started by hand; Linux: a unit not installed) is neither restarted nor
  # judged after it, only named. The gateway restarts before the console2 that talks to it.
  local -a units=() up=() down=()
  local u gw=false
  # The gateway runs bin/console in process (console v2 serves the v1 acts through it): it keeps
  # the old code until restarted, so a v1 console change restarts it too.
  grep -qxE 'bin/console|bin/lib/.*|bridge/console/.*' <<< "$files" && { gw=true; units+=(guildery-console); }
  grep -qx 'bin/responder' <<< "$files" && units+=(guildery-responder)
  grep -qxE 'bin/gateway|console2/gateway/.*' <<< "$files" && gw=true
  $gw && units+=(guildery-gateway)
  { $built || $gw || grep -qx 'bin/console2' <<< "$files"; } && units+=(guildery-console2)
  for u in ${units[@]+"${units[@]}"}; do
    if "$home/bin/lib/svc" is-active --quiet "$u" 9>&-; then up+=("$u"); else down+=("$u"); fi
  done
  units=(${up[@]+"${up[@]}"})

  # 4. Fast-forward main in the home, setting aside only the touched files it has modified.
  local -a dirty=() st=()
  [ ${#fs[@]} -eq 0 ] \
    || mapfile -d '' -t st < <(g "$home" status --porcelain=v1 -z --untracked-files=all -- "${fs[@]/#/:(literal)}")
  local i e p clash="" tmp
  for ((i = 0; i < ${#st[@]}; i++)); do
    e=${st[i]}; p=${e:3}
    if [ "${e:0:2}" = "??" ]; then clash+="$p (untracked in the home)"$'\n'; continue; fi
    dirty+=("$p")
    case ${e:0:1} in R|C) i=$((i + 1)); dirty+=("${st[i]}") ;; esac
  done
  # Would the home's version merge with the branch's? The same 3-way merge the pop does.
  tmp=$(mktemp -d)
  for p in "${dirty[@]}"; do
    if g "$home" cat-file -e "$old:$p" 2>/dev/null && g "$home" cat-file -e "$new:$p" 2>/dev/null \
       && [ -f "$home/$p" ]; then
      g "$home" show "$old:$p" > "$tmp/base"; g "$home" show "$new:$p" > "$tmp/branch"
      git merge-file -p --quiet "$home/$p" "$tmp/base" "$tmp/branch" >/dev/null 2>&1 \
        || clash+="$p (both changed it)"$'\n'
    elif g "$home" cat-file -e "$new:$p" 2>/dev/null || [ -e "$home/$p" ]; then
      clash+="$p (deleted on one side, changed on the other)"$'\n'
    fi
  done
  rm -rf "$tmp"
  [ -z "$clash" ] || { printf %s "$clash" >&2
    refuse 4 stash "the home's uncommitted changes conflict with $slug in: $(flat "$clash"); nothing merged, tell the Director"; }

  local stash=""
  if [ ${#dirty[@]} -gt 0 ]; then
    local before
    before=$(g "$home" rev-parse -q --verify refs/stash)
    out=$(g "$home" stash push -q -m "bin/land $slug: home changes on ${dirty[*]}" -- "${dirty[@]/#/:(literal)}" 2>&1) \
      || refuse 1 stash "git stash push failed: $out"
    stash=$(g "$home" rev-parse -q --verify refs/stash)
    [ -n "$stash" ] && [ "$stash" != "$before" ] || refuse 1 stash "git stash push stashed nothing: $out"
    echo "land $slug: stashed the home's changes on ${dirty[*]}"
  fi
  unstash() { # pop our stash (by its id: others may stack on it); 1 on a conflict, stash left
    [ -n "$stash" ] || return 0
    local n
    n=$(g "$home" stash list --format=%H | grep -nxF "$stash" | cut -d: -f1)
    [ -n "$n" ] || { echo "land $slug: stash $stash no longer in the stash list" >&2; return 1; }
    g "$home" stash pop -q "stash@{$((n - 1))}" >/dev/null 2>&1 && { stash=""; return 0; }
    echo "land $slug: the stash pop conflicted; left as stash@{$((n - 1))} ($stash)" >&2
    return 1
  }
  if ! out=$(g "$home" merge --ff-only -q "$slug" 2>&1); then
    unstash || refuse 4 stash-pop "the merge failed ($out) and the stash pop conflicted; stash $stash left"
    refuse 1 merge "git merge --ff-only failed (main moved meanwhile? rerun): $out"
  fi
  landed=true
  echo "land $slug: main ${old:0:7} → ${new:0:7}"

  # 5. Put the new console v2 build in place, restart what runs the changed code, then make
  # sure it runs. The rename is the only moment .output changes: the old build is kept beside.
  put_build() { # .output.new of the worktree → console2/.output, the old one → .output.old
    local d="$home/console2/.output"
    rm -rf "$d.old" "$d.next" && mv "$wt/console2/.output.new" "$d.next" \
      && { [ ! -e "$d" ] || mv "$d" "$d.old"; } && mv "$d.next" "$d"
  }
  undo_build() { # the previous build back (none before: none after)
    local d="$home/console2/.output"
    rm -rf "$d" && { [ ! -e "$d.old" ] || mv "$d.old" "$d"; }
  }
  restart() { # prints the units not active after a restart
    local u
    for u in ${units[@]+"${units[@]}"}; do "$home/bin/lib/svc" restart "$u" 9>&- || true; done
    sleep "${LAND_SETTLE_S:-3}"
    for u in ${units[@]+"${units[@]}"}; do "$home/bin/lib/svc" is-active --quiet "$u" 9>&- || echo "$u"; done
  }
  local swapfail=""
  if $built; then
    put_build 9>&- || swapfail="the console v2's build could not be put in place"
  fi
  if [ ${#units[@]} -gt 0 ] || [ -n "$swapfail" ]; then
    local inactive why still revert
    inactive=$(restart)
    [ ${#units[@]} -eq 0 ] || restarted=$(printf '%s\n' "${units[@]}")
    if [ -n "$inactive" ] || [ -n "$swapfail" ]; then
      why="$swapfail"
      [ -z "$inactive" ] || why="${why:+$why; }$(flat "$inactive") inactive after restart"
      # The stash still holds the home's changes: the touched files are as landed, so
      # the revert is clean. Commit only the touched paths: the home's index may hold
      # the Director's staged changes.
      if g "$home" revert --no-commit "$old..$new" >/dev/null 2>&1 \
         && g "$home" commit -q -m "Revert $slug landing ($(flat "$commits")): $why (bin/land)" \
              -- "${fs[@]/#/:(literal)}"; then
        revert=$(g "$home" rev-parse --short HEAD)
        landed=false
        ! $built || undo_build 9>&-
        still=$(restart)
        unstash || refuse 4 stash-pop "$why; reverted by $revert, but the stash pop conflicted; stash $stash left"
        refuse 5 inactive "$why; reverted by $revert, restarted again${still:+, still inactive: $(flat "$still")}. To land again: in $wt, git rebase main, git revert $revert, fix, commit, rerun bin/land $slug"
      fi
      refuse 5 inactive "$why; the revert of $old..$new FAILED, main still holds it: the home (git status) and the stash ${stash:-(none)} need the Director"
    fi
    [ ${#units[@]} -eq 0 ] || echo "land $slug: restarted ${units[*]}, active"
  fi
  [ ${#down[@]} -eq 0 ] \
    || echo "land $slug: ${down[*]} not running before the merge: neither restarted nor judged, restart by hand (bin/console, bin/responder, bin/gateway, bin/console2)"
  unstash || refuse 4 stash-pop "landed, but the stash pop conflicted; stash $stash left, the home's files need the Director"

  # 6. Clean up.
  local cleanup=""
  out=$(g "$home" worktree remove "$wt" 2>&1) || cleanup+="worktree remove: $out; "
  out=$(g "$home" branch -q -d "$slug" 2>&1) || cleanup+="branch -d: $out; "
  [ -z "$cleanup" ] || { cleanup="cleanup left: $cleanup"; echo "land $slug: $cleanup" >&2; }

  # 7. Record it.
  event land.ok "" "$cleanup"
  echo "land $slug: landed $(flat "$commits")"

  # 8. A fast test run: the whole suite on what landed, in the background, in a session of its own.
  if $fast && [ "${LAND_FULL_SUITE:-1}" != 0 ]; then
    local -a detach=()
    command -v setsid >/dev/null && detach=(setsid)
    mkdir -p "$home/runtime/land-full"
    ${detach[@]+"${detach[@]}"} "$home/bin/land.bash" --full-suite "$slug" "$new" \
      </dev/null >>"$home/runtime/land-full/runs.log" 2>&1 9>&- &
    echo "land $slug: the whole suite runs in the background (runtime/land-full/, event land.full_ok or land.full_failed)"
  fi
}

main "$@"
