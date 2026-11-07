# The messaging bridge — how it materializes

The bridge connects the Director to the collective, while **plain-md stays the
source of truth**: every message is a file in `bridge/`, so the channel is
transport, not memory. Lose the channel → the conversation still lives in `bridge/`.

> **Discord removed (2026-11-07, Director).** The chat bridge (`bin/responder`, the
> `discord` channel plugin, `guildery-responder`) and the Discord post of `bin/notify`
> are gone. The Director writes and reads in the console; Web Push (`bin/push`) tells
> him something is waiting. ADR 0009 D28 keeps the original design as history.

## Pieces
- **Console** (`core/console2/`): the Director writes into `bridge/inbox/<ts>.md`
  (`via: console`) and reads `bridge/outbox/` replies in the Conversation tab.
- **Web Push** (`bin/notify` → `bin/push`): his subscribed devices; `bin/notify`
  also writes a line to `runtime/logs/notify.log`.
- **Tick** (`bin/tick`): step 2 routes the inbox to each agent's box, step 2b
  pushes each reply and files it in `bridge/outbox/sent/`.

## Data flow
```
 Director ──console──▶ bridge/inbox/<ts>.md       (governor drains next iteration)

 swarm publisher/governor ──writes──▶ bridge/outbox/<ts>.md ──tick 2b──▶ bin/push (his devices)
                                       bridge/meetings/<date>/dashboard.html (link pushed)
```

## What flows over it
- **Meeting pings (1pm, 9pm):** "Review stack ready — posture=Ship, N PRs,
  ~M review-min, <dashboard link>." Director opens the dashboard, acts.
- **Incidents / HOLD alerts:** governor posts prod-red or budget-threshold
  events immediately (off-meeting), so nothing waits until 1pm.
- **Decisions (Ask posture):** batched Agree / Disagree / Push-back-with-context,
  answered in the console's decisions panel; the answer lands in `bridge/inbox/`.
- **Director-initiated direction:** ad-hoc "do A instead of B", reprioritize —
  written in the console into `bridge/inbox/` and picked up by the governor.

## Access & safety
- The console's own access rules (LAN, authorised devices, login) decide who writes.
- Pause / resume is the console's switch on the `operating/PAUSE` kill-switch.
- Secrets live outside md (`~/.config/guildery/secrets.env`), never committed.

Setup and limits: `docs/operating/runtime.md`.
