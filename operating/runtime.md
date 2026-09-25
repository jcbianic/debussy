# Runtime — heartbeat, sessions, bridge (v0)

Implements ADR 0009. Everything is bash + `claude -p`. State lives in
`runtime/`, which is gitignored and ephemeral. Durable conversation lives in
`bridge/` and `memory/`.

## Pieces
| File | Role |
|---|---|
| `guildery.conf` | paths, AIR model roles (`scout`→haiku, `default`→sonnet, `slow`→opus), permission mode, budgets |
| `bin/tick` | 15-min heartbeat. Bash gate, zero tokens when idle (see below) |
| `bin/guildery` | control plane: `ps`, `spawn`, `stop`, `logs`, `send`, `reconcile` |
| `bin/usage` | real subscription quota (weekly + 5-hour) and the weekly pace check |
| `bin/notify` | posts to `#guildery` as the responder's bot (threaded via `reply_to:` frontmatter); webhook fallback, then log only |
| `bin/conversation` | the Director ⇄ Guildery chat from `bridge/`, oldest first (`--pending`: not handled yet); the tick feeds it to the governor |
| `bin/review` | opens a decision batch (`*.json`) in the browser; answers land in `bridge/inbox/` (see `bridge/review/README.md`) |
| `bin/build` | `bin/build <issue> <branch> <specialist> [spawn opts]`: worktree on `RELEASE_BRANCH` + builder session (`operating/prompts/builder.md`) |
| `bin/pr-review` | `bin/pr-review <pr> [spawn opts]`: reviewer session in the PR's worktree; posts one "Guildery review" comment (`operating/prompts/reviewer.md`) |
| `bin/responder` | always-on Claude Code session with the `discord` channel plugin (inbound) |
| `operating/prompts/governor.md` | governor instructions (v0: triage only) |
| `operating/prompts/responder.md` | responder instructions (relay only) |
| `ops/systemd/guildery-tick.{service,timer}` | user timer `*:0/15`, symlinked into `~/.config/systemd/user/` |
| `ops/systemd/guildery-responder.service` | runs `bin/responder` in tmux (socket `guildery`), `Restart=always` |

## What a tick does
1. `reconcile`: running sessions whose process died are marked `lost`.
2. Flush `bridge/outbox/*.md` to Discord, oldest first by mtime, then move them
   to `outbox/sent/`. This still happens while paused.
3. `operating/PAUSE` present → stop here.
4. Pacing on the real quota (`bin/usage check`): weekly quota ≥ `WEEKLY_HARD_PCT`
   → write `PAUSE` and alert. 5-hour window ≥ `FIVE_HOUR_HOLD_PCT` → hold until it
   rolls. Ahead of the weekly pace → a governor woken by agent mail only runs on
   `scout`; Director messages always get `default`.
5. Gate: something in `bridge/inbox/` or `runtime/mailboxes/governor/`, and no
   governor running → `guildery spawn governor` with a generated prompt
   (`runtime/governor.prompt.md`): `governor.md` + the time, release branch,
   latest journal, the last 12 chat messages and the new ones. Otherwise log
   `idle` or `busy`.

When the governor ends, its runner calls `tick --followup`: the reply is posted
at once, and if messages arrived while it ran (not in `runtime/governor.pending`)
the tick goes on and wakes it again. An inbox it failed to drain waits for the
next regular tick, so a failing governor never loops.

The tick is `flock`-guarded, so ticks never overlap. Spawned sessions get their
own process group, and `stop` kills the whole tree. The tick unit uses
`KillMode=process`: with the default, systemd kills every session the oneshot
spawned as soon as the tick exits.

## Weekly pacing
Director rule (2026-09-24): the weekly quota resets Thursday 21:00, and each 24h
may use about 1/7 of it. `bin/usage` reads the same quota Claude Code's `/usage`
shows (OAuth usage endpoint, token from `~/.claude/.credentials.json`, cached
5 min in `runtime/usage.json`). At +N hours into the week the allowance is
`(N+24)/168`, so each day's seventh is available from that day's start.
`PACE_UNTIL` in `guildery.conf` compresses one week: 168 becomes the hours up to
that time, and it is ignored once the week resets past it.
`guildery spawn` refuses to start a session when the week is ahead of pace
(`--force` overrides, and the tick uses it for the scout governor). If the quota
can't be read, spawn is allowed and the tick drops the governor to `scout`.
`SESSION_BUDGET_USD` stays as a per-session runaway cap.

