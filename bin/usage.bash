#!/usr/bin/env bash
# usage — real Claude subscription quota + weekly pacing (Director rule 2026-09-24:
# every 24h of the week may use ~1/7 of the weekly limit; it resets Thu 21:00).
#   usage          human summary
#   usage refresh  fetch now (ignore the cache), then the human summary
#   usage --json   cached raw quota + computed pace, hours_left, lost_at_reset
#   usage check    exit 0 ok | 1 ahead of pace | 2 5-hour window full
#                       | 3 weekly hard cap | 4 quota unknown
# Source: the OAuth usage endpoint Claude Code's /usage reads, with the token
# Claude Code keeps in ~/.claude/.credentials.json ($CLAUDE_CREDENTIALS) or, no
# such file (macOS), in the Keychain entry « Claude Code-credentials » (same
# JSON, read with `security`). Cached for USAGE_TTL_S.
set -euo pipefail
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"
mkdir -p "$RUNTIME"
cache="$RUNTIME/usage.json"

# Claude Code's credentials JSON: the file, else (macOS) its Keychain entry.
credentials() {
  if [ -e "$CLAUDE_CREDENTIALS" ]; then cat "$CLAUDE_CREDENTIALS"
  elif command -v security >/dev/null; then security find-generic-password -s "Claude Code-credentials" -w
  else return 1; fi
}

fetch() {
  local tok
  tok=$(credentials 2>/dev/null | jq -r '.claudeAiOauth.accessToken // empty' 2>/dev/null) || return 1
  [ -n "$tok" ] || return 1
  # The reading in hand before any file: a failed fetch leaves no empty $cache.tmp behind.
  local out
  out=$(curl -fsS -m 15 https://api.anthropic.com/api/oauth/usage \
    -H "Authorization: Bearer $tok" -H 'anthropic-beta: oauth-2025-04-20' |
    jq --arg t "$(date -u +%s)" '{fetched_at: ($t | tonumber), five_hour, seven_day}') || return 1
  printf '%s\n' "$out" > "$cache.tmp" && mv "$cache.tmp" "$cache"
}

