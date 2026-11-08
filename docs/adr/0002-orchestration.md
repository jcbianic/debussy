# ADR 0002 — Orchestration, heartbeat, and ping channel

Date: 2026-09-21
Status: Accepted (pending director confirmation of operational params)
Deciders: Director + collective
Detail spec: `docs/operating/orchestration.md`

## Context
`omp` is invocation-based — no always-on agent. The collective needs to run
autonomously across days under a weekly token budget and a fixed daily review
rhythm. Question raised by the Director: how do the heartbeat and effort
orchestration actually work?

## Decisions

### D5 — Conductor = macOS launchd
Two launchd agents in `~/Library/LaunchAgents/` invoke `omp -p` in `corp/`: a
frequent **heartbeat** (~45 min, within a work window) and a **meeting** agent
at the fixed review hour(s). Chosen over `omp ps`/`hub` because launchd survives
reboots and wakes across days. Matches the existing `make log-patrol-setup`
launchd precedent.

### D6 — Two-tier loop: cheap heartbeat gates expensive work sessions
Heartbeat is a ~2-min `omp -p --smol` run that checks prod health, weekly-budget
pace, and the director inbox, then decides whether to launch a full work
session. This gate is where the Q4 weekly-pacing controller lives: it launches
work only when not paused, prod is green, an unblocked priority exists, the last
review stack has been consumed, and pace is at/above the reserve floor.

### D7 — All continuity in plain-md state
Each run is a cold process; `operating/state.md` (phase, release, in-flight
issues, blockers) is read first and written last, making runs resumable without
relying on omp session memory. `LOCK` enforces a single work session; `PAUSE`
is the kill-switch; `--max-time` bounds every run.

### D8 — Unattended safety is structural, not prompt-based
Work sessions run `--approval-mode yolo`. Safety = `main` branch-protection
(cannot merge), protected-path rules, `PAUSE` kill-switch (auto-written on
budget hard-stop), `--max-time`, and `ask.timeout > 0`.

### D9 — Ping channel = Discord incoming webhook
Neither Discord nor Telegram is native to omp; both are a webhook `curl`.
Discord chosen: needs only a webhook URL, no bot token/registration. Fired from
REFLECT and prod-red heartbeats with a link to the rendered dashboard. Secret
stored outside md.

## Open (need director input before wiring)
- Fixed **meeting hour(s)** and the heartbeat **work window**.
- Heartbeat interval (default 45 min) and whether overnight runs are allowed
  when budget-rich.
- Confirm the `yolo` + branch-protection + PAUSE safety posture is acceptable.
