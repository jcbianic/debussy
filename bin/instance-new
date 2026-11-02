#!/usr/bin/env bash
# instance-new — a new instance of the engine in one command, and its check
# (proposal 2026-10-05-d27, operating/instances.md § 1–3). Run by the Director
# from the Guildery's home or a clone of it: the clone is made of the tree this
# script sits in (its HEAD commit, the branch named main in the instance).
#   bin/instance-new <dir> --name <Name> [--repo owner/name] [--product-dir <path>]
#                    [--depts governor,ops,product]
#     1. git clone into <dir> (absent or empty), the source remote named
#        `upstream` and pointed at the source's own upstream, else its origin,
#        else its path; its push URL `no-push`; no origin (the instance's
#        repository, once it has one: git remote add origin …)
#     2. git config merge.ours.driver true, and a .gitattributes declaring
#        merge=ours what the instance owns (§ 3)
#     3. instance/ (§ 2, guildery.conf § Instance: INSTANCE_DIR), a git repository
#        of its own the engine ignores: instance.conf (INSTANCE_NAME and
#        PRODUCT_NAME <Name>; INKLYNE_REPO and INKLYNE_DIR the given ones, empty
#        otherwise (no product yet), PRODUCT_PITCH and RELEASE_NOTES_URL empty, so
#        nothing keeps the Guildery's product; MODULES_OFF="verify stacks
#        release-watch discord"; STACK_BIND, CONSOLE_BIND and REVIEW_BIND 127.0.0.1
#        (loopback only)) and operating/routines.json with no objective (the
#        engine's « about », "routines": []); one commit « instance <Name> » there
#     4. --depts (governor among them): instance/departments/roster.json, the
#        engine's (the catalogue of models, left whole) keeping those, committed
#        in instance/ (guildery.conf ROSTER, bin/lib/roster.py read it first);
#        operating/workflows.json names only them (a thread led by another is
#        dropped, a voice, topic owner or gesture of another removed, a role row
#        of another dropped or, if it maps an item, kept without its department)
#     5. operating/pipeline.json with release_steps [] and operating/NO_BUILD
#     6. one commit « instance <Name> » in the engine's clone; nothing pushed
#     7. on macOS, the tick and the console installed as launchd agents
#        (bin/launchd install, from <dir>): without the tick nothing runs by itself
#   bin/instance-new --here --name <Name> [--repo owner/name] [--product-dir <path>]
#                    [--depts governor,ops,product]
#     Steps 2 to 7 on the home this script sits in, no clone (the console's
#     Installation page runs it in a fresh clone, bin/console). With no
#     `upstream` and an `origin` that is the source (HEAD on one of its
#     branches), origin is renamed `upstream`, its push URL `no-push`. Refused
#     (exit 1) on an installed home, by the console's marker ($INSTANCE_DIR/instance.conf,
#     or a line in memory/log/events/ other than the page's own install.* events),
#     and on uncommitted changes (untracked files included).
#   bin/instance-new --check <dir>
#     1. <dir>/bin/doctor, if there is one (the machine's tools)
#     2. <dir>/bin/test (INSTANCE_NEW_CHECK=1: tests/test_instance_new.py skips)
#     3. one real bin/tick, in a scratch copy of <dir> (its committed tree plus
#        the uncommitted and untracked files, and its instance/, a fresh runtime: <dir>'s own state
#        is left alone), with shims gh, omp, curl, systemctl and notify first in
#        PATH: each logs its call and fails (no network). No secrets file, no
#        Claude credentials. Bounded by INSTANCE_CHECK_TIMEOUT_S (default 180)
#        for the tick and the sessions and background jobs it starts.
#     Every logged call is listed; the ones naming inklyne (any case) again.
# Exit: 0 done (--check: every step passed, no call names inklyne); 1 a step
# failed or a call names inklyne (--check), or git failed; 2 usage.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
src=$(cd "$here/.." && pwd)
usage() {
  cat >&2 <<'EOF'
usage: bin/instance-new <dir> --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
       bin/instance-new --here --name <Name> [--repo owner/name] [--product-dir <path>] [--depts governor,ops,product]
       bin/instance-new --check <dir>
EOF
  exit 2
}
die() { echo "instance-new: $1" >&2; exit "${2:-1}"; }
# A value written between double quotes in instance/instance.conf.
plain() { [[ $2 != *[\"\$\`\\$'\n']* ]] || die "$1: no quote, \$, backquote, backslash nor newline" 2; }

# The options of create and --here, checked (exit 2): name, repo, pdir, keep
# (the --depts as a JSON array, "" without), pos (the other arguments).
opts() {
  name="" repo="" pdir="" keep="" pos=()
  local depts=""
  while [ $# -gt 0 ]; do
    case $1 in
      --name) name=${2:-}; shift 2 || usage ;;
      --repo) repo=${2:-}; shift 2 || usage ;;
      --product-dir) pdir=${2:-}; shift 2 || usage ;;
      --depts) depts=${2:-}; shift 2 || usage ;;
      -*) usage ;;
      *) pos+=("$1"); shift ;;
    esac
  done
  [ -n "$name" ] || usage
  plain --name "$name"
  [ -z "$repo" ] || [[ $repo =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || die "--repo: owner/name expected" 2
  if [ -n "$pdir" ]; then case $pdir in /*) ;; *) pdir="$PWD/$pdir" ;; esac; plain --product-dir "$pdir"; fi
  if [ -n "$depts" ]; then
    keep=$(jq -cn --arg d "$depts" '$d | split(",") | map(gsub("^\\s+|\\s+$"; "") | select(. != "")) | unique')
    local bad
    bad=$(jq -r --argjson k "$keep" '[.departments[].id] as $ids | $k - $ids | join(", ")' "$src/departments/roster.json")
    [ -z "$bad" ] || die "--depts: not in departments/roster.json: $bad" 2
    jq -en --argjson k "$keep" 'any($k[]; . == "governor")' >/dev/null || die "--depts: governor is required (the tick's default recipient)" 2
  fi
}

# Installed, as bin/console's installed() sees it: an $INSTANCE_DIR/instance.conf
# (instance/instance.conf, else one at the root of a home without instance/), or
# a line in memory/log/events/ that is not an install.* event (those the
# Installation page writes before the configuration). The Guildery is; a fresh clone is not.
installed() { [ -e "$1/instance/instance.conf" ] || [ -e "$1/instance.conf" ] || grep -rqsv -e '"kind": "install\.' "$1/memory/log/events"; }

create() {
  local dir url
  opts "$@"
  [ ${#pos[@]} -eq 1 ] || usage
  dir=${pos[0]}
  if [ -e "$dir" ] && [ -n "$(ls -A "$dir")" ]; then die "$dir exists and is not empty" 2; fi

  # The source's own upstream, else its origin, else its path.
  url=$(git -C "$src" remote get-url upstream 2>/dev/null || git -C "$src" remote get-url origin 2>/dev/null || echo "$src")
  git clone -q -o upstream "$src" "$dir"
  dir=$(cd "$dir" && pwd)
  git -C "$dir" checkout -q -B main
  git -C "$dir" remote set-url upstream "$url"
  git -C "$dir" remote set-url --push upstream no-push
  configure "$dir"
  echo "instance $name: $dir (commit $(git -C "$dir" rev-parse --short HEAD); upstream $url, push off; no origin)"
  services "$dir"
  echo "next: bin/instance-new --check $dir"
}

here() {
  local dir=$src st how="remotes unchanged"
  local g=(git -C "$dir")
  opts "$@"
  [ ${#pos[@]} -eq 0 ] || usage
  ! installed "$dir" || die "$dir is already installed (instance/instance.conf, or events in memory/log/events/)"
  st=$("${g[@]}" status --porcelain) || die "$dir: git status failed"
  [ -z "$st" ] || die "$dir has uncommitted changes: commit or stash them first"
  # The commit at the end needs an identity: without one, fail before a file is written.
  "${g[@]}" var GIT_COMMITTER_IDENT >/dev/null 2>&1 || die "git has no identity: git config --global user.name …, user.email …"
  if ! "${g[@]}" remote get-url upstream >/dev/null 2>&1 && "${g[@]}" remote get-url origin >/dev/null 2>&1 \
      && [ -n "$("${g[@]}" for-each-ref --contains HEAD refs/remotes/origin/)" ]; then
    "${g[@]}" remote rename origin upstream
    "${g[@]}" remote set-url --push upstream no-push
    how="origin renamed upstream, push off; no origin"
  fi
  configure "$dir"
  echo "instance $name: $dir (commit $("${g[@]}" rev-parse --short HEAD); $how)"
  services "$dir"
  echo "next: bin/instance-new --check $dir"
}

# Step 7, macOS: the tick and the console as launchd agents (bin/launchd), from
# the new home; without the tick nothing runs by itself. A failure is said, never
# fatal: the instance is made, `bin/launchd install` from it does it again.
services() {
  [ -x "$1/bin/launchd" ] || return 0
  env -u GUILDERY_HOME "$1/bin/launchd" install | sed 's/^/services: /' || echo "services: bin/launchd failed: run $1/bin/launchd install"
}

# Steps 2 to 6 in the home `$1`, with opts' values.
configure() {
  local dir=$1
  local g=(git -C "$dir")
  "${g[@]}" config merge.ours.driver true

  cat > "$dir/.gitattributes" <<'EOF'
# What this instance owns (operating/instances.md § 3): on an update from
# upstream, a file both sides changed keeps this instance's version. Needs
# `git config merge.ours.driver true` in each clone.
constitution.md            merge=ours
norms/**                   merge=ours
departments/**             merge=ours
operating/prompts/**       merge=ours
operating/workflows.json   merge=ours
operating/pipeline.json    merge=ours
EOF

  local inst="$dir/instance"
  mkdir -p "$inst/operating"
  {
    printf '# %s: this instance of the engine (guildery.conf § Instance,\n' "$name"
    printf '# operating/instances.md § 2), written by bin/instance-new. Versioned in instance/; no secret.\n'
    printf 'INSTANCE_NAME="%s"\n' "$name"
    printf 'PRODUCT_NAME="%s"\n' "$name"
    printf 'PRODUCT_PITCH=""\n'
    printf 'RELEASE_NOTES_URL=""\n'
    if [ -n "$repo" ]; then printf 'INKLYNE_REPO="%s"\n' "$repo"
    else printf 'INKLYNE_REPO=""   # the product'"'"'s GitHub owner/name: none yet\n'; fi
    if [ -n "$pdir" ]; then printf 'INKLYNE_DIR="%s"\n' "$pdir"
    else printf 'INKLYNE_DIR=""    # the product'"'"'s checkout: none yet\n'; fi
    printf 'MODULES_OFF="verify stacks release-watch discord"\n'
    printf '# Loopback only. To open them to the local network: 0.0.0.0 (off loopback,\n'
    printf '# the console asks for the login set with `bin/console passwd`).\n'
    printf 'STACK_BIND="127.0.0.1"\n'
    printf 'CONSOLE_BIND="127.0.0.1"\n'
    printf 'REVIEW_BIND="127.0.0.1"\n'
  } > "$inst/instance.conf"
  # No auto objective: the instance's own, from Réglages › Routines.
  jq '{about, routines: []}' "$dir/operating/routines.json" > "$inst/operating/routines.json"

  # A JSON file rewritten by a jq filter, laid out as these files are: one
  # line per top-level key, and per entry of a top-level object or array.
  rewrite() { # file filter [jq args…]
    local f=$1 filter=$2; shift 2
    jq -r "$@" "($filter)"' | to_entries | map("  \(.key | tojson): " + (.value
      | if (type == "object" or type == "array") and length > 0
        then (if type == "object" then ["{", "}"] else ["[", "]"] end) as [$o, $c]
          | $o + "\n" + ([if type == "object" then to_entries[] | "    \(.key | tojson): \(.value | tojson)"
                           else .[] | "    \(tojson)" end] | join(",\n")) + "\n  " + $c
        else tojson end)) | "{\n" + join(",\n") + "\n}"' "$f" > "$f.tmp" && mv "$f.tmp" "$f"
  }
  if [ -n "$keep" ]; then
    mkdir -p "$inst/departments"
    cp "$dir/departments/roster.json" "$inst/departments/roster.json"
    rewrite "$inst/departments/roster.json" '.departments |= map(select(.id as $i | any($k[]; . == $i)))' --argjson k "$keep"
    rewrite "$dir/operating/workflows.json" '
      def kept: . as $i | any($k[]; . == $i);
      .threads |= with_entries(select(.value.lead | IN("owner", "committee") or kept)
                               | .value.voices |= map(select(kept)))
      | .roles |= map(if .[1] == null or (.[1] | kept) then . elif .[2] != null then .[1] = null else empty end)
      | .topic_owners |= map(select(kept))
      | .issue_gestures |= with_entries(select(.value | kept))' --argjson k "$keep"
  fi
  rewrite "$dir/operating/pipeline.json" '.release_steps = []'
  printf 'chantiers off by bin/instance-new: no release circuit yet (operating/instances.md § 6)\n' > "$dir/operating/NO_BUILD"

  "${g[@]}" add -A
  "${g[@]}" commit -q -m "instance $name"
  git -C "$inst" init -q -b main
  git -C "$inst" add -A
  git -C "$inst" commit -q -m "instance $name"
}

check() {
  [ $# -eq 1 ] || usage
  local dir; dir=$(cd "$1" 2>/dev/null && pwd) || die "$1: no such directory" 2
  [ -x "$dir/bin/tick" ] && [ -f "$dir/guildery.conf" ] || die "$dir: not an instance (no bin/tick, guildery.conf)" 2
  local failed=() limit=${INSTANCE_CHECK_TIMEOUT_S:-180} rc out
  tmp=$(mktemp -d "${TMPDIR:-/tmp}/instance-check.XXXXXX")   # global: the EXIT trap reads it
  trap 'rm -rf "$tmp"' EXIT

  # 1. doctor
  if [ -x "$dir/bin/doctor" ]; then
    rc=0; out=$(env -u GUILDERY_HOME "$dir/bin/doctor" 2>&1) || rc=$?
    if [ "$rc" = 0 ]; then echo "doctor: ok"; else echo "doctor: exit $rc"; sed 's/^/    /' <<<"$out"; failed+=(doctor); fi
  else echo "doctor: none in this instance, skipped"; fi

  # 2. bin/test (INSTANCE_CHECK_SKIP_TEST=1: not run, for the engine's own test of this check, which would
  #    otherwise run the whole suite inside the suite)
  if [ -n "${INSTANCE_CHECK_SKIP_TEST:-}" ]; then echo "test: skipped (INSTANCE_CHECK_SKIP_TEST)"
  else
    rc=0; out=$(INSTANCE_NEW_CHECK=1 "$dir/bin/test" 2>&1) || rc=$?
    if [ "$rc" = 0 ]; then echo "test: ok ($(grep -m1 '^Ran ' <<<"$out" || echo '?'))"
    else echo "test: exit $rc"; tail -n 40 <<<"$out" | sed 's/^/    /'; failed+=(test); fi
  fi

  # 3. one tick in a scratch copy, shims first in PATH
  local home="$tmp/home" shims="$tmp/shims" calls="$tmp/calls.log"
  git clone -q --shared "$dir" "$home"
  git -C "$dir" ls-files -z -m -o --exclude-standard | while IFS= read -r -d '' f; do
    if [ -e "$dir/$f" ]; then mkdir -p "$home/$(dirname "$f")"; cp -p "$dir/$f" "$home/$f"; else rm -f "$home/$f"; fi
  done
  [ ! -d "$dir/instance" ] || cp -a "$dir/instance" "$home/instance"   # its configuration, ignored by the engine's git
  mkdir -p "$shims"; : > "$calls"
  # A fresh quota reading, on pace: the tick runs every step (no reading is
  # quota unknown, which stops it at step 4 before any gh call).
  mkdir -p "$home/runtime"
  jq -n 'now | floor | {fetched_at: ., five_hour: {utilization: 10, resets_at: (. + 7200 | todate)},
                        seven_day: {utilization: 10, resets_at: (. + 3 * 86400 | todate)}}' > "$home/runtime/usage.json"
  # A digest slot due at any hour (DIGEST_HOURS=0, in the scratch copy's
  # instance.conf only): its snapshot is the tick's gh calls when NO_BUILD
  # leaves no drive, so the check sees them whatever the time of day (before
  # the first slot, 13h Paris, the tick made none and the check saw no call).
  local iconf="$home/instance/instance.conf"; [ -f "$iconf" ] || iconf="$home/instance.conf"
  printf '\nDIGEST_HOURS="0"   # bin/instance-new --check: a digest due at any hour\n' >> "$iconf"
  local s
  for s in gh omp claude curl systemctl notify; do
    printf '#!/usr/bin/env bash\n{ printf %%s %s; for a; do printf " %%q" "$a"; done; echo; } >> %q\nexit 1\n' "$s" "$calls" > "$shims/$s"
    chmod +x "$shims/$s"
  done
  local tenv=(env -u GUILDERY_HOME -u GUILDERY_INSTANCE_CONF -u INKLYNE_DIR -u INKLYNE_REPO -u MODULES_OFF
              PATH="$shims:$PATH" SECRETS_FILE="$tmp/no-secrets.env" CLAUDE_CREDENTIALS="$tmp/no-credentials.json"
              DISCORD_BOT_ENV="$tmp/no-discord.env")
  # The tick, then what it left running (observe in the background, a session's
  # runner and its followup tick): every such process names a path under $tmp.
  local deadline=$(( $(date +%s) + limit ))
  rc=0; timeout "$limit" "${tenv[@]}" "$home/bin/tick" > "$tmp/tick.out" 2>&1 || rc=$?
  if [ "$rc" = 0 ]; then echo "tick: ok"
  else echo "tick: exit $rc$([ "$rc" = 124 ] && echo " (timeout ${limit}s)")"; sed 's/^/    /' "$tmp/tick.out"; failed+=(tick); fi
  while pgrep -f -- "$tmp/" >/dev/null; do
    if [ "$(date +%s)" -ge "$deadline" ]; then
      echo "tick: still running after ${limit}s, stopped"; pkill -f -- "$tmp/" || true; failed+=(tick-left); break
    fi
    sleep 1
  done
  tail -n 30 "$home/runtime/logs/tick.log" 2>/dev/null | sed 's/^/    /' || true

  local n hits
  n=$(wc -l < "$calls" | tr -d ' ')
  echo "calls: $n"; cut -c1-300 "$calls" | sed 's/^/    /'
  hits=$(grep -ci inklyne "$calls" || true)
  echo "calls naming inklyne: $hits"
  if [ "$hits" -gt 0 ]; then grep -i inklyne "$calls" | cut -c1-300 | sed 's/^/    /'; failed+=(inklyne); fi
  if [ ${#failed[@]} -gt 0 ]; then echo "check: failed (${failed[*]})"; exit 1; fi
  echo "check: ok"
}

case ${1:-} in
  --check) shift; check "$@" ;;
  --here) shift; here "$@" ;;
  ""|-h|--help) usage ;;
  *) create "$@" ;;
esac
