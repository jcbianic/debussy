# Orchestration & Heartbeat (swarm-extension core, Linux-portable)

Revised after finding first-party omp packages (`docs/operating/ecosystem.md`). We
build almost nothing: **`@oh-my-pi/swarm-extension` is the orchestrator + swarm +
autonomous loop.** Everything else is a thin governor and a process supervisor.

## The stack (all first-party / native)
```
 swarm-extension   YAML DAG of omp subagents, run unattended (omp-swarm, no timeout)
   workspace = corp/ md files (agents talk via signal/tracking/structured files)
   per-agent model override = AIR budget routing
 omp stats         budget ledger (--json), read by the governor agent
 discord plugin    bidirectional director bridge + PI_NOTIFICATIONS
 github MCP        backlog (Issues) read/write + PR ops, used by swarm agents
 supervisor        systemd Restart=always / Docker restart:always keeps omp-swarm alive
 (optional) robomp reactive issue-comment→PR path, phase 2
 (optional) pi-heartbeat  separate warm responder session for real-time director chat
```

## The release as a swarm DAG (the "Diamond", run in pipeline mode)
`release.yaml` — one iteration = one release slice; `target_count` = how many
slices to attempt before the runner stops (or a governor writes STOP).
```
 wave 0  governor    reads omp stats (pace), prod health (sentry/logfire),
                     bridge/inbox, review-queue fill → writes signals/go.txt =
                     GO | HOLD:<reason>. All downstream agents no-op on HOLD.
 wave 1  shaper      reads instance/guildery/norms/L2-priorities + strategy → files 3–6 traced
                     GitHub issues (github MCP), writes the release trace
 wave 2  api / ui / tests / coach…  parallel specialists implement one issue
                     each → branch → PR onto release/<id> (never main)
 wave 3  integrator  stacks PRs in order, resolves integration, runs checks
 wave 4  reviewer    pr-review-toolkit pass; blocks/annotates
 wave 5  publisher   renders bridge/meetings/<date>/dashboard.html (Playwright
                     screenshots) + fires Discord ping IF a stack is ready
```
Agents are stateless per iteration and coordinate only through workspace files —
exactly corp's plain-md contract. `state.md`, `ledger/`, `processed`, `asks.md`
are the swarm's tracking/signal files. State also mirrors to `.swarm_release/`
(pipeline.json, orchestrator.log, per-agent logs) for monitoring.

## Heartbeat = the governor agent, not a cron
The Q4 weekly-pacing controller and the prod-health gate live in the **wave-0
governor**, re-run every iteration. It never front-loads: computes
`pace = remaining_weekly_tokens / remaining_meetings_before_reset` from
`omp stats --json`, holds a reserve, and writes HOLD when behind pace, when prod
is red, or when the last review stack is unconsumed. No launchd, no cron sidecar
for gating.

## Scheduling = a supervisor, minimal and cross-platform
The swarm runner is itself the long-running loop, so we only need to keep it
alive and (re)launch it: **systemd `Restart=always`** on the Linux box, or a
Docker service with `restart: always` (portable). One optional timer fires a
fixed-hour relaunch if we prefer discrete daily runs over a always-on
`target_count`. launchd (mac-only) is retired.

## Budget = omp stats (D4)
`omp stats --json` per-folder/model cost is the ledger (already live: `corp`
≈$4.58). The governor reads it each wave-0; daily snapshots append to
`operating/ledger/`. Per-agent model overrides in `release.yaml` keep cheap work
on `smol`/scout and reserve opus for hard design — routing enforced by the DAG.

## Bridge = discord plugin + our dashboard (D1/D9)
Bidirectional, access-controlled; director pings out and instructs in; the
governor drains `bridge/inbox/`. `PI_NOTIFICATIONS` desktop alerts. The publisher
agent renders our templated `dashboard.html` (release + trace, PR cards +
screenshots, dev-stack link + QA plan, decisions panel), alongside the swarm's
own `.swarm_release/` monitor and `omp stats` `:3847`.

## Safety model (unchanged, structural)
- **`main` is the Director's, by convention** — no branch protection (the product is
  private on the free plan; Director 2026-10-05, ask 771fe5b5e0 B): the
  Guildery and its bot may merge onto `release/<id>`, `auto/<date>` and their
  own branches, never onto `main`; the director's `release → main` merge is the
  ship gate.
- **Label / protected-path gate** — governor never shapes `protected-path`
  work (auth, billing, migrations, infra, prompts) into auto-buildable issues.
- **`PAUSE` file** — governor writes HOLD while present; supervisor can stop the
  runner; budget hard-stop writes PAUSE automatically.
- **Bounded** — per-agent tasks scoped tight; runner monitored via `.swarm_*`.
- Runner uses `--approval-mode yolo`; safety is the controls above.

## pi-heartbeat & robomp — where they fit
- **pi-heartbeat** (upstream `pi` ext; loads in omp via legacy-pi-compat, or
  replicate natively with `ctx.setInterval` + `sendUserMessage({triggerTurn})`):
  optional **separate warm session** that stays interactive for the director
  between swarm iterations. Not needed for the build loop — swarm pipeline mode
  already loops without `sleep`.
- **robomp**: optional phase-2 **reactive** path (GitHub webhook / issue-comment
  → PR) to complement the proactive swarm. Skip for phase 1.

## Open (need director input before wiring)
- Confirm **swarm-extension as the chassis** (recommended) over robomp-first.
- Fixed **meeting hour(s)** + always-on `target_count` vs daily discrete relaunch.
- Confirm `yolo` + branch-protection + protected-path-gate + PAUSE posture.
