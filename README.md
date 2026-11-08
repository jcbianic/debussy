# The Guildery — Inklyne's operating collective (design v1)

Author: the collective. Reader: the Director. Date: 2026-09-21.
Status: **shape approved; four founding decisions locked (see §10).** Runtime v0
(heartbeat, control plane, triage governor) is live on the Linux host; see
`docs/operating/runtime.md`. Current state and next steps: `memory/journal/2026-09-25.md`.

---

## État actuel (2026-11-03)

Ce document est le design v1 de septembre : il n'est pas réécrit. Ce qui tourne aujourd'hui :
- le code vit dans `core/src/guildery/` (Python 3.14, quatre couches `api` / `service` / `repository` / `domain`) ; les scripts de `bin/` sont des lanceurs ou
  du bash résiduel (`bin/tick` en cours de portage) : voir `docs/operating/architecture.md` ;
- le fonctionnement (tick, sessions, bridge, événements, secrets) est décrit par `docs/operating/runtime.md` ;
- la console du Directeur est la v2 (`core/console2/`, Nuxt 4 + passerelle FastAPI) ; la v1 (`bin/console`) est retirée (2026-11-06, `docs/operating/ice.md`) ;
- les règles de travail sur le code de la Guildery elle-même : `AGENTS.md`.

---

## 0. What this is (one paragraph)

**The Guildery** is the **operating layer** of a one-person SaaS: a durable, plain-md
"company" that runs autonomous sessions to convert your intent into a
reviewable stack of small PRs — while defending alignment, quality, and a
weekly token budget. It lives beside the product, never inside it:

```
~/Projets/perso/
  corp/      ← the company: memory, norms, departments, loops, budget, bridge
  inklyne/   ← the product: code + GitHub Issues backlog + .kb/.debussy/.planning
```

The Guildery is an instance of **Debussy**, the engine (`docs/operating/runtime.md`
§ Instance); `inklyne/.debussy/` below is the product's strategy folder, not it.

**Two hard constraints govern everything:** your weekly **token budget** and
your **1–2h/day of review time**. Every design choice maximizes reviewed,
aligned, shippable work under both.

---

## 1. Grounding: what already exists (do not reinvent)

Inklyne is mature. The collective **orchestrates** its infrastructure, never
duplicates it:

| Existing asset | Role | corp stance |
|---|---|---|
| `.debussy/strategy/*` (vision, problem-space, product) | Canonical strategy & personas A1–A4 | **Upstream truth.** corp references, never forks. |
| **GitHub Issues on `jcbianic/inklyne`** (open ≤ #1888) | **The backlog** | corp does *not* own it; corp holds priorities/direction that map onto it (§Q3). |
| `.kb/` (KB graph) | Feature/decision knowledge base | issues/specs cite KB units. |
| `.planning/`, local `.issues/` | Milestone engine + legacy local issue mirror | Read-only history; superseded by GitHub Issues + corp priorities. |
| `.claude/agents/` (~26 specialists) | leads/devs, qa, ux-designer, product-owner, 5 coaches, fixers, writers | corp's **AIR dept** owns this roster; swarms reuse them. |
| `claude/*` git branches | Existing agent work branches | Formalized into the release-branch model (§5). |
| `.debussy/usage/*.jsonl` | Daily usage/cost signal | feeds the weekly budget controller (§7). |

**Product in one line:** _a writing workshop pairing an AI reading coach (Prima
Lectio) with guided training (the Atelier) and a beta-reader community, for
serious amateur writers, EN+FR from day one._
**North star:** weekly active writers (≥ 5 min of writing in the ISO week, Paris
time); secondary: writers on ≥ 3 days, total active minutes; entry: 2nd writing
day ≤ 7 d after signup. Personas A1 (no project — top priority) → A2 (drafter) → A3
(social) + A4 (AI-wary, cross-cutting). Framing rule: serious tool, never
"beginner".

---

## 2. Hierarchy of norms (the alignment spine)

Each artifact **must trace up** to the level above; nothing ships without a
complete trace. That traceability *is* the alignment guarantee.

```
L0  Constitution   — mission, values, your authority, non-negotiables      (you own)
L1  Strategy       — vision, north star, personas, positioning             (→ .debussy/strategy)
L2  Priorities     — direction & ranking that compares against GitHub Issues (corp owns — §Q3)
L3  Issues         — reviewable units of work on GitHub, each traced        (GitHub, corp curates)
L4  Architecture   — engineering standards, boundaries, stack rules         (→ inklyne CLAUDE.md)
L5  Quality        — Definition of Done, review checklist, quality bars      (collective)
```

**Trace contract** — every issue/PR carries:
```yaml
trace:
  mission: habit-formation
  strategy: A1-atelier-habit
  priority: P-2026-W39-01     # corp priority id it advances
  persona: [A1, A4]
  north_star: weekly-active-writers
```
A unit with an incomplete trace **cannot enter a release**. The gate against
autonomous drift.

---

## 3. Departments (lean charters, not bureaucracy)

Eight, each one ~1-page `charter.md` (mission, scope, owned artifacts, KPIs,
escalation) + working memory. Lenses on the same loop, not separate processes.

| Dept | Owns | Primary KPI |
|---|---|---|
| **Product** | L2 priorities, issue curation, user research | north-star movement, trace completeness |
| **Tech** | L4 architecture, implementation, code health | revert rate, complexity trend |
| **Design (UX/UI)** | flows, components, screenshots, a11y, EN/FR parity | review-time per screen, a11y baseline |
| **QA** | DoD, test strategy, QA plans, dev instances | escaped-defect rate, green-CI-at-review |
| **DevOps** | CI, blue-green deploy, release branches, prod monitoring | deploy success, MTTR, uptime |
| **Marketing** | positioning fidelity, campaigns, landing copy (framing rule) | activation from acquisition, copy-compliance |
| **AIOps** (was Ops) | budget controller, cadence, review dashboard, metrics, the Guildery's self-improvement | tokens/release, releases/week, director-min/release, improvements delivered/week |
| **AIR** (AI-HR) | agent roster, model routing, spawn/retire, swarm caps | tokens/agent-run, agent success rate |

---

## 4. The autonomous loop

One **session** = one autonomous run advancing a release. Budget-aware,
resumable from plain-md state:

```
 1 ORIENT   read L0/L2 + bridge/inbox + prod health + weekly budget remaining
            → pick ONE session goal, top priority, that fits the pacing plan
 2 SHAPE    goal → 3–6 balanced, independently-reviewable GitHub issues;
            each fully traced (§2); est. review-minutes each
 3 BUILD    swarm: 1 integration owner + specialists; each issue → stacked PR
            onto the release branch (diff + screenshots + test evidence)
 4 ASSEMBLE order PRs by dependency → render the review dashboard (§6);
            spin dev instance + QA plan; size to one meeting slot
 5 REFLECT  update metrics, budget ledger, decisions, journal;
            collect director asks into ONE batch; ping when the stack is ready
```

A between-sessions **heartbeat** checks prod health + weekly token burn and can
raise an incident into `bridge/inbox/`.

**Review economics (enforced in phase 4):**
- PR size cap: **≤ ~400 net LOC, ≤ ~15 files**. Bigger → split.
- Every PR answers 6 lines: **What / Why / Aligns-with (trace) / How to test /
  Risk / Screenshots**.
- Your review verbs, batched: **Approve · Request-changes · Decide(A|B) ·
  Push-back(with-context)**.
- A review stack is sized to fit one fixed-hour meeting slot; overflow rolls.

---

## 5. Branching & stacked-PR model (Q2)

**You merge to `main`. The collective never does.**

```
main                         ← director-only. Protected. Only you merge here.
release/<id>                 ← integration branch the collective owns
  ├─ pr-1  (feature)         ← stacked in dependency order, each targets the
  ├─ pr-2  (feature)            release branch or the PR below it
  └─ pr-3  (feature)
```
- The collective opens a `release/<id>` branch and stacks feature PRs onto it in
  a defined order (each PR builds on the one below).
- The collective **may auto-merge low-risk PRs onto the release branch** (docs,
  tests, chore, green CI, non-protected paths) to advance asynchronously while
  you sleep — **never onto `main`**.
- At your meeting you review the assembled release branch top-to-bottom, then
  **merge `release/<id>` → `main` yourself**. That single act is the ship gate.
- Protected paths (auth, billing, migrations, infra, prompts) never auto-merge
  even onto a release branch — they wait for your eyes. *(Path list is a v1
  follow-up to confirm.)*
- Swarm: 1 integration owner serializes shared-file boundaries + merge order; N
  specialists implement one issue each; ≤32 concurrent; AIR routes models (§7).
  Cross-issue contracts are fixed in SHAPE, before fan-out.

---

## 6. Bridge — the review dashboard (Q1)

Optimized for your **fixed-hour meetings**. Source of truth stays plain-md; the
meeting artifact is a **rendered, templated dashboard** (local HTML, same
pattern as inklyne's existing `loc-history.html` / `app-map.html`).

Each meeting the collective generates one dashboard presenting **all context in
one place**:
- the release summary + trace (why this, who it serves);
- each PR to review, linked, with its 6-line card + **screenshots/captures**;
- a link to the **live dev stack** to test out, with the QA plan;
- a **decisions panel**: each open call rendered as Agree / Disagree /
  Push-back-with-context, with the context needed to decide.

```
bridge/
  inbox/            director → collective : answers, decisions, requests
  outbox/           collective → director : reports, audits
  meetings/<date>/  rendered dashboard.html + the md it was built from
  asks.md           open decisions, batched, source for the decisions panel
```
A **Discord incoming webhook** fires when a review stack is ready (chosen over
Telegram: webhook URL only, no bot token). See `docs/operating/orchestration.md` for
how autonomous runs, the heartbeat, and this ping are wired via launchd.

---

## 7. Budget — weekly token-pacing controller (Q4)

Two constraints, one controller. The goal is **maximum reviewed-and-aligned work
under both**, not maximum spend.

Mechanism:
- Track the **weekly token limit** (Max ×20) and burn-to-date, seeded from
  `.debussy/usage/*.jsonl` into `operating/ledger/`.
- **Never front-load.** Reserve budget for iterations *after* your feedback
  arrives — spending the week's tokens on day 1 leaves nothing to act on your
  first review. Target burn tracks the feedback loop, not the calendar.
- **Adaptive cadence:** if early-week spend is well under pace (e.g. 2% day-1),
  *speed up* — give you more to review. If ahead of pace, slow to protect the
  reserve. Report tokens/release and projected week-end burn every session.
- Soft-warn at 60/80% of the weekly ceiling → narrow to highest-trace items.
  Hard reserve floor protects post-feedback iteration capacity.
- **Model routing** (AIR): `scout`/`smol` for research & mechanical work;
  `default` for implementation; `slow`/opus only for hard design or ambiguous
  product calls. Cheapest model that passes the DoD wins.
- We fine-tune the pacing curve together as real numbers come in.

---

## 8. Proposed directory tree

```
corp/
  README.md                 this design (entry point)
  instance/guildery/constitution.md           L0 — mission, values, your authority, non-negotiables
  instance/guildery/norms/
    L1-strategy.md          links .debussy/strategy (upstream truth)
    L2-priorities.md        ranked direction that maps onto GitHub Issues
    L4-architecture.md      links inklyne CLAUDE.md + standards
    L5-quality.md           Definition of Done + review checklist
  instance/guildery/departments/{product,tech,design,qa,devops,marketing,ops,air}/charter.md
  operating/
    loop.md  swarming.md  cadence.md  budget.md  branching.md
    ledger/                 append-only session + token log
  bridge/
    inbox/ outbox/ meetings/ asks.md
    dashboard/              the HTML template + generator
  memory/
    decisions/              org-level ADRs (append-only) — 0001 written
    journal/                per-session logs
    metrics.md              north-star + delivery metrics
```

---

## 9. First moves (on your go)

1. Write `instance/guildery/constitution.md` + `instance/guildery/norms/L1/L4/L5` from `.debussy` + inklyne CLAUDE.md.
2. Draft `L2-priorities.md` by triaging current GitHub Issues against strategy;
   surface untraceable-but-open issues in `asks.md` for your call.
3. Confirm operational params for `docs/operating/orchestration.md`: **meeting
   hour(s)**, heartbeat work-window, and the `yolo`+branch-protection+PAUSE
   safety posture. (Protected-path list ✓ approved; ping ✓ Discord.)
4. Build the dashboard template + run **one dry-run session**: SHAPE a real
   release from the top priority, stack PRs on a `release/` branch, render the
   dashboard — *without merging to main* — so you judge output quality before
   granting standing autonomy.

---

## 10. Founding decisions (locked 2026-09-21)

- **Q1 Bridge → templated review dashboard.** All context in one rendered
  view (PRs, dev-stack link, captures, decisions panel) for fixed-hour
  meetings; a messaging ping signals when a stack is ready. Local is fine.
- **Q2 Merge autonomy → release-branch model.** Collective may auto-merge
  low-risk PRs onto `release/<id>` branches; **only you merge to `main`.**
  Stacked PRs in defined order.
- **Q3 Backlog → GitHub Issues on `jcbianic/inklyne`.** corp keeps
  **priorities/direction** locally (L2) that compare against those issues;
  corp does not host the backlog.
- **Q4 Cadence ↔ budget → weekly pacing controller.** Maximize reviewed
  aligned work under the weekly token limit *and* your daily review time; never
  front-load the week; speed up when underspent, protect a reserve for
  post-feedback iteration. Fine-tuned over time.
