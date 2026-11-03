#!/usr/bin/env bash
# converse — one turn of a Director conversation: the common machinery behind
# the governor's chat (Discord + console), a department, a release, a card.
#   converse <agent> <thread>
# agent: an id of departments/roster.json (`governor` included); thread: the
# conversation (see bin/conversation). Its waiting messages sit in
# bridge/inbox/to-<agent>/, routed there by bin/tick, which runs one turn per
# agent at a time.
# A turn resumes the thread's previous Claude Code session (in place: --resume), so the agent
# keeps what it read and said, and only gets the time, what was posted in the
# thread since (its own posts cut short: conversation --agent) and the new
# messages. The first turn of a thread, one whose transcript is gone, or one
# whose previous session is heavy or old (bin/lib/converse-resume.sh: CONVERSE_RESUME_MAX_TOKENS,
# CONVERSE_RESUME_MAX_BYTES, CONVERSE_RESUME_MAX_AGE_H; a resumed turn on a cold
# cache re-writes the whole context, past the turn's budget) starts fresh: the
# agent's prompt, the conversation protocol (operating/prompts/conversation.md)
# and the last 12 messages; why it did not resume goes to stderr in one line.
# bin/guildery records the model and the context fill of each turn.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
. "$here/lib/converse-resume.sh"
agent=${1:?usage: converse <agent> <thread>}; thread=${2:?usage: converse <agent> <thread>}
row=$(jq -c --arg id "$agent" '.departments[] | select(.id == $id)' "$ROSTER")
[ -n "$row" ] || { echo "unknown agent: $agent" >&2; exit 2; }
box="$INBOX/to-$agent"
mapfile -t msgs < <(grep -lx "thread: $thread" "$box"/*.md 2>/dev/null | xargs -r ls -tr)
[ ${#msgs[@]} -gt 0 ] || { echo "nothing for $agent in $thread"; exit 0; }

if [ "$agent" = governor ]; then
  role=governor budget=$SESSION_BUDGET_USD persona="$(prompt_path governor)"
else
  role="dept-$agent" budget=$DEPT_BUDGET_USD persona="$(prompt_path department)"
fi

# Model role and effort: the Director's setting for this conversation, else his
# default for the department (console), else guildery.conf's. AIOps framing an
# idea (its proposal-* thread) skips its department's default and falls back to
# slow/high; any other agent there, the governor included, follows the common
# order (proposal 2026-10-22-d2).
settings="$CONVERSATIONS/$thread.json"
subject=$thread; [[ $thread =~ ^(.*)-[0-9]{8}-[0-9]{6}$ ]] && subject=${BASH_REMATCH[1]}
framing=""; [[ $agent == ops && $subject == proposal-* ]] && framing=1
pick() { # key
  { jq -r --arg k "$1" '.[$k] // empty' "$settings" 2>/dev/null
    [ -n "$framing" ] || jq -r --arg a "$agent" --arg k "$1" '.[$a][$k] // empty' "$DEPT_DEFAULTS" 2>/dev/null; } | grep -m1 . || true
}
mrole=$(pick model); effort=$(pick effort)
if [ -n "$framing" ]; then mrole=${mrole:-slow} effort=${effort:-high}; else mrole=${mrole:-default}; fi
# A summary asked for (console: Résumer): the whole history, not the last 12.
summarize=""; grep -qx 'summarize: true' "${msgs[@]}" && summarize=1
history=12; [ -n "$summarize" ] && history=200 && mkdir -p "$SUMMARIES"

# The thread's last finished turn of this agent whose Claude Code transcript
# is still on disk ($CLAUDE_DIR/projects/<slug>/<session>.jsonl; none from
# before the Director deleted a conversation of the same id; an omp turn, from
# 2026-10-02 to proposal 2026-10-31-d14, isn't resumed: the history below
# carries it). Per agent: a cadrage thread has several voices, each with
# its own session. A permanent thread (gov-<id>, the governor's with a
# department) never resumes: each ask is a fresh turn with the last messages,
# so its context doesn't grow for good. Nor does a heavy or old one (above):
# that turn starts fresh too, like the first of the thread.
deleted=$(jq -r '.deleted // ""' "$settings" 2>/dev/null || true)
prev=""
[[ $thread == gov-* ]] || prev=$(jq -r --arg t "$thread" --arg d "$deleted" --arg r "$role" 'select(.thread == $t and .role == $r and .status != "running" and .started_at > $d
                                and .agent == "claude" and .session != null)
         | "\(.started_at) \(.id) \(.session)"' "$SESSIONS"/*.json 2>/dev/null | sort -r | while read -r _ id sid; do
         compgen -G "$CLAUDE_DIR/projects/*/$sid.jsonl" >/dev/null && { echo "$id"; break; }; done || true)
if [ -n "$prev" ] && why=$(too_heavy_or_old "$SESSIONS/$prev.json"); then
  echo "converse $agent $thread: fresh session ($why)" >&2; prev=""
fi

case $subject in
  dept-governor) about="the main chat with the Director (Discord and the console's Conversation tab): your replies are posted to Discord" ;;
  dept-*) about="the Director's conversation with the $(jq -r .name <<<"$row") department" ;;
  gov-*) about="the governor's permanent thread with your department (\`department.md\` § *The governor's thread*): it hands you your slice of its work; your reply goes to its mailbox and wakes it. Each turn here starts fresh with the thread's last messages" ;;
  pr-*) about="PR #${subject#pr-} (\`gh pr view ${subject#pr-} -R $INKLYNE_REPO\`, its review and its code)" ;;
  issue-*) about="issue #${subject#issue-} (\`gh issue view ${subject#issue-} -R $INKLYNE_REPO\`)" ;;
  release-*) about="release ${subject#release-} (branch \`release/${subject#release-}\`, its milestone and PRs)" ;;
  grill-*) about="the grill of release ${subject#grill-} (\`bridge/grills/${subject#grill-}.json\`: the plan and the questions put to the Director, each with its \`owner\` department; branch \`release/${subject#grill-}\`, its milestone and PRs; department.md *Grill*). Product leads it; the department owning a question answers when he asks to dig or when Product asks it. His answers to its questions arrive here as \`grill:\` messages"
    if [ "$agent" = product ]; then about="$about. You lead it"; else about="$about. You are a second voice in it: answer what you were asked"; fi ;;
  review-*) about="the review of release ${subject#review-} (\`bridge/release-reviews/${subject#review-}.json\`: its verdict and findings; branch \`release/${subject#review-}\`, its milestone and PRs). His triage of each finding arrives here as \`review:\` messages" ;;
  scope-*) about="the cadrage of release ${subject#scope-} (which issues the milestone \`${subject#scope-}\` holds, their \`priority:*\` and \`dept:*\` labels, the release's semver nature; department.md *Cadrage*). Product leads it; other departments speak in it when Product or the Director asks them. His validation of the scope arrives here as a \`scope:\` message"
    if [ "$agent" = product ]; then about="$about. You lead it"; else about="$about. You are a second voice in it: answer what you were asked"; fi ;;
  straighten-*) about="the mise au carré of release ${subject#straighten-} (\`bridge/straighten/${subject#straighten-}.json\`: what bin/straighten put in order and left; branch \`release/${subject#straighten-}\` against main, the milestone's labels, the PR to main)" ;;
  ask-*) about="the open ask \`${subject#ask-}\` of bridge/asks.md" ;;
  proposal-*) about="the improvement \`${subject#proposal-}\` of the Auto-amélioration board (its framing: \`memory/log/proposals/\`, the weekly file or \`${subject#proposal-}.json\`; an idea not framed yet has none: your charter § *Frame an idea*)" ;;
  unblock-card-issue-*|unblock-card-pr-*|unblock-card-proposal-*|unblock-card-ask-*|unblock-card-release-*)   # issue/pr: <N> or <context>-<N>
    # one card's « Débloquer » (proposal 2026-11-03-d2); the live excerpt (## The card) is service/converse.py's, not this way back's
    ubk=${subject#unblock-card-}; ubt=${ubk%%-*}; ubr=${ubk#"$ubt"-}
    about="one card the Director wants moving again: the $ubt \`$ubr\` (\`gh issue view\` / \`gh pr view $ubr -R $INKLYNE_REPO --comments\`, its framing, its ask line or its release). He says what is stuck; read the card yourself (state, labels, last \`Attend :\` comment, its PR and sessions, the journal lines citing it; governor.md § *Unblocking a card*): act in the turn, and close the thread with its bilan once the card moves" ;;
  unblock-*) # unblock-<x.y.z>-<key>: one blocker of the release's « Bloquée » cards (console blockerOf)
    ubv=${subject#unblock-}; ubv=${ubv%%-*}; ubk=${subject#unblock-"$ubv"-}
    case $ubk in
      main-*) what="« ${ubk#main-} dans main » (its PR to main, merged by the Director)" ;;
      autre) what="nothing the console could group: neither « X.Y.Z dans main » nor any #N (or no \`Attend :\` comment at all)" ;;
      *) what="#$ubk (the first #N of the line, no « X.Y.Z dans main » in it)" ;;
    esac
    about="the cards of release $ubv blocked on one same thing: the open issues of milestone \`$ubv\` labelled \`status:blocked\` whose last \`Attend :\` comment waits, by its first line, on $what (the console groups them so: « X.Y.Z dans main » first, else the line's first #N, else « autre »; \`gh issue list -R $INKLYNE_REPO --milestone $ubv --label status:blocked --state open --json number,title,comments\`). The Director wants to unblock them in conversation (governor.md § *Unblocking with the Director*)" ;;
  *) about="\`$subject\`" ;;
