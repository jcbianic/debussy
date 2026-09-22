# ADR 0003 — Adopt ecosystem infrastructure over hand-rolled orchestration

Date: 2026-09-21
Status: Accepted (pending director confirmation of chassis + params)
Deciders: Director + collective
Supersedes: ADR 0002 §D5 (launchd Conductor — retired: mac-only)
Detail: `operating/ecosystem.md`, `operating/orchestration.md`

## Context
Director: "instead of reinventing the wheel, look into the omp ecosystem of
plugins" + FYI we will eventually run on a Linux machine (not this Mac).
Surveyed 310 official plugins + omp's `python/robomp`, `packages/stats`,
extension API.

## Decisions

### D10 — robomp is the build chassis (reactive spine)
Use omp's `python/robomp` (self-hosted Docker) as the issue→PR builder swarm:
GitHub webhook → classify → `omp --mode rpc` session per issue → open PR →
follow-up conversation. Cross-platform (Docker), event-driven, PAT isolated in
an HMAC `gh-proxy` sidecar. Trigger gated by a `corp:ready` label the manager
controls; `protected-path` issues never get it. Replaces the hand-rolled BUILD
state machine.

### D11 — `omp stats` is the budget ledger (D4 data source)
Native `omp stats`/`--json` (session-log SQLite aggregates, dashboards `:3847`)
feeds the weekly pacing controller. Confirmed working here (reports `corp` folder
cost live). Retire hand-rolled cost parsing. Note: `session-report`/`receipts`
plugins read Claude Code transcripts, not omp — not used.

### D12 — Messaging bridge plugin for the channel (D1/D9)
Use the `discord` (or `telegram`) plugin — bidirectional, access-controlled — as
the director channel for both pings and inbound instructions, plus native
`PI_NOTIFICATIONS` desktop alerts. Retires the hand-rolled Discord webhook.

### D13 — Scheduling is a cron sidecar in robomp's Compose, not launchd
launchd is mac-only. Time-based cadence (SHAPE, heartbeat, meeting-render) runs
`omp -p` from a cron sidecar container in robomp's Docker Compose (portable to
Linux); `systemd` timer is the bare-host fallback. robomp itself is
webhook-driven and covers no time-based needs.

### D14 — Manager/builder split
The proactive "manager" (scheduled `omp -p`) never builds — it shapes priorities
into traced GitHub issues, paces via `omp stats`, gates via labels, and reports.
The reactive builders (robomp) turn `corp:ready` issues into stacked PRs. Swarm =
robomp concurrency, throttled by the manager.

## Recommended install set (phase 1)
`github`, `discord`, `playwright`, `posthog`, one of `sentry`/`logfire`, one of
`pr-review-toolkit`/`code-review`, `render` — all cross-platform and matched to
inklyne's stack. `robomp` stood up in phase 2 after a throwaway-issue validation.

## Open
- Confirm robomp chassis vs a simpler scheduled-`omp -p` BUILD loop for phase 1.
- Meeting hour(s), heartbeat window, and `yolo`+branch-protection+label-gate+PAUSE
  posture.
