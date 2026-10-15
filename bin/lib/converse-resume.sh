# converse-resume.sh — sourced by bin/converse: may a conversation turn resume
# the thread's previous session, or must it start fresh?
#   too_heavy_or_old <session record runtime/sessions/<id>.json> [now epoch]
# Succeeds and prints why ("context 648k >= 150k", "idle 7.2 h > 5 h") when the
# session must not be resumed; fails, silent, when it may. A resumed turn sends
# the whole transcript again, and after an hour without a message the prompt
# cache is cold: a full cache write of it (648k tokens on Opus: 5.2 $, past the
# per-turn cap, the turn dies unanswered). Heavy: its context_tokens is at least
# CONVERSE_RESUME_MAX_TOKENS; a turn stopped at its budget cap records 0 or
# nothing there, then its transcript is at least CONVERSE_RESUME_MAX_BYTES. Old:
# it ended (ended_at, else started_at) more than CONVERSE_RESUME_MAX_AGE_H hours
# ago. The three settings: guildery.conf.
too_heavy_or_old() {
  local rec=$1 now=${2:-$(date +%s)} tok tr bytes end
  tok=$(jq -r '.context_tokens // 0 | floor' "$rec")
  if [ "$tok" -gt 0 ]; then
    if [ "$tok" -ge "$CONVERSE_RESUME_MAX_TOKENS" ]; then
      echo "context $((tok / 1000))k >= $((CONVERSE_RESUME_MAX_TOKENS / 1000))k"; return 0
    fi
  else
    tr=$(jq -r '.transcript // ""' "$rec")
    bytes=$(stat -L -c %s "$tr" 2>/dev/null || echo 0)
    if [ "$bytes" -ge "$CONVERSE_RESUME_MAX_BYTES" ]; then
      echo "no context recorded, transcript $((bytes / 1000)) kB >= $((CONVERSE_RESUME_MAX_BYTES / 1000)) kB"; return 0
    fi
  fi
  end=$(date -d "$(jq -r '.ended_at // .started_at' "$rec")" +%s)
  LC_ALL=C awk -v idle=$((now - end)) -v max="$CONVERSE_RESUME_MAX_AGE_H" \
    'BEGIN { h = idle / 3600; if (h > max) { printf "idle %.1f h > %s h\n", h, max; exit 0 } exit 1 }'
}