# A cache read before a reset is stale the moment the reset passes
# (2026-10-01 21:00:04: a 96% reading from 20:58 re-paused the new week at 0%),
# and so is one read before the credentials changed (another account, another
# quota). A 5-hour window with no reset date has not started: nothing to pass.
fresh() {
  [ -s "$cache" ] && [ ! "$CLAUDE_CREDENTIALS" -nt "$cache" ] &&
    [ $(( $(date -u +%s) - $(jq -r .fetched_at "$cache") )) -lt "$USAGE_TTL_S" ] &&
    jq -e --argjson now "$(date -u +%s)" '
      def ts: sub("\\.[0-9]+"; "") | sub("\\+00:00$"; "Z") | fromdateiso8601? // 0;
      (.seven_day.resets_at // "" | ts) > $now
      and (.five_hour.resets_at == null or (.five_hour.resets_at | ts) > $now)' \
      "$cache" >/dev/null
}
if [ "${1:-}" = refresh ]; then
  fetch || { echo "quota fetch failed (no credentials or endpoint unreachable)" >&2; exit 4; }
  set --
else
  fresh || fetch || true
fi

# Readings the tick logged (tick.log: "idle (<this script's line>)", wake,
# hard-stop…), old and current line format: [{t, u, r}] = epoch, % of the week
# used, epoch of the reset that reading announced.
samples() {
  [ -s "$LOGS/tick.log" ] || { echo '[]'; return; }
  tail -n 20000 "$LOGS/tick.log" | { grep -aE 'week [0-9.]+% used|[0-9.]+ % utilisés' || true; } |
    jq -Rs '
      def lts: (.[0:19] + "Z" | fromdateiso8601)
        - (if .[19:20] == "-" then -1 else 1 end) * ((.[20:22] | tonumber) * 3600 + (.[23:25] | tonumber) * 60);
      [split("\n")[]
       | capture("^(?<t>[0-9]{4}-[0-9-]{5}T[0-9:]{8}[+-][0-9]{2}:[0-9]{2}) .*?(?:week (?<a>[0-9.]+)% used|(?<b>[0-9.]+) % utilisés).* resets (?<r>[0-9]{4}-[0-9-]{5}T[0-9]{2}:[0-9]{2})Z")?
       | {t: (.t | lts), u: ((.a // .b) | tonumber), r: (.r + ":00Z" | fromdateiso8601)}]'
}

# Pace: the allowance at any moment is (elapsed hours + 24) / 168 of the week,
# i.e. each day's seventh is available from the start of that day. With
# PACE_UNTIL inside the current week, 168 becomes the hours up to PACE_UNTIL.
# lost_at_reset: the share of the week left unused at the reset if the last
# 24 h's rate goes on, max(0, 100 − used − rate × hours_left). The rate is
# taken on the current window only: readings announcing another reset (±1 h)
# or older than the last drop of the reading (a reset, even one Anthropic
# moved, as on 2026-10-02) don't count. Under 1 h of readings: null (unknown).
pace() {
  [ -s "$cache" ] || return 1
  local pu=null
  if [ -n "${PACE_UNTIL:-}" ]; then pu=$(date -u -d "$PACE_UNTIL" +%s); fi
  jq --argjson now "$(date -u +%s)" --argjson pu "$pu" --slurpfile samples <(samples) '
    (.seven_day.resets_at | sub("\\.[0-9]+"; "") | sub("\\+00:00$"; "Z") | fromdateiso8601) as $reset
    | ($reset - 604800) as $start
    | (($now - $start) / 3600) as $elapsed_h
    | (if $pu != null and $pu > $start and $pu <= $reset
       then ($pu - $start) / 3600 else 168 end) as $week_h
    | .fetched_at as $f | .seven_day.utilization as $used
    | ([($samples[0] // [])[] | select(.t >= ([$now - 86400, $start] | max) and .t < $f
                            and ((.r - $reset) | fabs) <= 3600)] | sort_by(.t)
       + [{t: $f, u: $used}]
       | reduce .[] as $s ([]; if length > 0 and $s.u < .[-1].u then [$s] else . + [$s] end)) as $win
    | (($win[-1].t - $win[0].t) / 3600) as $span_h
    | (if $span_h >= 1 then ($win[-1].u - $win[0].u) / $span_h else null end) as $rate
    | ([0, ($reset - $now) / 3600] | max) as $left
    | . + { week_used: $used,
            five_hour_used: .five_hour.utilization,
            elapsed_h: ($elapsed_h * 10 | round / 10),
            allowance: ([100, (($elapsed_h + 24) / $week_h * 100)] | min | . * 10 | round / 10),
            pace_h: ($week_h * 10 | round / 10),
            resets_at: .seven_day.resets_at,
            hours_left: ($left * 10 | round / 10),
            rate_pct_h: (if $rate == null then null else $rate * 100 | round / 100 end),
            rate_span_h: ($span_h * 10 | round / 10),
            lost_at_reset: (if $rate == null then null
                            else [0, 100 - $used - $rate * $left] | max | . * 10 | round / 10 end),
            stale_s: ($now - .fetched_at) }' "$cache"
}

case ${1:-} in
  --json) pace || { echo '{"error":"quota unknown"}'; exit 4; } ;;
  check)
    p=$(pace) || exit 4
    [ "$(jq '.stale_s' <<<"$p")" -lt 3600 ] || exit 4
    jq -e --argjson h "$WEEKLY_HARD_PCT" '.week_used >= $h' <<<"$p" >/dev/null && exit 3
    jq -e --argjson f "$FIVE_HOUR_HOLD_PCT" '.five_hour_used >= $f' <<<"$p" >/dev/null && exit 2
    # Director "use the week" instruction (guildery.conf § budget): no weekly pace.
    [ -n "${BUDGET_NO_PACE:-}" ] && exit 0
    jq -e '.week_used > .allowance' <<<"$p" >/dev/null && exit 1
    exit 0 ;;
  "")
    p=$(pace) || { echo "quota unknown (no credentials or endpoint unreachable)"; exit 4; }
    jq -j '"\(.week_used * 10 | round / 10) % utilisés · \(.hours_left | round) h avant le reset · "
      + (if .lost_at_reset == null then "~? % perdus (rythme inconnu)"
         else "~\(.lost_at_reset | round) % perdus à ce rythme" end)
      + " · \(.allowance)% allowed at +\(.elapsed_h)h"
      + (if .week_used > .allowance then " — AHEAD OF PACE" else " — on pace" end)
      + (if .pace_h < 168 then " (paced over \(.pace_h)h)" else "" end)
      + " · 5h window \(.five_hour_used)% · resets \(.resets_at[0:16])Z"' <<<"$p"
    lv=()
    [ -n "$BUDGET_WEEK" ] && lv+=("week $BUDGET_WEEK until $(LC_ALL=C TZ=Europe/Paris date -d "$BUDGET_WEEK_UNTIL" '+%a %H:%M')")
    [ -n "$BUDGET_5H" ] && lv+=("5h $BUDGET_5H until $(LC_ALL=C TZ=Europe/Paris date -d "$BUDGET_5H_UNTIL" '+%a %H:%M')")
    if [ ${#lv[@]} -gt 0 ]; then
      printf ' · Director budget: %s' "${lv[0]}"; [ ${#lv[@]} -gt 1 ] && printf ', %s' "${lv[1]}"; printf ' Paris'
    fi
    echo ;;
  *) echo "usage: usage [refresh|--json|check]" >&2; exit 2 ;;
esac
