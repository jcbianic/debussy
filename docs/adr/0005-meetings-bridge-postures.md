# ADR 0005 — Meeting hours, bridge, postures; sketch-only on this machine

Date: 2026-09-21
Status: Accepted
Deciders: Director + collective
Detail: `docs/bridge.md`, `docs/operating/postures.md`

## Decisions

### D19 — Meeting hours: 13:00 and 21:00
Two review meetings/day at 1pm and 9pm. The budget pacing denominator counts
these two slots as `remaining_meetings_before_reset`; the governor holds a
reserve so neither the 9pm nor the next 1pm stack is starved.

### D20 — Safety posture approved
`--approval-mode yolo` for autonomous runs, made safe structurally: `main`
branch-protected (collective opens PRs, never merges main), protected-path gate
(auth, billing, migrations, infra, prompts), and the `PAUSE` kill-switch (also
driveable over the bridge; auto-written on budget hard-stop).

### D21 — Bridge = discord plugin ⇄ plain-md, hosted by a warm responder session
Bidirectional, access-controlled (pairing/allowlist). A lightweight always-on
responder session owns the connection and syncs Discord ⇄ `bridge/inbox|outbox`.
md remains source of truth; channel is transport. Carries meeting pings,
incident/HOLD alerts, batched decisions, and director-initiated direction incl.
PAUSE/RESUME. `telegram` is the alternative; `fakechat` tests the flow.

### D22 — Collective runs as a posture state machine
Not one ship pipeline. The wave-0 governor selects one posture per iteration —
Ship / Audit / Monitor / Research / Market / Ask / Idle — each a swarm DAG (or a
wait state) producing a distinct deliverable to the dashboard. Departments own
KPIs; postures are the runtime mode. See `docs/operating/postures.md`.

### D23 — Sketch-only on this machine
This Mac is for sketching the design. Do NOT install plugins, scaffold runnable
pipelines, or stand up the runner here. Build/install happens later on the
Linux host.

## Open (next, still sketch)
- Which postures ship in phase 1 (proposed: Ship + Monitor + Ask; Audit/Research/
  Market as fast-follow).
- Draft `instance/guildery/departments/*/charter.md` and one illustrative `release.yaml` sketch.
