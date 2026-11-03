#!/usr/bin/env bash
# tick — the heartbeat, every minute (ADR 0009 D25, improve 2026-10-03-d50).
# Bash first: zero tokens when idle.
# It runs a conversation turn when the Director wrote (bin/converse), lands the
# finished improve-<id> branches (bin/land), and wakes the governor's ops run
# only when agent mail waits (sweep, drive, digest, land refusals).
#   tick               regular heartbeat (systemd timer, or the responder on a message)
#   tick --followup    run by a session's runner when it ends: post its reply now,
#                      start the next waiting conversation turn, and go on to a
#                      full tick only if agent mail arrived meanwhile
#   tick --dry-run     (or TICK_DRY_RUN=1) what this tick would do on the current
#                      state, without doing it: one line per step, in order (its
#                      id, the guard as evaluated), then, indented, the acts and
#                      log lines it would write, no timestamps; « non évalué :
#                      dépend de gh » where the decision needs GitHub. No lock,
#                      nothing written, no child that acts, no gh, git fetch,
#                      curl nor systemctl; the quota from its cache, not refreshed.
# A branch that touches bin/tick attaches the output of `bin/tick --dry-run`
# before and after it, on the same state (proposal 2026-10-05-d20).
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
followup="" dry=""
for a in "$@"; do case $a in --followup) followup=1 ;; --dry-run) dry=1 ;; esac; done
[ "${TICK_DRY_RUN:-}" != 1 ] || dry=1
[ -z "$dry" ] || exec {dry_fd}>&1   # the dry run's lines, even from inside a $(…)

