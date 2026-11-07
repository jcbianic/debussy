# ADR 0004 — swarm-extension is the orchestration core

Date: 2026-09-21
Status: Superseded by ADR 0009 (swarm-extension removed upstream 2026-08-05)
Deciders: Director + collective
Supersedes: ADR 0003 §D10 (robomp as primary chassis → now optional phase-2),
            §D13 (cron sidecar → supervisor)
Detail: `docs/operating/ecosystem.md`, `docs/operating/orchestration.md`

## Context
Director pointed to `@marcfargas/pi-heartbeat` and `@oh-my-pi/swarm-extension`.
The latter is a first-party omp multi-agent orchestration extension — exactly
the swarm + autonomous loop we were designing.

## Decisions

### D15 — `@oh-my-pi/swarm-extension` is the orchestrator, swarm, and loop
Author the release as a YAML DAG (the "Diamond": governor → shaper → parallel
specialists → integrator → reviewer → publisher). Run unattended via `omp-swarm
release.yaml` (pipeline mode, no timeout). Agents coordinate through
shared-workspace files — which are corp's plain-md memory (state.md, ledger,
signals, asks). Per-agent model overrides implement AIR routing. Replaces the
hand-rolled manager/builder split and robomp-as-primary.

### D16 — Heartbeat = wave-0 governor agent (not cron/launchd)
The Q4 pacing controller and prod-health gate are a governor agent re-run each
iteration: reads `omp stats --json` + prod signals + `bridge/inbox/` + review-
queue fill, writes `signals/go.txt` = GO|HOLD. Downstream agents no-op on HOLD.

### D17 — Scheduling = a process supervisor, minimal
Keep `omp-swarm` alive across reboots with systemd `Restart=always` (Linux) or
Docker `restart: always` (portable). Optional single timer for a fixed-hour
discrete relaunch instead of an always-on `target_count`. launchd retired
(mac-only). Supersedes the D13 cron sidecar.

### D18 — pi-heartbeat and robomp are optional
pi-heartbeat: optional separate warm session for real-time director chat between
iterations (loads via legacy-pi-compat, or replicate natively). robomp: optional
phase-2 reactive issue→PR path. Neither is needed for phase 1.

## Net effect
Phase-1 build surface shrinks to: `release.yaml`, the governor agent, the
publisher/dashboard agent, plus installing `swarm-extension`, `discord`,
`github`, `playwright`, a review plugin, and a prod-health plugin. `omp stats`
already works.