## Responder (inbound Discord)
For each Director message, the responder either flips `operating/PAUSE`
(`PAUSE`/`RESUME`), replies with `guildery ps` (the literal `status`/`ps`), or
writes the message to `bridge/inbox/` and starts `guildery-tick.service` right
away. The governor's reply goes out through `bridge/outbox/` and `bin/notify`,
posted by the same bot and threaded under the Director's message, typically a
minute or two later. The responder never posts the outbox itself. It runs without
the claude.ai connectors (`ENABLE_CLAUDEAI_MCP_SERVERS=false`). Permission prompts
are relayed to the Director's Discord DM. Its prompt is read at startup:
`systemctl --user restart guildery-responder.service` after editing it.

## Everyday use
```bash
bin/usage                                  # week used vs allowed, 5h window
bin/guildery ps -a                         # what ran / is running, with cost
bin/guildery spawn tech --model slow --cwd "$INKLYNE_DIR" --agent backend-lead -- "…"
bin/guildery stop 575b                     # id prefix is enough
bin/guildery spawn build-1903 --resume 8cea57ea -- "follow-up for the builder"   # forks it, same cwd/model
bin/build 1904 1904-feat-margin-current-worklist backend-dev --model slow --budget 12
bin/pr-review 1906 --model slow --budget 4
bin/guildery logs 575b
bin/guildery send governor "reprioritize: …"
echo "…" > bridge/inbox/$(date +%Y%m%dT%H%M%S)-director.md   # talk to the governor
touch operating/PAUSE                      # kill-switch;  rm to resume
tail -f runtime/logs/tick.log
systemctl --user list-timers guildery-tick.timer
```

## Secrets
- `~/.config/guildery/secrets.env` (outside the repo, mode 600): `DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/…"` (fallback when the bot post fails)
- `~/.claude/channels/discord/.env` (written by `/discord:configure`): `DISCORD_BOT_TOKEN=…`. `bin/notify` sources it itself, so sessions never inherit the token.
- `~/.claude/channels/discord/access.json`: allowlist + channel opt-ins (`/discord:access`)
- The channel id (`DISCORD_CHANNEL_ID`) is not a secret: `guildery.conf`.

## Discord setup (one-time)
1. Create a private server with a `#guildery` channel. Turn on Developer Mode
   (User Settings → Advanced) so you can copy IDs.
2. **Webhook (outbound):** `#guildery` → Edit Channel → Integrations → Webhooks →
   New → Copy URL → paste it into `secrets.env`. Check with `bin/notify "hello"`.
3. **Bot (inbound):** in the Developer Portal, create an app. Under Bot, enable
   *Message Content Intent*, turn *Public Bot* off, then Reset Token. Under OAuth2
   → URL Generator, pick scope `bot` with View Channels, Send Messages, Send
   Messages in Threads, Read Message History, Attach Files and Add Reactions.
   Open the generated URL to add the bot to the server.
4. Run `bin/responder` in a terminal, then:
   `/discord:configure <token>`, restart `bin/responder`, DM the bot,
   `/discord:access pair <code>`, `/discord:access policy allowlist`,
   `/discord:access group add <#guildery channel id> --no-mention --allow <your user id>`.
   Quit. (Equivalent without pairing: write `access.json` directly with
   `dmPolicy: "allowlist"`, your user ID in `allowFrom`, and the channel under
   `groups` with `requireMention: false`; the server re-reads it on every message.)
5. `systemctl --user enable --now guildery-responder.service`.
   To attach: `tmux -L guildery attach -t responder` (detach with `C-b d`).

## Known v0 limits
- The quota endpoint is undocumented (it's what Claude Code's `/usage` reads).
  If it changes, `bin/usage` reports "unknown" and pacing stops being enforced.
- The governor only triages: it spawns no work and does not touch inklyne.
- **Responder live since 2026-09-25** (org channels now allowed). Before that it
  was parked, see `memory/journal/2026-09-24.md`. The plugin stays **disabled at
  user scope**; `bin/responder` enables it via `--settings`. Every enabled copy
  logs into the bot gateway, so enabling it globally would make every session
  (builders, reviewers, your own) ack Director messages and hold Discord tools.
- The responder is not in `runtime/sessions/`: it is interactive, so it does not
  report cost. `@dept` messages go to the inbox with `to: <dept>`; department
  heads are not wired yet.
- Governor replies reach Discord when the governor ends (claude -p start + one
  run, usually 1–2 min). The responder's own `status` replies are not persisted,
  so the governor does not see them in the conversation.
