# Alignment enforcement — three layers

The Director asked: can we add an alignment-agent on its own model, like the
advisor? **It already exists** — the native omp **advisor/watchdog** subsystem is
exactly that, and adding an Alignment reviewer is config, not code. But an
advisor is a *per-turn tactical* reviewer; it is not the whole alignment story.
Use three layers, each doing what it is best at.

## Layer 1 — deterministic gate (free, CI/schema — do NOT pay a model for this)
Mechanical alignment checks that a regex/schema/label enforces for zero tokens:
- **Trace contract** — an issue/PR without a complete `trace` (mission→strategy→
  priority→persona→north-star) cannot enter a release. Schema check.
- **Framing-rule lint** — banned marketing words (`beginner`, `learn to write`,
  `course`, `lesson`, `tutorial`, `for new writers`) fail a keyword check.
- **Protected-path label** — PRs touching auth/billing/migrations/infra/prompts
  are labelled and blocked from auto-merge.
Never delegate these to a model — deterministic is cheaper and more reliable.

## Layer 2 — the Alignment advisor (native watchdog, cheap model, per-turn judgment)
For genuinely *judgment*-based drift a regex can't catch (scope creep, a spec
subtly serving the wrong persona, copy that's technically clean but off-voice).
The native advisor reviews each primary transcript delta and injects `advise`
notes at `nit` / `concern` / `blocker`; concern/blocker can steer, nit is a quiet
aside. It **advises, never decides** — it cannot mutate or approve. Config only:

```yaml
# WATCHDOG.yml (sketch — lives on the runner, not committed here)
advisors:
  - name: Alignment
    enabled: true
    model: <cheap-model>          # its own model, per modelRoles.advisor fallback
    tools: [read, grep, glob]      # read-only investigation
    instructions: |
      Flag drift from the norms. concern/blocker only for real misalignment:
      - an issue/spec/PR with an incomplete or wrong trace
      - work serving a persona other than the stated one
      - marketing copy breaking the framing rule (serious tool, never "beginner")
      - scope creep beyond the priority; features padding beyond the acceptance
      - a change touching a protected path without the gate
```
```markdown
# WATCHDOG.md (sketch) — shared advisor guidance, points at the norms
Review against corp norms L0–L2 and the framing rule. Prefer nits; escalate to
concern only on material drift, blocker only when continuing wastes work.
```
- **Routing/cost:** per-advisor `model` (or `modelRoles.advisor`); usage is
  tracked by `omp stats` per session → stays inside the budget ledger.
- **Scope it:** enable on judgment-heavy agents (shaper, publisher, marketing/
  copy, protected-path work) — NOT every specialist on every turn, or the
  per-turn multiplier eats the weekly budget. `syncBacklog: off` so it never
  stalls the primary.
- **Anti-nag:** emission guard (dedupe + per-update budget) and
  `advisor.immuneTurns` are built in.

## Layer 3 — the Alignment posture + Director (strategic, periodic)
The advisor is blind to the *whole*: it sees turn deltas, not "this release is
drifting from the roadmap" or "Tech and Product now conflict." That is the weekly
**Alignment posture** (`operating/postures.md`): heads self-check with full
context, AIOps+AIR synthesize cross-dept conflicts, and the **Director signs off**.
The Director owns intent — the advisor reduces obvious drift; it does not replace
the ritual or the Director.

## Is it a good idea? — yes, scoped and layered
- **Easy:** config-only (`WATCHDOG.yml`/`.md` + `advisor.enabled`/`--advisor`);
  trivial to add or remove; runs headless.
- **Cheap & budget-visible:** own cheap model, cost tracked by `omp stats`.
- **Real value:** catches judgment-based drift *as it happens*, before it reaches
  a PR — lowering Director review load.
- **Caveats that make it a bad idea if ignored:** (1) don't pay a model for Layer-1
  deterministic checks; (2) don't run it on every agent/turn — budget multiplier;
  (3) it can be wrong — keep it advisory (it can't decide), keep the trace
  contract as source of truth; (4) it is tactical — cross-dept/strategic
  alignment stays in Layer 3 with Director sign-off.

Net: adopt the Alignment advisor for Layer 2 only, cheap-model and scoped, atop
the free deterministic gate and beneath the periodic ritual.

> Sketch only — no `WATCHDOG.yml` installed on this machine yet.
