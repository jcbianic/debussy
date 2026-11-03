#!/usr/bin/env bash
# conversation — Director ⇄ Guildery conversations as persisted in bridge/, oldest first.
#   conversation [N]                      last N messages (default 12) of the governor's current conversation
#   conversation --thread ID [N]          last N messages of one conversation
#   conversation --thread ID --since T [--agent A]
#                                         what was posted in it after epoch T, handled messages included (what a resumed session missed);
#                                         with --agent, A's own posts cut at 400 characters (it wrote them), with the file holding the rest
#   conversation --current SUBJECT        the current conversation of a subject (dept-<id>, pr-<n>, release-<x>, …)
#   conversation --pending                agent mail waiting for the governor's ops run, in full
# A thread id is <subject> or <subject>-<YYYYmmdd-HHMMSS> (one subject, several
# conversations). Messages from before threads existed (no `thread:`) belong to
# `dept-governor`, the main chat. Order is file mtime: names are written by
# models and are not reliable timestamps.
set -euo pipefail
. "$(dirname "$(readlink -f "$0")")/../guildery.conf"

render() { # file max-chars [pointer: when cut, a line naming the file]
  local f=$1 max=$2 when who id body from to
  when=$(LC_ALL=C TZ=Europe/Paris date -d "@$(stat -c %Y "$f")" '+%a %F %H:%M')
  id=$(fm "$f" message_id); from=$(fm "$f" from); to=$(fm "$f" to)
  case $f in
    # A department asking another in a thread (bin/guildery send --thread)
    # writes to the inbox too: `from:` says who.
    "$INBOX"/*) [ -n "$from" ] && [ "$from" != director ] || from=Director
                who="$from${to:+ → $to}${id:+ · message_id $id}" ;;
    "$MAILBOXES"/*) who="agent ${from:-?}" ;;
    *) who="${from:-Guildery}" ;;
  esac
  body=$(awk 'NR==1 && /^---[[:space:]]*$/ {fm=1; next}
    fm && /^---[[:space:]]*$/ {fm=0; next} !fm' "$f" | sed '/./,$!d')
  if [ "${#body}" -gt "$max" ]; then
    body="${body:0:$max} […]"
    [ -z "${3:-}" ] || body+=$'\n'"(cut at $max characters: the rest in \`${f#"$GUILDERY_HOME"/}\`)"
  fi
  printf '[%s, %s]\n%s\n\n' "$who" "$when" "$body"
}

fm() { awk -v k="$2" 'NR==1 && !/^---/ {exit} NR>1 && /^---/ {exit} $1 == k":" {print $2; exit}' "$1"; }
# own <file> <agent>: written by that agent (`from:`); for the governor also
# the replies with no `from:` (its ops runs', the tick's). An inbox message
# with no `from:` is the Director's.
own() {
  local from; from=$(fm "$1" from)
  [ "$from" = "$2" ] || { [ "$2" = governor ] && [ -z "$from" ] && [[ $1 != "$INBOX"/* ]]; }
}
files() { find "$@" -maxdepth 1 -type f -name '*.md' -printf '%T@ %p\n' 2>/dev/null | sort -n; }
done_boxes() { echo "$INBOX/processed" "$OUTBOX/sent" "$OUTBOX"; }

in_thread() { # thread < "mtime path" lines → same lines, filtered
  local t=$1 m p th
  while read -r m p; do
    th=$(fm "$p" thread)
    if [ "$th" = "$t" ] || { [ -z "$th" ] && [ "$t" = dept-governor ]; }; then echo "$m $p"; fi
  done
}

archived() { [ -f "$CONVERSATIONS/$1.json" ] && jq -e '.archived // .deleted // empty' "$CONVERSATIONS/$1.json" >/dev/null 2>&1; }

case ${1:-} in
  --current)
    # The latest conversation of the subject with activity, archived ones
    # skipped; none left → a new one.
    s=${2:?subject}
    # shellcheck disable=SC2046
    t=$(files $(done_boxes) "$INBOX" "$INBOX"/to-*/ | sort -rn | cut -d' ' -f2- | while read -r p; do
          th=$(fm "$p" thread); [[ $th =~ ^${s//./\\.}(-[0-9]{8}-[0-9]{6})?$ ]] && ! archived "$th" && { echo "$th"; break; }; done || true)
    if [ -z "$t" ]; then t=$s; archived "$s" && t="$s-$(TZ=Europe/Paris date +%Y%m%d-%H%M%S)"; fi
    echo "$t" ;;
  --thread)
    t=${2:?thread id}
    if [ "${3:-}" = --since ]; then
      # What the others posted: replies, and messages handled by another agent
      # of the thread (the Director asking Tech directly in a cadrage). The
      # agent's own posts (--agent) shortened: it wrote them.
      s=${4:?epoch}; a=""; [ "${5:-}" = --agent ] && a=${6:?agent id}
      files "$INBOX/processed" "$OUTBOX/sent" "$OUTBOX" | in_thread "$t" | awk -v s="$s" '$1 > s' | cut -d' ' -f2- |
        while read -r f; do
          if [ -n "$a" ] && own "$f" "$a"; then render "$f" 400 pointer; else render "$f" 4000; fi
        done
    else
      # shellcheck disable=SC2046
      files $(done_boxes) | in_thread "$t" | tail -n "${3:-12}" | cut -d' ' -f2- | while read -r f; do render "$f" 1500; done
    fi ;;
  --pending)
    files "$MAILBOXES/governor" | cut -d' ' -f2- | while read -r f; do
      printf '### %s\n' "${f#"$GUILDERY_HOME"/}"; render "$f" 4000
    done ;;
  *)
    "$0" --thread "$("$0" --current dept-governor)" "${1:-12}" ;;
esac
