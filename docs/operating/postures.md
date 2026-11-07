# Operating postures of the collective

The collective is **not one pipeline that ships code.** It is a small state
machine of *postures* — distinct stances, each a swarm DAG producing a distinct
deliverable to the review dashboard. The **wave-0 governor agent is the
posture-selector**: each iteration it reads priorities (L2), state, budget pace
(`omp stats`), prod health, review-queue fill, and `bridge/inbox/`, then writes
`signals/posture.txt` + `signals/go.txt` and launches the matching pipeline
(`operating/pipelines/<posture>.yaml`).

## The postures

| Posture | Pipeline | Lead dept(s) | Trigger | Deliverable to the 1pm/9pm dashboard |
|---|---|---|---|---|
| **Ship** | `release.yaml` (Diamond) | Tech · Product · Design | ready, traced build work + budget OK | stacked PRs on `release/<id>`, screenshots, QA plan |
| **Audit** | `audit.yaml` (fan-in) | QA · Security · DevOps | cadence / on trigger / risk signal | prioritized findings report + proposed issues (no code) |
| **Monitor** | `monitor.yaml` (light) | DevOps · AIOps | always-on minimal slice | prod health + error/uptime/web-vitals + budget-burn status; raises incidents |
| **Research** | `research.yaml` | Product | cadence / on trigger | user/competitor/problem-space insight briefs → candidate L1/L2 updates |
| **Market** | `marketing.yaml` | Marketing | on trigger / campaign window | positioning/framing-rule check, campaign plan, landing copy, social schedule drafts |
| **Ask** | *(no pipeline — a state)* | whoever is blocked | blocked on direction or material-tradeoff decision | batched decisions in the dashboard's decisions panel; no autonomous work on the blocked track |
| **Idle/Reserve** | *(park)* | — | budget HOLD or review-queue full | nothing; only Monitor keeps running |
| **Alignment** | `alignment.yaml` (fan-in of heads) | AIOps (arbiter) · AIR · all heads | weekly + on drift signal / on-demand | cross-dept + director alignment report; conflicts & drift as Ask decisions |

## How selection works (the governor as posture state machine)
```
each iteration:
  read L2 priorities, state.md, omp stats --json, prod signals, inbox, queue-fill
  → if PAUSE or budget<reserve or prod RED → posture = Monitor (+ incident if RED)
  → elif review-queue unconsumed (last stack not reviewed) → posture = Idle/Reserve
  → elif a blocking decision is open → posture = Ask (surface to bridge)
  → elif top priority needs research/positioning → Research / Market
  → elif alignment is due (weekly) or a drift signal fired → posture = Alignment
  → elif cadence says audit is due → Audit
  → else → Ship (default when ready build work exists)
  write signals/posture.txt + signals/go.txt; launch operating/pipelines/<posture>.yaml
```

## Why postures, not departments, are the runtime unit
Departments (`instance/guildery/departments/*/charter.md`) are *ownership and KPIs*; postures are
*what the collective is doing right now*. Each posture names its lead
department(s), so a charter tells you "who owns this," a posture tells you "what
mode we're in." One posture runs per iteration; a day mixes several (e.g. a
9pm dashboard may carry a Ship PR stack **and** a Monitor status **and** one Ask).

## Cadence coupling (1pm / 9pm)
Two meetings/day → the pacing denominator is `remaining_meetings_before_reset`
counting 1pm and 9pm slots. The governor holds a reserve so the 9pm stack and
the next 1pm stack are never starved by an over-eager morning. The **publisher**
agent renders whatever deliverables accumulated since the last meeting into one
dashboard and pings the bridge.

## Alignment ritual (the Alignment posture)
Two levels keep departments aligned with each other and the Director:
- **Continuous (micro):** the per-issue **trace contract** (mission → strategy →
  priority → persona → north-star) gates every unit — always-on drift guard.
- **Periodic (macro):** the **Alignment posture** (`alignment.yaml`), weekly or on
  a drift signal, is a fan-in of the department **heads**:
  1. each head writes a self-check to `signals/align/<dept>.md` — "am I still
     serving L0/L1/L2? where am I drifting? conflicts with other depts?";
  2. the **AIOps arbiter** (with AIR) synthesizes cross-department conflicts, drift
     from Director intent, and any proposed norm changes;
  3. output is an **alignment report** to the dashboard, with unresolved conflicts
     and priority realignments surfaced as **Ask** decisions for the Director to
     confirm or adjust.
A drift signal (e.g. a head repeatedly working off-priority, or budget/north-star
trending against plan) can trigger Alignment off-schedule.

## Materialization checklist (when we build — not on this machine yet)
- `docs/operating/postures.md` — this file (the state machine). ✓ sketched
- `operating/pipelines/{release,audit,monitor,research,marketing,alignment}.yaml`
  — one swarm DAG per active posture. — to author
- governor agent — implements the selection logic above. — to author
- `instance/guildery/departments/*/charter.md` — ownership/KPIs, each naming the postures it leads.