esac

now() {
  printf '\n## Now\n%s UTC · %s Paris · release branch `%s` · product repo `%s` (`gh -R %s …`), checkout `%s`\n' \
    "$(date -u '+%F %H:%M')" "$(LC_ALL=C TZ=Europe/Paris date '+%a %F %H:%M')" "$RELEASE_BRANCH" \
    "$INKLYNE_REPO" "$INKLYNE_REPO" "$INKLYNE_DIR"
  printf -- '- Latest journal: `%s`\n' "$(ls "$GUILDERY_HOME"/memory/journal/*.md | sort | tail -n 1 | sed "s|^$GUILDERY_HOME/||")"
}
signals() {
  [ "$agent" = governor ] && return 0
  printf '\n## Signals (computed by the console from live state)\n```json\n'
  jq --arg id "$agent" '.[$id] // {}' "$RUNTIME/signals.json" 2>/dev/null || echo '{}'
  printf '```\n'
}

prompt="$RUNTIME/converse-$agent.prompt.md"
{
  if [ -n "$prev" ]; then
    printf '# Next turn of this conversation\nSame thread (`%s`), resumed: your earlier turns are above. Live state may have moved since: check sources again before any status answer.\n' "$thread"
    now; signals
    since=$(date -d "$(jq -r '.ended_at // .started_at' "$SESSIONS/$prev.json")" +%s)
    posted=$("$here/conversation" --thread "$thread" --since "$since" --agent "$agent")
    [ -z "$posted" ] || printf '\n## Posted in this conversation since your last turn\n\n%s\n' "$posted"
  else
    cat "$persona"; printf '\n'; cat "$(prompt_path conversation)"
    now
    [ "$agent" = governor ] || printf '\n## Your department\n```json\n%s\n```\n' "$(jq . <<<"$row")"
    charter="$INSTANCE_DIR/departments/$agent/charter.md"   # the instance's, else the engine's model (guildery.conf § Instance); the governor's too
    [ -f "$charter" ] || charter="$GUILDERY_HOME/departments/$agent/charter.md"
    if [ -f "$charter" ]; then printf '\n## Charter\n'; cat "$charter"; else printf '\n(No charter written yet: departments/README.md is the reference.)\n'; fi
    signals
    printf '\n## This conversation\nThread `%s`, about %s. You answer as `%s`; your inbox for it is `%s/`.\n' \
      "$thread" "$about" "$agent" "${box#"$GUILDERY_HOME"/}"
    printf '\n## Conversation so far (oldest first, already answered)\n\n'
    "$here/conversation" --thread "$thread" "$history"
  fi
  printf '\n## New messages to handle\n\n'
  for f in "${msgs[@]}"; do printf '### %s\n' "${f#"$GUILDERY_HOME"/}"; cat "$f"; echo; done
  if [ -n "$summarize" ]; then
    printf '\n## Summary requested\nThe Director asked for a summary of this whole conversation (the message with `summarize: true`). Write it to `%s/%s.md`, in French, factual, at most 400 words, from the conversation itself and the sources you checked in it:\n' \
      "${SUMMARIES#"$GUILDERY_HOME"/}" "$thread"
    printf '```\n# <what it was about> — %s, <first day> → <last day>\n## Décidé\n## Ouvert\n## Actions (qui, quoi)\n## Références (PR/issues, asks, fichiers)\n```\n' "$agent"
    printf 'Then reply in the thread as usual, with `summary: %s/%s.md` in the frontmatter and the gist in three lines.\n' \
      "${SUMMARIES#"$GUILDERY_HOME"/}" "$thread"
  fi
} > "$prompt"

# --force: the Director is waiting on this answer.
"$here/guildery" spawn "$role" --thread "$thread" --dept "$agent" ${prev:+--resume "$prev"} --force --model "$mrole" \
  ${effort:+--effort "$effort"} --budget "$budget" --prompt-file "$prompt"
