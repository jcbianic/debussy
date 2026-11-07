# Departments — roster, heads, and the execute+steward principle

## The principle: every department executes AND stewards its norms
A department is not a task-runner. It (1) **executes** its work in the postures
it leads, and (2) **proactively stewards its slice of the norms hierarchy** —
watching for drift and *proposing* new guidelines up the stack (the Director
ratifies L0–L2; departments draft L4–L5). Example the Director named: Tech ships
code **and**, seeing feature diffs creeping up, proactively drafts an L5
guideline — "ship features with less LOC" (LOC economy, complexity budgets,
delete weightless code) wired to `make pr-metrics` / lizard CCN — and opens it as
a norm-change proposal, not a silent habit. The same shape holds for every dept.

## Where a department is defined (guildery#29)
This folder is the engine's **catalogue of models**: `roster.json` and each
`<dept>/charter.md`. An instance defines its own departments under
`INSTANCE_DIR` (`instance/departments/roster.json`, `instance/departments/<dept>/charter.md`),
which win over the models; a file it lacks is the model's. Without
`instance/departments/`, as on the Guildery, every reader takes this folder:
`ROSTER` in `guildery.conf` (shell), `bin/lib/roster.py` (Python),
`docs/operating/instances.md` § 3. A department's roadmap, studies and data stay
here, in `instance/guildery/departments/<dept>/`.

