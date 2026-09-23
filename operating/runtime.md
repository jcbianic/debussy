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
| `bin/notify` | posts to the Discord webhook; only logs if none is configured |
| `operating/prompts/governor.md` | governor instructions (v0: triage only) |
| `ops/systemd/guildery-tick.{service,timer}` | user timer `*:0/15`, symlinked into `~/.config/systemd/user/` |

## What a tick does
1. `reconcile`: running sessions whose process died are marked `lost`.
2. Flush `bridge/outbox/*.md` to Discord, then move them to `outbox/sent/`. This
   still happens while paused.
3. `operating/PAUSE` present → stop here.
4. Budget proxy: sum `cost_usd` of this ISO week's sessions. Soft cap → the
   governor runs on `scout`. Hard cap → write `PAUSE` and alert.
5. Gate: something in `bridge/inbox/` or `runtime/mailboxes/governor/`, and no
   governor running → `guildery spawn governor`. Otherwise log `idle` or `busy`.

The tick is `flock`-guarded, so ticks never overlap. Spawned sessions get their
own process group, and `stop` kills the whole tree.

## Everyday use
```bash
bin/guildery ps -a                         # what ran / is running, with cost
bin/guildery spawn tech --model slow --cwd "$INKLYNE_DIR" --agent backend-lead -- "…"
bin/guildery stop 575b                     # id prefix is enough
bin/guildery logs 575b
bin/guildery send governor "reprioritize: …"
echo "…" > bridge/inbox/$(date +%Y%m%dT%H%M%S)-director.md   # talk to the governor
touch operating/PAUSE                      # kill-switch;  rm to resume
tail -f runtime/logs/tick.log
systemctl --user list-timers guildery-tick.timer
```

## Secrets
`~/.config/guildery/secrets.env` (outside the repo):
```bash
DISCORD_WEBHOOK_URL="https://discord.com/api/webhooks/…"
```

## Known v0 limits
- The budget uses a **USD-equivalent** proxy (`total_cost_usd`), not the real
  Max weekly quota.
- The governor only triages: it spawns no work and does not touch inklyne.
- The responder (inbound Discord, `@dept` heads) is not wired yet. Inbound goes
  through `bridge/inbox/` files for now.
