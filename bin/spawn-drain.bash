#!/usr/bin/env bash
# spawn-drain — start the oldest chantier waiting in runtime/spawn-queue/, at
# most one (proposal 2026-10-27-p1-1; the queue: guildery.conf SPAWN_GAP_S,
# bin/guildery spawn). bin/tick runs it at the start of each pass, after the
# PAUSE and quota checks, and from its « skip: previous tick still running »
# branch: the queue moves every minute, at SPAWN_GAP_S's pace, not at the pace
# of a pass that lasts 6 to 19 min.
#   spawn-drain            start the oldest entry if it may, else leave it
#   spawn-drain --dry-run  what it would do, nothing written, no lock, no gh nor
#                          quota fetch: a `spawn-queue: <guard>` line, then the
#                          acts and log lines indented (bin/tick --dry-run's
#                          format; the tick prints it as its step 4)
# Held, the entry stays and nothing is logged: operating/NO_BUILD,
# operating/PAUSE, the quota hard stop (runtime/quota.hardstop), `bin/usage
# check` ≠ 0 (off pace, 5-hour window, quota unknown), spawn_gate <role>
# (SPAWN_GAP_S, machine_saturation). Dropped unstarted, one tick.log line: an
# unreadable entry, a session of its role already running, its prompt or its
# --cwd gone, none of its issue-<n>/pr-<n> items still open (gh; « non évalué »
# in a dry run). Otherwise `guildery spawn <role> … --queued <entry>`, which
# checks SPAWN_GAP_S and the machine again: started, the entry goes (a tick.log
# line with its wait and why it was queued); held again or refused with exit 3
# (the pace), it stays; any other refusal drops it.
# Locks: runtime/spawn-drain.lock, one drain at a time (held elsewhere: exit 0,
# that one is on it); runtime/spawn-queue.lock (bin/guildery spawn's,
# bin/release-rename's) from the pick of the entry to the spawn, released just
# before it: `guildery spawn` takes it again (on its own descriptor, it would
# wait on ours). Busy for 5 s (a start or a rename under way): nothing this
# time. The session started gets neither lock nor the tick's fd 9.
# Exit 0 whatever the entry's fate; ≠ 0 on an error of its own.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
dry=""
for a in "$@"; do case $a in --dry-run) dry=1 ;; *) echo "usage: spawn-drain [--dry-run]" >&2; exit 2 ;; esac; done
[ -z "$dry" ] || exec {dry_fd}>&1   # the dry run's lines, even from inside a $(…)
G="$here/guildery"

