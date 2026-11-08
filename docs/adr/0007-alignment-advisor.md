# ADR 0007 — Alignment advisor via native watchdog, layered

Date: 2026-09-21
Status: Accepted (sketch; not installed on this machine)
Deciders: Director + collective
Detail: `docs/operating/alignment.md`

## Context
Director asked whether omp can host an alignment-agent on its own model, like the
advisor. Finding: omp's native advisor/watchdog subsystem IS that mechanism —
`WATCHDOG.yml` rosters named advisors each with their own `model`, `tools`, and
`instructions`; they review each primary transcript delta and inject nit/concern/
blocker notes; usage is tracked by `omp stats`. Adding an Alignment reviewer is
config, not code.

## Decision — adopt it as Layer 2 of a three-layer model
- **L1 deterministic gate (free):** trace-contract schema, framing-rule banned-word
  lint, protected-path labels. Never delegated to a model.
- **L2 Alignment advisor (native watchdog, cheap model, scoped):** judgment-based
  drift only (wrong persona, scope creep, off-voice copy, missing//wrong trace,
  protected-path touches). Advises, never decides. Enabled only on judgment-heavy
  agents (shaper, publisher, marketing/copy, protected-path work), `syncBacklog:
  off`, own cheap model, cost in the ledger.
- **L3 Alignment posture + Director (periodic, strategic):** cross-dept/roadmap
  drift with full context and Director sign-off — the advisor cannot see this.

## Why not a custom extension
The native `WATCHDOG.yml` roster already gives per-advisor model + tools +
instructions, emission-guard anti-nag, immune-turns, headless `--advisor`, and
`omp stats` cost attribution. A hand-rolled `session_stop` extension would
reimplement all of that for no gain.

## Caveats (binding)
Don't pay a model for L1 checks; don't run the advisor on every agent/turn
(weekly-budget multiplier); keep it advisory with the trace contract as source of
truth; it does not replace the L3 ritual or the Director.
