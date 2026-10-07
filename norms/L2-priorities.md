# L2 — Priorities

Owner: the Director (ratifies). The Guildery drafts the traces.
Upstream: L1 = `inklyne/.debussy/strategy/` (vision, problem-space, personas A1–A4).
Backlog: GitHub Issues on `jcbianic/inklyne`. Each priority below maps onto issues
that carry its id in their `trace.priority`.

2026-10-07 (Director) : north_star `activation-2nd-session` → `weekly-active-writers` ; définition `departments/data/kpi-framework-v2.md`

## Release v1.3.10 — set by the Director 2026-09-24

### P-2026-W39-01 — "Continue Writing" only ever resumes the writer's own work
On the home dashboard, the **"Reprendre le projet" / "Continue Writing"** card
must only ever point to a project the user **owns and writes**. It must never
point to a read-only claimed reference/demo project, even when that project is
the most recently touched one in their list.
- Scope (Director, 2026-09-24): exclude projects the writer doesn't **own**. Owned
  reference texts are not excluded.
- trace: mission `habit-formation` · persona `[A1, A2]` · north_star
  `weekly-active-writers` (the resume card brings a writer back to write this week).
  Strategy: confirmed 2026-09-24.

### P-2026-W39-02 — Stop Prima Lectio annotations from drowning the manuscript
AI annotations currently bury the manuscript. Back away from "Prima Lectio
annotates everything":
- only the annotations of the **current reading** are visible (Director: the
  latest completed reading's items);
- only annotations tied to an **action item** (worklist) appear in the margins,
  plus the writer's own pins from the current reading;
- **entity annotations are not margin annotations** and don't count as such.
  They get a separate pane for exploration.
- First, understand **what is bloating the annotations today**, then reduce
  annotations on manuscripts **drastically**. Existing prose-mention rows are
  hidden, not purged.
- trace: mission `habit-formation` · persona `[A2, A4]` (A4 is AI-wary: an
  over-annotated manuscript is exactly what drives it away) · north_star
  `weekly-active-writers`. Strategy: confirmed 2026-09-24.

### P-2026-W39-03 — Move the public Writing Journey page forward
Move forward on the **public page that shows the hours put into making a text**
(the Writing Journey / authenticity track). Existing work: PR #1875 (plans only).
- **On hold (2026-09-24):** the #1875 plan is being challenged. #1877 (pasted-word
  undercount) goes ahead in v1.3.10 as the truthfulness prerequisite.
- Already decided for when it resumes: a new token after withdraw, a link-only page
  (`robots: false`), and "Check this text" as a follow-up.
- trace: mission `habit-formation` · persona `[A4, A3]` · north_star
  `weekly-active-writers`. Strategy: trust & authenticity, the proof-of-human
  counterpart to the coach's "never writes for you" guarantee. Confirmed 2026-09-24.

## Release v1.3.12 (asked for v1.3.11, built in milestone 1.3.12) — set by the Director 2026-09-28

### P-2026-W40-01 — Mobile audit: horizontal scroll, Prima Lectio readability, rung-choice modal
Three mobile UX complaints, given together as one direction (Director,
2026-09-28) — shape into separate issues as warranted:
1. Some screens still scroll horizontally on mobile — at least the project
   screen and/or the story screen. Audit which, and why.
2. Prima Lectio isn't readable on mobile — needs a way to expand its
   components.
3. The rung-choice screen/modal doesn't display well on mobile — audit it.
- trace: mission `habit-formation` (mobile is where a habit session actually
  happens for a writer on the move). persona / north_star: not set by the
  Director at this level — the shaper claims them per issue only where that
  issue's own change reaches that persona (see `operating/prompts/shaper.md`).
  Strategy: direction given 2026-09-28 (chat), not a SHAPE-meeting trace.

## Standing rule — work while no priority is open (Director, 2026-09-27)
While there is budget, the Guildery keeps work in flight. When the Director has
set no product priority for the next release yet, **bugs, then refactors** are
the default candidates (open `type:bug`, then `type:refactor` / `tech-debt`
issues), each one PR under the L5 size caps, built onto the next release branch.
The governor also asks the Director for his priorities and suggests some; it
doesn't wait idle for the answer.
- trace for such issues: mission `habit-formation` · `kind: bugfix` (a bug
  writers hit) or `kind: enabler` (engineering gain), with a one-line `why:`.

## Pacing for this release
The weekly quota resets Thursday 21:00. Each 24h may use about 1/7 of it
(enforced by `bin/usage`, see `operating/runtime.md`).

## Release v1.3.11 — direction set by the Director 2026-10-02
Patch « fiabilité » : correctifs seulement, pas de grosse feature. Outillage des captures d'écran
sans serveur (#1942, #1552) en tête. #1977, #1336, #1369 sortent vers une mineure (destination à
trancher, grill q20); #1405 (drill de restauration) = piste devops hors release.

## Release branches open at once — Director 2026-10-02 (ask a0ea554952, A)
Up to three release branches may be open in parallel: 1.3.11, 1.3.12 and 1.4.0. Each still needs its
own cadrage and grill before anything is built on it; parallel branches do not lift that gate.