# act: every call that acts and every write goes through it, so that a dry run
# prints it instead (an act missed acts in a dry run: tests/test_tick_dry.py).
# Its status is the command's; under --dry-run 0.
#   act cmd args…     run it
#   act -b cmd args…  run it in the background (`cmd &`)
#   act -o file       the file to redirect a write to: `> "$(act -o "$f")"`;
#                     under --dry-run /dev/null
# Printed `    act: …`, paths relative to the home, the tick's clock as @<tick>
# and file stamps as <now>, so that two dry runs on one state diff clean.
act() {
  if [ -z "$dry" ]; then
    case $1 in -o) printf '%s\n' "$2" ;; -b) shift; "$@" & ;; *) "$@" ;; esac
    return
  fi
  local s
  case $1 in -o) s="write $2"; echo /dev/null ;; -b) shift; s="$* &" ;; *) s=$* ;; esac
  s=${s//"$here/"/bin/}; s=${s//"$GUILDERY_HOME/"/}; s=${s//$'\n'/\\n}
  [ -z "${tick_at:-}" ] || s=${s//"@$tick_at"/@<tick>}
  printf '    act: %s\n' "$s" | sed -E 's/[0-9]{8}T[0-9]{6}/<now>/g' >&"$dry_fd"
}
# step: a step's line in a dry run, `<id> <name>: <guard>`. In a regular run its
# clock (proposal 2026-10-27-d3): a step that lasted over STEP_SLOW_S, up to the
# next step or the pass's end, is one tick.log line `step <id> <name> <s> s`, to
# read what makes a pass long. The clock lives in runtime/tick.step (the start
# and the step), so a step inside a ( … ) is timed too; indented lines are not
# steps.
STEP_SLOW_S=30
step_clock="$RUNTIME/tick.step"
step_done() {
  local t0 id now
  IFS=$'\t' read -r t0 id < "$step_clock" 2>/dev/null || return 0
  printf -v now '%(%s)T' -1
  [[ $t0 =~ ^[0-9]+$ ]] && [ $(( now - t0 )) -gt "$STEP_SLOW_S" ] &&
    echo "$(date -Iseconds) step $id $(( now - t0 )) s" >> "$LOGS/tick.log"
  rm -f "$step_clock"
}
step() {
  if [ -n "$dry" ]; then printf '%s\n' "$*" >&"$dry_fd"; return 0; fi
  [[ $1 != " "* ]] || return 0
  step_done || true
  printf '%(%s)T\t%s\n' -1 "${1%%:*}" > "$step_clock" || true
}
act mkdir -p "$LOGS" "$INBOX/processed" "$OUTBOX/sent" "$MAILBOXES/governor/processed"

if [ -z "$dry" ]; then
  exec 9>"$RUNTIME/tick.lock"
  # A followup waits for a running tick (the next turn must not wait for the next one);
  # a regular tick just skips. A dry run takes no lock. Skipping, it still moves
  # the spawn queue (bin/spawn-drain, § 4 spawn queue): a pass may last 6 to 19 min.
  if [ -n "$followup" ]; then flock -w 300 9; else flock -n 9; fi || {
    echo "$(date -Iseconds) skip: previous tick still running" >> "$LOGS/tick.log"
    "$here/spawn-drain" 9>&- || echo "$(date -Iseconds) spawn-drain failed rc=$?" >> "$LOGS/tick.log"
    exit 0
  }
  # The step clock is this pass's (one a killed pass left goes); its last step
  # ends with the pass.
  rm -f "$step_clock"; trap step_done EXIT
fi
# The tick's start, once it holds the lock: the clock of the throttled steps
# (observe's PR pass, the drive). A tick takes 1–2 min: a stamp taken when a
# step is reached would move the period with the load.
tick_at=$(date +%s)

log() {
  [ -z "$dry" ] || { printf '    log: %s\n' "$*" >&"$dry_fd"; return 0; }
  echo "$(date -Iseconds) $*" >> "$LOGS/tick.log"
}
# The logs the children append to; /dev/null in a dry run, where opening one
# would create it.
tick_log="$LOGS/tick.log" observe_log="$LOGS/observe.log" verify_log="$LOGS/verify.log" publish_log="$LOGS/publish.log"
[ -z "$dry" ] || tick_log=/dev/null observe_log=/dev/null verify_log=/dev/null publish_log=/dev/null
G="$here/guildery"
# Factory view (console § Usine): what this tick decided and why, in one file.
# Written at every exit of a regular tick, so the console never has to guess
# from tick.log why nothing is moving.
drive_dir="$RUNTIME/drive"; act mkdir -p "$drive_dir"
workers_now() { "$G" ps --workers | awk 'NR>1' | wc -l; }
drive_state() { # decision reason [drive note]
  [ -z "$dry" ] || { act drive_state "$@"; return 0; }   # printed, not written
  local last check; last=$(stat -c %Y "$drive_dir/drive.last" 2>/dev/null || echo 0)
  check=$(stat -c %Y "$drive_dir/drive.check" 2>/dev/null || echo "$last")
  jq -n --arg at "$(date -Iseconds)" --arg decision "$1" --arg reason "$2" --arg drive "${3:-}" \
    --arg pace "${pace:-}" --arg rc "${rc:-}" --argjson workers "$(workers_now)" --argjson cap "$DRIVE_MAX_WORKERS" \
    --argjson every "$DRIVE_EVERY_MIN" --argjson last "$last" --argjson check "$check" \
    --arg wmode "${BUDGET_WEEK:-normal}" --arg wuntil "${BUDGET_WEEK_UNTIL:-}" --arg fmode "${BUDGET_5H:-normal}" --arg funtil "${BUDGET_5H_UNTIL:-}" \
    --argjson mail "$(find "$MAILBOXES/governor" -maxdepth 1 -type f -name '*.md' | wc -l)" \
    '{at: $at, decision: $decision, reason: $reason, drive: $drive, pace: $pace,
      pace_rc: (if $rc == "" then null else ($rc | tonumber) end), workers: $workers, cap: $cap, mail: $mail,
      drive_every_min: $every, last_drive: (if $last > 0 then ($last | todate) else null end),
      next_drive: (if $check > 0 then ($check + $every * 60 | todate) else null end),
      budget: {week: {mode: $wmode, until: $wuntil}, five_hour: {mode: $fmode, until: $funtil}}}' > "$drive_dir/state.json.tmp" &&
    mv "$drive_dir/state.json.tmp" "$drive_dir/state.json"
}
fm() { awk -v k="$2" 'NR==1 && !/^---/ {exit} NR>1 && /^---/ {exit} $1 == k":" {print $2; exit}' "$1"; }
fm_add() { # file key value: add a frontmatter line (and the frontmatter if missing)
  # mtime kept: it orders conversations and tells a resumed turn what it missed.
  local m; m=$(stat -c %Y "$1")
  if head -n 1 "$1" | grep -q '^---[[:space:]]*$'; then sed -i "1a $2: $3" "$1"
  else sed -i "1i ---\n$2: $3\n---" "$1"; fi
  touch -d "@$m" "$1"
}
body() { awk 'NR==1 && /^---[[:space:]]*$/ {fm=1; next} fm && /^---[[:space:]]*$/ {fm=0; next} !fm' "$1"; }
# The session that wrote a reply: the thread's latest turn of its author
# (`from:`; a cadrage thread has several voices) started before the file (ops
# posts: the latest governor run without a thread). Fields: started, id, model,
# context %, effort; "-" when unknown (tab-separated `read` would collapse
# empty fields).
writer() { # thread|"" mtime from
  local role=""
  case $3 in governor) role=governor ;; ""|guildery|director|committee) ;; *) role="dept-$3" ;; esac
  jq -r --arg t "$1" --arg m "$(date -d "@$2" -Iseconds)" --arg r "$role" '
    select((if $t == "" then .role == "governor" and (.thread == null) else .thread == $t end)
           and ($r == "" or .role == $r) and .started_at <= $m)
    | [.started_at, .id, (.model_id // .model),
       (if (.context_window // 0) > 0 and .status != "running" then ((.context_tokens // 0) * 100 / .context_window | floor | tostring) else "-" end),
       (.effort // "-")]
    | @tsv' "$SESSIONS"/*.json 2>/dev/null | sort -r | head -n 1
}
# A summary the Director asked for gets a line in today's journal, where the
# governor and the nightly review read.
journal_summary() { # reply file
  local s day; s=$(fm "$1" summary); [ -n "$s" ] && [ -f "$GUILDERY_HOME/$s" ] || return 0
  day="$GUILDERY_HOME/memory/journal/$(TZ=Europe/Paris date +%F).md"
  printf '\n## %s (Paris %s) — résumé de conversation\n%s · `%s` : %s\n' "$(TZ=Europe/Paris date +%H:%M)" \
    "$(TZ=Europe/Paris date +%m-%d)" "$(fm "$1" from)" "$(fm "$1" thread)" "$s" >> "$(act -o "$day")"
  # « Résumer et archiver »: archived once the summary exists.
  local st; st="$CONVERSATIONS/$(fm "$1" thread).json"
  if [ -f "$st" ] && jq -e '.archive_after_summary' "$st" >/dev/null 2>&1; then
    jq --arg t "$(date -Iseconds)" '.archived = $t | del(.archive_after_summary)' "$st" > "$(act -o "$st.tmp")" && act mv "$st.tmp" "$st"
  fi
}

# A department's answer to the governor goes to its mailbox, which wakes its
# ops run like any agent mail (step 6; a turn's followup goes on to a full tick
# on new mail): a head's reply in its permanent thread gov-<id> (governor.md
# § Departments), or one addressed to the governor in another thread (`to:
# governor`, or `reply_to:` one of its send --thread messages, id
# <stamp>-governor-<pid>). Once per reply: `relayed: governor` marks it.
relay() { # reply file
  local of th; of=$(fm "$1" from); th=$(fm "$1" thread)
  case $of in ""|governor|committee) return 0 ;; esac
  case $ids in *" $of "*) ;; *) return 0 ;; esac
  [ -z "$(fm "$1" relayed)" ] || return 0
  [[ $th == gov-* || $(fm "$1" to) == governor || $(fm "$1" reply_to) =~ ^[0-9]{8}T[0-9]{6}-governor- ]] || return 0
  { printf -- '---\nfrom: %s\nthread: %s\nreply: bridge/outbox/sent/%s\nat: %s\n---\n' "$of" "$th" "${1##*/}" "$(date -Iseconds)"
    printf '[@%s] réponse dans `%s` :\n\n' "$of" "$th"; body "$1"
  } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-answer-${1##*/}")" &&
    act fm_add "$1" relayed governor && log "relay: $of's answer in $th → governor"
}

# 1. Registry truth: sessions whose process died → lost.
step "1 reconcile: always"
act "$G" reconcile | while read -r l; do log "$l"; done

# 1b. Event log (bin/observe): record what changed since the last pass, PRs
#     included. In the background (gh takes ~20 s) with its own lock; it keeps
#     running while paused, so the log shows the pause too. The files at every
#     tick, the PRs (gh pr list, gh pr view per open release PR) at most once
#     per SWEEP_MIN_INTERVAL_MIN like bin/sweep: an idle minute calls no GitHub.
obs_gh="$RUNTIME/observe-gh.last"; obs=(--no-gh)
if [ ! -e "$obs_gh" ] || [ $(( tick_at - $(stat -c %Y "$obs_gh") )) -ge $(( SWEEP_MIN_INTERVAL_MIN * 60 )) ]; then
  step "1b observe: files and PRs (the PR pass is due, every $SWEEP_MIN_INTERVAL_MIN min)"
  act touch -d "@$tick_at" "$obs_gh"; obs=()
else step "1b observe: files only (the PR pass every $SWEEP_MIN_INTERVAL_MIN min)"; fi
act -b nohup "$here/observe" "${obs[@]}" >/dev/null 2>>"$observe_log" 9>&-   # 9>&-: not the tick lock

# 1c. Verification queue (bin/verify, operating/verify-queue.md): a worker for
#     requests that wait with none running (`verify kick`: a transient service
#     with the Guildery's environment; it exits once the queue is empty; the
#     flock on runtime/verify/slot.lock makes a second start a no-op), and
#     the Director's make ci runs read back from inklyne's ledgers for the Labo.
#     Then auto-scan (improve-2026-10-06-d32): each open PR auto/<lot> → main
#     (label auto) whose head contains origin/main gets its lot's make ci
#     (`verify auto <lot>`) once per head, a refused one again after an hour.
#     Module `verify` (guildery.conf MODULES_OFF).
if module_on verify; then
  step "1c verify: module on"
  act "$here/verify" kick >/dev/null 2>>"$verify_log" 9>&- || log "verify kick failed (see verify.log)"
  act "$here/verify" import-full 2>>"$verify_log" 9>&- || log "verify import-full failed (see verify.log)"
  act "$here/verify" auto-scan 2>>"$verify_log" 9>&- || log "verify auto-scan failed (see verify.log)"
else step "1c verify: module off"; log "no verify: module off (MODULES_OFF)"; fi

# 2. Route every Director message to its agent's box, bridge/inbox/to-<id>/
#    (`to:` of departments/roster.json, the governor by default, or a steering
#    committee), and every message a department sent another in a thread
#    (bin/guildery send --thread). A message without a conversation joins the
#    agent's current one; `/new` (Discord) opens a new one, and alone it only
#    opens it.
step "2 route: each bridge/inbox/*.md to its agent's box"
ids=" $(jq -r '[.departments[].id] | join(" ")' "$ROSTER" 2>/dev/null) committee "
for f in "$INBOX"/*.md; do
  [ -e "$f" ] || continue
  to=$(fm "$f" to | tr -d "\"'@"); case $ids in *" $to "*) ;; *) to=governor ;; esac
  # He wrote on Discord: he's back there, so Discord goes back on (his replies
  # would otherwise only reach the console).
  if [ -f "$DISCORD_OFF_FILE" ] && [ "$(fm "$f" via)" = discord ]; then
    act rm -f "$DISCORD_OFF_FILE" && log "discord back on: the Director wrote there"
  fi
  if [ "$to" != committee ] && [ -z "$(fm "$f" thread)" ]; then
    text=$(body "$f" | sed '/./,$!d' | sed -E '1s/^@[A-Za-z]+[[:space:]]+//')
    if [[ $text =~ ^/new([[:space:]]|$) ]]; then
      th="dept-$to-$(TZ=Europe/Paris date +%Y%m%d-%H%M%S)"; act fm_add "$f" thread "$th"
      if [ -z "$(sed -E '1s#^/new##' <<<"$text" | tr -d '[:space:]')" ]; then
        name=$(jq -r --arg id "$to" '.departments[] | select(.id == $id) | .name' "$ROSTER")
        printf -- '---\nfrom: guildery\nthread: %s\nreply_to: %s\nping: false\n---\nNouvelle conversation avec %s (modèle %s) : elle repart de zéro.\n' \
          "$th" "$(fm "$f" message_id)" "$name" "$MODEL_default" > "$(act -o "$OUTBOX/$(date -u +%Y%m%dT%H%M%S)-new-$to.md")"
        act mv "$f" "$INBOX/processed/" && log "new conversation $th"; continue
      fi
    else
      act fm_add "$f" thread "$("$here/conversation" --current "dept-$to")"
    fi
  fi
  act mkdir -p "$INBOX/to-$to"; act mv "$f" "$INBOX/to-$to/" && log "routed $(basename "$f") → $to"
done

# 2b. Outbound: flush bridge/outbox/*.md to Discord (works even if paused),
#     oldest first by mtime (file names are written by models). Each reply is
#     stamped first: its conversation (an ops post without one joins the
#     governor's current chat) and the model of the session that wrote it, so
#     the console and the Discord footer show who answered. A department's
#     answer to the governor is copied to its mailbox (relay, above). Module
#     `discord` off (guildery.conf MODULES_OFF): the DISCORD_OFF path, the file
#     untouched.
step "2b outbox: each bridge/outbox/*.md, oldest first, to Discord or filed"
module_on discord || log "no discord: module off (MODULES_OFF)"
find "$OUTBOX" -maxdepth 1 -type f -name '*.md' -printf '%T@ %p\n' | sort -n | cut -d' ' -f2- |
while read -r f; do
  th=$(fm "$f" thread)
  if [ -z "$(fm "$f" model)" ]; then
    sid="" model="" ctx="" effort=""
    IFS=$'\t' read -r _ sid model ctx effort <<<"$(writer "$th" "$(stat -c %Y "$f")" "$(fm "$f" from)")" || true
    if [ -n "$sid" ]; then
      act fm_add "$f" session "$sid"; act fm_add "$f" model "$model"
      [ "$effort" = - ] || act fm_add "$f" effort "$effort"
      [ "$ctx" = - ] || [ -n "$(fm "$f" context)" ] || act fm_add "$f" context "$ctx"
      # A second voice contesting Product's proposal in a cadrage or a release
      # grill (`objection: yes`, operating/prompts/department.md) wakes Product in
      # the thread for a synthesis turn (proposal 2026-10-07-d11), once: here, at
      # the stamp. A send_thread from the voice's session, so `from:` is its
      # department and THREAD_AGENT_MAX holds; Product's synthesis wakes nothing;
      # a refusal is logged, never blocking.
      of=$(fm "$f" from)
      if [ "$(fm "$f" objection)" = yes ] && [[ $th == scope-* || $th == grill-[0-9]* ]]; then
        case $of in
          ""|product|governor|guildery) ;;
          *) if ores=$(act env GUILDERY_SESSION_ID="$sid" "$here/guildery" send product --thread "$th" \
                         "$of conteste ta proposition (sa réponse est dans le fil) : tour de synthèse." 2>&1); then
               log "objection: $of in $th, product woken"
             else log "objection: $of in $th, product not woken: ${ores//$'\n'/ }"; fi ;;
        esac
      fi
    fi
  fi
  journal_summary "$f"
  [ -n "$th" ] || act fm_add "$f" thread "$("$here/conversation" --current dept-governor)"
  relay "$f" || log "relay: $(basename "$f") failed rc=$?"
  # A reply in a private console thread (card, department, committee), or any
  # reply while Discord is off, stays in the console: "sent" once filed. Discord
  # off, it still goes to the Director's devices (bin/push; bin/notify does it
  # when Discord is on).
  if grep -qm1 '^channel:[[:space:]]*console' "$f"; then act mv "$f" "$OUTBOX/sent/" && log "filed $(basename "$f") (console thread)"; continue; fi
  if [ -f "$DISCORD_OFF_FILE" ] || ! module_on discord; then act "$here/push" < "$f" || true; act mv "$f" "$OUTBOX/sent/" && log "filed $(basename "$f") (discord off)"; continue; fi
  act "$here/notify" < "$f" && act mv "$f" "$OUTBOX/sent/" && log "sent $(basename "$f")"
done

# 2c. Landing (improve 2026-10-03-d43): every finished improve-<id> branch goes
#     into main through bin/land (AGENTS.md § Procedure), no governor wake.
#     Guildery upkeep, not a chantier and no tokens: before the kill-switch,
#     whatever PAUSE, NO_BUILD or the quota say; regular ticks only (a followup
#     stays quick for the Director). One branch per pass, the longest-waiting
#     first, LAND_LOCK_WAIT_S=0 (a busy lock: next pass). A branch is left alone
#     while a session of its role runs, if its latest run isn't `done` (failed,
#     lost, stopped: the governor's), if it has no commit ahead of main, if
#     runtime/land.hold/<slug> exists (the governor reads it first and lands it
#     by hand: one `from: land` mail to him per head, which is then written in
#     the hold file, so the branch moving re-arms it), or if it was refused at
#     its current head. runtime/land/<slug>
#     keeps "<code> <head>" of its last refusal: exit 1 is retried next pass;
#     4 (the home's changes) is one notice to the Director; any other code
#     (2 conflict, 3 check, 5 reverted) one `from: land` mail to the governor,
#     which wakes him at step 6. Once per slug, code and head: the branch
#     moving (a fix, a rebase) re-arms it. A failure here never stops the tick.
#     Skipped while operating/NO_IMPROVE exists (Director's directive
#     2026-10-08): nothing lands, no held or proof mail.
#     A card of kind ux (proposal 2026-11-02-d1) owes its proof whatever its
#     framing says, and lands only once the Director validated its before/after
#     pair in the console (« À valider »): runtime/land.valid/<slug> holds the
#     branch's patch id then (`git diff main...<slug> | git patch-id --stable`,
#     which a clean rebase keeps); until it matches, no landing and no mail (the
#     board shows it to him), one log line per head. Refused, his note goes to
#     the governor, who resumes its session; its new head waits again.
land_dir="$RUNTIME/land"
land_improvements() {
  local -A last=() running=()
  local r s slug head st out code err kind proof patch
  local -a ready=()
  act mkdir -p "$land_dir"
  # Each improve role's latest run (started_at order) and whether one still runs.
  while IFS=$'\t' read -r r _ s; do
    [ -n "$r" ] || continue
    last[$r]=$s; [ "$s" = running ] && running[$r]=1
  done < <(jq -r 'select((.role // "") | startswith("improve-")) | [.role, .started_at, .status] | @tsv' \
             "$SESSIONS"/*.json 2>/dev/null | sort)
  while read -r slug head; do
    case $slug in */*) continue ;; esac
    [ -z "${running[$slug]:-}" ] && [ "${last[$slug]:-}" = done ] || continue
    [ "$(git -C "$GUILDERY_HOME" rev-list --count "main..$head" 2>/dev/null || echo 0)" -gt 0 ] || continue
    if [ -e "$RUNTIME/land.hold/$slug" ]; then
      [ "$(cat "$RUNTIME/land.hold/$slug" 2>/dev/null)" = "$head" ] && continue
      { printf 'from: land\n\n%s is done, held for your review at %s: `git diff main...%s`, then `bin/land %s` and `rm runtime/land.hold/%s`.\n\n' \
          "$slug" "${head:0:12}" "$slug" "$slug" "$slug"
        printf 'The tick does not land it; this mail comes once per head (governor.md § Improvements, land.hold).\n'
      } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-held-$slug.md")" \
        && echo "$head" > "$(act -o "$RUNTIME/land.hold/$slug")" && log "land: held $slug notified"
      continue
    fi
    st=$(cat "$land_dir/$slug" 2>/dev/null || true)
    [ -n "$st" ] && [ "${st%% *}" != 1 ] && [ "${st#* }" = "$head" ] && continue
    # Its card (memory/log/proposals): its kind and whether it asks for a proof; none: "".
    kind= proof=
    IFS=$'\t' read -r proof kind < <(grep -lF "\"${slug#improve-}\"" "$GUILDERY_HOME"/memory/log/proposals/*.json 2>/dev/null \
      | xargs -r jq -rn --arg id "${slug#improve-}" \
          '[inputs | .proposals[]? | select(.id == $id)] | last // empty
           | [(try ((.proof.types // []) | length > 0) catch false), ((.kind | strings) // "")] | @tsv' 2>/dev/null | tail -n 1) || true
    # Proof gate (proposal 2026-10-06-d2): a card framed with a `proof` (types), or of kind ux,
    # lands once bridge/review/<slug>.md, its delivered proof, is in the home; until then one
    # `from: land` mail per head (runtime/land.proof/<slug>). No valid operating/proofs.json,
    # no card or no proof: as before.
    if [ ! -e "$GUILDERY_HOME/bridge/review/$slug.md" ] \
       && jq -e '.version == 1 and (.types | type) == "array"' "$GUILDERY_HOME/operating/proofs.json" >/dev/null 2>&1 \
       && { [ "$proof" = true ] || [ "$kind" = ux ]; }; then
      [ "$(cat "$RUNTIME/land.proof/$slug" 2>/dev/null)" = "$head" ] && continue
      act mkdir -p "$RUNTIME/land.proof"
      { printf 'from: land\n\n%s is done, preuve manquante at %s: its card asks for a proof and bridge/review/%s.md is not in the home. Resume its improve session to deliver it, or write the note yourself with the reason (governor.md § Improvements).\n\n' \
          "$slug" "${head:0:12}" "$slug"
        printf 'The tick does not land it until the note is there; this mail comes once per head.\n'
      } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-proof-$slug.md")" \
        && echo "$head" > "$(act -o "$RUNTIME/land.proof/$slug")" && log "land: $slug waits for its proof, notified"
      continue
    fi
    # Validation gate (proposal 2026-11-02-d1): a ux card waits for the Director's Valider.
    if [ "$kind" = ux ]; then
      patch=$(git -C "$GUILDERY_HOME" diff "main...$head" 2>/dev/null | git -C "$GUILDERY_HOME" patch-id --stable 2>/dev/null | cut -d' ' -f1)
      if [ -z "$patch" ] || [ "$(cat "$RUNTIME/land.valid/$slug" 2>/dev/null)" != "$patch" ]; then
        if [ "$(cat "$RUNTIME/land.wait/$slug" 2>/dev/null)" != "$head" ]; then
          act mkdir -p "$RUNTIME/land.wait"
          echo "$head" > "$(act -o "$RUNTIME/land.wait/$slug")" && log "land: $slug waits for the Director's validation (À valider)"
        fi
        continue
      fi
    fi
    ready+=("$(stat -c %Y "$land_dir/$slug" 2>/dev/null || echo 0) $slug")
  done < <(git -C "$GUILDERY_HOME" for-each-ref --format='%(refname:short) %(objectname)' 'refs/heads/improve-*')
  [ ${#ready[@]} -gt 0 ] || return 0
  slug=$(printf '%s\n' "${ready[@]}" | sort -n | awk 'NR == 1 {print $2}')
  code=0; out=$(LAND_LOCK_WAIT_S=0 act "$here/land" "$slug" 2>&1 9>&-) || code=$?
  [ -z "$dry" ] || { log "land: $slug next, $(( ${#ready[@]} - 1 )) more ready"; return 0; }
  printf '%s\n' "$out" | sed 's/^/    /' >> "$tick_log"
  head=$(git -C "$GUILDERY_HOME" rev-parse -q --verify "refs/heads/$slug" || true)
  err=$(grep -m1 ': refused (' <<<"$out" || tail -n 1 <<<"$out")
  # The state first: whatever happens next, this head is not tried again.
  if [ "$code" = 0 ]; then act rm -f "$land_dir/$slug" "$RUNTIME/land.valid/$slug" "$RUNTIME/land.wait/$slug"; else echo "$code $head" > "$(act -o "$land_dir/$slug")"; fi
  case $code in
    0|1) ;;
    4) act "$here/notify" "bin/land $slug (amélioration) refusé, code 4 : $err — rien de fusionné (ou le stash est resté dans la home). Nettoie la home, puis bin/land $slug : le tick ne le retente pas tant que la branche n'a pas bougé." 9>&- \
         || log "land: notify failed for $slug" ;;
    *) { printf 'from: land\n\n`bin/land %s` refused, exit %s, at %s: %s\n\n' "$slug" "$code" "${head:0:12}" "$err"
         printf 'The tick leaves this head alone until the branch moves (governor.md § Improvements).\n'
       } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-land-$slug.md")" ;;
  esac
  log "land: $([ "$code" = 0 ] && echo 1 || echo 0) landed ($slug exit $code), $(( ${#ready[@]} - 1 )) more ready"
}
if [ -n "$followup" ]; then step "2c land: skipped (--followup)"
elif [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ]; then step "2c land: skipped (operating/NO_IMPROVE)"
else step "2c land: the longest-waiting ready improve-* branch"; fi
[ -n "$followup" ] || [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ] || ( land_improvements ) || log "land step failed rc=$?"

#     Next to it, the improve queue (proposal 2026-10-06-d24): a Go that
#     bin/guildery spawn refused for a full pool waits in
#     runtime/improve-queue/<id>; once a place frees (m < IMPROVE_MAX and
#     w + m < POOL_MAX, guildery.conf pool_counts) the oldest becomes one
#     `from: improve-queue` mail to the governor, « relance improve-<id> », and
#     its file is removed. One per regular tick; before the kill-switch, like 2c.
#     Skipped while operating/NO_IMPROVE exists (no « relance » mail; the
#     queue stays as it is, though bin/guildery queues nothing then).
improve_queue() {
  local w total oldest id since
  pool_counts
  [ "$IMPROVE_QUEUED" -gt 0 ] || { step "2c improve-queue: empty"; return 0; }
  w=$(workers_now); total=$(( w + IMPROVE_RUNNING ))
  if [ "$IMPROVE_RUNNING" -ge "$IMPROVE_MAX" ] || [ "$total" -ge "$POOL_MAX" ]; then
    step "2c improve-queue: $IMPROVE_QUEUED waiting, pool full (improve $IMPROVE_RUNNING/$IMPROVE_MAX, total $total/$POOL_MAX)"
    return 0
  fi
  oldest=$(find "$IMPROVE_QUEUE_DIR" -maxdepth 1 -type f -printf '%T@ %f\n' | sort -n | awk 'NR == 1 {print $2}')
  step "2c improve-queue: relaunch improve-$oldest (improve $IMPROVE_RUNNING/$IMPROVE_MAX, total $total/$POOL_MAX, $IMPROVE_QUEUED waiting)"
  id=$oldest; since=$(head -c 40 "$IMPROVE_QUEUE_DIR/$id" 2>/dev/null || true)
  { printf 'from: improve-queue\n\nrelance improve-%s : une place est libre (auto-amélioration %s/%s, total %s/%s).' \
      "$id" "$IMPROVE_RUNNING" "$IMPROVE_MAX" "$total" "$POOL_MAX"
    printf ' Son Go attendait depuis %s, refusé pour pool plein ; lance-le maintenant (governor.md § Improvements).\n' "${since:-?}"
  } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-improve-queue-$id.md")" \
    && act rm -f "$IMPROVE_QUEUE_DIR/$id" && log "improve-queue: improve-$id relaunched, $(( IMPROVE_QUEUED - 1 )) more waiting"
}
if [ -n "$followup" ]; then :
elif [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ]; then step "2c improve-queue: skipped (operating/NO_IMPROVE)"
else ( improve_queue ) || log "improve-queue step failed rc=$?"; fi

# What the governor's ops run was woken for. After it ends, only new mail
# re-wakes it: mail it failed to drain waits for the next regular tick.
pending() { find "$MAILBOXES/governor" -maxdepth 1 -type f -name '*.md' -printf '%f\n' | sort; }
snapshot="$RUNTIME/governor.pending"

# 3. Kill-switch, and the weekly quota's hard stop (step 4 writes it): both
#    stay until the Director resumes (console « Reprendre », Discord RESUME).
if [ -f "$PAUSE_FILE" ]; then step "3 pause: operating/PAUSE present"; log "paused"; drive_state paused "$(head -c 300 "$PAUSE_FILE")"; exit 0; fi
if [ -f "$HARDSTOP_FILE" ]; then step "3 pause: runtime/quota.hardstop present"; log "stopped: quota hard-stop"; drive_state hard-stop "$(head -c 300 "$HARDSTOP_FILE")"; exit 0; fi
step "3 pause: no operating/PAUSE"
# Usine à l'arrêt (console switch « Chantiers »): steps 1–4b and 6 run, so the
# Director keeps talking to the departments; no release-step scan (5a'), no
# drive mail (5c), and bin/guildery refuses any chantier spawn.
no_build=""
if [ -f "$GUILDERY_HOME/operating/NO_BUILD" ]; then no_build=1; step "3' build: operating/NO_BUILD present (no release-step scan, no drive mail)"
else step "3' build: no operating/NO_BUILD"; fi

#     Next to it, the instance PRs (proposal 2026-10-07-d6): bin/instance-prs
#     every INSTANCE_PRS_EVERY_MIN minutes (30 s slack, like the drive),
#     regular ticks only. After the kill-switch: a new PR is a message that
#     wakes AIOps, so nothing leaves under PAUSE or a hard stop. A no-op in an
#     instance (operating/instances.md § 1). Its stderr goes to tick.log; it
#     never fails the tick. Skipped while operating/NO_IMPROVE exists (a new
#     PR wakes AIOps to review it into a card: framing work), its stamp left
#     alone so the pass is due the moment the directive is lifted.
ipr_last="$RUNTIME/instance-prs.last"
if [ -n "$followup" ]; then step "3' instance-prs: skipped (--followup)"
elif [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ]; then step "3' instance-prs: skipped (operating/NO_IMPROVE)"
elif [ ! -e "$ipr_last" ] || [ $(( tick_at - $(stat -c %Y "$ipr_last") )) -ge $(( INSTANCE_PRS_EVERY_MIN * 60 - 30 )) ]; then
  step "3' instance-prs: due (every $INSTANCE_PRS_EVERY_MIN min)"
  act touch -d "@$tick_at" "$ipr_last"
  act "$here/instance-prs" 2>>"$tick_log" 9>&- || log "instance-prs failed rc=$?"
else step "3' instance-prs: next pass within $INSTANCE_PRS_EVERY_MIN min"; fi

#     Next to it, the release merges (proposal 2026-10-08-d15), no tokens: each
#     approve waiting in the governor's box (bridge/inbox/to-governor/,
#     `verdict: approve` + `pr:`) goes to bin/release-merge first, the common
#     case (base release/*, a green ci-fast on the PR's head) needing no
#     agent. Merged: one reply in its thread (from the governor, `model:
#     bin/release-merge`, its `channel:` kept), the message to processed/ (the
#     console reads the verdict as handled). Refused or error: the message
#     stays for the governor's turn (4b), the reasons in
#     runtime/logs/release-merge.log. Never tried: an approve with a note (his
#     instruction: the governor reads it), one a governor turn took already
#     (runtime/to-governor.spawned). One try per message
#     (runtime/release-merge.tried, pruned to the box). After the kill-switch (a
#     merge acts on GitHub), before the quota (it costs none), on --followup too
#     (a followup starts turns at 4b).
release_merges() {
  local box="$INBOX/to-governor" tried="$RUNTIME/release-merge.tried" taken="$RUNTIME/to-governor.spawned"
  local f name pr code out line base sha ch
  local -a todo=() keep=()
  for f in "$box"/*.md; do
    [ -e "$f" ] || continue
    [ "$(fm "$f" verdict)" = approve ] && [[ $(fm "$f" pr) =~ ^[0-9]+$ ]] || continue
    name=${f##*/}
    if grep -qxF -- "$name" "$tried" 2>/dev/null; then keep+=("$name"); continue; fi
    grep -q '^Note : ' <<<"$(body "$f")" && continue
    grep -qxF -- "$f" "$taken" 2>/dev/null && continue
    todo+=("$f")
  done
  step "3' release-merge: ${#todo[@]} approve(s) for bin/release-merge, ${#keep[@]} refused already (the governor's)"
  for f in "${todo[@]}"; do
    pr=$(fm "$f" pr) name=${f##*/}
    code=0; out=$(act "$here/release-merge" "$pr" 2>&1 9>&-) || code=$?
    [ -z "$dry" ] || { keep+=("$name"); continue; }
    line=$(grep -m1 "^merged #$pr " <<<"$out" || true)
    if [ "$code" = 0 ] && [ -n "$line" ]; then
      base=$(awk '{print $4}' <<<"$line"); sha=${line##*(}; sha=${sha%)}
      ch=$(fm "$f" channel)
      { printf -- '---\nfrom: governor\nthread: %s\nreply_to: %s\nmodel: bin/release-merge\n' "$(fm "$f" thread)" "$(fm "$f" message_id)"
        [ -z "$ch" ] || printf 'channel: %s\n' "$ch"
        printf -- '---\n#%s intégrée dans %s (%s).\n' "$pr" "$base" "$sha"
      } > "$(act -o "$OUTBOX/$(date -u +%Y%m%dT%H%M%S)-release-merge-$pr.md")"
      act mv "$f" "$INBOX/processed/"
      log "release-merge: #$pr merged into $base ($sha), $name processed"
    else
      keep+=("$name")
      log "release-merge: #$pr left to the governor (exit $code): $(tail -n 1 <<<"$out")"
    fi
  done
  if [ ${#keep[@]} -gt 0 ]; then printf '%s\n' "${keep[@]}" > "$(act -o "$tried")"
  elif [ -e "$tried" ]; then act rm -f "$tried"; fi
}
( release_merges ) || log "release-merge step failed rc=$?"

#     Next to them, the publication (bin/publish, improve-2026-10-08-d22), no
#     tokens: a release merged into main and archived by the console's GitHub
#     read (`merged` gate, no `packages`) gets its images, its tag and its
#     GitHub release as a draft by script, never a deploy. `bin/publish scan`
#     in the background at each pass (a build takes ~20 min: its own lock, one
#     at a time; each merge commit tried once), after this pass's report: a
#     refusal or a failure it recorded in runtime/publish/<x.y.z>.json and not
#     told yet (<x.y.z>.told holds the `at` told) is one mail to the governor,
#     `[@publish] publication <x.y.z> : <reasons, end of the log>`, whose
#     unblocking session fixes the host and runs it again (governor.md
#     § Livraison). After the kill-switch (it acts on GitHub and the registry),
#     on --followup too. Module `publish` (guildery.conf MODULES_OFF).
publish_releases() {
  local st v status at
  if ! module_on publish; then step "3' publish: module off"; log "no publish: module off (MODULES_OFF)"; return 0; fi
  step "3' publish: module on"
  for st in "$RUNTIME/publish"/*.json; do
    [ -f "$st" ] || continue
    IFS=$'\t' read -r v status at < <(jq -r '[.version // "", .status // "", .at // ""] | @tsv' "$st" 2>/dev/null) || continue
    case $status in refused|failed) ;; *) continue ;; esac
    [ "$(cat "$RUNTIME/publish/$v.told" 2>/dev/null)" != "$at" ] || continue
    { printf -- '---\nfrom: publish\nrelease: %s\nat: %s\n---\n' "$v" "$(date -Iseconds)"
      jq -r '"[@publish] publication \(.version) : \(.status) sur \((.sha // "")[:8]) : \((.reasons // []) | join(" ; "))"
        + (if (.tail // []) | length > 0
           then "\n\nFin du log (runtime/logs/publish.log) :\n```\n" + ((.tail // []) | join("\n")) + "\n```" else "" end)' "$st"
    } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-publish-$v.md")" &&
      printf '%s\n' "$at" > "$(act -o "$RUNTIME/publish/$v.told")" && log "publish: $v $status, told to the governor"
  done
  act -b nohup "$here/publish" scan >/dev/null 2>>"$publish_log" 9>&-
}
( publish_releases ) || log "publish step failed rc=$?"

# 4. Weekly pacing on the real quota (bin/usage).
# bin/usage; in a dry run on its cache alone: no credentials file, so no fetch (no curl).
quota() {
  if [ -z "$dry" ]; then "$here/usage" "$@"; else CLAUDE_CREDENTIALS=/nonexistent/tick-dry-run "$here/usage" "$@"; fi
}
pace=$(quota 2>&1 || true)
# One line: a failed fetch's curl error (stderr) stays beside the summary on the
# snapshot's first line, out of the drive hash, as on a good reading (2026-10-29-d1).
pace=${pace//$'\n'/ · }
rc=0; quota check || rc=$?
step "4 quota: usage check rc=$rc ($pace)"
quota_unknown=""
case $rc in
  3) echo "quota hard-stop: $pace" > "$(act -o "$HARDSTOP_FILE")"
     act "$here/notify" "⛔ Guildery stopped — weekly quota ≥ $WEEKLY_HARD_PCT%: nothing starts until you resume (console « Reprendre », or RESUME). $pace"
     log "hard-stop $pace"; drive_state hard-stop "weekly quota ≥ $WEEKLY_HARD_PCT%"; exit 0 ;;
  2) log "hold: 5h window over its hold threshold ($pace)"
     drive_state hold "5-hour window over its hold threshold: no new session until it rolls"; exit 0 ;;
  # Quota unknown (no reading, or one over an hour old): no limit would hold,
  # so nothing autonomous starts. At most one notice an hour (its stamp under
  # runtime/drive/). Only what QUOTA_UNKNOWN_ALLOW admits may run: then step 4b
  # (bin/guildery spawn sorts role by role), and the tick stops there.
  4) log "quota unknown: no autonomous start ($pace)"
     drive_state quota-unknown "quota unknown (bin/usage check rc=4): nothing starts until a reading comes back$([ -n "$QUOTA_UNKNOWN_ALLOW" ] && echo "; allowed: $QUOTA_UNKNOWN_ALLOW")"
     qu_stamp="$drive_dir/quota-unknown.notified"
     if [ ! -e "$qu_stamp" ] || [ $(( tick_at - $(stat -c %Y "$qu_stamp") )) -ge 3600 ]; then
       act touch -d "@$tick_at" "$qu_stamp"
       act "$here/notify" "⏸ Guildery à l'arrêt — quota inconnu (bin/usage check rc=4) : rien ne démarre tant qu'un relevé ne revient pas. $pace" ||
         log "quota unknown: notify failed"
     fi
     [ -n "$QUOTA_UNKNOWN_ALLOW" ] || { step "4 quota-unknown: QUOTA_UNKNOWN_ALLOW empty: stop"; exit 0; }
     step "4 quota-unknown: QUOTA_UNKNOWN_ALLOW=$QUOTA_UNKNOWN_ALLOW: conversation turns only"
     quota_unknown=1 ;;
esac

# 4, spawn queue (improve-2026-10-08-p1-1, proposal 2026-10-27-p1-1; guildery.conf
#     SPAWN_GAP_S): a chantier bin/guildery spawn held (another started less
#     than SPAWN_GAP_S ago, or machine_saturation) waits in runtime/spawn-queue/;
#     bin/spawn-drain starts the oldest, one per call, under the same gates
#     (NO_BUILD, PAUSE, hard stop, usage rc, spawn_gate <role>) and drops one
#     whose context is gone. Called here, at the start of the pass, and from
#     the « skip » branch (top) while a pass runs: the queue moves every minute,
#     not once per pass. Its dry run is this step's line (id 4).
if [ -n "$dry" ]; then "$here/spawn-drain" --dry-run | sed 's/^[^ ]/4 &/' >&"$dry_fd" || log "spawn-drain failed rc=$?"
else step "4 spawn-queue"; "$here/spawn-drain" 9>&- || log "spawn-drain failed rc=$?"; fi

# 4b. Conversation turns (bin/converse): per department, one turn at a time, on
#     the conversation with the oldest waiting message; the governor, up to
#     GOVERNOR_TURNS_MAX turns at once on distinct threads, oldest waiting
#     message first, none while its ops wake runs (proposal 2026-10-07-d5). The
#     turn's end re-runs this (--followup) for the next. Steering committees:
#     one at a time (bin/committee). The Director waits on these, so they run
#     even ahead of pace.
# converse_turn <thread>: one turn of the loop's agent ($id, box $d) on it; the
# thread's waiting messages join the agent's seen list ($seen, read from $seen_r).
converse_turn() {
  local th=$1 sid
  if sid=$(act "$here/converse" "$id" "$th" 2>>"$tick_log"); then log "converse $id $th → ${sid##*$'\n'}"; else log "converse $id $th failed rc=$?"; fi
  { cat "$seen_r"; grep -lx "thread: $th" "$d"*.md || true; } | sort -u | while read -r f; do [ -e "$f" ] && echo "$f"; done > "$(act -o "$seen.tmp")" || true
  act mv "$seen.tmp" "$seen"
}
dispatch() {
running_roles=$("$G" ps | awk 'NR>1 {print $2}')
for d in "$INBOX"/to-*/; do
  [ -d "$d" ] || continue
  id=${d%/}; id=${id##*/to-}
  ls "$d"*.md >/dev/null 2>&1 || continue
  # A turn that ended without filing its messages is not relaunched on the same
  # ones every tick (no hot loop): only new messages wake it again.
  seen="$RUNTIME/to-$id.spawned"; act touch "$seen"
  seen_r=$seen; [ -e "$seen" ] || seen_r=/dev/null   # a dry run touched nothing
  if [ "$id" = committee ]; then
    grep -qx committee <<<"$running_roles" && continue
    first=$(ls -tr "$d"*.md | grep -vxFf "$seen_r" | head -n 1 || true)
    [ -n "$first" ] || continue
    if sid=$(act "$here/committee" "$first" 2>>"$tick_log"); then log "committee $(basename "$first") → $sid"; else log "committee $(basename "$first") failed rc=$?"; fi
    printf '%s\n' "$first" >> "$(act -o "$seen")"
    continue
  fi
  if [ "$id" = governor ]; then
    # Its running sessions, one `=<thread>` line each (`=` alone: the ops wake).
    busy=$(jq -r 'select(.status == "running" and .role == "governor") | "=" + (.thread // "")' "$SESSIONS"/*.json 2>/dev/null || true)
    grep -qx '=' <<<"$busy" && continue
    n=$(grep -c '^=' <<<"$busy" || true)
    mapfile -t waiting < <(ls -tr "$d"*.md | grep -vxFf "$seen_r" || true)
    for f in "${waiting[@]}"; do
      [ "$n" -lt "$GOVERNOR_TURNS_MAX" ] || break
      th=$(fm "$f" thread)
      grep -qxF -- "=$th" <<<"$busy" && continue
      busy+=$'\n'"=$th"; n=$(( n + 1 ))
      converse_turn "$th"
    done
    continue
  fi
  grep -qx "dept-$id" <<<"$running_roles" && continue
  first=$(ls -tr "$d"*.md | grep -vxFf "$seen_r" | head -n 1 || true)
  [ -n "$first" ] || continue
  converse_turn "$(fm "$first" thread)"
done
}
step "4b dispatch: per department, one turn on its oldest waiting message; governor, up to $GOVERNOR_TURNS_MAX on distinct threads"
dispatch
# Quota unknown with QUOTA_UNKNOWN_ALLOW set: the conversation turns only.
[ -z "$quota_unknown" ] || { step "4c quota-unknown: stop after the turns"; exit 0; }

if [ -n "$followup" ]; then
  if [ -z "$(comm -13 <(sort "$snapshot" 2>/dev/null) <(pending))" ]; then step "4c followup: no new agent mail: stop"; exit 0; fi
  step "4c followup: new agent mail: full tick"
  log "followup: new agent mail while the governor ran"
fi

# 5. Bash-only stalled-work scan: a "needs fixes" review or a pushed fix with
#    no follow-up session in that PR's worktree becomes one mailbox message
#    (dedup'd per trigger, see bin/sweep), so the gate below wakes on stalled
#    product state, not only on messages arriving.
step "5 sweep: always"
act "$here/sweep" 2>>"$tick_log" || log "sweep failed rc=$?"

# 5 (disk). Early warning before the disk floor (improve-2026-10-18-p1-1):
#    under DISK_WARN_GIB free GiB on / (the df of the auto check, 5c'), one
#    `from: disk` mail to the governor per 24 h (runtime/disk.warned): the free
#    GiB, the floor MIN_FREE_GIB and the du -sx of the usual fillers of / outside
#    the system, so that its purge ask reaches the Director before bin/verify
#    refuses. Nothing is purged here: the purge is the Director's call.
free_gib() { df -B1 --output=avail / | awk 'NR==2 {print int($1 / 1073741824)}'; }   # whole GiB, rounded down
# The fillers that sit on /, biggest first. ~/.cache spelled out: guildery.conf
# points XDG_CACHE_HOME and the yarn/Playwright caches at GUILDERY_CACHE, while
# the Director's own installs still fill ~/.cache (ask 60046c8ef5).
disk_fillers() {
  local d root; root=$(stat -c %d /)
  for d in ~/.cache/yarn ~/.cache/ms-playwright /tmp ~/.local/share; do
    { [ -d "$d" ] && [ "$(stat -c %d "$d")" = "$root" ] && du -sxh "$d" 2>/dev/null; } || true
  done | sort -rh | sed 's/^/    /'
}
disk_free=$(free_gib) || disk_free=""
disk_warned="$RUNTIME/disk.warned"
if ! [[ $disk_free =~ ^[0-9]+$ ]]; then step "5 disk: free GiB on / unknown (df)"
elif [ "$disk_free" -ge "$DISK_WARN_GIB" ]; then step "5 disk: $disk_free GiB free on /, warning under $DISK_WARN_GIB"
elif [ -e "$disk_warned" ] && [ $(( tick_at - $(stat -c %Y "$disk_warned") )) -lt 86400 ]; then
  step "5 disk: $disk_free GiB free on /, under $DISK_WARN_GIB, governor warned less than 24 h ago"
else
  step "5 disk: $disk_free GiB free on /, under $DISK_WARN_GIB: mail the governor"
  { printf 'from: disk\n\n/ has %s GiB free, under DISK_WARN_GIB (%s). At MIN_FREE_GIB (%s) bin/verify starts no run (ci-fast, make ci) and the tick sends no auto mail (norms/L5-quality.md § « Norms from the 1.3.11 review », 2).\n\n' \
      "$disk_free" "$DISK_WARN_GIB" "$MIN_FREE_GIB"
    printf 'Put the purge to the Director as an ask now, before the floor stops the verifications (as ask 60046c8ef5 did on 2026-10-17, once it had). What to purge is his call: nothing is purged by the tick. Next mail in 24 h if / stays under %s GiB.\n\n' "$DISK_WARN_GIB"
    printf 'The usual fillers of / outside the system (du -sx):\n'
    fillers=""; [ -n "$dry" ] || fillers=$(disk_fillers)   # a dry run writes the mail to /dev/null: no du
    printf '%s\n' "${fillers:-    (none of them on /)}"; } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-disk.md")"
  act touch -d "@$tick_at" "$disk_warned"
  log "disk: $disk_free GiB free on /, under $DISK_WARN_GIB: governor mailed"
fi

# 5a. Decision cards (bin/brief, Director 2026-10-01): a reader session reads
#     each new open ask as the Director would and writes its card; the console
#     shows the card, a card it can't make decidable goes back to the governor.
step "5a brief: always"
act "$here/brief" scan >>"$tick_log" 2>&1 || log "brief scan failed rc=$?"

# 5a'. The steps of a release run as sessions (Director 2026-10-02), each asked
#     for from the console and each a chantier (it waits for a free slot): its
#     grill at the beginning (bin/grill: the plan put to the Director as
#     questions; bin/build refuses a release until it passes), its review once
#     every PR is integrated (bin/release-review), its mise au carré before
#     shipping (bin/straighten: rebase on main, tags, the PR to main), its
#     post-mortem once merged into main (bin/postmortem; the console archives
#     the release at the merge and asks for it).
#     Before the drive, so a freed slot goes to what he asked for first.
#     Beside them, from Revue to Livraison (a PR release/<x.y.z> → main open),
#     bin/release-watch wakes the release's Release Manager on a new failure
#     of its final make ci or of its live stack, else at most hourly if its
#     state changed (operating/prompts/release-manager.md).
#     Before them, the release sync (improve 2026-10-04-d38): main's fixes
#     reach the open releases without waiting for their mise au carré. An open
#     release (origin's release/<v>, not merged into main by a merged PR or by
#     ancestry with its milestone closed, not archived) that origin/main isn't an ancestor of gets
#     bridge/straighten/<v>.request with first line `sync`, once per head of
#     main (runtime/sync/<v>.main, its sha): `straighten scan` runs it by
#     script (bin/lib/release_sync.py: the branch rebased on main, then its
#     open PRs) and starts a sync-<v> session only on a conflict or a refused
#     push (improve-2026-10-08-d17).
#     Not while straighten-<v> or sync-<v> runs or a request waits: next tick.
#     An auto lot (improve-2026-10-06-d32) follows main the same way once its
#     PR auto/<lot> → main (label auto) is open: key auto-<lot> (branch
#     auto/<lot>, runtime/sync/auto-<lot>.main, bridge/straighten/
#     auto-<lot>.request), same guards; its make ci is 1c's auto-scan.
#     Which steps and in what order: operating/pipeline.json `release_steps`
#     (proposal 2026-10-05-d26), read once per tick, each id `bin/<id> scan`
#     or `sync` (sync_releases); an id not among them or a script missing is a
#     log line, the others still run; an empty list skips 5a'. A file absent or
#     not of that form: the list written here, today's.
#     A release en pause (operating/RELEASE_OFF/<v>: its card, the v2's
#     line-set) gets no step: no sync asked here, its sessions refused by
#     bin/guildery spawn (exit 3, the request stays), release-watch skips it;
#     the step line names it.
sync_dir="$RUNTIME/sync"
sync_releases() {
  local main ref v req roles merged open_ms br lots
  [ -z "$dry" ] || { step "5a' sync: non évalué : dépend de gh (git fetch, gh)"; return 0; }
  act mkdir -p "$sync_dir" "$GUILDERY_HOME/bridge/straighten"
  act git -C "$INKLYNE_DIR" fetch -q --prune origin main '+refs/heads/release/*:refs/remotes/origin/release/*' \
    '+refs/heads/auto/*:refs/remotes/origin/auto/*' || return 1
  main=$(git -C "$INKLYNE_DIR" rev-parse -q --verify refs/remotes/origin/main) || return 1
  roles=$("$G" ps | awk 'NR>1 {print $2}')
  open_ms=$(act gh api "repos/$INKLYNE_REPO/milestones?state=open&per_page=100" --jq '.[].title' 2>/dev/null) || open_ms=""
  while read -r ref; do
    v=${ref#refs/remotes/origin/release/}; req="$GUILDERY_HOME/bridge/straighten/$v.request"
    [[ $v =~ ^[A-Za-z0-9._-]{1,40}$ ]] || continue
    [ -e "$GUILDERY_HOME/operating/RELEASE_OFF/$v" ] && continue   # en pause: no step
    [ "$(cat "$sync_dir/$v.main" 2>/dev/null)" = "$main" ] && continue
    git -C "$INKLYNE_DIR" merge-base --is-ancestor "$main" "$ref" && continue   # up to date
    # Ancestry means merged only once its milestone is closed: a release just
    # cut, nothing merged into it yet, sits behind main too and must follow it.
    if git -C "$INKLYNE_DIR" merge-base --is-ancestor "$ref" "$main"; then
      [ -n "$open_ms" ] || continue
      grep -qxF "$v" <<<"$open_ms" || continue
    fi
    [ -e "$GUILDERY_HOME/bridge/archives/$v.release.json" ] && continue
    grep -qxF -e "straighten-$v" -e "sync-$v" <<<"$roles" && continue
    [ -e "$req" ] && continue
    # Squash merges leave no ancestry (bin/stack open_releases): a merged PR to
    # main settles this head of main; gh unavailable, next tick.
    merged=$(act gh pr list -R "$INKLYNE_REPO" --base main --head "release/$v" --state merged \
               --json number --jq '.[0].number // empty' 2>/dev/null) || continue
    if [ -n "$merged" ]; then echo "$main" > "$(act -o "$sync_dir/$v.main")"; continue; fi
    printf 'sync\n' > "$(act -o "$req")" && echo "$main" > "$(act -o "$sync_dir/$v.main")" && log "sync: release/$v behind main ${main:0:8}, requested"
  done < <(git -C "$INKLYNE_DIR" for-each-ref --format='%(refname)' refs/remotes/origin/release/)
  lots=$(act gh pr list -R "$INKLYNE_REPO" --base main --state open --label auto --limit 50 \
           --json headRefName --jq '.[].headRefName' 2>/dev/null) || return 1
  while read -r br; do
    [[ $br =~ ^auto/([0-9]{4}-[0-9]{2}-[0-9]{2}(-[0-9]+)?)$ ]] || continue
    v=auto-${BASH_REMATCH[1]}; ref=refs/remotes/origin/$br; req="$GUILDERY_HOME/bridge/straighten/$v.request"
    git -C "$INKLYNE_DIR" rev-parse -q --verify "$ref" >/dev/null || continue
    [ -e "$GUILDERY_HOME/operating/RELEASE_OFF/$v" ] && continue   # en pause: no step
    [ "$(cat "$sync_dir/$v.main" 2>/dev/null)" = "$main" ] && continue
    git -C "$INKLYNE_DIR" merge-base --is-ancestor "$main" "$ref" && continue   # up to date
    grep -qxF -e "straighten-$v" -e "sync-$v" <<<"$roles" && continue
    [ -e "$req" ] && continue
    printf 'sync\n' > "$(act -o "$req")" && echo "$main" > "$(act -o "$sync_dir/$v.main")" && log "sync: $br behind main ${main:0:8}, requested"
  done <<<"$lots"
  return 0
}
release_steps_default=(grill release-review sync straighten release-watch postmortem)
read_release_steps() { # → release_steps: the file's list, or the default
  local -a got=()
  # A "v1" line first, then the ids: an empty list stays told apart from a
  # file jq couldn't read (absent, not JSON, several documents, another form).
  mapfile -t got < <(jq -rs 'if length == 1 and (.[0] | type) == "object"
      and (.[0].release_steps | type) == "array" and all(.[0].release_steps[]; type == "string")
    then "v1", .[0].release_steps[] else empty end' "$GUILDERY_HOME/operating/pipeline.json" 2>/dev/null || true)
  if [ "${got[0]:-}" = v1 ]; then release_steps=("${got[@]:1}"); else release_steps=("${release_steps_default[@]}"); fi
}
if [ -n "$no_build" ]; then step "5a' release steps: skipped (operating/NO_BUILD)"; log "build off: release-step scans skipped (operating/NO_BUILD)"
elif [ -n "$DELIVERY_BASE" ]; then step "5a' release steps: skipped (delivery mode: DELIVERY_BASE=$DELIVERY_BASE, no release train)"
else
  read_release_steps
  release_off=$(find "$GUILDERY_HOME/operating/RELEASE_OFF" -maxdepth 1 -type f -printf '%f ' 2>/dev/null | sed 's/ $//') || release_off=""
  step "5a' release steps: ${release_steps[*]:-none}${release_off:+ (en pause, no step: $release_off)}"
  [ ${#release_steps[@]} -gt 0 ] || log "no release steps (operating/pipeline.json)"
  for id in "${release_steps[@]}"; do
    case $id in
      sync) ( sync_releases ) || log "sync step failed rc=$?" ;;
      grill|release-review|straighten|release-watch|postmortem)
        if [ ! -x "$here/$id" ]; then log "release step $id: no script bin/$id, skipped (operating/pipeline.json)"
        elif [ "$id" = release-watch ] && ! module_on release-watch; then log "no release-watch: module off (MODULES_OFF)"
        else act "$here/$id" scan >>"$tick_log" 2>&1 || log "$id scan failed rc=$?"; fi ;;
      *) log "unknown release step '$id', skipped (operating/pipeline.json)" ;;
    esac
  done
fi

# 5b. Live stacks (bin/stack): redeploy the ones whose release branch moved, in
#     the background; drop the ones merged to main. Bash only. Module `stacks`
#     (guildery.conf MODULES_OFF).
if module_on stacks; then
  step "5b stacks: module on"
  act "$here/stack" refresh 2>>"$tick_log" || log "stack refresh failed rc=$?"
else step "5b stacks: module off"; log "no stacks: module off (MODULES_OFF)"; fi

# 5c. Drive (Director 2026-09-27): the governor's job is to move releases, not
#     only to answer. Two self-generated wakes, as governor mail:
#     - digest: once per meeting slot (DIGEST_HOURS, Paris), a status update;
#     - drive: every DRIVE_EVERY_MIN while the week is on pace, fewer than
#       DRIVE_MAX_WORKERS chantiers (worker sessions, bin/guildery) run and the
#       machine keeps up (machine_saturation): put budget to work.
workers=$(workers_now)
snapshot_body() {
  printf 'Snapshot (bash, %s UTC): %s chantiers running (cap %s). Quota: %s.\n' \
    "$(date -u '+%F %H:%M')" "$workers" "$DRIVE_MAX_WORKERS" "$pace"
  "$G" ps --workers | awk 'NR>1 {print "    " $0}'
  printf '\nOpen PRs on release and auto branches:\n'
  # Conflicts and "never reviewed" are drive level 1 (Unblock): name them here,
  # the governor doesn't look them up by itself (#1996, #1999 on 2026-10-01).
  act gh pr list -R "$INKLYNE_REPO" --state open --limit 100 --json number,title,baseRefName,isDraft,mergeable,comments \
    --jq '.[] | select(.baseRefName | startswith("release/") or startswith("auto/"))
      | ([if .isDraft then "draft" else empty end, if .mergeable == "CONFLICTING" then "CONFLICTS: rebase owed" else empty end,
          if (.isDraft | not) and ([.comments[].body | select(test("^\\s*#*\\s*Guildery review"; "i"))] | length) == 0
          then "NEVER REVIEWED" else empty end] | join(", ")) as $f
      | "- #\(.number) → \(.baseRefName)\(if $f != "" then " (\($f))" else "" end): \(.title)"' \
    2>/dev/null || echo "- (gh unavailable)"
  printf '\nOpen asks for the Director: %s (bridge/asks.md)\n' "$(grep -c '^- \[ \]' "$GUILDERY_HOME/bridge/asks.md" || true)"
  printf '\nLive stacks:\n'; act "$here/stack" ls 2>/dev/null | sed 's/^/    /'
}
# 5c'. Auto work (guildery.conf § Auto work, norms/L5-quality.md § « Branches
#     auto/<date> »): every drive that is due (week on pace and 5h window under
#     its hold, usage rc 0; workers under DRIVE_MAX_WORKERS; DRIVE_EVERY_MIN
#     elapsed; chantiers on, no NO_BUILD; the machine keeping up), whether its drive mail goes or it is
#     skipped because nothing changed, also becomes an `auto` mail while the
#     week is set to end with at least AUTO_MIN_LOST_PCT unused at this pace
#     (bin/usage lost_at_reset) or runs at least AUTO_MIN_BEHIND_PCT points
#     behind the straight line (elapsed_h / pace_h × 100 − week_used, proposal
#     2026-10-07-d16), fewer than AUTO_MAX auto chantiers run or wait in
#     runtime/spawn-queue/ (a start held there with `--release auto/…` is one,
#     proposal 2026-10-23-d3), no auto mail waits, and the state differs from
#     the last auto mail's or that mail is drive_cap_h old (4 h, 1 h under
#     BUDGET_EAGER, as the drive's own guard): the lot's branch, the objective
#     picked (its runs, last run, last 5), the id:status of the lot's sessions,
#     reviews included, and the mtimes of operating/workers.json and
#     operating/routines.json, hashed into runtime/drive/auto.key {key, at},
#     written only when the mail goes; a read that fails holds nothing back
#     (2026-10-22/23: 42 auto mails in 11 h on one unchanged lot, 27 of them
#     while its start waited in the queue). The mail asks for work on one
#     objective (AUTO_PATHS plus its own file
#     scope) on auto/<reset day>, merged there by bin/auto-merge, into main by
#     the Director at the reset. Counts as a drive
#     wake (drive.last), so at most one per DRIVE_EVERY_MIN. AUTO_MODE
#     (Réglages › Chantiers): off sends none, even under « Tout consommer »;
#     idle sends none while the free chantier slots (DRIVE_MAX_WORKERS, the
#     global pool's chantier cap, minus the chantiers running, auto ones
#     included) are at most AUTO_IDLE_KEEP, kept for the release; no gh, so a
#     dry run evaluates it. The mail names one objective of
#     operating/routines.json (Réglages › Routines, auto_pick) and its file
#     scope (bin/lib/auto_scope.py: AUTO_PATHS plus its `paths`, Director
#     2026-10-05, ask 1908e8d7a7 B); none active sends none.
#     The mail names a lot (auto_lots, proposal 2026-10-08-d7): among the open
#     lots of the week that have an active objective, the one with the fewest
#     auto chantiers running, ties to the oldest. A directed lot (opened by the
#     Director, Releases › En cours, « Lot auto »: runtime/auto-lots/
#     auto-<lot>.json) works only its own objectives; the default lot, the
#     first of the week with neither marker, the active ones no open directed
#     lot holds. The objective is picked among the lot's. A lot with
#     AUTO_LOT_MAX_PRS PRs merged on it is closed here, before the mail
#     (runtime/auto-lots/auto-<lot>.closed, by seuil; the Director closes one
#     from its Livraison tab, by director), and the governor gets a `from:
#     auto` mail to open its PR into main once no PR is open on it; the next
#     default lot is auto/<reset day>-2, -3… (proposal 2026-10-06-d14), a
#     closed directed lot's objectives go back to the default lot. A failed
#     count sends none.
auto_running() { # "<n> <k>": n auto chantiers, k of them a start waiting in the queue
  { find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + 2>/dev/null || true; } |
    jq -rs --slurpfile q <(find "$SPAWN_QUEUE_DIR" -maxdepth 1 -name '*.json' -exec cat {} + 2>/dev/null || true) '
      ([.[] | select(.status == "running" and ((.release // "") | startswith("auto/")))] | length) as $s
      | ([$q[] | objects | (.args // []) as $a
          | select(any(range(1; $a | length); $a[. - 1] == "--release" and ((($a[.] | strings) // "") | startswith("auto/"))))]
         | length) as $k
      | "\($s + $k) \($k)"' 2>/dev/null || echo "0 0"
}
# The state an auto mail answers (proposal 2026-10-23-d3): the lot's branch,
# the objective picked (auto_pick's line: runs over 7 days, last run, last 5),
# the id:status of the sessions whose release is the lot, reviews included
# (sorted by id: the +02:00/+01:00 started_at of 10-25 would order them wrong),
# the mtimes of operating/workers.json and operating/routines.json, as one
# sha256. Nothing when a read fails: nothing is held back.
auto_key() { # branch pick
  local sessions
  sessions=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + 2>/dev/null |
    jq -rs --arg b "$1" '[.[] | objects | select(.release == $b) | "\(.id):\(.status)"] | sort | join(" ")' 2>/dev/null) || return 0
  { printf '%s\n' "$1"; jq -cS . <<<"$2"; printf '%s\n' "$sessions"
    stat -c %Y "$WORKERS_FILE" "$INSTANCE_DIR/operating/routines.json" 2>/dev/null || true
  } | sha256sum | cut -d' ' -f1
}
lots_dir="$RUNTIME/auto-lots"
# The open lots of the week (day: the reset day) as one JSON array, in the
# order the next auto chantier takes them: the fewest auto chantiers running
# on the lot first (sessions whose release is its branch), then the oldest
# (date, then n; auto/<day> is 1). The first lot keeps the priority, and with
# AUTO_MAX 2 or more each lot gets its chantier (proposal 2026-10-08-d7). Each
# {lot, branch, direction, routines: its active objectives' ids, running}:
# - a directed lot: $lots_dir/auto-<lot>.json {direction, routines, by, at}
#   with no .closed marker (bin/console POST /api/lots/open); its objectives,
#   those of its .json still active;
# - the default lot: the first auto/<day>[-<n>] with neither a .closed nor a
#   .json marker; the active objectives no open directed lot holds.
# A lot without an active objective has `routines: []` (auto_wake skips it).
# rc 1 when the catalogue is unreadable. No gh: a dry run evaluates it.
auto_lots() {
  local day=$1 n=1 id f running directed="" catalogue="$INSTANCE_DIR/operating/routines.json"
  [ -e "$catalogue" ] || catalogue=<(echo '{"routines": []}')
  for f in "$lots_dir/auto-$day.json" "$lots_dir/auto-$day"-*.json; do
    [ -e "$f" ] || continue
    id=${f##*/auto-}; id=${id%.json}
    [[ $id =~ ^$day(-[0-9]+)?$ ]] && [ ! -e "$lots_dir/auto-$id.closed" ] || continue
    directed+=$(jq -c --arg lot "$id" '{lot: $lot, direction: (.direction | if type == "string" then . else "" end),
                                        routines: [.routines[]? | strings]}' "$f" 2>/dev/null ||
                jq -cn --arg lot "$id" '{lot: $lot, direction: "", routines: []}')$'\n'
  done
  id=$day
  while [ -e "$lots_dir/auto-$id.closed" ] || [ -e "$lots_dir/auto-$id.json" ]; do n=$((n + 1)); id="$day-$n"; done
  running=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + 2>/dev/null |
    jq -cs '[.[] | select(.status == "running") | .release | strings]' 2>/dev/null) || running="[]"
  jq -cn --slurpfile cat "$catalogue" --arg dflt "$id" --argjson running "${running:-[]}" \
    --argjson directed "$(jq -cs . <<<"$directed")" '
    [$cat[0].routines[] | select(.enabled == true) | .id] as $on
    | [$directed[].routines[]] as $held
    | [($directed[] | .routines |= map(select(IN($on[])))),
       {lot: $dflt, direction: "", routines: [$on[] | select(IN($held[]) | not)]}]
    | map(.branch = "auto/" + .lot | .branch as $b | .running = ([$running[] | select(. == $b)] | length))
    | sort_by(.running, .lot[:10], (.lot[11:] | if . == "" then 1 else tonumber end))'
}
# Close a lot that reached AUTO_LOT_MAX_PRS merged PRs: its marker (by seuil),
# and the governor's mail to open its PR into main.
lot_close() { # branch merged
  act mkdir -p "$lots_dir"
  jq -n --arg at "$(date -u +%Y-%m-%dT%H:%M:%SZ)" '{by: "seuil", at: $at}' > "$(act -o "$lots_dir/auto-${1#auto/}.closed")"
  printf 'from: auto\n\nlot %s clos (%s PR) : ouvre sa PR vers main dès qu'"'"'il n'"'"'a plus de PR ouverte (governor.md § Drive, level 6 « Auto » ; norms/L5-quality.md § « Branches auto/<date> » 5).\n' \
    "$1" "$2" > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-lot-${1#auto/}.md")"
}
# The auto objective to work on: among the enabled ones of operating/routines.json
# under INSTANCE_DIR (guildery.conf § Instance; no file: no objective), those of
# the JSON array of ids given (a lot's, auto_lots; none: every one), the
# fewest runs over 7 days (memory/log/routines.jsonl) per weight of its
# priority (haute 3, normale 2, basse 1), ties to the least recently run (never
# run first). One JSON line {id, title, goal, priority, week, last, recent: its
# last 5 runs}; nothing when none is enabled; rc 1 when the catalogue is unreadable.
auto_pick() { # [ids]
  local since catalogue="$INSTANCE_DIR/operating/routines.json"; since=$(date -u -d '7 days ago' +%Y-%m-%dT%H:%M:%SZ)
  [ -e "$catalogue" ] || return 0
  { cat "$GUILDERY_HOME/memory/log/routines.jsonl" 2>/dev/null || true; } |
    jq -cnR --slurpfile cat "$catalogue" --arg since "$since" --argjson ids "${1:-null}" '
      [inputs | fromjson? | objects | select(.date and .routine)] as $runs
      | [$cat[0].routines[] | select(.enabled == true and ($ids == null or (.id | IN($ids[])))) | . as $o
         | [$runs[] | select(.routine == $o.id)] as $mine
         | {id, title, goal, priority, week: ([$mine[] | select(.date >= $since)] | length),
            last: ([$mine[].date] | max // ""), recent: $mine[-5:]}
         | .score = .week / ({"haute": 3, "normale": 2, "basse": 1}[.priority] // 2)]
      | sort_by(.score, .last) | first // empty'
}
auto_wake() { # sets auto_note; 0 = mail sent
  local u lost resets behind why n pick scope
  if [ "$AUTO_MODE" = off ]; then auto_note="no auto: coupé (Réglages › Chantiers)"; return 1; fi
  pick=$(auto_pick) || { auto_note="no auto: operating/routines.json illisible"; return 1; }
  if [ -z "$pick" ]; then auto_note="no auto: aucune routine active"; return 1; fi
  local free; free=$(free_gib)
  if [ "${free:-0}" -lt "$MIN_FREE_GIB" ]; then auto_note="no auto: ${free:-?} GiB free on /, under $MIN_FREE_GIB"; return 1; fi
  u=$(quota --json 2>/dev/null) || { auto_note="no auto: quota unknown"; return 1; }
  lost=$(jq -r '.lost_at_reset // empty' <<<"$u"); resets=$(jq -r '.resets_at // empty' <<<"$u")
  if [ -z "$lost" ] || [ -z "$resets" ]; then auto_note="no auto: pace unknown (under 1 h of readings)"; return 1; fi
  behind=$(jq -r '(.elapsed_h / .pace_h * 100 - .week_used) * 10 | round / 10' <<<"$u")
  if jq -en --argjson l "$lost" --argjson m "$AUTO_MIN_LOST_PCT" '$l >= $m' >/dev/null; then
    why="~$lost % perdus au reset"
  elif jq -en --argjson b "$behind" --argjson m "$AUTO_MIN_BEHIND_PCT" '$b >= $m' >/dev/null; then
    why="$behind points de retard sur la ligne droite"
  else
    auto_note="no auto: ~$lost % perdus, $behind points de retard (seuils $AUTO_MIN_LOST_PCT %, $AUTO_MIN_BEHIND_PCT points)"; return 1
  fi
  local k; read -r n k <<<"$(auto_running)"
  if [ "$n" -ge "$AUTO_MAX" ]; then auto_note="no auto: $n/$AUTO_MAX auto chantiers (dont $k en file)"; return 1; fi
  if ls "$MAILBOXES/governor/"*-auto.md >/dev/null 2>&1; then auto_note="no auto: an auto mail is already waiting"; return 1; fi
  if [ "$AUTO_MODE" = idle ]; then
    if ! [[ $workers =~ ^[0-9]+$ && $DRIVE_MAX_WORKERS =~ ^[0-9]+$ && $AUTO_IDLE_KEEP =~ ^[0-9]+$ ]]; then
      auto_note="no auto: slots inconnus"; return 1
    fi
    local slots=$(( DRIVE_MAX_WORKERS - workers ))
    if [ "$slots" -le "$AUTO_IDLE_KEEP" ]; then
      auto_note="no auto: $slots slot(s) libre(s), $AUTO_IDLE_KEEP gardé(s) pour la release"; return 1
    fi
  fi
  local day lots lot branch merged direction; day=$(TZ=Europe/Paris date -d "$resets" +%F)
  # The lot: the first of auto_lots with an active objective; one that reached
  # AUTO_LOT_MAX_PRS merged PRs is closed and the choice made again.
  while :; do
    lots=$(auto_lots "$day") || { auto_note="no auto: operating/routines.json illisible"; return 1; }
    lot=$(jq -c 'map(select(.routines != [])) | first // empty' <<<"$lots")
    if [ -z "$lot" ]; then auto_note="no auto: aucun lot n'a d'objectif actif"; return 1; fi
    branch=$(jq -r .branch <<<"$lot")
    [ -z "$dry" ] || break
    merged=$(act gh pr list -R "$INKLYNE_REPO" --base "$branch" --state merged --limit 200 --json number --jq length 2>/dev/null) &&
      [[ $merged =~ ^[0-9]+$ ]] || { auto_note="no auto: merged PRs of $branch unknown (gh)"; return 1; }
    [ "$merged" -ge "$AUTO_LOT_MAX_PRS" ] || break
    lot_close "$branch" "$merged"
    [ -e "$lots_dir/auto-${branch#auto/}.closed" ] || { auto_note="no auto: $branch not closed (runtime/auto-lots)"; return 1; }
  done
  pick=$(auto_pick "$(jq -c .routines <<<"$lot")") || { auto_note="no auto: operating/routines.json illisible"; return 1; }
  if [ -z "$pick" ]; then auto_note="no auto: aucune routine active"; return 1; fi
  # The same state as the last auto mail, younger than the drive's cap: held
  # (runtime/drive/auto.key, written below once the mail is out).
  local key last=""; key=$(auto_key "$branch" "$pick")
  [ -z "$key" ] || last=$(jq -r --arg k "$key" 'select(.key == $k) | .at | fromdateiso8601' "$drive_dir/auto.key" 2>/dev/null) || last=""
  if [[ $last =~ ^[0-9]+$ ]] && [ $(( tick_at - last )) -lt $(( drive_cap_h * 3600 )) ]; then
    auto_note="no auto: même état que le mail de $(TZ=Europe/Paris date -d "@$last" +%H:%M)"; return 1
  fi
  if [ -n "$dry" ]; then
    auto_note="auto: non évalué : dépend de gh (lot de la semaine, auto/$day… : PR fusionnées de $branch) ; sinon $branch, objectif $(jq -r .id <<<"$pick") ; lots : $(jq -r 'map("\(.branch)\(if .direction != "" then " dirigé" else "" end) \(.running) en cours\(if .routines == [] then " sans objectif" else "" end)") | join(", ")' <<<"$lots") ; déclenché par $why ; clé ${key:-illisible}"
    return 1
  fi
  direction=$(jq -r .direction <<<"$lot")
  act touch -d "@$tick_at" "$drive_dir/drive.last"
  { printf 'from: auto\n\nThe week is set to end with ~%s %% unused at the reset (%s UTC): start one auto chantier on `%s` (governor.md § Drive, level 6 « Auto »).\n\n' \
      "$lost" "${resets:0:16}" "$branch"
    if [ -n "$direction" ]; then
      printf 'A lot the Director opened with its own direction (Releases › En cours, « Lot auto »): « %s »; its objectives: %s. Serve that direction.\n\n' \
        "$direction" "$(jq -r '.routines | join(", ")' <<<"$lot")"
    fi
    jq -r '"Objective `\(.id)` (Réglages › Routines, priority \(.priority), \(.week) run(s) over 7 days): \(.title)\nGoal: \(.goal)"' <<<"$pick"
    scope=$(python3 "$here/lib/auto_scope.py" scope "$(jq -r .id <<<"$pick")" 2>/dev/null) || scope=""
    printf 'Files it may change: AUTO_PATHS (%s)%s; pass `--routine %s` to bin/build.\n\nIts last 5 runs (memory/log/routines.jsonl):\n' \
      "$AUTO_PATHS" "${scope:+ + its scope ($scope)}" "$(jq -r .id <<<"$pick")"
    jq -c '.recent[]' <<<"$pick" | sed 's/^/    /' | grep . || echo '    (none yet)'
    printf '\n%s\n' "$drive_body"; } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-auto.md")"
  [ -z "$key" ] || jq -n --arg k "$key" --arg at "$(date -u -d "@$tick_at" +%Y-%m-%dT%H:%M:%SZ)" '{key: $k, at: $at}' \
    > "$(act -o "$drive_dir/auto.key")"
  auto_note="auto mail sent: $(jq -r .id <<<"$pick") ($why, $branch)"
}

# 5c''. Dependency lots (norms/L5-quality.md § « Mises à jour de dépendances »):
#     on the same due drives, while a Dependabot frontend or backend PR is open
#     onto main, no open PR carries the `deps` label, no deps-* session runs and
#     no deps mail waits, one `from: deps` mail to the governor listing them,
#     once per lot: its PR numbers, kept in runtime/drive/deps.last (Dependabot
#     replacing a PR by a newer one makes a new lot). The actions, docker and
#     devcontainers groups touch infra: the Director's, never listed.
deps_wake() { # sets deps_note; 0 = mail sent
  local n prs lots lot month
  n=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + 2>/dev/null |
    jq -s '[.[] | select(.status == "running" and ((.role // "") | startswith("deps-")))] | length' 2>/dev/null || echo 0)
  if [ "$n" -gt 0 ]; then deps_note="no deps: a deps-* session is running"; return 1; fi
  if ls "$MAILBOXES/governor/"*-deps.md >/dev/null 2>&1; then deps_note="no deps: a deps mail is already waiting"; return 1; fi
  [ -z "$dry" ] || { deps_note="deps: non évalué : dépend de gh"; return 1; }
  prs=$(act gh pr list -R "$INKLYNE_REPO" --state open --limit 100 \
          --json number,title,headRefName,baseRefName,author,labels,createdAt 2>/dev/null) ||
    { deps_note="no deps: gh unavailable"; return 1; }
  if jq -e 'any(.[]; any(.labels[]; .name == "deps"))' <<<"$prs" >/dev/null; then
    deps_note="no deps: a deps PR is open"; return 1
  fi
  lots=$(jq -c '[.[] | select(.baseRefName == "main" and .author.login == "app/dependabot"
                   and (.headRefName | test("^dependabot/[^/]+/(frontend|backend)/")))] | sort_by(.number)' <<<"$prs")
  lot=$(jq -r 'map(.number | tostring) | join(" ")' <<<"$lots")
  if [ -z "$lot" ]; then deps_note="no deps: no Dependabot frontend/backend PR open"; return 1; fi
  if [ "$lot" = "$(cat "$drive_dir/deps.last" 2>/dev/null)" ]; then deps_note="no deps: lot $lot already mailed"; return 1; fi
  month=$(jq -r 'map(.createdAt) | max | .[0:7]' <<<"$lots")
  { printf 'from: deps\n\nDependabot lots open onto main, no `deps` PR open and no deps-* session running: start `bin/build --deps %s` (governor.md § Drive, « from: deps »).\n\n' "$month"
    jq -r '.[] | "- #\(.number) `\(.headRefName)` (opened \(.createdAt[0:10])): \(.title)"' <<<"$lots"
  } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-deps.md")" && echo "$lot" > "$(act -o "$drive_dir/deps.last")"
  deps_note="deps mail sent (lot $lot, deps/$month)"
}

paris_hour=$(TZ=Europe/Paris date +%-H); slot=""
for h in $DIGEST_HOURS; do [ "$paris_hour" -ge "$h" ] && slot="$(TZ=Europe/Paris date +%F)T$h"; done
if [ -n "$slot" ] && [ "$(cat "$drive_dir/digest.last" 2>/dev/null)" != "$slot" ]; then
  step "5c digest: slot ${slot#*T}h Paris due"
  echo "$slot" > "$(act -o "$drive_dir/digest.last")"
  { printf 'from: digest\n\nMeeting slot %s (Paris): send the Director his status digest (governor.md § Drive).\n\n' "${slot#*T}h"
    snapshot_body; } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-digest.md")"
else step "5c digest: none due"; fi
last_drive=$(stat -c %Y "$drive_dir/drive.last" 2>/dev/null || echo 0)
# A drive on an unchanged pipeline only wakes the governor to write "nothing
# changed" (2026-09-30/10-01: ~10 such wakes a day). The hash leaves out the
# snapshot's first line (clock, workers, quota) and adds the open issues on
# release milestones; an unchanged pipeline still gets a drive every 4 h, every
# hour under a burn instruction (either level: BUDGET_EAGER; 2026-10-13/16: 75 %
# of its 5-min drives left the governor's list as it was). A console wake (its
# drive mail waiting) skips the check.
# The period runs from the last due check (drive.check, the tick's start, mail
# sent or skipped as unchanged): an unchanged pipeline costs its two gh calls
# once per DRIVE_EVERY_MIN, not at every minute's tick. Slack: a quarter of the
# period, at most 30 s (half the timer's minute), so a check is due again at
# the tick DRIVE_EVERY_MIN minutes later, never at the one before (60 s put a
# 4-min drive at 3), and a tick starting a few seconds early still counts.
last_check=$(stat -c %Y "$drive_dir/drive.check" 2>/dev/null || echo "$last_drive")
drive_due=$(( last_check + DRIVE_EVERY_MIN * 60 - (DRIVE_EVERY_MIN * 15 < 30 ? DRIVE_EVERY_MIN * 15 : 30) ))
step "5c drive: usage rc=$rc, workers $workers/$DRIVE_MAX_WORKERS"
if [ -n "$no_build" ]; then drive_note="no drive wake: chantiers off (operating/NO_BUILD)"
elif [ "$rc" = 0 ] && [ "$workers" -lt "$DRIVE_MAX_WORKERS" ] && saturation=$(machine_saturation) && [ -n "$saturation" ]; then
  drive_note="no drive wake: machine saturée ($saturation)"
elif [ "$rc" = 0 ] && [ "$workers" -lt "$DRIVE_MAX_WORKERS" ] && [ "$tick_at" -ge "$drive_due" ]; then
  act touch -d "@$tick_at" "$drive_dir/drive.check"
  drive_body=$(snapshot_body)
  drive_hash=$({ tail -n +2 <<<"$drive_body"
    act gh issue list -R "$INKLYNE_REPO" --state open --limit 200 --json number,milestone \
      --jq '[.[] | select(.milestone != null) | .number] | sort | map(tostring) | join(" ")' 2>/dev/null || echo "(gh unavailable)"
  } | sha256sum | cut -d' ' -f1)
  drive_cap_h=4; [ -z "${BUDGET_EAGER:-}" ] || drive_cap_h=1
  if [ -n "$dry" ]; then drive_note="drive mail: non évalué : dépend de gh"
  elif ! grep -qs 'asked for a wake from the console' "$MAILBOXES/governor/"*-drive.md &&
     [ "$drive_hash" = "$(cat "$drive_dir/drive.hash" 2>/dev/null)" ] &&
     [ $(( tick_at - last_drive )) -lt $(( drive_cap_h * 3600 )) ]; then
    drive_note="no drive wake: nothing changed since $(TZ=Europe/Paris date -d "@$last_drive" +%H:%M)"
  else
    act touch -d "@$tick_at" "$drive_dir/drive.last"; echo "$drive_hash" > "$(act -o "$drive_dir/drive.hash")"
    { printf 'from: drive\n\nBudget is on pace and the pipeline has room: put work in flight (governor.md § Drive).\n\n'
      printf '%s\n' "$drive_body"; } > "$(act -o "$MAILBOXES/governor/$(date -u +%Y%m%dT%H%M%S)-drive.md")"
    drive_note="drive mail sent"
  fi
  auto_note=""; auto_wake || true; drive_note="$drive_note; $auto_note"
  deps_note=""; deps_wake || true; drive_note="$drive_note; $deps_note"
elif [ "$rc" = 1 ]; then drive_note="no drive wake: ahead of weekly pace"
elif [ "$workers" -ge "$DRIVE_MAX_WORKERS" ]; then drive_note="no drive wake: $workers/$DRIVE_MAX_WORKERS workers, cap reached"
else drive_note="no drive wake: next one $(TZ=Europe/Paris date -d "@$(( last_check + DRIVE_EVERY_MIN * 60 ))" +%H:%M) Paris (every $DRIVE_EVERY_MIN min)"
fi
step "    drive: $drive_note"

# 6. Gate: agent mail for the governor's ops run? (The Director's messages are
#    conversation turns, step 4b; both are the `governor` role: the ops run
#    waits for no governor session at all, and no turn starts while it runs.)
#    A turn may have ended during steps 5: the Director goes first.
step "6 dispatch: turns whose session ended meanwhile"
dispatch
mail=$(find "$MAILBOXES/governor" -maxdepth 1 -type f -name '*.md' 2>/dev/null | wc -l)
running=$("$G" ps | awk 'NR>1 && $2=="governor"' | wc -l)
step "6 gate: $mail agent mail for the governor, $running governor run"
reason=""; [ "$mail" -gt 0 ] && reason="mail=$mail"

if [ -z "$reason" ]; then
  log "idle ($pace)"
  if [ -n "$no_build" ]; then drive_state build-off "chantiers off (operating/NO_BUILD): no chantier starts" "$drive_note"
  else drive_state idle "no agent mail for the governor" "$drive_note"; fi
  exit 0
fi
if [ "$running" -gt 0 ]; then log "busy: governor running ($reason)"; drive_state busy "governor already running ($reason)" "$drive_note"; exit 0; fi

# 6, launch outage (proposal 2026-10-31-d7): omp dies at launch (the governor's
# last 3 sessions failed in ≤ 10 s, 0 turn, one error: a lost API key on
# 2026-10-31, 13 h of wakes every pass and nobody told). bin/lib/launch_watch.py
# reads it from the records; the ops wake waits for the next try (5, 10, then 15
# min after the last death) and the Director gets one notice per outage (stamp
# under runtime/drive/, again after 6 h). Conversation turns (4b) never pass
# here: a governor start that holds, wake or turn, lifts the outage.
lo=$(python3 "$here/lib/launch_watch.py" --role governor --now "$tick_at" 2>>"$tick_log" || true)
lo_stamp="$drive_dir/launch-outage.notified"
if [ -n "$lo" ] && [ "$tick_at" -lt "$(jq -r .next_try <<<"$lo")" ]; then
  hm() { TZ=Europe/Paris date -d "@$1" +%H:%M; }
  lo_err=$(jq -r .error <<<"$lo") lo_n=$(jq -r .deaths <<<"$lo")
  lo_since=$(hm "$(jq -r .since <<<"$lo")") lo_next=$(hm "$(jq -r .next_try <<<"$lo")")
  step "6 launch-outage: governor, $lo_n launch deaths since $lo_since ($lo_err), next try $lo_next Paris"
  log "launch outage: $lo_err, $lo_n governor launch deaths since $lo_since, next try $lo_next ($reason)"
  if [ ! -e "$lo_stamp" ] || [ $(( tick_at - $(stat -c %Y "$lo_stamp") )) -ge 21600 ]; then
    act touch -d "@$tick_at" "$lo_stamp"
    act "$here/notify" "⏸ Guildery : omp ne démarre plus — $lo_err $(jq -r .help <<<"$lo") · $lo_n démarrages du gouverneur morts au lancement depuis $lo_since ; rôles touchés : $(jq -r '[.touched[] | "\(.role) ×\(.deaths)"] | join(", ")' <<<"$lo") ; prochain réveil ops à $lo_next (Paris)." ||
      log "launch outage: notify failed"
  fi
  drive_state launch-outage "$lo_err : $lo_n morts depuis $lo_since, prochain essai $lo_next" "$drive_note"
  exit 0
fi
if [ -z "$lo" ] && [ -e "$lo_stamp" ]; then act rm -f "$lo_stamp"; log "launch outage over"; fi

# Agent mail only: the model of operating/model-policy.json's `governor-ops`
# (proposal 2026-10-19-d1), else the Director's default for the governor
# (console), but ahead of pace (1) → scout. Effort: his default, if any. His
# conversations with the governor (step 4b) keep the console's setting.
model=$(jq -r '."governor-ops".model // empty' "$GUILDERY_HOME/operating/model-policy.json" 2>/dev/null || true)
[ -n "$model" ] || model=$(jq -r '.governor.model // "default"' "$DEPT_DEFAULTS" 2>/dev/null || echo default)
effort=$(jq -r '.governor.effort // empty' "$DEPT_DEFAULTS" 2>/dev/null || true)
if [ "$rc" = 1 ]; then model=scout; fi

# The ops run starts blank: hand it the clock, the main chat so far and the mail.
# Built by act: a dry run reads no conversation for it.
prompt="$RUNTIME/governor.prompt.md"
governor_prompt() {
  cat "$(prompt_path governor)"
  printf '\n## Now\n%s UTC · %s Paris\n' "$(date -u '+%F %H:%M')" "$(LC_ALL=C TZ=Europe/Paris date '+%a %F %H:%M')"
  printf -- '- Release branch: `%s` · product repo: `%s` (`gh -R %s …`), checkout `%s`\n' \
    "$RELEASE_BRANCH" "$INKLYNE_REPO" "$INKLYNE_REPO" "$INKLYNE_DIR"
  printf -- '- Latest journal: `%s`\n' "$(ls "$GUILDERY_HOME"/memory/journal/*.md | sort | tail -n 1 | sed "s|^$GUILDERY_HOME/||")"
  printf '\n## Main chat so far (oldest first, already answered)\n\n'
  "$here/conversation" 12
  printf '\n## Agent mail to handle (ops run)\n\n'
  "$here/conversation" --pending
} > "$prompt"
act governor_prompt
pending > "$(act -o "$snapshot")"
id=$(act "$G" spawn governor --dept governor --force --model "$model" ${effort:+--effort "$effort"} --prompt-file "$prompt")
log "wake governor $id ($reason) model=$model ($pace)"
drive_state wake "governor woken ($reason, model $model)" "$drive_note"
