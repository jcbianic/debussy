# allow.sh — pre-approved tool rules, sourced by bin/tick (governor ops run)
# and bin/converse (conversation turns). Required, not optional: auto mode does
# not apply on haiku (scout), so without these every write is denied in -p, the
# inbox never drains, and each tick re-wakes the session.
# Models often use absolute paths; legacy `mv <abs>/:*` rules never match them,
# the space-wildcard form does. Destinations pinned to processed/.

allow_governor() {
  printf '%s\n' \
    "Edit(./bridge/outbox/**)" "Write(./bridge/outbox/**)" \
    "Edit(./bridge/asks.md)" "Write(./runtime/drive/verdict.json)" "Edit(./runtime/drive/verdict.json)" \
    "Edit(./memory/journal/**)" "Write(./memory/log/conversations/**)" "Edit(./memory/log/conversations/**)" \
    "Edit(./operating/PAUSE)" "Bash(rm -f operating/PAUSE)" "Bash(rm -f $PAUSE_FILE)" \
    "Bash(mv runtime/mailboxes/governor/* runtime/mailboxes/governor/processed*)" \
    "Bash(mv $MAILBOXES/governor/* $MAILBOXES/governor/processed*)" \
    "Bash(mv bridge/inbox/to-governor/* bridge/inbox/processed*)" \
    "Bash(mv $INBOX/to-governor/* $INBOX/processed*)" \
    "Bash(bin/guildery ps:*)" "Bash(bin/stack ls:*)" "Bash(bin/stack url:*)" "Bash(bin/pr-size:*)" \
    "Bash(gh pr list:*)" "Bash(gh pr view:*)" "Bash(gh pr diff:*)" "Bash(gh issue view:*)" "Bash(gh issue list:*)" \
    "Bash(git -C $INKLYNE_DIR log:*)" "Bash(git -C $INKLYNE_DIR branch:*)" \
    "Bash(bin/build:*)" "Bash(bin/pr-review:*)" "Bash(bin/guildery spawn:*)" \
    "Bash(gh issue create:*)" "Bash(gh issue comment:*)" "Bash(gh issue edit:*)" \
    "Bash(gh pr edit:*)" "Bash(gh pr comment:*)"
}

# A department head answers, asks and hands work to the governor; it can't
# spawn or edit code.
allow_department() { # id
  printf '%s\n' \
    "Edit(./bridge/outbox/**)" "Write(./bridge/outbox/**)" "Edit(./bridge/asks.md)" \
    "Bash(mv bridge/inbox/to-$1/* bridge/inbox/processed*)" "Bash(mv $INBOX/to-$1/* $INBOX/processed*)" \
    "Write(./memory/log/conversations/**)" "Edit(./memory/log/conversations/**)" \
    "Bash(bin/guildery send governor:*)" "Bash(bin/guildery ps:*)" "Bash(bin/stack ls:*)" "Bash(bin/observe stats:*)" \
    "Bash(gh pr list:*)" "Bash(gh pr view:*)" "Bash(gh pr diff:*)" "Bash(gh issue view:*)" "Bash(gh issue list:*)" \
    "Bash(git -C $INKLYNE_DIR log:*)" "Bash(git -C $INKLYNE_DIR show:*)"
}
