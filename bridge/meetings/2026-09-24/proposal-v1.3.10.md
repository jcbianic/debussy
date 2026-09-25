# v1.3.10 — SHAPE proposal (for the Director's review)

Built from three shaper runs on 2026-09-24 (opus, read-only, $8.45 USD-equivalent,
weekly quota 2% → 4%). The details, with `path:line` evidence, are in
`shape-P-2026-W39-0{1,2,3}.md` next to this file. Nothing has been filed on GitHub.

## The release: 8 PRs, about 230 review-minutes
| # | Draft | Priority | Size | Review | Protected | Depends on |
|---|---|---|---|---|---|---|
| 1 | `fix(projects)`: "Continue Writing" and the sidebar's current project resolve only to a project the writer owns **and** writes (`canWriteSessionsIn` in `stores/projects.ts`) | P01 | ~+90 LOC, 5 files | 15 min | no | — |
| 2 | `fix(ai_coach)`: stop projecting reading prose mentions onto the manuscript (delete writer W2) | P02 | ≈ −1,300 LOC (deletions) | 15 min | no | — |
| 3 | `feat(annotations)`: the margin shows only the **current reading's worklist** points (new `aiScope` filter; "go to passage" stops persisting the AI layer) | P02 | ~350 LOC, ~12 files | 40 min | no | — |
| 4 | `feat(editor)`: entity mentions leave the margin for their own exploration pane (default off, stored value migrated once) | P02 | ~250 LOC, ~10 files | 30 min | no | 3 · ux pass first |
| 5 | `feat(stories)`: writing days + fingerprinted text record on the Writing Journey (backend) | P03 | ~350 LOC, ~9 files | 25 min | no | — |
| 6 | `feat(sharing)`: public journey record: publish/refresh/withdraw + public read by token | P03 | ~450 LOC, ~13 files | 40 min | **migration**, public endpoint | 5 |
| 7 | `feat(stories)`: public page `/journey/[token]`, server-rendered, shows the **hours of active writing** | P03 | ~420 LOC, ~15 files | 35 min | no | 6 · #1877 before it goes public |
| 8 | `feat(stories)`: publish/refresh/withdraw from the owner's Journey page | P03 | ~380 LOC, ~11 files | 30 min | no | 6 |

## Key findings
- **P01:** `currentProject` (`stores/projects.ts:126-145`) never checks ownership.
  Every new signup gets an auto-granted membership on the Odysseus demo, so a new
  A1 writer's "Continue Writing" points at the demo. The demo is also ranked by its
  *owner's* activity. The fix is one predicate that already exists (`canWriteSessionsIn`).
- **P02:** six writers feed one `annotation` table, and the worklist, the one source
  to keep, is **1–3% of AI rows**. The bloat comes from prose mentions (writer W2:
  30–120 rows per reading, never cleaned up), entity projection and name scan
  (hundreds of dots), and older readings. The UX trigger: one worklist "go to
  passage" click turns the AI layer on **permanently, on every manuscript**
  (`CoachWorklistPanel.vue:208` → global localStorage). Volumes are code-derived
  (the DB was down); `shape-…-02.md` §1.4 has a 2-minute SELECT to measure them for real.
- **P03:** PR #1875 is **plans only** (5 doc files, 0 code), 11 commits behind, and a
  single ~2.5k-LOC monolith. Its plan is good but has a colliding migration id and a
  wrong locale assumption. The Phase-0 owner journey already computes active writing
  seconds; what's missing is the public record, writing days and the page.

## Director asks — one batch
Reply "recommendations" to take every **bold** default.

| # | Ask | Options | Recommended |
|---|---|---|---|
| 1 | Owned reference texts on "Continue Writing" | A exclude too · B exclude only non-owned | **A** |
| 2 | Projects-index "Resume" hero | A leave · B align to the same predicate | **B** |
| 3 | Empty slot for a demo-only newcomer | A leave empty now · B add "Start your first piece" card | **A** (follow-up) |
| 4 | #1825 (`GET /projects` owned-only by default) | A keep low · B raise to medium, next release | **B** |
| 5 | "Current reading" means | A latest completed reading's items · B every open worklist item | **A** |
| 6 | Existing prose-mention rows | hide · purge (migration) | **hide** |
| 7 | Writer-requested observation pins in the margin | keep (current reading only) · drop | **keep** |
| 8 | AI entity projection at ingest (W3) | keep (feeds the pane) · stop | **keep** |
| 9 | PR #1875 | A close as superseded by 5–8 · B reuse branch for 5 | **A** |
| 10 | #1877 (paste-only sessions undercount pasted words) before the page goes public | A fix first (add to release) · B ship with known undercount | **A** |
| 11 | Token after withdraw → re-publish | A new token · B same token | **A** |
| 12 | Public page indexing | A link-only (`robots: false`) · B indexable | **A** |
| 13 | "Check this text" box | B follow-up · C this release | **B** |
| 14 | Strategy lines in the L2 traces (marked *proposed*) | confirm · amend | confirm |

## Build plan once approved
- File the 8 issues (plus #1877 if ask 10 = A) with the trace and `v1.3.10` in the
  body. Create `release/1.3.10` from `main`; each PR targets it.
- Order, paced to about 1/7 of the weekly quota per day:
  - wave 1: 1, 2, 5 (independent, small);
  - wave 2: 3, 6;
  - wave 3: 4, 7 (after #1877), 8.
- Each PR: scope → specialist in its own worktree → `make ci-fast` green → review
  card. You run `make ci` and merge `release/1.3.10` → `main`.

## Director decisions — 2026-09-24 22:49 (via `bin/review`)
Source: `bridge/inbox/processed/20260924T224910-director-decisions.md`.
- **R (release shape): no answer.** BUILD waits for an explicit go on the revised
  shape below.
- **1 → B:** the card excludes only projects the writer doesn't own. So PR #1 uses
  `isProjectOwner`, not `canWriteSessionsIn`. Consequence: an owned reference text
  can hold the card, and starting a session there is refused by the backend (#1850).
- **2 → B**, but it becomes a no-op: `useResumeHero` already filters on
  `isProjectOwner` (`useResumeHero.ts:28-29`), so it already matches decision 1.
- **3 → A** (leave the slot empty) · **4 → B** (done: #1825 raised to
  `priority:medium` with a comment) · **5 → A** · **6 → hide** · **7 → keep** ·
  **8 → keep** · **10 → A** (#1877 joins v1.3.10) · **11 → A** · **12 → A** ·
  **13 → follow-up** · **14 → confirmed**.
- **9 → push back:** "the current plan is being challenged as we speak." PRs #5–#8
  are **on hold** until the #1875 plan settles. Decisions 11–13 stand for when it does.

## Revised release (pending go)
| # | Draft | Wave |
|---|---|---|
| 1 | `fix(projects)`: Continue Writing and the sidebar resolve only to a project the writer owns (`isProjectOwner`) | 1 |
| 2 | `fix(ai_coach)`: stop projecting reading prose mentions | 1 |
| 9 | `fix(sessions)`: #1877, paste-only sessions no longer drop pasted words from the Writing Journey | 1 |
| 3 | `feat(annotations)`: margin = current reading's worklist only (+ pins from the current reading) | 2 |
| 4 | `feat(editor)`: entity mentions move to their own pane | 3 |
| 5–8 | public Writing Journey | on hold (#1875 plan under challenge) |

About 115 review-minutes without P03.
