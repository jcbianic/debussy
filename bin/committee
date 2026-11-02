#!/usr/bin/env bash
# committee — run a steering committee the Director convened (console).
#   committee <convocation.md>     a file of bridge/inbox/to-committee/
# Frontmatter: thread, message_id, departments (comma-separated ids or "all");
# body: the topic. One chair session (slow) runs one subagent per department and
# writes the minutes to bridge/meetings/<day>/, asks to bridge/asks.md, actions
# to the governor (operating/prompts/committee.md).
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
f=$(readlink -f "${1:?usage: committee <convocation.md>}")
depts=$(awk '/^departments:/ {sub(/^departments:[ \t]*/, ""); print; exit}' "$f")
# The governor is in the roster but not a committee member: it gets the actions.
case ${depts:-all} in all) ids=$(jq -r '.departments[] | select(.id != "governor") | .id' "$ROSTER") ;; *) ids=$(tr ',' '\n' <<<"$depts" | tr -d ' ') ;; esac
prompt="$RUNTIME/committee-$(basename "$f" .md).prompt.md"
{
  cat "$(prompt_path committee)"
  printf '\n## Now\n%s UTC · %s Paris · product repo `%s`, checkout `%s`\n' \
    "$(date -u '+%F %H:%M')" "$(LC_ALL=C TZ=Europe/Paris date '+%a %F %H:%M')" "$INKLYNE_REPO" "$INKLYNE_DIR"
  printf '\n## Convocation (`%s`)\n' "${f#"$GUILDERY_HOME"/}"; cat "$f"
  printf '\n## Invited departments\n'
  for id in $ids; do
    printf '\n### %s\n```json\n' "$id"
    jq --arg id "$id" '.departments[] | select(.id == $id)' "$ROSTER"
    printf '```\nSignals:\n```json\n'
    jq --arg id "$id" '.[$id] // {}' "$RUNTIME/signals.json" 2>/dev/null || echo '{}'
    printf '```\n'
  done
} > "$prompt"
"$here/guildery" spawn "committee" --force --budget 8 --prompt-file "$prompt"
