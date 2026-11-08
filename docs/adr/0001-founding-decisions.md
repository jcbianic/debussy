# ADR 0001 — Founding decisions of the collective

Date: 2026-09-21
Status: Accepted
Deciders: Director + collective

## Context

First design pass for `corp/`, the AI operating layer beside `inklyne/`. Four
forks materially shaped the build. Recorded here as durable, append-only memory.

## Decisions

### D1 — Bridge: templated review dashboard
The director reviews at fixed-hour meetings. The meeting artifact is a rendered,
templated dashboard (local HTML acceptable) presenting all context at once: the
release + trace, each PR to review (linked, with 6-line card + screenshots), a
link to a live dev stack + QA plan, and a decisions panel (Agree / Disagree /
Push-back-with-context, each with context). Plain-md remains source of truth. A
messaging ping fires when a stack is ready; channel is deferrable.

### D2 — Merge autonomy: release-branch model
`main` is director-only and protected; the collective never merges to it.
The collective owns `release/<id>` integration branches and stacks feature PRs
onto them in a defined dependency order. It MAY auto-merge low-risk PRs (docs,
tests, chore, green CI, non-protected paths) onto a release branch to progress
asynchronously — never to `main`. The director reviews the assembled release
branch and merges `release/<id> → main` himself; that merge is the ship gate.
Protected paths (auth, billing, migrations, infra, prompts — list to confirm)
never auto-merge even onto a release branch.

### D3 — Backlog: GitHub Issues on jcbianic/inklyne
The canonical backlog is GitHub Issues on `jcbianic/inklyne` (open ≤ #1888 at
decision time). corp does not host the backlog. corp holds priorities/direction
locally (`instance/guildery/norms/L2-priorities.md`) that compare against and map onto those
issues. Local `.issues/` and `.planning/` become read-only history.

### D4 — Cadence ↔ budget: weekly token-pacing controller
Objective: maximize reviewed, aligned, shippable work under two constraints —
the weekly token budget (Max ×20) and the director's 1–2h/day review time.
Never front-load the week; reserve budget for iterations after director
feedback arrives. If early-week spend is well under pace, speed cadence up; if
ahead, slow to protect the reserve. Report tokens/release + projected week-end
burn each session. Pacing curve fine-tuned with real data.

## Consequences

- Alignment enforced by a trace contract (mission → strategy → priority →
  persona → north-star) gating every unit into a release.
- Open follow-ups before standing autonomy: confirm protected-path list (D2),
  ping channel (D1), and run one no-merge dry-run session to judge output.
