# ADR 0010 — The north star becomes `weekly-active-writers`

Date: 2026-10-07
Status: Accepted
Deciders: Director (console, thread `dept-data-20261007-001004`)
Supersedes: the `activation-2nd-session` definition (v1) in
            `instance/guildery/departments/data/instrumentation-plan.md` §1 and its annex
Detail: `instance/guildery/departments/data/kpi-framework-v2.md` (definitions, reference SQL v2,
        reference list)

## Decision
1. "Active" means **has written**: one qualifying session. Reading the coach or
   doing an exercise without writing does not count.
2. The north star is the number of **weekly active writers**: writers with at
   least **5 minutes of writing** in the week. Secondary indicators: writers who
   wrote on **≥ 3 days** in the week, and **total active minutes** per week.
3. Weeks and days are counted in **Paris time** (ISO week).
4. The task covers updating the docs and every reference to the north star, and
   scoping an evolution of the admin dashboard.

The former north star is kept as an **entry indicator**, the activation: 2nd
writing day ≤ 7 days after signup, 3rd ≤ 30 days.

## Why
The v1 measured a single return at D+7. The Director wants the intensity of
writing, week after week, not one comeback. A threshold of cumulative active
minutes in the week is insensitive to how the product splits sessions (pause,
resume). Reading without writing is not the product's outcome.

## Consequences
- Identifier `activation-2nd-session` → `weekly-active-writers`. Transition rule:
  an existing trace that still carries the old identifier reads as the new one;
  new traces carry the new one.
- **No series break:** v1 was never run on prod; the first v2 run is the
  baseline (measurement-break register, `instance/guildery/departments/data/kpi-framework-v2.md` §4).
- A `north_star: weekly-active-writers` label with no figure reads "not
  measured"; any figure cites the v2 query and its run date.
- Inklyne's `.debussy/strategy/vision.md` § North Star is updated by a doc PR the
  Director reviews (L1).
