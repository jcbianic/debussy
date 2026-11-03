#!/usr/bin/env bash
# guildery — session control plane (ADR 0009 D26).
# Every session is started through here so runtime/sessions/ stays true.
# Sessions run on Claude Code (`claude -p --output-format stream-json`) since
# proposal 2026-10-31-d14, as before the omp interlude (2026-10-02): a new
# session's Claude id is its record's id (`--session-id`), the record's
# `session` names it and `transcript` is Claude Code's file
# ($CLAUDE_DIR/projects/<slug>/<session>.jsonl); a resume continues that same
# session in place (`--resume`, one record per run). A record `agent: omp` is
# still closed from omp's events (_finish), and resumed as a new Claude session
# carrying its omp transcript. A builder may run in Claude Code's cloud
# instead (`spawn --cloud`, proposal 2026-10-22-d3): its record's `agent` is
# `claude-cloud`, `session` the cloud session's id; a watcher on the machine
# reads its end on GitHub.
set -euo pipefail
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"
. "$(dirname "$(readlink -f "$0")")/lib/follow-origin.sh"
OMP_DIR=${PI_CODING_AGENT_DIR:-$HOME/.omp/agent}   # the omp records' transcripts (closed, never started)
TELL="$RUNTIME/tell"   # Director messages waiting for a session's run to end
mkdir -p "$SESSIONS" "$LOGS" "$MAILBOXES" "$TELL"
# A cloud builder's watcher (cmd__cloudwatch): GitHub read every CLOUD_POLL_S;
# no ready PR nor BLOCKED after CLOUD_TIMEOUT_S, the record ends failed.
CLOUD_POLL_S=${CLOUD_POLL_S:-120} CLOUD_TIMEOUT_S=${CLOUD_TIMEOUT_S:-21600}

