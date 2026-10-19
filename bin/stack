#!/usr/bin/env bash
# stack — one live inklyne stack per open release/* branch, reachable from the
# Director's machine, so he tests a release without asking for captures
# (Director 2026-09-26/27). The portal logs him in and switches releases.
#
#   stack ls                  every stack: release, URL, commit, status
#   stack up <release>        deploy <release> at its origin tip: worktree, deps,
#                             DB (migrate; fresh DB gets the demo seeds), frontend
#                             build, restart. The previous build keeps serving until
#                             the new one is ready. No-op when already current.
#   stack down <release>      stop it (keeps worktree, DB, build)
#   stack rm <release>        stop it and drop its worktree, DB and state
#   stack refresh             tick hook, bash only: deploy a release never
#                             deployed; redeploy a stack whose branch moved only
#                             when wanted (stack want) or when the release's
#                             final make ci is asked on its head (bin/verify
#                             release: queued, running or answered), else it
#                             keeps serving its last build (one background job,
#                             one build at a time); remove stacks whose release
#                             was merged to main
#   stack want <release>      ask for its redeploy at the next refresh: the
#                             marker runtime/stacks/<slug>/want (dated), dropped
#                             when that deploy ends, up or failed
#   stack url                 the portal link (with its token)
#   stack tunnel [ssh-dest]   the ssh command that forwards the portal and every
#                             stack's port to the Director's machine
#   stack run <slug>          (systemd) backend + frontend in the foreground
#   stack portal              (systemd) the login/switch portal
# <release> is `1.3.10` or `release/1.3.10`.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
mkdir -p "$STACKS"

log() { echo "$(date -Iseconds) [stack] $*" >> "$LOGS/stack.log"; }
die() { echo "stack: $*" >&2; exit 1; }

# A deploy runs as a transient service of the user manager (guildery-stack-<command>-<pid>),
# never in its starter's process tree: its environment is the Guildery's, whoever starts it
# (the tick, a session, the console, the Director's shell): the drop-in
# ops/systemd/guildery-.service.d (PATH with the machine's Node, CI_CORES) and guildery.conf,
# which this script sources (its caches), plus GUILDERY_HOME (which Guildery). A session that
# starts one (`setsid bin/stack up … &`) may end before it, and bin/lib/reap.py, at that
# session's end, spares what runs in a unit of its own: killing the waiting systemd-run does
# not stop the deploy. `up` waits for its unit (--wait --pipe): the caller gets its output and
# exit code. Already in a guildery-stack unit (its cgroup, or GUILDERY_STACK_UNIT, which the
# units started here carry): as is.
own_unit() { # command args…
  case $(cat /proc/self/cgroup) in */guildery-stack[-@]*) return 0 ;; esac
  [ -z "${GUILDERY_STACK_UNIT:-}" ] || return 0
  local unit="guildery-stack-$1-$$"
  exec systemd-run --user --quiet --collect --wait --pipe --unit="$unit" \
    --setenv=GUILDERY_HOME="$GUILDERY_HOME" --setenv=GUILDERY_STACK_UNIT="$unit" "$here/stack" "$@"
}

