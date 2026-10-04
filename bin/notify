#!/usr/bin/env bash
# notify — post a message to the Director's Discord channel (ADR 0009 D28).
# Usage: notify "text"   |   notify < file.md
#
# Posts as the responder's bot (REST, no gateway, so it works while the responder
# is down): the Director sees one author, and `reply_to:` in the frontmatter
# threads the answer under the message it answers. Falls back to the webhook,
# then to a log line, so the loop never depends on Discord.
#
# Optional frontmatter (metadata, never posted):
#   ---
#   reply_to: <Director message_id>
#   chat_id: <channel id>        # default DISCORD_CHANNEL_ID
#   ping: false                  # don't notify the Director
#   model: <model id>            # stamped by bin/tick: shown as a small footer,
#   effort: <level>              #   with the effort and
#   context: <pct>               #   the conversation's context fill
#   ---
# The Director is notified by default (DISCORD_DIRECTOR_ID): a reply mentions
# the author it answers, any other post starts with an @mention. Without it,
# Discord posts silently and he only sees updates when he opens the channel.
# Every message also goes to bin/push (his subscribed devices, Discord on or
# off; ping: false pushes nothing), which never blocks this post.
set -euo pipefail
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"

raw=${1:-$(cat)}
fm=$(printf '%s\n' "$raw" | awk 'NR==1 && /^---[[:space:]]*$/ {fm=1; next}
  fm && /^---[[:space:]]*$/ {exit} fm')
body=$(printf '%s\n' "$raw" | awk 'NR==1 && /^---[[:space:]]*$/ {fm=1; next}
  fm && /^---[[:space:]]*$/ {fm=0; next} !fm')
msg=$raw; [ -n "$fm" ] && [ -n "$body" ] && msg=$body
msg=${msg:0:1850}   # Discord content limit is 2000 (mention and footer included)
model=$(printf '%s\n' "$fm" | sed -n 's/^[[:space:]]*model:[[:space:]]*//p' | head -n 1)
ctx=$(printf '%s\n' "$fm" | sed -n 's/^[[:space:]]*context:[[:space:]]*\([0-9]*\).*/\1/p' | head -n 1)
effort=$(printf '%s\n' "$fm" | sed -n 's/^[[:space:]]*effort:[[:space:]]*\([a-z]*\).*/\1/p' | head -n 1)
[ -z "$model" ] || msg="$msg"$'\n'"-# $model${effort:+ · effort $effort}${ctx:+ · contexte $ctx %}"

field() { printf '%s\n' "$fm" | sed -n "s/^[[:space:]]*$1:[[:space:]]*[\"']*\([0-9]*\).*/\1/p" | head -n 1; }
reply_to=$(field reply_to)
chat=$(field chat_id); chat=${chat:-${DISCORD_CHANNEL_ID:-}}
director=${DISCORD_DIRECTOR_ID:-}
printf '%s\n' "$fm" | grep -qiE '^[[:space:]]*ping:[[:space:]]*["'\'']?(false|no|0)' && director=""
if [ -n "$director" ] && [ -z "$reply_to" ]; then msg="<@$director> $msg"; fi
mentions=$(jq -nc --arg d "$director" --arg r "$reply_to" \
  '{parse: []} + (if $d == "" then {} else {users: [$d]} end)
   + (if $d != "" and $r != "" then {replied_user: true} else {} end)')

printf '%s\n' "$raw" | "$(dirname "$(readlink -f "$0")")/push" >/dev/null 2>&1 || true

# Discord off (DISCORD_OFF_FILE, console switch): the post is only logged.
if [ -f "${DISCORD_OFF_FILE:-}" ]; then
  echo "$(date -Iseconds) [notify:discord-off] ${msg:0:200}" >> "$LOGS/notify.log"
  exit 0
fi

# Scoped to this process: sessions must not inherit the bot token.
if [ -f "${DISCORD_BOT_ENV:-}" ]; then . "$DISCORD_BOT_ENV"; fi

if [ -n "${DISCORD_BOT_TOKEN:-}" ] && [ -n "$chat" ]; then
  if jq -n --arg c "$msg" --arg r "$reply_to" --argjson m "$mentions" '{content: $c, allowed_mentions: $m}
       + (if $r == "" then {} else {message_reference: {message_id: $r, fail_if_not_exists: false}} end)' |
     curl -fsS -H "Authorization: Bot $DISCORD_BOT_TOKEN" -H 'Content-Type: application/json' \
       -d @- "https://discord.com/api/v10/channels/$chat/messages" >/dev/null; then
    exit 0
  fi
  echo "$(date -Iseconds) [notify] bot post failed, trying the webhook" >> "$LOGS/notify.log"
fi
if [ -z "${DISCORD_WEBHOOK_URL:-}" ]; then
  echo "$(date -Iseconds) [notify:undelivered] ${msg:0:200}" >> "$LOGS/notify.log"
  exit 0
fi
jq -n --arg c "$msg" --argjson m "$mentions" '{content:$c, username:"The Guildery", allowed_mentions:$m}' |
  curl -fsS -H 'Content-Type: application/json' -d @- "$DISCORD_WEBHOOK_URL" >/dev/null
