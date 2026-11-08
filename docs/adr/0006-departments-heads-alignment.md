# ADR 0006 — Department roster, heads over Discord, alignment ritual, steward principle

Date: 2026-09-21
Status: Accepted
Deciders: Director + collective
Detail: `instance/guildery/departments/README.md`, `docs/operating/postures.md`

## Decisions

### D24 — Execute + steward principle
Every department both executes its work and proactively stewards its slice of the
norms hierarchy, drafting new guidelines (Director ratifies L0–L2; departments
draft L4–L5). Named example: Tech ships code AND owns code-quality bars — LOC
economy, complexity budgets, delete-weightless-code (wired to `make pr-metrics`/
lizard) — proposed as norm-change PRs, not silent habits.

### D25 — Roster: 10 departments (+1 deferred)
Core 8 (Product, Tech, Design, QA, DevOps, Marketing, Ops, AIR) plus two
additions: **Data & Analytics** (owns north-star instrumentation/measurement —
split from Product because deciding ≠ measuring) and **Security & Privacy**
(secrets, protected paths, GDPR export/deletion, the org privacy rule — too
load-bearing to be a QA sub-facet). **Support & Community** deferred until a real
user-feedback stream exists.

### D26 — Department heads are reachable via Discord
Each department is embodied by a head agent grounded in its charter + state.
The bridge responder routes a mention/thread (`@tech`, `@data`, …) to that head,
which answers in-channel and logs to `bridge/`. Heads are addressable for status,
rationale, and push-back — not only the governor.

### D27 — Alignment kept at two levels
Continuous micro-alignment = the per-issue trace contract (always-on gate).
Periodic macro-alignment = the **Alignment posture** (`alignment.yaml`), weekly or
on a drift signal: each head self-checks against L0/L1/L2, an Ops+AIR arbiter
synthesizes cross-dept conflicts + drift + proposed norm changes, and surfaces
realignments as Ask decisions for the Director.

## Open (next, still sketch)
- Author `instance/guildery/departments/*/charter.md` (Tech first, as the execute+steward exemplar).
- Sketch `release.yaml` and `alignment.yaml` swarm DAGs end-to-end.