# Model policy per kind of session (operating/model-policy.json, Director
# 2026-10-02): the entry whose key is the role or its '<key>-' prefix (longest
# wins) gives model and effort. {} when none. Builders (build, build-*): the
# console's model and effort (guildery.conf BUILD_MODEL, BUILD_EFFORT, from
# operating/workers.json) over it.
POLICY="$GUILDERY_HOME/operating/model-policy.json"
is_build() { [[ $1 == build || $1 == build-* ]]; }
policy() { # role → JSON object
  local p='{}'
  if [ -f "$POLICY" ]; then
    p=$(jq -c --arg r "$1" '[to_entries[] | select(.key | startswith("_") | not) | .key as $k
      | select($r == $k or ($r | startswith($k + "-")))] | sort_by(.key | length) | (last // {value: {}}).value' "$POLICY")
  fi
  if is_build "$1"; then
    p=$(jq -c --arg m "$BUILD_MODEL" --arg e "$BUILD_EFFORT" '. + {model: $m, effort: $e}' <<<"$p")
  fi
  printf '%s\n' "$p"
}

usage() {
  cat <<'EOF'
guildery ps [-a] [--workers]           running sessions (-a: all; --workers: chantiers only)
guildery spawn <role> [opts] -- <prompt…>
    --model scout|default|slow        AIR model role (default: operating/model-policy.json
                                       for the role, else default)
    --effort low|medium|high|xhigh|max Claude Code's --effort (default: the policy's, else
                                       the model's own: medium on sonnet and opus 5.5)
    --cwd DIR                          working dir (default: guildery home)
    --prompt-file FILE                 read prompt from FILE instead of args
    --budget USD                       per-session cap, Claude Code's --max-budget-usd
                                       (default: conf, builders BUILD_HARD_USD, empty:
                                       none; a resume keeps the previous run's, a
                                       builder's takes the current setting)
    --tools LIST                       the comma-separated tools the session may use
                                       (read,write: Claude Code's Read,Write; a Claude
                                       name passes as is; "": none); default: all
    --alert-usd USD                    past USD, alert the governor once (record
                                       budget_alert), never stop the session; replaces
                                       the cap of a non-builder session
    --force                            spawn even when ahead of weekly pace or with the
                                       5-hour window full, and a chantier without
                                       waiting for SPAWN_GAP_S nor the machine; never
                                       lifts a PAUSE, a quota hard stop, an unknown
                                       quota nor NO_BUILD
    --force-unknown                    spawn even when the quota is unknown
                                       (usage check 4; else QUOTA_UNKNOWN_ALLOW)
    --queued ENTRY                     internal (bin/tick): the start of a waiting
                                       runtime/spawn-queue/ENTRY; held again, it
                                       stays there, not queued twice
    --resume ID                        continue session ID's Claude Code session in
                                       place (its cwd, model and scope unless given;
                                       an omp record's: a new session carrying its
                                       transcript and last result);
                                       refused while a run of it is going: use tell;
                                       refused for a cloud session (exit 2): tell
    --cloud                            a builder in Claude Code's cloud: `claude
                                       --cloud` from --cwd, a checkout whose branch
                                       is on GitHub, the prompt as its first
                                       message. Never held by SPAWN_GAP_S nor the
                                       machine, no budget cap; it ends when the
                                       branch's PR has pr:ready-for-review (done),
                                       a comment starting BLOCKED on its issue (its
                                       PR without one) since the start (done), or
                                       after CLOUD_TIMEOUT_S (failed)
    --thread ID                        the Director conversation this turn serves
                                       (bin/converse): recorded, context watched
    --item KEY                         what the session works on (repeatable):
                                       pr-<n>, issue-<n>, release-<v>, ask-<key>,
                                       proposal-<id>; a --thread's subject is one
    --release V                        the release it works for (v1.3.10)
    --dept ID                          the department it acts for (roster id)
                                       Item, release and department are the
                                       session's scope, kept in its record (the
                                       ledger the console reads); --resume
                                       inherits the previous session's.
    Exit 3: refused, the caller waits and doesn't retry: operating/PAUSE (unless
    the role starts with a PAUSE_ALLOW prefix, or `thread` is listed and it is a
    conversation turn), runtime/quota.hardstop or usage check 3 (the weekly hard
    cap), usage check 4 (quota unknown; QUOTA_UNKNOWN_ALLOW, same form, or
    --force-unknown), operating/NO_BUILD for a chantier, operating/NO_IMPROVE for an
    improve-* (--force and --resume included; no Go queued), operating/RELEASE_OFF/<v>
    for a session of release <v> (the release its record carries; --force and --resume
    included; a conversation turn passes, a session with no known release too), the
    pace without --force.
    Also exit 3, a chantier queued without --force (a chantier started less than
    SPAWN_GAP_S ago, machine_saturation, or other chantiers already waiting there,
    a release-manager-* excepted): it waits in runtime/spawn-queue/ and the tick
    starts it in its turn, oldest first; don't relaunch it.
guildery tell <id> -- <message…>       the Director's message to a session: resumes
                                       it now, or when its current run ends; a
                                       cloud session gets it at once (claude -p --cloud)
guildery stop <id>                     stop a session (SIGTERM its group); a cloud
                                       session: its watcher only, the session goes on
                                       on claude.ai/code until archived there, which
                                       the governor's mail and stderr say, with its URL
guildery archived <id>                 a cloud session archived on claude.ai/code by
                                       the Director: its branch may be started again
guildery logs <id>                     session log / result
guildery send governor <message…>      drop a md message in the governor's mailbox
                                       (the only mailbox read; another agent
                                       without --thread is refused, exit 2)
                                       Signed `from:` the sending session's id:
                                       GUILDERY_SESSION_ID, else the nearest
                                       ancestor process's (omp's eval kernel lacks
                                       it); « director » only from outside any
                                       session
guildery send <agent> --thread ID <message…>
                                       ask <agent> in a Director conversation, as
                                       your department (from inside a session
                                       whose record is missing: its id; never
                                       « director »): a turn of <agent> answers
                                       there (refused past THREAD_AGENT_MAX agent
                                       messages since the Director's last one); its
                                       answer to the governor reaches its mailbox.
                                       Thread gov-<agent>: the governor's own with
                                       <agent>, only it writes there (GOV_THREAD_MAX
                                       a Paris day)
guildery reconcile                     mark sessions whose process died
EOF
}

now() { date -Iseconds; }

# Atomic jq update of a session record.
update() { # id jq-filter [jq args…]
  local f="$SESSIONS/$1.json"; shift
  ( flock 9; jq "$@" "$f" > "$f.tmp" && mv "$f.tmp" "$f" ) 9>"$f.lock"
}

resolve() { # id prefix → full id
  local m; m=$(ls "$SESSIONS" | grep -E "^$1.*\.json$" || true)
  [ "$(printf '%s\n' "$m" | grep -c .)" = 1 ] || { echo "no unique session: $1" >&2; exit 1; }
  basename "$m" .json
}

# A chantier (worker): what the drive caps (DRIVE_MAX_WORKERS) and the console
# lists as such. Everything but the Guildery's own upkeep: a conversation turn,
# the governor's runs, a department head, the committee, a brief, compaction,
# applying a proposal. A release's steps (grill-, release-review-,
# straighten-, postmortem-) are chantiers (Director 2026-10-02). Decided once, here, and
# kept in the record.
is_worker() { # role thread
  [ -z "$2" ] || return 1
  case $1 in governor|committee|brief-*|compact-*|improve-*) return 1 ;; esac
  if [[ $1 == dept-* ]] && jq -e --arg d "${1#dept-}" 'any(.departments[]; .id == $d)' \
       "$ROSTER" >/dev/null; then return 1; fi
  return 0
}

# During a PAUSE (PAUSE_ALLOW) or with the quota unknown (QUOTA_UNKNOWN_ALLOW),
# only the roles the list lets through start: a prefix of the role, or `thread`
# for any conversation turn.
allowed_by() { # list role thread
  local p; local -a allow; read -ra allow <<<"$1"; shift
  for p in "${allow[@]}"; do
    [[ $1 == "$p"* ]] && return 0
    [ "$p" = thread ] && [ -n "$2" ] && return 0
  done
  return 1
}

# The session a record runs on (records from before 2026-10-02: their own id).
key_of() { jq -r '.session // .id' "$SESSIONS/$1.json"; }
claude_transcript() { # Claude Code session id → its transcript, if any
  ls "$CLAUDE_DIR"/projects/*/"$1".jsonl 2>/dev/null | head -n 1 || true
}
claude_tools() { # read,write → Claude Code's Read,Write; a Claude name passes as is; "" → ""
  local t; local -a list out=()
  IFS=, read -ra list <<<"$1"
  for t in "${list[@]}"; do
    t=${t//[[:space:]]/}
    case $t in
      "") continue ;;
      read) t=Read ;; write) t=Write ;; edit) t=Edit ;; bash) t=Bash ;; grep) t=Grep ;; find|glob) t=Glob ;;
      fetch) t=WebFetch ;; web_search) t=WebSearch ;; task) t=Task ;;
    esac
    out+=("$t")
  done
  local IFS=,; printf '%s' "${out[*]}"
}
running_on() { # key → the running record on that session, if any
  jq -r --arg k "$1" 'select(.status == "running" and ((.session // .id) == $k)) | .id' \
    "$SESSIONS"/*.json 2>/dev/null | head -n 1
}

cmd_ps() {
  local all="" workers=""
  for a in "$@"; do
    case $a in -a) all=1 ;; --workers) workers=1 ;; *) echo "unknown option: $a" >&2; exit 2 ;; esac
  done
  printf '%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s\n' ID ROLE STATUS MODEL COST STARTED SCOPE TITLE
  # All records in one jq (one per record took 17 s on 6 000 of them, proposal
  # 2026-10-23-d2), each behind an RS (json-seq): --seq skips a truncated or
  # malformed record (a spawn mid-write) with a warning and reads on, where a
  # parse error would end the stream and fail ps under pipefail.
  find "$SESSIONS" -maxdepth 1 -name '*.json' -exec awk 'FNR == 1 { printf "\036" } { print }' {} + |
    jq --seq -r --arg all "$all" --arg w "$workers" '
      select($all != "" or .status == "running") | select($w == "" or .worker == true)
      | [ .id[0:8], .role, .status, .model, ((.cost_usd // 0) | tostring | .[0:6]),
          .started_at[0:19], ((.scope.items // []) | join(",") | if . == "" then "-" else . end),
          (.title // "")[0:50] ] | @tsv' |
    sort -t$'\t' -k6 | awk -F'\t' '{ printf "%-8s %-10s %-9s %-7s %-8s %-19s %-16s %s\n", $1,$2,$3,$4,$5,$6,$7,$8 }'
}

cmd_spawn() {
  case ${1:-} in
    -h|--help) usage; exit 0 ;;
    -*) echo "refusing to spawn: role must not start with '-'" >&2; exit 2 ;;
  esac
  local role=${1:?role required}; shift
  local model_role="" cwd="" pfile="" budget="" force="" force_unknown="" resume="" thread="" effort="" alert="" tools=""
  local rel="" dept="" queued="" cloud="" tools_given=""
  local -a items=() qargs=()   # qargs: the options a queued start replays (bin/tick)
  while [ $# -gt 0 ]; do
    case $1 in
      --model) model_role=$2; qargs+=("$1" "$2"); shift 2 ;;
      --effort) case $2 in low|medium|high|xhigh|max) effort=$2 ;; *) echo "unknown effort: $2" >&2; exit 2 ;; esac; qargs+=("$1" "$2"); shift 2 ;;
      --cwd) cwd=$2; if [[ $2 == /* ]]; then qargs+=("$1" "$2"); else qargs+=("$1" "$PWD/$2"); fi; shift 2 ;;
      --prompt-file) pfile=$2; shift 2 ;;
      --budget) budget=$2; qargs+=("$1" "$2"); shift 2 ;;
      --tools) tools=$2 tools_given=1; qargs+=("$1" "$2"); shift 2 ;;
      --alert-usd) [[ $2 =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "invalid --alert-usd: $2" >&2; exit 2; }; alert=$2; qargs+=("$1" "$2"); shift 2 ;;
      --force) force=1; shift ;;
      --force-unknown) force_unknown=1; qargs+=("$1"); shift ;;
      --resume) resume=$(resolve "$2"); qargs+=("$1" "$resume"); shift 2 ;;
      --thread) thread=$2; qargs+=("$1" "$2"); shift 2 ;;
      --item) items+=("$2"); qargs+=("$1" "$2"); shift 2 ;;
      --release) rel=${2#release/}; qargs+=("$1" "$2"); shift 2 ;;
      --dept) dept=$2; qargs+=("$1" "$2"); shift 2 ;;
      --queued) queued=$2; shift 2 ;;
      --cloud) cloud=1; qargs+=("$1"); shift ;;
      --) shift; break ;;
      *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
  done
  local here; here=$(dirname "$(readlink -f "$0")")
  # A cloud session goes on in the cloud: a message reaches it, nothing resumes it here.
  if [ -n "$resume" ] && { [ -n "$cloud" ] || [ "$(jq -r '.agent // ""' "$SESSIONS/$resume.json")" = claude-cloud ]; }; then
    echo "refusing to resume $resume: a cloud session, it takes a message instead: guildery tell $resume -- …" >&2
    exit 2
  fi
  # Usine à l'arrêt (operating/NO_BUILD, console switch « Chantiers »): no
  # chantier starts, a resume included, --force or not; the Guildery's upkeep
  # (conversations, governor, committee, briefs, compaction, improve-*) runs.
  if [ -f "$GUILDERY_HOME/operating/NO_BUILD" ] && is_worker "$role" "$thread"; then
    echo "refusing to spawn $role: usine à l'arrêt (operating/NO_BUILD): no chantier starts until the Director turns chantiers back on; wait for it, don't retry" >&2
    exit 3
  fi
  # Auto-amélioration suspendue (operating/NO_IMPROVE, directive of the
  # Director 2026-10-08): no improve-* starts, a resume included, --force or
  # not. Refused here, before the improve pool below, so no Go is put in
  # runtime/improve-queue/ either.
  if [ -f "$GUILDERY_HOME/operating/NO_IMPROVE" ] && [[ $role == improve-* ]]; then
    motif=$(sed -n '/[^[:space:]]/{s/^[[:space:]]*//;s/[[:space:]]*$//;p;q}' "$GUILDERY_HOME/operating/NO_IMPROVE")
    echo "refusing to spawn $role: auto-amélioration en pause (operating/NO_IMPROVE)${motif:+ : $motif}; wait for the Director to lift it, don't retry" >&2
    exit 3
  fi
  # Kill-switch (operating/PAUSE, « En pause », Discord PAUSE): nothing new
  # starts, a resume, a tell, a compaction or a session's own spawn included,
  # --force or not; only the roles PAUSE_ALLOW names.
  if [ -f "$PAUSE_FILE" ] && ! allowed_by "$PAUSE_ALLOW" "$role" "$thread"; then
    echo "refusing to spawn $role: Guildery en pause (operating/PAUSE): nothing new starts until the Director resumes; --force does not lift it; wait for it, don't retry" >&2
    exit 3
  fi
  # Weekly quota hard stop (bin/tick writes runtime/quota.hardstop): nothing
  # starts, PAUSE_ALLOW and --force included, until the Director resumes.
  if [ -f "$HARDSTOP_FILE" ]; then
    echo "refusing to spawn $role: quota hard-stop (runtime/quota.hardstop): nothing starts until the Director resumes; --force does not lift it; wait for it, don't retry" >&2
    exit 3
  fi
  # Policy for this kind of session fills what the command line left out.
  local pol
  pol=$(policy "$role")
  : "${model_role:=$(jq -r '.model // empty' <<<"$pol")}"
  : "${effort:=$(jq -r '.effort // empty' <<<"$pol")}"
  case $effort in ""|low|medium|high|xhigh|max) ;; *) echo "unknown effort in $POLICY for $role: $effort" >&2; exit 2 ;; esac
  local rc=0; "$here/usage" check || rc=$?
  if [ "$rc" = 3 ]; then
    echo "refusing to spawn $role: weekly quota hard cap: $("$here/usage") (usage check rc=3; --force does not override)" >&2
    exit 3
  fi
  # Quota unknown (rc 4): nothing starts, --force included, but with
  # --force-unknown or what QUOTA_UNKNOWN_ALLOW admits. Without a reading no
  # limit holds, not even the hard stop.
  if [ "$rc" = 4 ]; then
    if [ -z "$force_unknown" ] && ! allowed_by "$QUOTA_UNKNOWN_ALLOW" "$role" "$thread"; then
      echo "refusing to spawn $role: quota unknown (bin/usage check rc=4): nothing starts until a reading comes back; \`bin/usage refresh\` to retry (--force-unknown overrides)" >&2
      exit 3
    fi
  elif [ "$rc" != 0 ] && [ -z "$force" ]; then
    echo "refusing to spawn: $("$here/usage") (usage check rc=$rc; --force overrides)" >&2
    exit 3
  fi
  # The global pool (proposal 2026-10-06-d24, guildery.conf pool_counts): an
  # improve-*, a resume included, starts if m < IMPROVE_MAX and w + m < POOL_MAX
  # (m: improve-* running, w: chantiers running), --force or not; otherwise its
  # Go waits in runtime/improve-queue/<id> (the first refusal's date kept) and
  # the tick sends the governor a « relance » mail once a place frees. A start
  # leaves runtime/pool/improve/<pid> (the runner's pid, this one's until it
  # runs), removed when the session ends; one check at a time (the .lock).
  local pool_mark=""
  if [[ $role == improve-* ]]; then
    mkdir -p "$POOL_IMPROVE_DIR" "$IMPROVE_QUEUE_DIR"
    exec 7>"$POOL_IMPROVE_DIR.lock"; flock 7
    pool_counts
    local w; w=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + | jq -s '[.[] | select(.status == "running" and .worker == true)] | length')
    if [ "$IMPROVE_RUNNING" -ge "$IMPROVE_MAX" ] || [ $(( w + IMPROVE_RUNNING )) -ge "$POOL_MAX" ]; then
      [ -e "$IMPROVE_QUEUE_DIR/${role#improve-}" ] || now > "$IMPROVE_QUEUE_DIR/${role#improve-}"
      echo "refusing to spawn $role: pool plein pour l'auto-amélioration ($IMPROVE_RUNNING/$IMPROVE_MAX, total $(( w + IMPROVE_RUNNING ))/$POOL_MAX) : ton Go est mis en file, ne relance pas" >&2
      exit 3
    fi
    rm -f "$IMPROVE_QUEUE_DIR/${role#improve-}"
    pool_mark=$POOL_IMPROVE_DIR; : > "$pool_mark/$$"
    exec 7>&-
  fi
  local osession="" otranscript="" carry=""
  if [ -n "$resume" ]; then
    local prev="$SESSIONS/$resume.json" key busy
    : "${cwd:=$(jq -r .cwd "$prev")}" "${model_role:=$(jq -r .model_role "$prev")}"
    is_build "$role" || : "${budget:=$(jq -r '.budget_usd // empty' "$prev")}" "${alert:=$(jq -r '.alert_usd // empty' "$prev")}"
    key=$(key_of "$resume")
    busy=$(running_on "$key")
    [ -z "$busy" ] || { echo "session $key is running ($busy): guildery tell $resume -- …" >&2; exit 4; }
    if [ "$(jq -r '.agent // ""' "$prev")" != omp ] && otranscript=$(claude_transcript "$key") && [ -n "$otranscript" ]; then
      osession=$key
    else
      # An omp session (Claude Code can't resume it), or a Claude one whose
      # transcript is gone: a new session starts from its transcript and last result.
      local otr; otr=$(jq -r 'if .agent == "omp" then .transcript // "" else "" end' "$prev"); [ -f "$otr" ] || otr=""
      carry=$(jq -r --arg tr "$otr" '
        "You continue \(if .agent == "omp" then "omp" else "Claude Code" end) session \(.session // .id) (role \(.role)), which Claude Code cannot resume here. Its full transcript is \(if $tr == "" then "gone" else $tr end); its last result:\n\n\(.result // "(none)")\n\n---\n"' "$prev")
    fi
  fi
  : "${cwd:=$GUILDERY_HOME}" "${model_role:=default}"
  # A branch whose cloud session may still be working (a running record, or
  # one that `stop`, the timeout or a lost watcher closed, or one a tell woke
  # up again: cloud_open, until `archived`; a session that reported its end, a
  # ready PR or BLOCKED, has stopped by itself) is not started again: two
  # sessions would write it. Tell it (guildery tell), or archive it first.
  if [ -n "$cloud" ]; then
    local cb live
    cb=$(git -C "$cwd" symbolic-ref -q --short HEAD 2>/dev/null) || cb=""
    live=$([ -z "$cb" ] || find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + | jq -sr --arg b "$cb" '
      [.[] | select(.agent == "claude-cloud" and .cloud_open == true and .branch == $b)] | first
      | if . then "\(.id[0:8]) \(.cloud_url // "")" else empty end')
    if [ -n "$live" ]; then
      echo "refusing to start $cb in the cloud again: the cloud session of record ${live%% *} may still live and write it (${live#* }). guildery tell ${live%% *} -- … to go on with it; or archive it on claude.ai/code, then guildery archived ${live%% *}" >&2
      exit 4
    fi
  fi
  # A builder is stopped past BUILD_HARD_USD only (empty: never) and alerts the
  # governor past BUILD_ALERT_USD (cmd__watch); the others stop at their budget.
  if is_build "$role"; then alert=$BUILD_ALERT_USD; [ -n "$budget" ] || budget=$BUILD_HARD_USD
  elif [ -n "$alert" ]; then :   # --alert-usd replaces the cap: no budget, the watcher only alerts
  else : "${budget:=$SESSION_BUDGET_USD}"; fi
  # A cloud session runs on the account's own model and has no cost reading
  # here: no model or effort of the policy applies, no cap, no alert, the
  # weekly pace alone (bin/usage).
  [ -z "$cloud" ] || { budget="" alert="" effort=""; }
  local model_var="MODEL_$model_role" model
  model=${!model_var:?unknown model role: $model_role}
  # Spaced chantier starts (guildery.conf SPAWN_GAP_S, spawn_gate): a chantier,
  # a resume included, starts only when no chantier started within SPAWN_GAP_S
  # and the machine keeps up; otherwise it waits in runtime/spawn-queue/
  # (<stamp>-<role>.json: its options, the reason, the date; .prompt.md: the
  # prompt, copied, the caller's file may go) and the tick starts the oldest
  # (bin/spawn-drain). The queue is first come, first served (proposal
  # 2026-10-27-d3): while it holds an entry, a direct start goes to its tail,
  # gate open or not; a release-manager-* (its wakes follow a release's failures)
  # and --force skip that, and --force the gate too. One check at a time (the
  # .lock, held until the record is written): two spawns in the same second
  # don't both pass the gap. A --queued start held again stays in its entry. A
  # cloud chantier loads no CPU here: neither the gap, the machine nor the queue
  # holds it.
  local gate_held=""
  if [ -z "$force" ] && [ -z "$cloud" ] && is_worker "$role" "$thread"; then
    mkdir -p "$SPAWN_QUEUE_DIR"
    exec 6>"$SPAWN_QUEUE_DIR.lock"; flock 6; gate_held=1
    local why="" waiting=0
    if [ -z "$queued" ] && [[ $role != release-manager-* ]]; then
      waiting=$(find "$SPAWN_QUEUE_DIR" -maxdepth 1 -type f -name '*.json' | wc -l)
    fi
    if [ "$waiting" -gt 0 ]; then why="file de démarrage non vide ($waiting en attente avant lui)"
    else why=$(spawn_gate "$role"); fi
    if [ -n "$why" ]; then
      [ -z "$queued" ] || { echo "refusing to spawn $role: $why; it stays in runtime/spawn-queue/${queued##*/}" >&2; exit 3; }
      local qe; qe="$SPAWN_QUEUE_DIR/$(date -u +%Y%m%dT%H%M%S)-$$-$role"
      { if [ -n "$pfile" ]; then cat "$pfile"; else printf '%s\n' "$*"; fi; } > "$qe.prompt.md"
      [ -s "$qe.prompt.md" ] || { rm -f "$qe.prompt.md"; echo "empty prompt" >&2; exit 2; }
      # The options through NUL-split stdin: jq would read a positional `--item` as its own option.
      if ! { [ ${#qargs[@]} -eq 0 ] || printf '%s\0' "${qargs[@]}"; } | jq -Rs --arg at "$(now)" --arg role "$role" --arg why "$why" \
             --arg prompt "${qe##*/}.prompt.md" --arg by "${GUILDERY_SESSION_ID:-}" '
             {queued_at: $at, role: $role, reason: $why, args: (split("\u0000") | .[:-1]), prompt: $prompt}
             + (if $by == "" then {} else {queued_by: $by} end)' > "$qe.json.tmp" || ! mv "$qe.json.tmp" "$qe.json"; then
        rm -f "$qe.json.tmp" "$qe.prompt.md"; echo "refusing to spawn $role: $why, and runtime/spawn-queue/ unwritable" >&2; exit 1
      fi
      echo "$(now) spawn-queue: $role en attente (${qe##*/}.json): $why" >> "$LOGS/tick.log"
      echo "spawn of $role en attente (runtime/spawn-queue/${qe##*/}.json): $why. Le tick le démarre à son tour, le plus ancien d'abord, dès que SPAWN_GAP_S est passé et que la machine suit : ne le relance pas, ne le force pas" >&2
      exit 3
    fi
  fi

  # No /proc (macOS): uuidgen, lowercased like the kernel's (transcript ids are matched lowercase).
  local id; if [ -r /proc/sys/kernel/random/uuid ]; then id=$(cat /proc/sys/kernel/random/uuid); else id=$(uuidgen | tr 'A-Z' 'a-z'); fi
  local prompt="$SESSIONS/$id.prompt.md"
  { [ -z "$carry" ] || printf '%s\n' "$carry"
    if [ -n "$pfile" ]; then cat "$pfile"; else printf '%s\n' "$*"; fi; } > "$prompt"
  [ -s "$prompt" ] || { echo "empty prompt" >&2; exit 2; }
  local title; title=$( { if [ -n "$pfile" ]; then head -c 200 "$pfile"; else printf '%.200s\n' "$*"; fi; } | head -c 200 | tr '\n' ' ')
  # Scope: what was declared, the thread's subject (a department's own chat is
  # no item), then whatever the resumed session had.
  local subj=${thread%-[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9]-[0-9][0-9][0-9][0-9][0-9][0-9]}
  [ -z "$subj" ] || [[ $subj == dept-* ]] || items+=("$subj")
  if [[ $subj == release-* ]]; then : "${rel:=${subj#release-}}"; fi
  local scope
  scope=$(jq -n --args '{items: ($ARGS.positional | unique), release: $rel, dept: $dept} | with_entries(select(.value != "" and .value != []))' \
            --arg rel "$rel" --arg dept "$dept" "${items[@]}")
  if [ -n "$resume" ]; then
    scope=$(jq -c --argjson s "$scope" '(.scope // {}) as $p
      | $p + $s + {items: (($p.items // []) + ($s.items // []) | unique)} | with_entries(select(.value != []))' "$SESSIONS/$resume.json")
  fi
  # Release the session's cost is summed under: the declared one (--release,
  # the thread's release-*, or inherited by --resume), else the one the ledger
  # already records for its PR/issue items, when all agree on a single release.
  # Otherwise left out: no guessing.
  local release; release=$(jq -r '.release // empty' <<<"$scope")
  if [ -z "$release" ]; then
    # One stream through jq -s: jaq (the bash tool's built-in jq) runs a multi-file filter once
    # per file; /usr/bin/jq, the one the tick and the services find on their PATH, is jq 1.7.
    release=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + | jq -sr --argjson s "$scope" '
      [($s.items // [])[] | select(test("^(pr|issue)-[0-9]+$"))] as $it
      | if ($it | length) == 0 then empty else
          [.[] | (.scope | objects) | select((.release // "") != "" and any((.items // [])[]; . as $i | any($it[]; . == $i))) | .release]
          | unique | if length == 1 then .[0] else empty end
        end')
  fi
  # Release en pause (operating/RELEASE_OFF/<version>: its card, the v2's line-set
  # "release:<version>"): no session of that release starts, a resume included,
  # --force or not; a conversation turn (--thread) still runs, he still talks to
  # it. The release is the one the record would carry (above): a session with no
  # known release passes, nothing is guessed. A lot's branch auto/<d>, deps/<m>
  # is its version auto-<d>, deps-<m>.
  local lane=$release; case $lane in auto/*|deps/*) lane=${lane/\//-} ;; esac
  if [ -n "$lane" ] && [ -z "$thread" ] && [[ $lane =~ ^[A-Za-z0-9._-]{1,40}$ ]] && [ -f "$GUILDERY_HOME/operating/RELEASE_OFF/$lane" ]; then
    rm -f "$prompt"
    motif=$(sed -n '/[^[:space:]]/{s/^[[:space:]]*//;s/[[:space:]]*$//;p;q}' "$GUILDERY_HOME/operating/RELEASE_OFF/$lane")
    echo "refusing to spawn $role: release $lane en pause (operating/RELEASE_OFF/$lane)${motif:+ : $motif}; wait for the Director to relaunch it, don't retry" >&2
    exit 3
  fi
  local worker=false; if is_worker "$role" "$thread"; then worker=true; fi

  local agent=claude session=${osession:-$id}; [ -z "$cloud" ] || { agent=claude-cloud model=cloud session=""; }
  jq -n --arg id "$id" --arg role "$role" --arg model "$model" --arg mr "$model_role" --arg agent "$agent" \
        --arg cwd "$cwd" --arg title "$title" --arg t "$(now)" \
        --arg from "$resume" --arg thread "$thread" --arg effort "$effort" --argjson scope "$scope" \
        --arg os "$session" --arg otr "$otranscript" --argjson worker "$worker" --arg budget "$budget" \
        --arg alert "$alert" --arg release "$release" \
    '{id:$id, role:$role, agent:$agent, model:$model, model_role:$mr, cwd:$cwd,
      title:$title, scope:$scope, worker:$worker, budget_usd:(if $budget == "" then null else ($budget | tonumber) end),
      status:"running", started_at:$t, pid:null,
      session:(if $os == "" then null else $os end), transcript:(if $otr == "" then null else $otr end)}
     + (if $from == "" then {} else {resumed_from:$from} end)
     + (if $thread == "" then {} else {thread:$thread} end)
     + (if $effort == "" then {} else {effort:$effort} end)
     + (if $release == "" then {} else {release:$release} end)
     + (if $alert == "" then {} else {alert_usd:($alert | tonumber)} end)' > "$SESSIONS/$id.json"
  [ -z "$gate_held" ] || exec 6>&-   # this start is on record: the next spawn_gate sees it
  if [ -n "$cloud" ]; then cloud_start "$id"; return; fi

  # The Director's own Claude Code layer stays out of every session: his
  # ~/.claude/settings.json (hooks, plugins, language, model), ~/.claude/CLAUDE.md
  # and rules, his MCP servers and claude.ai connectors, and the auto-memory that
  # reads and writes ~/.claude/projects/<slug>/memory/. --setting-sources
  # project,local loads only the repository's own settings and CLAUDE.md,
  # --strict-mcp-config no MCP server (none is given), autoMemoryEnabled false
  # no memory. The login stays Claude Code's own (OAuth): --bare would drop it.
  # disableAllHooks true no hook either, the project's own included: the
  # .claude/settings.json of the branch a session runs on (inklyne's) is read
  # from its worktree, so a commit there would run its shell at the next
  # session before any review; its CLAUDE.md and skills are kept.
  local args=(-p --output-format stream-json --verbose --model "$model" --permission-mode bypassPermissions
    --add-dir "$GUILDERY_HOME" --setting-sources project,local --strict-mcp-config
    --settings '{"autoMemoryEnabled": false, "disableAllHooks": true}')
  if [ -n "$effort" ]; then args+=(--effort "$effort"); fi
  if [ -n "$tools_given" ]; then args+=(--tools "$(claude_tools "$tools")"); fi
  if [ -n "$budget" ]; then args+=(--max-budget-usd "$budget"); fi
  if [ -n "$osession" ]; then args+=(--resume "$osession"); else args+=(--session-id "$id"); fi

  # Runner: own process group (setsid) so `stop` can kill the whole tree. The
  # watcher records the transcript and alerts past alert_usd; the budget cap is
  # Claude Code's (--max-budget-usd). The runner outlives a `stop` (its TERM
  # trapped; claude and the watcher take it) so that once claude has exited,
  # stopped or not, _reap stops what the session left running
  # (bin/lib/reap.py), before _finish starts its own followups.
  # No setsid (macOS): perl's POSIX::setsid, then exec, same pid.
  local detach=(setsid); command -v setsid >/dev/null || detach=(perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV')
  GUILDERY_SESSION_ID="$id" "${detach[@]}" bash -c '
    self=$1; id=$2; cwd=$3; prompt=$4; out=$5; err=$6; mark=$7; shift 7
    # Drop inherited descriptors: a spawning session (the governor) would
    # otherwise pass its own files down. No /proc (macOS): /dev/fd.
    fds=/proc/self/fd; [ -d "$fds" ] || fds=/dev/fd
    for fd in "$fds"/*; do n=${fd##*/}; [ "$n" -gt 2 ] 2>/dev/null && eval "exec $n>&-" 2>/dev/null; done
    trap : TERM
    rc=1
    if cd "$cwd"; then
      claude "$@" < "$prompt" > "$out" 2> "$err" & pid=$!
      "$self" _watch "$id" "$pid" &
      wait "$pid"; rc=$?
      while kill -0 "$pid" 2>/dev/null; do wait "$pid"; rc=$?; done   # a trapped TERM cut the wait short
    fi
    "$self" _reap "$id" "$$"
    [ -z "$mark" ] || rm -f "$mark/$$"   # its place in the global pool, freed before the followups
    "$self" _finish "$id" "$rc"
  ' _ "$(readlink -f "$0")" "$id" "$cwd" "$prompt" "$LOGS/$id.jsonl" "$LOGS/$id.err" "$pool_mark" "${args[@]}" \
    </dev/null >/dev/null 2>&1 9>&- &
  [ -z "$pool_mark" ] || mv -f "$pool_mark/$$" "$pool_mark/$!"
  update "$id" --argjson pid "$!" '.pid = $pid'
  echo "$id"
}

# `claude --cloud "<task>"` starts a cloud session only from a terminal
# (« interactive only » with -p, « requires an interactive terminal » without
# one): under a pty it prints the session's View: URL and exits within
# seconds (measured 2026-10-22, Claude Code 2.1.305). The task is the session's
# first message, verbatim: one argument, so ~120 kB at most. A folder Claude
# Code doesn't trust stops it on a dialog: refused, never answered here (inklyne's
# worktrees inherit the trust of the checkout). A branch missing on GitHub
# would start the session elsewhere: refused too.
cloud_launch() { # cwd prompt-file → "<session id> <url>"; the CLI's text on stderr
  python3 - "$1" "$2" <<'PY'
import os, pty, re, select, signal, sys, time
cwd, pfile = sys.argv[1], sys.argv[2]
prompt = open(pfile, encoding="utf-8").read()
if len(prompt.encode()) > 120_000:
    sys.exit(f"prompt of {len(prompt.encode())} bytes: over the 120 kB one argument holds")
pid, fd = pty.fork()
if pid == 0:
    try:
        os.chdir(cwd)
        os.execvp("claude", ["claude", "--cloud", prompt])
    finally:
        os._exit(127)
ansi = re.compile(rb"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b[]P][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[()][A-Z0-9]")
buf, end, url, why = b"", time.time() + 120, None, ""
while time.time() < end:
    if select.select([fd], [], [], 0.5)[0]:
        try:
            chunk = os.read(fd, 65536)
        except OSError:   # EIO: the CLI has exited
            chunk = b""
        if not chunk:
            break
        buf += chunk
    text = ansi.sub(b" ", buf).decode("utf-8", "replace")
    if "trust this folder" in text:
        why = f"{cwd} is not a folder Claude Code trusts: open claude there once and trust it"
        break
    if url is None and (m := re.search(r"https://claude\.ai/code/((?:session|cse)_[A-Za-z0-9]+)", text)):
        url, end = m, min(end, time.time() + 15)   # the CLI's last lines, then it exits
try:
    os.kill(pid, signal.SIGKILL)
except ProcessLookupError:
    pass
os.waitpid(pid, 0)
lines = []
for line in ansi.sub(b" ", buf).decode("utf-8", "replace").replace("\r", "\n").split("\n"):
    line = " ".join(line.split())
    if line and line not in lines:
        lines.append(line)
print("\n".join(lines), file=sys.stderr)
text = "\n".join(lines)
if not why and (m := re.search(r"Branch \S+ is not on GitHub", text)):
    why = f"{m[0]}: the session started elsewhere" + (f", archive it: {url[0]}" if url else "")
if why or not url:
    sys.exit(why or "no cloud session URL in the CLI's output")
print(url[1], url[0])
PY
}

# spawn --cloud, once the record is written: the session started from its cwd
# (the builder's worktree, its branch pushed), the record completed (session,
# URL, branch; the URL in `result` while it runs, what the console shows), and
# its watcher detached. Exit 1 if the CLI started nothing: the record ends failed.
cloud_start() { # id
  local id=$1 f="$SESSIONS/$1.json" cwd branch out sid url
  cwd=$(jq -r .cwd "$f")
  branch=$(git -C "$cwd" symbolic-ref -q --short HEAD 2>/dev/null) || branch=""
  if ! out=$(cloud_launch "$cwd" "$SESSIONS/$id.prompt.md" 2>>"$LOGS/$id.err"); then
    update "$id" --arg t "$(now)" --arg r "cloud launch failed: $(tail -n 2 "$LOGS/$id.err" | tr '\n' ' ' | cut -c1-400)" \
      '.status = "failed" | .ended_at = $t | .result = $r'
    echo "spawn of $(jq -r .role "$f") failed: claude --cloud started no session ($LOGS/$id.err)" >&2
    exit 1
  fi
  read -r sid url <<<"$out"
  update "$id" --arg s "$sid" --arg u "$url" --arg b "$branch" \
    '.session = $s | .cloud_url = $u | .where = "cloud" | .cloud_open = true | .result = "En cloud : \($u)"
     | if $b == "" then . else .branch = $b end'
  local detach=(setsid); command -v setsid >/dev/null || detach=(perl -MPOSIX -e 'POSIX::setsid(); exec @ARGV')
  GUILDERY_SESSION_ID="$id" "${detach[@]}" "$(readlink -f "$0")" _cloudwatch "$id" \
    </dev/null >>"$LOGS/$id.err" 2>&1 6>&- 7>&- 9>&- &
  update "$id" --argjson pid "$!" '.pid = $pid'
  echo "$id"
}

# A cloud builder's end, read on GitHub (REST) every CLOUD_POLL_S by this
# watcher, the record's pid (bin/guildery reconcile: a watcher gone is a lost
# record, the cloud session goes on): its branch's open PR labelled
# pr:ready-for-review → done, taken out of draft here (the cloud's GitHub proxy
# refuses GraphQL, so `gh pr ready` there), then its worktree, left at the launch
# commit, follows origin/<branch> (follow_origin, fast-forward only: diverged,
# left to bin/sweep) and the review starts as for a local builder (auto_review);
# a comment whose first line starts with BLOCKED on its issue (or, with none,
# on that PR) since the start → done, its text the result;
# neither after CLOUD_TIMEOUT_S → failed. A gh error waits for the next poll.
cmd__cloudwatch() { # internal: id
  local id=$1 f="$SESSIONS/$1.json" t0 since branch issue on pr draft ready blocked status result
  t0=$(date -d "$(jq -r .started_at "$f")" +%s); since=$(date -u -d "@$t0" +%FT%TZ)
  branch=$(jq -r '.branch // empty' "$f")
  issue=$(jq -r '[(.scope.items // [])[] | select(test("^issue-[0-9]+$")) | ltrimstr("issue-")] | first // empty' "$f")
  while :; do
    [ "$(jq -r .status "$f")" = running ] || return 0   # stopped meanwhile
    pr="" draft="" ready="" blocked=""
    if [ -n "$branch" ]; then
      read -r pr draft ready < <(gh api "repos/$INKLYNE_REPO/pulls?head=${INKLYNE_REPO%%/*}:$branch&state=open" \
        --jq '.[0] | select(.) | "\(.number) \(.draft) \([.labels[].name] | index("pr:ready-for-review") != null)"' || true) || true
    fi
    on=${issue:-$pr}
    if [ -n "$on" ]; then
      blocked=$(gh api "repos/$INKLYNE_REPO/issues/$on/comments?since=$since&per_page=100" \
        --jq '[.[] | select(.body | test("^\\s*BLOCKED"))] | last | .body // empty' || true)
    fi
    if [ "$ready" = true ]; then
      status=done result="PR #$pr prête (pr:ready-for-review)"
      if [ "$draft" = true ] && ! gh pr ready "$pr" -R "$INKLYNE_REPO" >/dev/null; then
        result+=", encore en brouillon : gh pr ready a échoué"
      fi
      break
    elif [ -n "$blocked" ]; then status=done result=$blocked; break
    elif [ $(( $(date +%s) - t0 )) -ge "$CLOUD_TIMEOUT_S" ]; then
      status=failed result="Aucune PR prête ni BLOCKED après $(( CLOUD_TIMEOUT_S / 60 )) min : la session cloud continue peut-être, $(jq -r '.cloud_url // ""' "$f")"
      break
    fi
    sleep "$CLOUD_POLL_S"
  done
  # A ready PR or BLOCKED: the session reported its end and stopped by itself.
  update "$id" --arg s "$status" --arg t "$(now)" --arg r "$result" \
    'if .status == "running" then .status = $s | .ended_at = $t | .result = ($r | .[0:2000])
       | if $s == "done" then .cloud_open = false else . end else . end'
  [ "$status" != failed ] || [ "$(jq -r .status "$f")" != failed ] || cloud_open_notice "$id" "délai de $(( CLOUD_TIMEOUT_S / 60 )) min sans PR prête ni BLOCKED" >&2
  if [ "$ready" = true ] && [ "$(jq -r .status "$f")" = done ]; then
    local err
    if err=$(follow_origin "$(jq -r .cwd "$f")" "$branch" 2>&1); then auto_review "$id" </dev/null >>"$LOGS/tick.log" 2>&1
    else echo "$(date -Iseconds) review.auto: build ${id:0:8} ($branch): $err: no review, left to bin/sweep" >>"$LOGS/tick.log"; fi
  fi
}

# The Director's message to a cloud session: queued into it by Claude Code
# (`claude -p --cloud <session>`, which returns at once), whether a turn runs
# or not; a copy in runtime/tell/<session>/sent/. The session works again and
# nobody watches its end: its branch is held (cloud_open) until `archived`.
tell_cloud() { # id message
  local id=$1 key at out; key=$(key_of "$1"); at=$(now)
  out=$(printf 'The Director wrote to you from the console (%s). Act on it, then end with a short answer to him (French, plain).\n\n%s\n' "$at" "$2" |
        claude -p --cloud "$key" --output-format json 2>&1) && jq -e '.ok == true' <<<"$out" >/dev/null ||
    { echo "cloud session $key: message not sent: $(tr '\n' ' ' <<<"$out" | cut -c1-300)" >&2; exit 1; }
  update "$id" '.cloud_open = true'
  mkdir -p "$TELL/$key/sent"
  printf -- '---\nfrom: director\nat: %s\nto: %s\n---\n%s\n' "$at" "$id" "$2" > "$TELL/$key/sent/$(date +%Y%m%dT%H%M%S%N).md"
  echo "queued $key"
}

# Where a run's session and transcript come from: a Claude Code run's
# stream-json, its `system` init event; an omp run's json mode (the records
# started before proposal 2026-10-31-d14), its first `session` event.
learn_session() { # id: record .session and .transcript once the run has started
  local f="$SESSIONS/$1.json" out="$LOGS/$1.jsonl" sid tr
  [ -z "$(jq -r '.transcript // empty' "$f")" ] || return 0
  if [ "$(jq -r '.agent // ""' "$f")" = omp ]; then
    sid=$(jq -R -r 'fromjson? | select(.type == "session") | .id' "$out" 2>/dev/null | head -n 1)
    [ -n "$sid" ] || return 0
    tr=$(ls "$OMP_DIR"/sessions/*/*_"$sid".jsonl 2>/dev/null | head -n 1 || true)
  else
    sid=$(jq -R -r 'fromjson? | objects | select(.type == "system" and .subtype == "init") | .session_id // empty' "$out" 2>/dev/null | head -n 1)
    [ -n "$sid" ] || return 0
    tr=$(claude_transcript "$sid")
  fi
  update "$1" --arg s "$sid" --arg tr "$tr" '.session = $s | .transcript = (if $tr == "" then null else $tr end)'
}

# What a run cost and said, as one object for _finish: {cost, turns, error,
# capped (stopped at its budget cap), result, usage}. usage: its tokens
# (UsageView of console2/contract/consumption.ts), per model too; null when no
# message carries one (absent, never zero).
# An omp run (a record started before proposal 2026-10-31-d14), from its events:
# the main agent's assistant messages.
run_summary_omp() { # events file
  jq -R -n 'def sum(f): [.[] | f // 0] | add // 0;
    [inputs | fromjson?] as $e
    | [$e[] | select(.type == "message_end" and .message.role == "assistant") | .message] as $a
    | ($a | last) as $m
    | ($a | sum(.usage.cost.total)) as $cost
    | ([$e[] | select(.type == "turn_end")] | length) as $turns
    | [$a[] | select((.usage | type) == "object")] as $u
    | {cost: $cost, turns: $turns, capped: false,
       error: (($m.stopReason // "") == "error"),
       result: (if $m == null then ""
                elif $m.stopReason == "error" then ($m.errorMessage // "error")
                else ([$m.content[]? | select(.type == "text") | .text] | join("\n")) end),
       usage: (if $u == [] then null else
         {in: ($u | sum(.usage.input)), out: ($u | sum(.usage.output)),
          cacheRead: ($u | sum(.usage.cacheRead)), cacheWrite: ($u | sum(.usage.cacheWrite)),
          costUsd: $cost, turns: $turns,
          models: ([$u[] | select((.model | type) == "string")] | group_by(.model)
                   | map({key: .[0].model, value: {costUsd: sum(.usage.cost.total), in: sum(.usage.input), out: sum(.usage.output)}})
                   | from_entries)}
         | if .models == {} then del(.models) else . end end)}' "$1" 2>/dev/null \
    || echo '{"cost":0,"turns":0,"capped":false,"error":true,"result":""}'
}

# A Claude Code run, from its stream-json: its `result` event gives the cost
# (total_cost_usd), the turns (none when no model answered: modelUsage empty, a
# launch that died), the error, the budget cap (subtype error_max_budget_usd)
# and what it said; usage from its modelUsage (every model, subagents
# included). Without a result (the run was killed), its assistant messages
# priced from MODEL_PRICES. cost_est: those messages' price, what the watcher
# reads while the run goes (the main agent's messages: a subagent's are not in
# the stream).
run_summary_claude() { # events file
  jq -R -n --argjson p "$MODEL_PRICES" 'def n: . // 0;
    def price: .message.usage as $x | ($p[.message.model] // $p[.message.model | sub("-[0-9]{8}$"; "")] // $p["*"]) as $q
      | ($x.cache_creation.ephemeral_1h_input_tokens | n) as $w1
      | (($x.input_tokens | n) * $q.in + ($x.output_tokens | n) * $q.out + ($x.cache_read_input_tokens | n) * $q.cacheRead
         + (($x.cache_creation_input_tokens | n) - $w1) * $q.cacheWrite5m + $w1 * $q.cacheWrite1h) / 1e6;
    def tok(f): [.[] | f | n] | add // 0;
    [inputs | fromjson? | objects] as $e
    | ([$e[] | select(.type == "result")] | last) as $r
    | [$e[] | select(.type == "assistant" and (.message.usage | type) == "object" and .message.model != "<synthetic>")]
      | group_by(.message.id) | map(last) as $u   # one per API message: stream-json repeats it per content block
    | ($u | map(price) | add // 0) as $est
    | ([$e[] | select(.type == "assistant" and .parent_tool_use_id == null)] | last) as $m
    | ($r.modelUsage // {}) as $mu
    | (if $r == null then ($u | length) elif ($r | has("modelUsage")) and $mu == {} then 0 else ($r.num_turns | n) end) as $turns
    | (if $r == null then $est else ($r.total_cost_usd | n) end) as $cost
    | {cost: $cost, cost_est: $est, turns: $turns,
       error: ($r.is_error == true), capped: ($r.subtype == "error_max_budget_usd"),
       result: (if $r == null then ([$m.message.content[]? | select(.type == "text") | .text] | join("\n"))
                else ($r.result // ($r.errors // [] | map(tostring) | join("\n"))) end),
       usage: (if $mu != {} then
         {in: ($mu | tok(.inputTokens)), out: ($mu | tok(.outputTokens)),
          cacheRead: ($mu | tok(.cacheReadInputTokens)), cacheWrite: ($mu | tok(.cacheCreationInputTokens)),
          costUsd: $cost, turns: $turns,
          models: ($mu | map_values({costUsd: (.costUSD | n), in: (.inputTokens | n), out: (.outputTokens | n)}))}
        elif $u != [] then
         {in: ($u | tok(.message.usage.input_tokens)), out: ($u | tok(.message.usage.output_tokens)),
          cacheRead: ($u | tok(.message.usage.cache_read_input_tokens)),
          cacheWrite: ($u | tok(.message.usage.cache_creation_input_tokens)),
          costUsd: $cost, turns: $turns,
          models: ($u | group_by(.message.model) | map({key: .[0].message.model, value:
                   {costUsd: (map(price) | add), in: tok(.message.usage.input_tokens), out: tok(.message.usage.output_tokens)}})
                   | from_entries)}
        else null end)}' "$1" 2>/dev/null \
    || echo '{"cost":0,"cost_est":0,"turns":0,"capped":false,"error":true,"result":""}'
}

cmd__watch() { # internal: id pid, run next to claude by the runner
  local id=$1 pid=$2 f="$SESSIONS/$1.json" alert cost
  # A builder's alert (alert_usd) is told once, from the cost estimated on the
  # stream; the run goes on. The cap (budget_usd) is Claude Code's own.
  alert=$(jq -r 'if .budget_alert then empty else (.alert_usd // empty) end' "$f")
  while kill -0 "$pid" 2>/dev/null; do
    learn_session "$id"
    if [ -n "$alert" ]; then
      cost=$(run_summary_claude "$LOGS/$id.jsonl" | jq -r .cost_est)
      if jq -n -e --argjson c "$cost" --argjson a "$alert" '$c > $a' >/dev/null; then
        update "$id" --argjson c "$cost" '.budget_alert = $c'
        alert_governor "$id" "$cost" || true   # the watcher keeps watching the run
        alert=""
      fi
    fi
    # Every second until the transcript is known (the console reads the live
    # session in it), then every 10 s.
    if [ -n "$(jq -r '.transcript // empty' "$f")" ]; then sleep 10; else sleep 1; fi
  done
}

# A builder past its alert: one mail to the governor, who decides; the run goes
# on until it ends or reaches its safety stop (budget_usd), if any.
alert_governor() { # id cost
  local box="$MAILBOXES/governor" name
  name="$(date -u +%Y%m%dT%H%M%S)-budget-alert-${1:0:8}.md"
  mkdir -p "$box"
  jq -r --argjson c "$2" --arg at "$(now)" '
    def usd: . * 100 | round / 100 | tostring | . + " $";
    "---\nfrom: budget\nat: \($at)\n---\n"
    + "\(.role) (session \(.id[0:8])\((.scope.items // []) | if . == [] then "" else ", " + join(", ") end))"
    + " a passé \(.alert_usd | usd), à \($c | usd) ; continue sauf si tu le stoppes (`bin/guildery stop \(.id[0:8])`)."
    + (if .budget_usd then " Arrêt de sécurité à \(.budget_usd | usd)." else " Aucun arrêt de sécurité." end)' \
    "$SESSIONS/$1.json" > "$box/.$name.part"
  mv "$box/.$name.part" "$box/$name"
}

# A governor conversation turn stopped by its cap (improve-2026-10-22-g1): its
# messages stay in bridge/inbox/to-governor/, in the tick's seen list, so no
# turn takes them again; one mail hands the reply it owes to the next ops run
# (governor.md § Ops runs). None once it filed them (its reply came first).
cut_turn_governor() { # id thread
  local f="$SESSIONS/$1.json" box="$MAILBOXES/governor" name m mid ch
  local -a msgs
  jq -e '.budget_exceeded' "$f" >/dev/null || return 0
  mapfile -t msgs < <(grep -lx "thread: $2" "$INBOX"/to-governor/*.md 2>/dev/null | xargs -r ls -tr)
  [ ${#msgs[@]} -gt 0 ] || return 0
  name="$(date -u +%Y%m%dT%H%M%S)-turn-cut-${1:0:8}.md"
  mkdir -p "$box"
  {
    jq -r --arg at "$(now)" --arg th "$2" '
      def usd: . * 100 | round / 100 | tostring | . + " $";
      "---\nfrom: budget\nat: \($at)\n---\n"
      + "Tour de conversation du gouverneur coupé à son plafond, ses messages pas encore rangés : session \(.id)"
      + " (\(.budget_exceeded | usd) sur \(.budget_usd | usd)), fil `\($th)`. Sa réponse est due, sauf si elle est"
      + " déjà dans bridge/outbox/ (governor.md § Ops runs). Ses messages, encore dans la boîte :"' "$f"
    for m in "${msgs[@]}"; do
      mid=$(awk 'NR==1 && !/^---/ {exit} NR>1 && /^---/ {exit} $1 == "message_id:" {print $2; exit}' "$m")
      ch=""; ! grep -qm1 '^channel:[[:space:]]*console' "$m" || ch=", channel: console"
      printf -- '- `%s` (message_id: %s%s)\n' "${m#"$GUILDERY_HOME"/}" "${mid:-?}" "$ch"
    done
  } > "$box/.$name.part"
  mv "$box/.$name.part" "$box/$name"
}

# What the session left running (detached servers, make qa, an MCP server) is
# stopped: bin/lib/reap.py, one session.reaped event per process killed.
cmd__reap() { # internal: id runner-pid, called by the runner once claude has exited
  python3 "$(dirname "$(readlink -f "$0")")/lib/reap.py" "$1" "$2" "$(jq -r '.role // ""' "$SESSIONS/$1.json")" \
    >>"$LOGS/$1.err" 2>&1 || true
}

# internal: called by the runner when claude exits; a record `agent: omp` (its
# run started before proposal 2026-10-31-d14) is closed from omp's events.
cmd__finish() {
  local id=$1 rc=$2 f="$SESSIONS/$1.json" cur role agent
  cur=$(jq -r .status "$f")
  role=$(jq -r .role "$f")
  [ "$cur" = stopped ] && return 0
  local status=done; [ "$rc" = 0 ] || status=failed
  agent=$(jq -r '.agent // ""' "$f")
  if [ "$agent" = claude ] || [ "$agent" = omp ]; then
    learn_session "$id"
    local r; r=$("run_summary_$agent" "$LOGS/$id.jsonl")
    update "$id" --arg s "$status" --arg t "$(now)" --argjson rc "$rc" --argjson r "$r" '
      (if $r.capped then .budget_exceeded = $r.cost else . end)
      | .status = (if $r.error or .budget_exceeded then "failed" else $s end) | .ended_at = $t | .exit_code = $rc
      | .cost_usd = $r.cost | .turns = $r.turns
      | if $r.usage then .usage = $r.usage else . end
      | .result = ((if .budget_exceeded then "Stopped: budget cap reached ($\(.budget_exceeded * 100 | round / 100) of $\(.budget_usd)). " else "" end)
                   + $r.result | .[0:2000])'
    context "$id"
  elif jq -e . "$LOGS/$id.json" >/dev/null 2>&1; then
    # A Claude Code run started before the omp cutover (2026-10-02), ending now.
    update "$id" --arg s "$status" --arg t "$(now)" --argjson rc "$rc" --slurpfile r "$LOGS/$id.json" '
      .status = (if $r[0].is_error then "failed" else $s end) | .ended_at = $t | .exit_code = $rc
      | .cost_usd = ($r[0].total_cost_usd // 0) | .turns = $r[0].num_turns
      | ($r[0].usage | if type == "object" then
          {in: (.input_tokens // 0), out: (.output_tokens // 0),
           cacheRead: (.cache_read_input_tokens // 0), cacheWrite: (.cache_creation_input_tokens // 0),
           costUsd: ($r[0].total_cost_usd // 0)}
          + ($r[0].num_turns | if type == "number" then {turns: .} else {} end)
        else null end) as $use
      | if $use then .usage = $use else . end
      | .result = (($r[0].result // "") | .[0:2000])'
  else
    update "$id" --arg s "$status" --arg t "$(now)" --argjson rc "$rc" \
      '.status = $s | .ended_at = $t | .exit_code = $rc'
  fi
  local thread; thread=$(jq -r '.thread // empty' "$f")
  [ -z "$thread" ] || warn_context "$id" "$thread"
  [ "$role" != governor ] || [ -z "$thread" ] || cut_turn_governor "$id" "$thread" || true
  deliver "$id"
  # The Director is waiting on the reply (governor, a department head, a
  # committee): post or file it now, not at the next 15-min tick (and pick up
  # messages that arrived while it ran).
  if [ "$role" = governor ] || [[ $role == dept-* ]] || [ "$role" = committee ]; then
    "$(dirname "$(readlink -f "$0")")/tick" --followup || true
  fi
  # A builder done: its release PR's review starts now, in the background.
  if is_build "$role" && [ "$(jq -r .status "$f")" = done ]; then
    auto_review "$id" </dev/null >>"$LOGS/tick.log" 2>&1 &
  fi
}

# A builder that ended done in a worktree of bin/build (improve-2026-10-04-d47):
# its open PR onto release/* gets `bin/pr-review` now, not after the next sweep
# pass and a governor wake. Only when no Guildery review is newer than the PR's
# last commit, no session runs in the worktree (review-<pr>, a builder resumed
# by a tell), fewer than DRIVE_MAX_WORKERS chantiers run and the machine keeps
# up (machine_saturation, guildery.conf). Anything else (no PR, cap full, gh error, spawn
# refused) starts nothing: bin/sweep and the governor stay the fallback. One
# check at a time (runtime/auto-review.lock): two builders ending together
# don't both take the last slot. tick.log says what it did; a start is also a
# review.auto event.
auto_review() { # id (run in the background, its output to tick.log)
  local id=$1 f="$SESSIONS/$1.json" root="$INKLYNE_DIR/.claude/worktrees/" wt branch
  wt=$(jq -r '.cwd // ""' "$f") || return 0
  wt=${wt%/}
  [[ $wt == "$root"?* ]] || return 0
  branch=${wt#"$root"}
  note() { echo "$(date -Iseconds) review.auto: build ${id:0:8} ($branch): $*"; }
  exec 7>"$RUNTIME/auto-review.lock"
  flock -w 120 7 || { note "lock busy, left to bin/sweep"; return 0; }
  local workers sat
  workers=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + |
    jq -s '[.[] | select(.status == "running" and .worker == true)] | length') || { note "sessions unreadable"; return 0; }
  [ "$workers" -lt "$DRIVE_MAX_WORKERS" ] || { note "cap full ($workers/$DRIVE_MAX_WORKERS chantiers), left to bin/sweep"; return 0; }
  sat=$(machine_saturation)
  [ -z "$sat" ] || { note "machine saturée ($sat), left to bin/sweep"; return 0; }
  local pr dates commit_at review_at
  pr=$(gh pr list -R "$INKLYNE_REPO" --head "$branch" --state open --json number,baseRefName \
    --jq '[.[] | select(.baseRefName | startswith("release/")) | .number] | first // empty') ||
    { note "gh pr list failed, left to bin/sweep"; return 0; }
  [ -n "$pr" ] || { note "no open PR onto release/*"; return 0; }
  dates=$(gh pr view "$pr" -R "$INKLYNE_REPO" --json commits,comments --jq '
    [(.commits[-1].committedDate // "-"),
     ([.comments[] | select(.body | test("^\\s*#*\\s*Guildery review"; "i")) | .createdAt] | last // "-")] | join(" ")') ||
    { note "gh pr view $pr failed, left to bin/sweep"; return 0; }
  read -r commit_at review_at <<<"$dates"
  [ "${commit_at:--}" != - ] || { note "PR #$pr has no commit"; return 0; }
  if [ "${review_at:--}" != - ] &&
     [ "$(date -d "$review_at" +%s 2>/dev/null || echo 0)" -ge "$(date -d "$commit_at" +%s 2>/dev/null || echo 0)" ]; then
    note "PR #$pr already reviewed since its last commit"; return 0
  fi
  local busy
  busy=$(find "$SESSIONS" -maxdepth 1 -name '*.json' -exec cat {} + | jq -rs --arg r "review-$pr" --arg wt "$wt" '
    [.[] | select(.status == "running" and (.role == $r or ((.cwd // "") | rtrimstr("/")) == $wt)) | "\(.role) \(.id[0:8])"] | join(", ")') ||
    { note "sessions unreadable"; return 0; }
  [ -z "$busy" ] || { note "PR #$pr: $busy running in the worktree"; return 0; }
  local out sid
  if ! out=$("$(dirname "$(readlink -f "$0")")/pr-review" "$pr" 2>&1 7>&-); then
    note "bin/pr-review $pr refused, left to bin/sweep: $(tail -n 1 <<<"$out")"; return 0
  fi
  sid=$(tail -n 1 <<<"$out")
  note "PR #$pr unreviewed since $commit_at: bin/pr-review $pr → review-$pr ${sid:0:8}"
  mkdir -p "$GUILDERY_HOME/memory/log/events"
  jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --argjson pr "$pr" --arg branch "$branch" \
    --arg build "$id" --arg session "$sid" --arg commit_at "$commit_at" \
    '{ts: $ts, kind: "review.auto", pr: $pr, branch: $branch, build: $build, session: $session, commit_at: $commit_at}' \
    >> "$GUILDERY_HOME/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
}

# How full the context was at the last turn: what the next resume re-reads.
# A Claude Code run: the main agent's last message in its stream-json, the
# window from its result's modelUsage (null without one). An omp run: its
# session file (main agent only: subagents have their own), the window from
# omp's model catalog.
context() { # id
  local f="$SESSIONS/$1.json" tr last win
  if [ "$(jq -r '.agent // ""' "$f")" = claude ]; then
    last=$(jq -c -R -n '[inputs | fromjson? | objects] as $e
      | ([$e[] | select(.type == "assistant" and .parent_tool_use_id == null and .message.model != "<synthetic>"
                        and (.message.usage | type) == "object")] | last) as $m
      | if $m == null then empty else
          ([$e[] | select(.type == "result")] | last | .modelUsage // {}) as $mu
          | $m.message.model as $id
          | {tokens: ($m.message.usage | (.input_tokens // 0) + (.cache_read_input_tokens // 0)
                                        + (.cache_creation_input_tokens // 0) + (.output_tokens // 0)),
             model: $id,
             window: ($mu[$id].contextWindow
                      // ([$mu | to_entries[] | .key as $k | select(($k | startswith($id)) or ($id | startswith($k))) | .value.contextWindow] | first)
                      // null)} end' "$LOGS/$1.jsonl" 2>/dev/null) || last=""
    [ -n "$last" ] || return 0
    update "$1" --argjson l "$last" '.context_tokens = $l.tokens | .model_id = ($l.model // .model) | .context_window = $l.window'
    return 0
  fi
  tr=$(jq -r '.transcript // empty' "$f")
  [ -f "$tr" ] || return 0
  last=$(jq -c -n '[inputs | select(.type == "message" and .message.role == "assistant") | .message] | last // empty
    | {tokens: (.usage | (.input // 0) + (.cacheRead // 0) + (.cacheWrite // 0) + (.output // 0)), model, provider}' "$tr")
  [ -n "$last" ] || return 0
  win=$(omp models "$(jq -r '.provider // ""' <<<"$last")" --json 2>/dev/null \
    | jq --arg m "$(jq -r .model <<<"$last")" 'first(.. | objects | select(.id? == $m and has("contextWindow")) | .contextWindow) // null' 2>/dev/null || echo null)
  update "$1" --argjson l "$last" --argjson w "${win:-null}" \
    '.context_tokens = $l.tokens | .model_id = ($l.model // .model) | .context_window = $w'
}

# Past CONTEXT_WARN_PCT, tell the Director once, in the conversation itself.
warn_context() { # id thread
  local s="$SESSIONS/$1.json" thread=$2 pct prev=0 from model ctx win channel f
  ctx=$(jq -r '.context_tokens // 0' "$s"); win=$(jq -r '.context_window // 0' "$s")
  [ "$win" -gt 0 ] 2>/dev/null || return 0
  pct=$(( ctx * 100 / win ))
  from=$(jq -r '.resumed_from // empty' "$s")
  if [ -n "$from" ] && [ -f "$SESSIONS/$from.json" ]; then
    prev=$(jq -r 'if (.context_window // 0) > 0 then ((.context_tokens // 0) * 100 / .context_window | floor) else 0 end' "$SESSIONS/$from.json")
  fi
  [ "$pct" -ge "$CONTEXT_WARN_PCT" ] && [ "$prev" -lt "$CONTEXT_WARN_PCT" ] || return 0
  model=$(jq -r '.model_id // .model' "$s")
  # Same channel as the conversation: a console thread stays in the console.
  f=$(grep -l "^thread: $thread\$" "$INBOX"/processed/*.md 2>/dev/null | xargs -r ls -t | head -n 1 || true)
  channel=""; [ -n "$f" ] && grep -qm1 '^channel:[[:space:]]*console' "$f" && channel=$'channel: console\n'
  mkdir -p "$OUTBOX"
  {
    printf -- '---\nfrom: guildery\nthread: %s\n%sping: false\ncontext: %s\n---\n' "$thread" "$channel" "$pct"
    printf '⚠️ Cette conversation remplit %s %% du contexte de %s (%sk sur %sk tokens) : chaque réponse relit tout cet historique, elle devient plus lente et plus chère. ' \
      "$pct" "$model" "$(( ctx / 1000 ))" "$(( win / 1000 ))"
    if [ -n "$channel" ]; then printf 'Démarre une nouvelle conversation (＋ Nouvelle conversation).\n'
    else printf 'Démarre une nouvelle conversation : ＋ dans la console, ou écris `/new` ici.\n'; fi
  } > "$OUTBOX/$(date -u +%Y%m%dT%H%M%S)-context-warning.md"
}

# The Director's messages to a session (console « Écris à cette session »),
# queued per session in runtime/tell/<key>/ while one of its runs goes,
# delivered as one resume when none does. Under the key's lock, so a message
# arriving as a run ends is either seen by that run's deliver or delivers itself.
# A cloud session takes it at once (tell_cloud).
cmd_tell() {
  local id; id=$(resolve "${1:?id required}"); shift
  [ "${1:-}" != -- ] || shift
  local msg="$*"
  [ -n "${msg//[[:space:]]/}" ] || { echo "empty message" >&2; exit 2; }
  [ -z "$(jq -r '.thread // empty' "$SESSIONS/$id.json")" ] ||
    { echo "a conversation turn: answer it in its conversation" >&2; exit 2; }
  if [ "$(jq -r '.agent // ""' "$SESSIONS/$id.json")" = claude-cloud ]; then tell_cloud "$id" "$msg"; return; fi
  local key; key=$(key_of "$id"); mkdir -p "$TELL/$key"
  (
    flock 8
    printf -- '---\nfrom: director\nat: %s\nto: %s\n---\n%s\n' "$(now)" "$id" "$msg" > "$TELL/$key/$(date +%Y%m%dT%H%M%S%N).md"
    if [ -n "$(running_on "$key")" ]; then echo "queued $key"; else deliver_locked "$key"; fi
  ) 8>"$TELL/$key.lock"
}

deliver() { # id: after a run ends, resume its session with what waits
  local key; key=$(key_of "$1")
  compgen -G "$TELL/$key/*.md" >/dev/null || return 0
  ( flock 8; deliver_locked "$key" ) 8>"$TELL/$key.lock" || true
}

deliver_locked() { # key (lock held): resume the session's latest run with its queued messages
  local key=$1 last p new
  local -a msgs; mapfile -t msgs < <(ls "$TELL/$key"/*.md 2>/dev/null | sort)
  [ ${#msgs[@]} -gt 0 ] || return 0
  [ -z "$(running_on "$key")" ] || return 0
  last=$(jq -r --arg k "$key" 'select((.session // .id) == $k) | "\(.started_at) \(.id)"' "$SESSIONS"/*.json | sort | tail -n 1 | cut -d' ' -f2)
  p=$(mktemp)
  {
    printf 'The Director wrote to you from the console (oldest first). Act on it, then end with a short answer to him (French, plain).\n'
    for m in "${msgs[@]}"; do
      printf '\n## %s\n%s\n' "$(awk '$1 == "at:" {print $2; exit}' "$m")" "$(awk 'NR==1 && /^---/ {fm=1; next} fm && /^---/ {fm=0; next} !fm' "$m")"
    done
  } > "$p"
  # 8>&-: the new run must not inherit (and hold) this key's lock.
  if new=$("$(readlink -f "$0")" spawn "$(jq -r .role "$SESSIONS/$last.json")" --resume "$last" --force --prompt-file "$p" 8>&-); then
    mkdir -p "$TELL/$key/sent"; mv "${msgs[@]}" "$TELL/$key/sent/"
    echo "resumed $new"
  else
    rm -f "$p"; echo "resume of $last failed: messages stay queued" >&2; return 1
  fi
  rm -f "$p"
}

# A cloud session outlives its record when `stop` or the timeout closes it: it
# may still run and write on GitHub (the proxy and its VM's push guard are all
# that hold it), and only archiving it on claude.ai/code cuts it. One mail to
# the governor, who tells the Director now; the same text on the caller's stderr.
cloud_open_notice() { # id why
  local f="$SESSIONS/$1.json" box="$MAILBOXES/governor" role sid url branch text name
  [ "$(jq -r '.cloud_open // false' "$f")" = true ] || return 0
  read -r role sid url branch < <(jq -r '[.role, .id[0:8], (.cloud_url // "(URL inconnue)"), (.branch // "?")] | join(" ")' "$f")
  text=$(printf "La session cloud de %s (%s) reste ouverte : son enregistrement est fermé (%s), pas la session, qui peut encore pousser sa branche %s et écrire sur GitHub. Seul l'archivage la coupe : à archiver sur claude.ai/code, %s. Une fois archivée : \`bin/guildery archived %s\`. D'ici là, sa branche n'est pas relancée (\`bin/guildery tell %s -- …\` pour continuer avec elle)." \
    "$role" "$sid" "$2" "$branch" "$url" "$sid" "$sid")
  name="$(date -u +%Y%m%dT%H%M%S)-cloud-open-$sid.md"
  mkdir -p "$box"
  printf -- '---\nfrom: cloud\nat: %s\n---\n%s\nDis-le au Director maintenant (pas de reply_to) : le lien à archiver est ci-dessus.\n' "$(now)" "$text" > "$box/.$name.part"
  mv "$box/.$name.part" "$box/$name"
  printf '%s\n' "$text"
}

cmd_stop() {
  local id; id=$(resolve "${1:?id required}")
  local pid; pid=$(jq -r '.pid // empty' "$SESSIONS/$id.json")
  update "$id" --arg t "$(now)" '.status = "stopped" | .ended_at = $t'
  if [ -n "$pid" ]; then kill -TERM -- "-$pid" 2>/dev/null || true; fi
  echo "stopped $id"
  cloud_open_notice "$id" "arrêtée par stop" >&2
}

cmd_archived() {
  local id; id=$(resolve "${1:?id required}")
  [ "$(jq -r '.agent // ""' "$SESSIONS/$id.json")" = claude-cloud ] || { echo "$id is not a cloud session" >&2; exit 2; }
  update "$id" '.cloud_open = false'
  echo "archived $id"
}

cmd_logs() {
  local id; id=$(resolve "${1:?id required}")
  jq . "$SESSIONS/$id.json"
  [ -s "$LOGS/$id.err" ] && { echo "--- stderr"; tail -n 50 "$LOGS/$id.err"; }
  return 0
}

# The session a send is made from: GUILDERY_SESSION_ID, else the nearest
# ancestor process's, read in /proc/<pid>/environ as bin/lib/reap.py does (omp's
# Python eval kernel doesn't carry it, its omp parent does: three agent mails
# signed « director », improve-2026-10-17-g2); empty outside any session.
caller_session() {
  [ -z "${GUILDERY_SESSION_ID:-}" ] || { echo "$GUILDERY_SESSION_ID"; return; }
  local pid=$PPID kv k v
  if [ ! -d /proc ]; then   # no /proc (macOS): ps -E prints the environment after the command line
    while [[ $pid =~ ^[0-9]+$ ]] && [ "$pid" -gt 1 ]; do
      kv=$(ps -Eww -o command= -p "$pid" 2>/dev/null) || break
      [[ $kv =~ (^|[[:space:]])GUILDERY_SESSION_ID=([^[:space:]]+) ]] && { echo "${BASH_REMATCH[2]}"; return 0; }
      pid=$(ps -o ppid= -p "$pid" 2>/dev/null | tr -d ' ')
    done
    return 0
  fi
  while [[ $pid =~ ^[0-9]+$ ]] && [ "$pid" -gt 1 ] && [ -r "/proc/$pid/environ" ]; do
    while IFS= read -r -d '' kv; do
      [[ $kv == GUILDERY_SESSION_ID=?* ]] && { echo "${kv#*=}"; return 0; }
    done 2>/dev/null < "/proc/$pid/environ" || true
    k=$pid pid=""
    while read -r kv v; do [ "$kv" != PPid: ] || pid=$v; done 2>/dev/null < "/proc/$k/status" || true
  done
  return 0
}

cmd_send() {
  local to=${1:?agent required}; shift
  if [ "${1:-}" = --thread ]; then shift; send_thread "$to" "${1:?thread id required}" "${@:2}"; return; fi
  # Only the governor's mailbox is read (the tick's gate): any other is a message
  # lost in silence (16 in 9 days, proposal 2026-10-07-d12).
  if [ "$to" != governor ]; then
    echo "refused: nobody reads $to's mailbox — a department: send $to --thread <its conversation or the subject's thread, e.g. proposal-<id>, scope-<x.y.z>>; a session: guildery tell <id> -- …" >&2
    return 2
  fi
  mkdir -p "$MAILBOXES/$to"
  local f sid; f="$MAILBOXES/$to/$(date +%Y%m%dT%H%M%S)-$$.md"; sid=$(caller_session)
  printf -- '---\nfrom: %s\nat: %s\n---\n%s\n' "${sid:-director}" "$(now)" "$*" > "$f"
  echo "$f"
}

# A message to another agent inside a Director conversation (a cadrage: Product
# asks Tech). It goes through the inbox like his, `from:` the sender's
# department, and bin/tick runs that agent's turn in the thread. The answer is a
# reply in the thread, which wakes no one (the Director keeps the tempo) but the
# governor: an answer to it reaches its mailbox (bin/tick step 2b). Past
# THREAD_AGENT_MAX such messages since his last one in the thread: refused, so
# agents can't keep each other going.
# gov-<id> (Director 2026-10-08): the governor's permanent thread with
# department <id>, where it hands the head its slice (governor.md
# § Departments). Only the governor writes there, only to <id>; the count runs
# since his last message or the Paris day's start, up to GOV_THREAD_MAX.
send_thread() {
  local to=$1 thread=$2; shift 2
  local sid; sid=$(caller_session)
  local from=${sid:-director} rec="$SESSIONS/${sid:-none}.json"
  [ -f "$rec" ] && from=$(jq -r 'if .role == "governor" then "governor" else (.scope.dept // "?") end' "$rec")
  jq -e --arg id "$to" 'any(.departments[]; .id == $id)' "$ROSTER" >/dev/null || { echo "unknown agent: $to" >&2; return 2; }
  [ "$to" != "$from" ] || { echo "refused: a message to yourself" >&2; return 2; }
  [[ $thread =~ ^[a-z]+-[A-Za-z0-9._-]{1,60}$ ]] || { echo "invalid thread: $thread" >&2; return 2; }
  [ -n "$*" ] || { echo "empty message" >&2; return 2; }
  local since=0 max=${THREAD_AGENT_MAX:-6} window="since the Director's last one" cap=THREAD_AGENT_MAX
  if [[ $thread == gov-* ]]; then
    [ "$from" = governor ] && [ "$thread" = "gov-$to" ] ||
      { echo "refused: $thread is the governor's thread with ${thread#gov-}: only the governor writes there, to ${thread#gov-}" >&2; return 2; }
    since=$(TZ=Europe/Paris date -d 'today 00:00' +%s) max=${GOV_THREAD_MAX:-12} window="today (Paris) since the Director's last one" cap=GOV_THREAD_MAX
  fi
  local n=0 f fr
  while read -r f; do
    [ "$(stat -c %Y "$f")" -ge "$since" ] || continue
    fr=$(awk 'NR==1 && !/^---/ {exit} NR>1 && /^---/ {exit} $1 == "from:" {print $2; exit}' "$f")
    if [ -z "$fr" ] || [ "$fr" = director ]; then n=0; else n=$((n + 1)); fi
  done < <(grep -lx "thread: $thread" "$INBOX"/*.md "$INBOX"/processed/*.md "$INBOX"/to-*/*.md 2>/dev/null | xargs -r ls -tr)
  [ "$n" -lt "$max" ] ||
    { echo "refused: $n agent messages in $thread $window ($cap)" >&2; return 3; }
  local stamp; stamp=$(date -u +%Y%m%dT%H%M%S)
  f="$INBOX/$stamp-$from-to-$to-$$.md"
  printf -- '---\nfrom: %s\nto: %s\nthread: %s\nchannel: console\nmessage_id: %s\nat: %s\n---\n%s\n' \
    "$from" "$to" "$thread" "$stamp-$from-$$" "$(now)" "$*" > "$f"
  echo "$f"
}

# Why a run vanished without `_finish` (AIR, committee 2026-10-04: a "lost" session
# left no cause). Facts only, read where reconcile runs: the host rebooted after the
# start, the runner's pid, the last event the run wrote and when, the tail of its stderr.
lost_cause() { # id pid → one line
  local id=$1 pid=$2 f="$SESSIONS/$1.json" out="$LOGS/$1.jsonl" err="$LOGS/$1.err"
  local started boot=0 boot_at parts=() last tail_err
  started=$(date -d "$(jq -r .started_at "$f")" +%s 2>/dev/null || echo 0)
  # No `uptime -s` (macOS): the boot time from sysctl kern.boottime, « { sec = N, usec = M } … ».
  if ! boot_at=$(uptime -s 2>/dev/null); then
    boot_at=$(sysctl -n kern.boottime 2>/dev/null | sed -n 's/^{ sec = \([0-9]*\),.*/\1/p')
    [ -z "$boot_at" ] || boot_at=$(date -d @"$boot_at" '+%F %T' 2>/dev/null || true)
  fi
  [ -z "$boot_at" ] || boot=$(date -d "$boot_at" +%s 2>/dev/null || echo 0)
  if [ "$boot" -gt "$started" ]; then parts+=("host rebooted at $boot_at after the start")
  elif [ -z "$pid" ]; then parts+=("no runner pid recorded: spawn died before starting it")
  else parts+=("runner pid $pid gone without _finish (killed: service restart, kill, OOM?)"); fi
  if [ -s "$out" ]; then
    last=$(tail -n 1 "$out" | jq -r '.type // empty' 2>/dev/null || true)
    parts+=("last $(jq -r '.agent // "run"' "$f") event ${last:-unreadable} at $(date -d @"$(stat -c %Y "$out")" -Iseconds)")
  else parts+=("the run wrote no event (${out##*/} empty or missing)"); fi
  tail_err=$(tail -n 2 "$err" 2>/dev/null | tr '\n' ' ' | cut -c1-200 || true)
  [ -z "${tail_err// }" ] || parts+=("stderr: $tail_err")
  local out_s p; for p in "${parts[@]}"; do out_s+="${out_s:+; }$p"; done; echo "$out_s"
}

cmd_reconcile() {
  for f in "$SESSIONS"/*.json; do
    [ -e "$f" ] || continue
    local id pid; id=$(basename "$f" .json)
    [ "$(jq -r .status "$f")" = running ] || continue
    pid=$(jq -r '.pid // empty' "$f")
    if [ -z "$pid" ] || ! kill -0 "$pid" 2>/dev/null; then
      update "$id" --arg t "$(now)" --arg c "$(lost_cause "$id" "$pid")" '.status = "lost" | .ended_at = $t | .lost_cause = $c'
      echo "lost $id"
      deliver "$id"
      cloud_open_notice "$id" "son veilleur a disparu (lost)" >&2
    fi
  done
}

case ${1:-} in
  ps) shift; cmd_ps "$@" ;;
  spawn) shift; cmd_spawn "$@" ;;
  tell) shift; cmd_tell "$@" ;;
  stop) shift; cmd_stop "$@" ;;
  logs) shift; cmd_logs "$@" ;;
  send) shift; cmd_send "$@" ;;
  reconcile) cmd_reconcile ;;
  _watch) shift; cmd__watch "$@" ;;
  _reap) shift; cmd__reap "$@" ;;
  _finish) shift; cmd__finish "$@" ;;
  _cloudwatch) shift; cmd__cloudwatch "$@" ;;
  archived) shift; cmd_archived "$@" ;;
  ""|-h|--help|help) usage ;;
  *) echo "unknown command: $1" >&2; usage; exit 2 ;;
esac
