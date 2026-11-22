# ADR 0009 — Claude Code is the runtime; 15-minute control-plane heartbeat

Date: 2026-09-23
Status: Accepted (D24 remplacé par l'ADR 0086)
Deciders: Director + collective
Supersedes: ADR 0003 §D10–D11 (robomp chassis, `omp stats` ledger),
            ADR 0004 (swarm-extension core), ADR 0005 §D21 (bridge host)
Detail: `docs/operating/orchestration.md` (to be revised)

## Context
- **swarm-extension is gone.** `@oh-my-pi/swarm-extension` was deleted from the
  omp monorepo on 2026-08-05 ("chore: cleanup"). The last npm build (13.17) pins
  `pi-coding-agent ^13`; omp is at 18.x. ADR 0004's chassis no longer exists.
- **Build moved to the Linux host** (`jcbianic-ubuntu`) per ADR 0005 §D23.
  Claude Code 2.1.x is installed and logged in on Max; omp is not installed there.
- **Cadence is denser than the design assumed.** The Director wants a heartbeat
  every ~15 min, plus the ability to see what is running, stop sessions, start
  new ones, and have agents talk to each other. The 13:00 and 21:00 review meetings
  still exist; they are now just two consumers of a continuous loop.
- **The Director explicitly does not want to maintain a chat bridge.** No mature
  bridge works across harnesses. The ACP bridges we looked at are young or stale:
  the OpenACP repo returns 404, its last npm release was 2026-05-18, and acp-discord
  has 17★. The only maintained Discord bridge is Anthropic's official `discord`
  plugin for Claude Code.
- **Billing is not a differentiator.** Anthropic's planned "Agent SDK credits"
  would have moved `claude -p`, the Agent SDK and third-party harnesses onto a
  separate monthly credit. That change is **paused**: all of them still draw from
  subscription limits
  (support.claude.com/en/articles/15036540, checked 2026-09-23). If it resumes it
  hits `claude -p` too, so no harness escapes it.

## Decisions

### D24 — Couple to Claude Code; no harness-adapter layer
The Director accepted harness coupling over maintaining glue. Claude Code is the
runtime for every session: governor, shaper, specialists, heads, responder.
We do **not** build a harness-abstraction layer. Plain-md remains the source of
truth, so a future migration is a rewrite of the runtime scripts, not of the
collective.
- **Model roles (AIR routing)** map to Claude Code natively: `model:` in agent
  frontmatter and `--model` per session. The Guildery keeps its role names
  (`scout` / `default` / `slow`) in config and resolves them to model ids.
- **Extension points**: hooks, plugins, MCP servers, skills.
- **Specialists** reuse inklyne's `.claude/agents/` roster as-is.

### D25 — Heartbeat = 15-min systemd timer running a script gate
`guildery-tick.timer` fires `tick.sh` every 15 min. The tick is **bash first,
zero tokens when idle**. It reads `PAUSE`, `bridge/inbox/`, the session registry,
budget and CI/prod signals, then chooses one outcome: nothing, wake the governor
(`claude -p`, cheap model), or alert. The LLM governor runs only when the gate
finds work, which keeps 96 ticks/day affordable.

### D26 — Session control plane: registry + CLI
`runtime/sessions/<id>.json` records every live or finished session: id, pid,
role, worktree, posture, status, cost, and the Claude session id for
`--resume`. A thin `guildery` CLI exposes `ps | spawn | stop | send | logs`.
Every session is started through it so the registry stays true. Cost comes from
`--output-format json` (per run) and, later, OTel.

### D27 — Inter-agent communication: md mailboxes, native messaging optional
`runtime/mailboxes/<agent>/` holds md messages and is the durable channel.
Claude Code's same-host cross-session `SendMessage` and agent teams (experimental)
may be used as accelerators, but nothing depends on them.

### D28 — Director bridge: official Discord plugin + outbound webhook
- **Conversation:** an always-on **responder** session (systemd) runs Claude Code
  with the official `discord` plugin via channels (research preview). It writes
  to `bridge/inbox/`, posts from `bridge/outbox/`, and answers `@<dept>` by
  spawning a head via `guildery spawn`. Its access is restricted to the Director's
  account (allowlist).
- **Alerts:** the tick posts pings (stack ready, incident, HOLD) through a
  **Discord incoming webhook** (`curl`). Alerts therefore survive a responder or
  plugin failure.
- Secrets (bot token, webhook URL) live in env files outside the repo.

### D29 — DAG orchestration via Claude Code primitives
The Ship posture DAG (governor → shaper → N specialists → integrator → reviewer →
publisher) runs through Claude Code: subagents with worktree isolation, or the
Workflow tool, with the governor as fallback driver. Which one depends on what
works headless from systemd; that is to be validated in the dry-run.

### D30 — Debussy is a candidate, not a dependency
`jcbianic/debussy` (Claude Code plugin + Nuxt UI) already covers much of what we
need: strategy/product/engineering strates, releases, review inbox,
usage, and SSE watch. It has not been exercised since 2026-04. Before anything
depends on it, we run a timeboxed spike on inklyne to inventory what works and
what breaks. Outcome: reuse, harvest views (roadmap, inbox, alignment),
or skip. The Guildery must stay operable with no UI at all.

## Consequences
- `docs/operating/orchestration.md` and `docs/operating/ecosystem.md` need a revision pass;
  the omp-specific sections are historical.
- Safety posture (D20) carries over. Permission mode is `auto`, falling back to
  `bypassPermissions` if the classifier blocks unattended runs too often. It is
  kept safe by structure: `main` protected, protected-path gate, `PAUSE`, a
  worktree each.
- Next steps:
  1. `runtime/` skeleton + `tick.sh` + `guildery` CLI (ps/spawn/stop).
  2. Discord webhook ping.
  3. Responder session.
  4. Debussy spike.
  5. Dry-run (norms, L2 triage, one release by hand).