# act / log as bin/tick's: under --dry-run printed, paths relative to the home.
act() {
  if [ -z "$dry" ]; then "$@"; return; fi
  local s=$*
  s=${s//"$here/"/bin/}; s=${s//"$GUILDERY_HOME/"/}; s=${s//$'\n'/\\n}
  printf '    act: %s\n' "$s" | sed -E 's/[0-9]{8}T[0-9]{6}/<now>/g' >&"$dry_fd"
}
log() {
  if [ -n "$dry" ]; then printf '    log: %s\n' "$*" >&"$dry_fd"; return 0; fi
  echo "$(date -Iseconds) $*" >> "$LOGS/tick.log"
}
step() { [ -z "$dry" ] || printf 'spawn-queue: %s\n' "$*" >&"$dry_fd"; }
oldest() { find "$SPAWN_QUEUE_DIR" -maxdepth 1 -type f -name '*.json' -printf '%f\n' | sort | head -n 1; }

[ -d "$SPAWN_QUEUE_DIR" ] && [ -n "$(oldest)" ] || { step "empty"; exit 0; }
if [ -z "$dry" ]; then
  exec {drain_fd}>"$RUNTIME/spawn-drain.lock"
  flock -n "$drain_fd" || exit 0
  exec {queue_fd}>"$SPAWN_QUEUE_DIR.lock"
  flock -w 5 "$queue_fd" || exit 0
fi

entry=$(oldest)
[ -n "$entry" ] || { step "empty"; exit 0; }
n=$(find "$SPAWN_QUEUE_DIR" -maxdepth 1 -type f -name '*.json' | wc -l)
e="$SPAWN_QUEUE_DIR/$entry"
role=$(jq -r '.role // empty' "$e" 2>/dev/null || true)
if [ -z "$role" ]; then
  step "$n waiting, $entry unreadable: dropped"
  act rm -f "$e" "${e%.json}.prompt.md"; log "spawn-queue: $entry illisible, abandonné"; exit 0
fi
at=$(jq -r '.queued_at // ""' "$e"); why=$(jq -r '.reason // ""' "$e")
prompt="$SPAWN_QUEUE_DIR/$(jq -r '.prompt // ""' "$e")"
mapfile -t args < <(jq -r '(.args // [])[]' "$e")
now=$(date +%s)
waited=$(( (now - $(date -d "$at" +%s 2>/dev/null || echo "$now")) / 60 ))

held() { step "$n waiting, $role held ($waited min): $1"; exit 0; }
[ ! -f "$GUILDERY_HOME/operating/NO_BUILD" ] || held "chantiers off (operating/NO_BUILD)"
[ ! -f "$PAUSE_FILE" ] || held "operating/PAUSE"
[ ! -f "$HARDSTOP_FILE" ] || held "quota hard-stop (runtime/quota.hardstop)"
rc=0
if [ -z "$dry" ]; then "$here/usage" check || rc=$?
else CLAUDE_CREDENTIALS=/nonexistent/spawn-drain-dry-run "$here/usage" check || rc=$?; fi
[ "$rc" = 0 ] || held "usage check rc=$rc"
gate=$(spawn_gate "$role")
[ -z "$gate" ] || held "$gate"
step "$n waiting, start the oldest, $role ($waited min)"

drop() { act rm -f "$e" "$prompt"; log "spawn-queue: $role abandonné après $waited min d'attente ($1) ; mis en attente pour : $why"; exit 0; }
busy=$(jq -r --arg r "$role" 'select(.status == "running" and .role == $r) | .id[0:8]' "$SESSIONS"/*.json 2>/dev/null | head -n 1 || true)
[ -z "$busy" ] || drop "$role déjà en cours, $busy"
[ -s "$prompt" ] || drop "prompt ${prompt##*/} absent"
cwd="" asked=() open=() st_closed=""
for (( i = 0; i < ${#args[@]}; i++ )); do
  case ${args[i]} in
    --cwd) cwd=${args[i + 1]:-} ;;
    --item) [[ ${args[i + 1]:-} =~ ^(issue|pr)-[0-9]+$ ]] && asked+=("${args[i + 1]}") ;;
  esac
done
[ -z "$cwd" ] || [ -d "$cwd" ] || drop "dossier $cwd disparu"
for i in "${asked[@]}"; do
  kind=${i%%-*} num=${i#*-}
  st=$(act gh "$kind" view "$num" -R "$INKLYNE_REPO" --json state --jq .state 2>/dev/null) ||
    { log "spawn-queue: $role gardé : gh $kind view $num a échoué"; exit 0; }
  if [ -n "$dry" ]; then open+=("$i"); else [ "$st" != OPEN ] || open+=("$i"); [ "$st" = OPEN ] || st_closed+=" $i $st"; fi
done
[ -z "$dry" ] || [ ${#asked[@]} -eq 0 ] || printf '    spawn-queue: état de %s non évalué : dépend de gh\n' "${asked[*]}" >&"$dry_fd"
[ ${#asked[@]} -eq 0 ] || [ ${#open[@]} -gt 0 ] || drop "plus rien d'ouvert :$st_closed"

rc_s=0
if [ -n "$dry" ]; then out=$(act "$G" spawn "$role" "${args[@]}" --queued "$entry" --prompt-file "$prompt")
else
  exec {queue_fd}>&-   # guildery spawn takes it again
  out=$("$G" spawn "$role" "${args[@]}" --queued "$entry" --prompt-file "$prompt" 2>&1 {drain_fd}>&- 9>&-) || rc_s=$?
fi
case $rc_s in
  0) act rm -f "$e" "$prompt"; out=$(tail -n 1 <<<"$out" | cut -c1-8)
     log "spawn-queue: $role démarré ${out:-<id>} après $waited min d'attente (mis en attente pour : $why), $(( n - 1 )) encore en attente" ;;
  3) log "spawn-queue: $role gardé : ${out//$'\n'/ }" ;;
  *) drop "spawn refusé, exit $rc_s : ${out//$'\n'/ }" ;;
esac