release_of() { local r=${1:?release required}; r=${r#origin/}; r=${r#release/}; printf '%s' "$r"; }
slug_of() { printf '%s' "$1" | tr -c 'A-Za-z0-9\n' '-'; }
dir_of() { printf '%s/%s' "$STACKS" "$(slug_of "$1")"; }
unit_of() { printf 'guildery-stack@%s.service' "$(slug_of "$1")"; }

host() {
  if [ -n "$STACK_HOST" ]; then printf '%s' "$STACK_HOST"; return; fi
  ip -4 route get 1.1.1.1 2>/dev/null | grep -oE 'src [^ ]+' | awk '{print $2}' || hostname
}

portal_token() {
  local f="$STACKS/portal.token"
  [ -s "$f" ] || { head -c 18 /dev/urandom | base64 | tr '+/' '-_' > "$f"; chmod 600 "$f"; }
  cat "$f"
}
portal_url() { printf 'http://%s:%s/?t=%s' "$(host)" "$STACK_PORTAL_PORT" "$(portal_token)"; }

# Each forwarded port keeps its number on the client, so the portal's redirect
# to <same host>:<stack port> lands on the tunnel, and cookies stay on localhost.
cmd_tunnel() {
  local fwd="-L $STACK_PORTAL_PORT:127.0.0.1:$STACK_PORTAL_PORT" p
  for p in $(sed -n 's/^FE_PORT=//p' "$STACKS"/*/env 2>/dev/null | sort -n); do fwd+=" -L $p:127.0.0.1:$p"; done
  echo "ssh -N $fwd ${1:-$USER@<this host>}"
}

set_status() { # dir status [detail]
  jq -n --arg s "$2" --arg d "${3:-}" --arg t "$(date -Iseconds)" \
    '{status: $s, detail: $d, at: $t}' > "$1/status.json"
}
field() { jq -r --arg k "$2" '.[$k] // empty' "$1/status.json" 2>/dev/null || true; }

# The QA checklist the preview-stack badge lists ([{label,path}], paths start
# with "/"): the stack's own $dir/checklist.json when it is a JSON array, else
# []. Nothing generates that file yet (checklist per release is out of scope of
# #2010); the build drops malformed entries.
checklist_of() { # dir
  local c=''
  [ -s "$1/checklist.json" ] && c=$(jq -c 'if type == "array" then . else empty end' "$1/checklist.json" 2>/dev/null) || true
  printf '%s' "${c:-[]}"
}

# Open releases: remote release/* branches not yet merged to main, by
# ancestry or by a merged release PR (squash merges leave no ancestry).
open_releases() {
  git -C "$INKLYNE_DIR" fetch -q --prune origin main '+refs/heads/release/*:refs/remotes/origin/release/*'
  # A release just cut, with nothing merged into it yet, is an ancestor of main
  # too: ancestry means merged only once its milestone is no longer open
  # (gh unavailable: keep it).
  local milestones ms_ok=1
  milestones=$(gh api "repos/$INKLYNE_REPO/milestones?state=open&per_page=100" --jq '.[].title' 2>/dev/null) || ms_ok=""
  git -C "$INKLYNE_DIR" for-each-ref --format='%(refname:short)' 'refs/remotes/origin/release/' |
  while read -r ref; do
    local v; v=$(release_of "$ref")
    if git -C "$INKLYNE_DIR" merge-base --is-ancestor "$ref" origin/main; then
      [ -z "$ms_ok" ] || grep -qxF "$v" <<<"$milestones" || continue
    fi
    [ -n "$(gh pr list -R "$INKLYNE_REPO" --base main --head "${ref#origin/}" --state merged --json number --jq '.[0].number // empty' 2>/dev/null)" ] && continue
    echo "$v"
  done
}

rnd() { head -c 36 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | cut -c1-40; }

# Per-stack settings, allocated once: ports, DB, secrets.
ensure_env() { # release dir
  local rel=$1 d=$2 n=0 used
  [ -f "$d/env" ] && return 0
  mkdir -p "$d"
  used=$(cat "$STACKS"/*/env 2>/dev/null | sed -n 's/^INDEX=//p' | sort -n || true)
  while printf '%s\n' "$used" | grep -qx "$n"; do n=$((n + 1)); done
  cat > "$d/env" <<EOF
RELEASE=$rel
BRANCH=release/$rel
INDEX=$n
FE_PORT=$((STACK_FE_BASE + n))
BE_PORT=$((STACK_BE_BASE + n))
DB=live_$(printf '%s' "$rel" | tr -c 'A-Za-z0-9\n' '_')
WORKTREE=$INKLYNE_DIR/.claude/worktrees/live-$(slug_of "$rel")
SECRET_KEY=$(rnd)
DEBUG_SECRET=$(rnd)
EOF
  chmod 600 "$d/env"
}

psql_admin() { psql "$STACK_PG/${2:-postgres}" -v ON_ERROR_STOP=1 -qtAc "$1"; }

# Settings every backend process of a stack gets. Real third-party keys (AI,
# Stripe test, Google) come from the Director's backend/.env; everything that
# makes this stack its own is overridden inline (env beats the dotenv file).
backend_env() { # dir → prints NAME=VALUE lines for env(1)
  . "$1/env"
  local fe="http://$(host):$FE_PORT"
  printf '%s\n' "INKLYNE_ENV_FILE=$INKLYNE_DIR/backend/.env" "ENV=local" \
    "DATABASE_URL=$STACK_PG/$DB" "SECRET_KEY=$SECRET_KEY" "DEBUG_ENDPOINT_SECRET=$DEBUG_SECRET" \
    "FRONTEND_URL=$fe" "BACKEND_CORS_ORIGINS=$fe,http://localhost:$FE_PORT" \
    "DB_POOL_SIZE=10" "DB_MAX_OVERFLOW=5"
}

db_exists() { [ "$(psql_admin "SELECT 1 FROM pg_database WHERE datname='$1'")" = 1 ]; }
db_create() {
  psql_admin "CREATE DATABASE $1"
  psql_admin 'CREATE EXTENSION IF NOT EXISTS "uuid-ossp"' "$1"
}
db_drop() { psql_admin "DROP DATABASE IF EXISTS $1 WITH (FORCE)"; }

migrate() { # dir
  ( . "$1/env"; cd "$WORKTREE/backend" && env $(backend_env "$1") uv run alembic upgrade head )
}

# Demo data so a fresh stack has something to review. Best effort: each demo
# that seeds records its owner in $dir/personas, the logins the portal offers.
seed() { # dir
  ( . "$1/env"; cd "$WORKTREE/backend"
    env $(backend_env "$1") uv run python -m scripts.seeds || echo "seed: base seeds failed"
    : > "$1/personas"
    for demo in app journal; do
      for lang in fr en; do
        if env $(backend_env "$1") uv run python -m "scripts.seed_${demo}_demo" --lang "$lang"; then
          echo "$demo-$lang|demo-$demo-$lang@inklyne-demo.com|${demo^} demo $lang" >> "$1/personas"
        else
          echo "seed: $demo demo ($lang) failed"
        fi
      done
    done )
}

# The Director's want is answered by the deploy that started after it: dropped
# when that one ends (up, failed or already current), kept when it was written
# during an older deploy.
want_done() { # dir start-epoch
  [ -e "$1/want" ] && [ "$(stat -c %Y "$1/want")" -le "$2" ] && rm -f "$1/want"
  return 0
}

cmd_up() {
  local rel; rel=$(release_of "${1:-}")
  local d; d=$(dir_of "$rel")
  ensure_env "$rel" "$d"
  . "$d/env"
  exec 8>"$d/lock"; flock -n 8 || die "$rel: a deploy is already running"
  exec 7>"$STACKS/build.lock"; flock 7   # one build at a time on this 4-CPU host
  trap "want_done $(printf %q "$d") $(date +%s)" EXIT

  git -C "$INKLYNE_DIR" fetch -q origin "$BRANCH" || die "$rel: no branch $BRANCH on origin"
  local sha; sha=$(git -C "$INKLYNE_DIR" rev-parse "origin/$BRANCH")
  if [ "$(cat "$d/deployed" 2>/dev/null)" = "$sha" ] && systemctl --user -q is-active "$(unit_of "$rel")"; then
    echo "$rel: already at ${sha:0:8}"; return 0
  fi
  echo "$sha" > "$d/attempted"
  local out="$d/deploy.log"
  : > "$out"
  step() { set_status "$d" building "$1"; echo "== $1" >> "$out"; }
  fail() {
    set_status "$d" failed "$1 (${sha:0:8})"
    log "$rel: deploy ${sha:0:8} failed at $1"
    local prev; prev=$(cat "$d/deployed" 2>/dev/null || true)
    "$here/notify" "$(printf -- '---\nping: false\n---\nLive stack %s: deploying %s failed at "%s". %s Log: %s' \
      "$rel" "${sha:0:8}" "$1" "${prev:+Still serving ${prev:0:8}.}" "$out")" || true
    exit 1
  }

  step "checkout ${sha:0:8}"
  # A stack directory without its own .git (left by a build still writing into it
  # after `stack rm`) is not a worktree: git -C would reach the enclosing inklyne
  # checkout and force-checkout it. Drop it and make the worktree again.
  if [ ! -e "$WORKTREE/.git" ]; then
    rm -rf "$WORKTREE"
    git -C "$INKLYNE_DIR" worktree prune >> "$out" 2>&1
    git -C "$INKLYNE_DIR" worktree add -q --detach "$WORKTREE" "$sha" >> "$out" 2>&1 || fail checkout
  fi
  { git -C "$WORKTREE" checkout -q --detach -f "$sha" && git -C "$WORKTREE" clean -fdq; } >> "$out" 2>&1 || fail checkout

  step "dependencies"
  ( cd "$WORKTREE/backend" && uv sync -q ) >> "$out" 2>&1 || fail "backend dependencies"
  ( cd "$WORKTREE/frontend" && yarn install --frozen-lockfile --ignore-engines --silent ) >> "$out" 2>&1 || fail "frontend dependencies"

  step "database"
  local fresh=""
  db_exists "$DB" || { db_create "$DB" >> "$out" 2>&1 || fail "create database"; fresh=1; }
  if ! migrate "$d" >> "$out" 2>&1; then
    [ -n "$fresh" ] && fail migrations
    # A disposable review DB: when the branch's migration history no longer
    # matches it (rebased/rewritten migrations), start over from scratch.
    echo "== migrations don't apply to the existing DB: recreating it" >> "$out"
    { db_drop "$DB" && db_create "$DB"; } >> "$out" 2>&1 || fail "recreate database"
    fresh=1
    migrate "$d" >> "$out" 2>&1 || fail migrations
  fi
  if [ -n "$fresh" ]; then step "demo seeds"; seed "$d" >> "$out" 2>&1; fi

  step "frontend build"
  # NUXT_PUBLIC_PREVIEW_STACK_*: read at build time by nuxt.config.ts (inklyne
  # #2011); the badge shows only with a branch and NUXT_PUBLIC_ENV != production.
  ( cd "$WORKTREE/frontend" && nice -n 10 env NODE_OPTIONS=--max-old-space-size=8192 \
      LOCAL_API_PROXY=1 NUXT_PUBLIC_API_BASE=/api/v1 E2E_BACKEND_URL="http://127.0.0.1:$BE_PORT" \
      NUXT_PUBLIC_PREVIEW_STACK_BRANCH="$BRANCH" NUXT_PUBLIC_PREVIEW_STACK_COMMIT="${sha:0:7}" \
      NUXT_PUBLIC_PREVIEW_STACK_CHECKLIST="$(checklist_of "$d")" \
      NUXT_PUBLIC_ENV=dev NUXT_PUBLIC_APP_ENV=development yarn build ) >> "$out" 2>&1 || fail "frontend build"
  # Serve a copy: the next build wipes frontend/.output while this one runs.
  rm -rf "$d/output.next"
  cp -a "$WORKTREE/frontend/.output" "$d/output.next" || fail "frontend build"

  step restart
  rm -rf "$d/output.prev"; [ -d "$d/output" ] && mv "$d/output" "$d/output.prev"
  mv "$d/output.next" "$d/output"
  echo "$sha" > "$d/deployed"
  systemctl --user restart "$(unit_of "$rel")"
  local waited=0
  until curl -fs -o /dev/null --max-time 3 "http://127.0.0.1:$BE_PORT/health" &&
        curl -s -o /dev/null --max-time 3 "http://127.0.0.1:$FE_PORT/"; do
    sleep 2; waited=$((waited + 2))
    [ "$waited" -ge 120 ] && fail "start (see $d/run.log)"
  done
  rm -rf "$d/output.prev"
  local subject; subject=$(git -C "$WORKTREE" log -1 --format=%s)
  set_status "$d" up "${sha:0:8} $subject"
  log "$rel: up at ${sha:0:8}"
  "$here/notify" "$(printf -- '---\nping: false\n---\nLive stack %s is up at %s (%s). Open it from the portal: %s' \
    "$rel" "${sha:0:8}" "$subject" "$(portal_url)")" || true
  echo "$rel: up at ${sha:0:8} — http://$(host):$FE_PORT (log in via $(portal_url))"
}

cmd_run() { # slug — ExecStart of guildery-stack@<slug>.service
  local d="$STACKS/${1:?slug required}"
  [ -f "$d/env" ] && [ -d "$d/output" ] || die "$1: not deployed (bin/stack up <release>)"
  . "$d/env"
  exec >> "$d/run.log" 2>&1
  echo "== $(date -Iseconds) start $(cat "$d/deployed" 2>/dev/null | cut -c1-8)"
  ( cd "$WORKTREE/backend" && exec env $(backend_env "$d") \
      uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port "$BE_PORT" ) &
  ( cd "$d/output" && exec env NITRO_HOST="$STACK_BIND" NITRO_PORT="$FE_PORT" PORT="$FE_PORT" \
      NUXT_PUBLIC_ENV=dev NUXT_PUBLIC_APP_ENV=development node server/index.mjs ) &
  wait -n   # either one dies → the unit fails and systemd restarts both
  exit 1
}

cmd_down() {
  local rel; rel=$(release_of "${1:-}")
  systemctl --user stop "$(unit_of "$rel")" 2>/dev/null || true
  [ -d "$(dir_of "$rel")" ] && set_status "$(dir_of "$rel")" stopped
  echo "$rel: stopped"
}

cmd_rm() {
  local rel; rel=$(release_of "${1:-}")
  local d; d=$(dir_of "$rel")
  [ -f "$d/env" ] || die "$rel: no stack"
  cmd_down "$rel" >/dev/null
  . "$d/env"
  [ -d "$WORKTREE" ] && git -C "$INKLYNE_DIR" worktree remove --force "$WORKTREE"
  db_drop "$DB" >/dev/null
  rm -rf "$d"
  log "$rel: removed"
  echo "$rel: removed"
}

cmd_ls() {
  printf '%-10s %-9s %-9s %-28s %s\n' RELEASE STATUS COMMIT URL DETAIL
  for d in "$STACKS"/*/; do
    [ -f "$d/env" ] || continue
    ( . "$d/env"
      local st; st=$(field "$d" status)
      if [ "$st" = up ] && ! systemctl --user -q is-active "$(unit_of "$RELEASE")"; then st=down; fi
      printf '%-10s %-9s %-9s %-28s %s\n' "$RELEASE" "${st:-new}" "$(cut -c1-8 "$d/deployed" 2>/dev/null || echo -)" \
        "http://$(host):$FE_PORT" "$(field "$d" detail)" )
  done
  echo "portal: $(portal_url)"
}

cmd_refresh() {
  local open; open=$(open_releases)
  # Merged or deleted releases: their stack goes.
  for d in "$STACKS"/*/; do
    [ -f "$d/env" ] || continue
    local rel; rel=$(. "$d/env"; echo "$RELEASE")
    printf '%s\n' "$open" | grep -qxF "$rel" && continue
    cmd_rm "$rel" >/dev/null && "$here/notify" "$(printf -- '---\nping: false\n---\nLive stack %s removed: the release is merged or its branch is gone.' "$rel")" || true
  done
  # Never-deployed releases (their live-<release> worktree and its dependencies
  # also serve the demo videos), and stacks behind their branch when wanted
  # (bin/stack want) or when the release's final make ci is asked on the branch
  # tip: one background job deploys them in turn. Any other stack behind keeps
  # serving its last build. A failed commit is retried only once the branch
  # moves again.
  local stale=()
  while read -r rel; do
    [ -n "$rel" ] || continue
    local d; d=$(dir_of "$rel")
    local sha; sha=$(git -C "$INKLYNE_DIR" rev-parse "origin/release/$rel")
    if [ "$(cat "$d/deployed" 2>/dev/null)" = "$sha" ]; then rm -f "$d/want"; continue; fi
    [ "$(cat "$d/attempted" 2>/dev/null)" = "$sha" ] && [ "$(field "$d" status)" = failed ] && continue
    [ -s "$d/deployed" ] && [ ! -e "$d/want" ] && ! final_ci_asked "$rel" "$sha" && continue
    stale+=("$rel")
  done <<<"$open"
  [ ${#stale[@]} -gt 0 ] || return 0
  if ! flock -n "$STACKS/build.lock" true; then return 0; fi   # a deploy is running; next tick
  log "refresh: deploying ${stale[*]}"
  # A transient service, as own_unit's, not waited for: the tick goes on; its output to stack.log.
  systemd-run --user --quiet --collect --unit="guildery-stack-refresh-$$" --setenv=GUILDERY_HOME="$GUILDERY_HOME" \
    --setenv=GUILDERY_STACK_UNIT="guildery-stack-refresh-$$" \
    -p StandardOutput="append:$LOGS/stack.log" -p StandardError="append:$LOGS/stack.log" \
    bash -c 'for r in "${@:2}"; do "$1" up "$r" || true; done' _ "$here/stack" "${stale[@]}" \
    </dev/null >> "$LOGS/stack.log" 2>&1 || log "refresh: the deploy job did not start (systemd-run), next tick"
}

# The release's final make ci (bin/verify release) asked on <sha>: its request
# queued, its run in the slot, or its answer (<ns>-release-<x.y.z>-<sha8>.json).
final_ci_asked() { # release sha
  local v="$RUNTIME/verify" id="-release-$1-${2:0:8}.json" f
  for f in "$v"/queue/*"$id" "$v"/results/*"$id"; do [ -e "$f" ] && return 0; done
  jq -e --arg r "$1" --arg s "$2" '.release == $r and .sha == $s' "$v/current.json" >/dev/null 2>&1
}

cmd_want() {
  local rel; rel=$(release_of "${1:-}")
  local d; d=$(dir_of "$rel")
  [ -f "$d/env" ] || die "$rel: no stack yet (refresh deploys an open release on its own)"
  git -C "$INKLYNE_DIR" fetch -q origin "release/$rel" || die "$rel: no branch release/$rel on origin"
  local sha; sha=$(git -C "$INKLYNE_DIR" rev-parse "origin/release/$rel")
  if [ "$(cat "$d/deployed" 2>/dev/null)" = "$sha" ]; then echo "$rel: already at ${sha:0:8}"; return 0; fi
  if [ "$(cat "$d/attempted" 2>/dev/null)" = "$sha" ] && [ "$(field "$d" status)" = failed ]; then
    die "$rel: deploying ${sha:0:8} failed (see $d/deploy.log); retried once the branch moves"
  fi
  date -Iseconds > "$d/want"
  log "$rel: wanted at ${sha:0:8}"
  echo "$rel: wanted; the next refresh deploys ${sha:0:8}"
}

case ${1:-} in
  ls|"") cmd_ls ;;
  up) own_unit "$@"; shift; cmd_up "$@" ;;
  down) shift; cmd_down "$@" ;;
  rm) shift; cmd_rm "$@" ;;
  refresh) cmd_refresh ;;
  want) shift; cmd_want "$@" ;;
  url) portal_url; echo ;;
  tunnel) shift; cmd_tunnel "$@" ;;
  run) shift; cmd_run "$@" ;;
  portal) exec python3 "$here/stack-portal" "$STACKS" "$STACK_BIND" "$STACK_PORTAL_PORT" "$(portal_token)" ;;
  -h|--help|help) sed -n '2,29p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) die "unknown command: $1 (bin/stack help)" ;;
esac