## Roster
Core 8 (Director's list) + 2 proposed additions (⊕) + 1 deferred (◇).

| Dept | Executes (postures it leads) | Stewards (norms slice) | Head handle |
|---|---|---|---|
| **Product** | Research, priorities, specs | L2 priorities; trace contract | `@product` |
| **Tech** (Engineering) | Ship | **L4 architecture + L5 code-quality bars** (LOC economy, complexity, delete-weightless-code) — proactive guideline authorship | `@tech` |
| **Design** (UX/UI) | Ship (UI), Research (usability) | a11y baseline, EN/FR parity, design-system | `@design` |
| **QA** | Audit (quality), gates Ship | Definition of Done, test strategy | `@qa` |
| **DevOps** | Monitor, releases | CI, deploy, blue-green, uptime/MTTR | `@devops` |
| **Marketing** | Market | positioning fidelity + framing rule | `@marketing` |
| **AIOps** (Chief-of-Staff; was Ops) | runs the governor, Alignment ritual, the self-improvement board | budget/pacing, cadence, review dashboard (the console and its UX), metrics, self-improvement | `@ops` |
| **AIR** (AI-HR) | staffs every swarm | agent roster, model routing, spawn/retire, swarm caps | `@air` |
| ⊕ **Data & Analytics** | Monitor (metrics), Research (experiments) | north-star instrumentation, funnels/retention, metric integrity | `@data` |
| ⊕ **Security & Privacy** | Audit (security) | secrets, protected paths, GDPR export/deletion, the org privacy rule (never store personal health/finance/family data) | `@security` |
| ◇ **Support & Community** *(deferred)* | Research (feedback) | beta-reader / Writing-Circle signals, support triage | `@support` |

**Why the additions.** North-star = habit formation, so *someone must own the
measurement* or priorities fly blind → **Data & Analytics** (split from Product:
deciding vs measuring are different jobs). The safety model + GDPR issues in the
backlog + the org privacy rule are too load-bearing to be a QA sub-facet →
**Security & Privacy** as its own head. Support & Community waits until there are
enough users to generate a real feedback stream.

Renamed **Ops → AIOps** (Director 2026-10-02): it now owns the Guildery's own
self-improvement. The id, the handle `@ops` and the inbox `to-ops` are unchanged.

## Self-improvement (AIOps)
The console's *Auto-amélioration* tab holds the **board** of improvement ideas
(cards = JSON in `memory/log/proposals/`). They come from the weekly retro
(`kind: process | ux`), from the Director (« Déposer une idée ») and from UX
proposals AIOps writes on demand from the console usage log.
- **Stages**, derived by the console: *déposée* → *cadrée* (AIOps wrote the
  framing: problem, evidence, change, files, size, risk) → *en cours* (his Go;
  an `improve-<id>` session, `--dept ops`, applies it in a worktree and merges
  it, AGENTS.md) → *livrée* (in `main`).
  *Fermée*: he closed it, or a retro proposal went unanswered for 7 days.
- AIOps frames ideas and reframes cards (conversation `proposal-<id>`, charter
  `instance/guildery/departments/ops/charter.md`); a Go, *Pas maintenant* or *Fermer* goes to the
  governor, who spawns the session. AIOps never spawns or edits outside the
  framing files. AIR keeps the roster and model routing.

## Department heads are reachable via Discord
Each department is embodied by a **head agent** grounded in its `charter.md` +
current state. The bridge responder (see `docs/bridge.md`) routes a mention or
a per-dept thread to that head, which answers in-channel and logs to `bridge/`.
```
Director: "@tech why is PR #123 ~600 LOC? can we split it?"
  responder → spawns Tech head (charter + PR diff + L5 bars) → replies in-thread,
  logs bridge/inbox + bridge/outbox
Director: "@data how many weekly active writers last week?"
  responder → Data head runs the north-star SQL → answers
```
Heads are addressable for status, rationale, and push-back — not just the
governor. They are also the participants in the Alignment ritual below.

## Roadmap claims
A head shows what it carries by **claiming** inklyne issues: labels
`dept:<id>` + `roadmap` (both exist for every id in `roster.json`). The console's
department page derives the state, no status label: open with no open PR
referencing it = *à venir* (by `priority:*`, with milestone), open with an open
PR = *en cours*, closed = *livré* (last 10).
- **Claim for your own scope only.** A claim says "this is ours to carry", not
  "this matters more". A head never adds, removes or reorders `priority:*` or
  milestones: those are **Product's L2 priorities**; disagreeing is a proposal to
  Product, not an edit. Product itself moves issues in and out of a milestone
  only in that release's cadrage (below).
- **Double claims escalate.** An open issue with two `dept:*` labels is flagged
  in both views and in the governor's signals (`claims`); the governor decides
  who carries it (or splits the issue) and removes the other label, with a trace.

## Release cadrage (Director, 2026-10-02)
Product leads the cadrage of every release, in its conversation `scope-<x.y.z>`
(tab *Cadrage* of the release in the console): it talks priorities through with
the Director, proposes the scope, puts the issues in the milestone and asks
**Tech, QA and Marketing** (Design, Data or Security when the release touches
them) in the same thread. Each voice answers with its own session of the thread;
the Director can address any of them directly. Their views inform, Product
names the disagreements, the Director decides; Product hands the agreed scope
to the governor, which builds in it. Product leads the release's **grill** the
same way (thread `grill-<x.y.z>`): its griller session consults the departments
and gives each question an owner, Product applies his answers, the owner explains
when he asks to dig. Details: `core/prompts/department.md` § *Cadrage*,
§ *Grill*.

## The governor's thread (Director, 2026-10-08)
The governor runs the factory; five judgements in it belong to a head, asked
for in one permanent thread per department, `gov-<id>`, where only the
governor writes (`bin/guildery send <id> --thread gov-<id>`): **Security**
re-reads a sensitive diff (an improvement held in `runtime/land.hold/`, a
protected path) before it lands, **Design** gives its opinion on a screen PR
as soon as it is up, **QA** its GO/NO-GO before a release goes to `main`,
**Product** says what an auto lot holds before it starts, **Tech** proposes
the split plan of a PR over the size caps. The head answers in that thread
like in any conversation; its reply (or its reply to the governor's message
in another thread, or one with `to: governor`) is copied to the governor's
mailbox and wakes its ops run (`bin/tick` step 2b). Between departments, a
message still goes only through a thread: `send <id>` without `--thread` is
refused for any agent but the governor. Details: `department.md` § *The
governor's thread*, `governor.md` § *Departments*.

## Charters
`instance/guildery/departments/<dept>/charter.md`, one per department, the governor's included
(`instance/guildery/departments/governor/charter.md`; its prompt is `core/prompts/governor.md`),
or the instance's own at `instance/departments/<dept>/charter.md`, which wins
(above). `bin/converse` gives it to the head, the governor too, in every
conversation; the console shows it on the department page (« Lire la charte »).
In French, ≤ 60 lines, these six sections in this order:
1. `## Mission`: 2-3 sentences.
2. `## Comment il la remplit`: the postures it leads, who it works with, what
   it produces.
3. `## Rôles`: bullets, one task per line (e.g. Design: prototypage d'écran,
   audit d'accessibilité, production des vidéos de démo).
4. `## Veille (normes)`: its norms slice and how it proposes a change.
5. `## KPI`.
6. `## Hors périmètre`: what belongs to another department, named.

Sources: its roster row, the table above, the norms it holds, its threads and
its real *Travaux*; no role invented outside them. **A new role the Director
gives a department is added to its « Rôles »** (a commit, like any change to
the Guildery). AIOps's charter keeps its longer operating shape, with the same
« Rôles » section.
