# The messaging bridge — how it materializes

The bridge connects the Director to the collective over a chat channel, while
**plain-md stays the source of truth**. It is a thin sync layer: Discord ⇄ md.

## Pieces
- **Channel:** the `discord` plugin — a bidirectional bridge with built-in access
  control (pairing + allowlist + policy via `/discord:access`), so only the
  Director's paired account can drive the collective. `telegram` is the drop-in
  alternative; `fakechat` is a tokenless localhost harness to test the flow.
- **Native alerts:** `PI_NOTIFICATIONS` for desktop pings on the same events.
- **Host session:** a lightweight **always-on "responder" session** owns the
  Discord connection. This is the concrete home for a warm/`pi-heartbeat`-style
  session — it stays interactive between swarm iterations. (It is *not* the
  swarm runner; it only relays.)

## Data flow (Discord ⇄ plain-md)
```
 Director ──Discord msg──▶ responder session ──writes──▶ bridge/inbox/<ts>.md
                                                          (governor drains next iteration)

 swarm publisher/governor ──writes──▶ bridge/outbox/<ts>.md ──bin/notify, as the bot──▶ Discord
                                       bridge/meetings/<date>/dashboard.html (link posted)
```
Every message is persisted as md on the way through, so the channel is transport,
not memory. Lose the channel → the conversation still lives in `bridge/`.

## What flows over it
- **Meeting pings (1pm, 9pm):** "Review stack ready — posture=Ship, N PRs,
  ~M review-min, <dashboard link>." Director opens the dashboard, acts.
- **Incidents / HOLD alerts:** governor posts prod-red or budget-threshold
  events immediately (off-meeting), so nothing waits until 1pm.
- **Decisions (Ask posture):** batched Agree / Disagree / Push-back-with-context,
  answerable inline in Discord or in the dashboard's decisions panel; the
  responder writes the answer to `bridge/inbox/`.
- **Director-initiated direction:** ad-hoc "do A instead of B", reprioritize,
  `PAUSE` / `RESUME` — parsed into `bridge/inbox/` and picked up by the governor.

## Access & safety
- Pairing + allowlist: only the Director's account is authorized; others are
  refused by the plugin's policy layer.
- `PAUSE`/`RESUME` over the bridge maps to the `operating/PAUSE` kill-switch.
- Secrets (bot token / webhook) live outside md (omp secrets / env), never
  committed.

## Cross-platform / review-anywhere
Discord runs on the Linux host and on the Director's phone — so the fixed-hour
meetings and any off-hours incident can be reviewed from mobile, while the
dashboard link opens the full templated review surface on desktop.

> Implemented in v0 per ADR 0009 D28: `bin/responder` (inbound) + `bin/notify`
> (outbound, as the same bot and threaded under the Director's message; webhook
> fallback). Setup and limits: `docs/operating/runtime.md`.
