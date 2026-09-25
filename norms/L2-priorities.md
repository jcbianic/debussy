# L2 — Priorities

Owner: the Director (ratifies). The Guildery drafts the traces.
Upstream: L1 = `inklyne/.debussy/strategy/` (vision, problem-space, personas A1–A4).
Backlog: GitHub Issues on `jcbianic/inklyne`. Each priority below maps onto issues
that carry its id in their `trace.priority`.

## Release v1.3.10 — set by the Director 2026-09-24

### P-2026-W39-01 — "Continue Writing" only ever resumes the writer's own work
On the home dashboard, the **"Reprendre le projet" / "Continue Writing"** card
must only ever point to a project the user **owns and writes**. It must never
point to a read-only claimed reference/demo project, even when that project is
the most recently touched one in their list.
- Scope (Director, 2026-09-24): exclude projects the writer doesn't **own**. Owned
  reference texts are not excluded.
- trace: mission `habit-formation` · persona `[A1, A2]` · north_star
  `activation-2nd-session` (the resume card is the second-session entry point).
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
  `activation-2nd-session`. Strategy: confirmed 2026-09-24.

### P-2026-W39-03 — Move the public Writing Journey page forward
Move forward on the **public page that shows the hours put into making a text**
(the Writing Journey / authenticity track). Existing work: PR #1875 (plans only).
- **On hold (2026-09-24):** the #1875 plan is being challenged. #1877 (pasted-word
  undercount) goes ahead in v1.3.10 as the truthfulness prerequisite.
- Already decided for when it resumes: a new token after withdraw, a link-only page
  (`robots: false`), and "Check this text" as a follow-up.
- trace: mission `habit-formation` · persona `[A4, A3]` · north_star
  `activation-2nd-session`. Strategy: trust & authenticity, the proof-of-human
  counterpart to the coach's "never writes for you" guarantee. Confirmed 2026-09-24.

## Pacing for this release
The weekly quota resets Thursday 21:00. Each 24h may use about 1/7 of it
(enforced by `bin/usage`, see `operating/runtime.md`).
