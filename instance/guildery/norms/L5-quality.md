# L5 — Quality: Definition of Done and review checklist

Drafted by the Guildery from `inklyne/.claude/CLAUDE.md` (the L4 source of truth)
and README §4. Where they differ, inklyne's rules win for code; these rules win
for how work is packaged for the Director.

## Definition of Done (per PR)
1. **Scoped:** the branch has `.scopes/scope-{branch}.md` (via `/scope`) and a
   draft PR from the start. Acceptance criteria are in the scope, and anything
   outside it goes to a follow-up issue.
2. **Traced:** the PR body carries the trace block (mission / strategy /
   priority / persona / north_star). No trace → it doesn't enter a release.
3. **Sized for review:** one behavior change per PR, and at most **200 lines of
   app code added** (product code: no tests, docs, tooling, comments or blank
   lines), **400 added lines in all** (lockfiles excluded) and **15 files**
   (Director 2026-09-27: "+800 for the smallest behavior change won't last").
   `bin/pr-size` measures it; the size box it keeps at the top of every release
   PR shows it to the Director. Tests count toward the 400: one test per
   acceptance criterion at the lowest tier that observes it, not a suite per
   branch. Bigger → split at a clean point, stacked only when the layers really
   are dependency-ordered.
   **One-off waiver (Director 2026-09-30):** the 1.3.10 hardening batch (P1–P8,
   children of #1974/#1975/#1976, see
   `bridge/meetings/2026-09-30/hardening-1.3.10.md`) is grouped by area and
   exempt from the size caps above. Don't split it. `bin/pr-size` still reports
   the size, and reviewers don't raise size as a finding on these PRs. Every other
   rule still applies.
   **Other waivers** (Director 2026-10-04): written in the PR body, `##
   Dérogation de taille` (see « Norms from the 1.3.11 review », 3).
4. **Green:** `make ci-fast` passes on the branch (the only PR gate; no remote CI
   runs on PRs). Agents get it through the verification queue, one run at a time
   on the machine: `bin/verify request <pr> --wait`, never `make ci-fast` by hand.
   A commit already green is answered from the ledger without running.
   **Exception, PR empilée** (QA, proposition 2026-10-28-d1) : une PR dont la
   base est la tête d'une PR ouverte (hors `auto/*`) n'a pas besoin de ci-fast
   vert pour sa relecture ; le builder l'a demandé sur sa tête (builder.md:36),
   un registre rouge reste un blocker. Son ci-fast est demandé par la relecture
   qui suit quand sa base devient la release, et reste exigé au merge.
   **Repeated runs** (Director, grill 1.3.13 q13, 2026-10-03): a test PR of 1.3.13
   (a flake fix) proves itself with `bin/verify request <pr> --wait --repeat 3`:
   three runs of its head commit in a row through the same queue, each recorded
   on its own (sha, `source: run`, duration), never answered from the ledger. The
   builder reads `Errors` in each run's journal (its `checks_log`, that run's copy
   of `logs/ci/*.log`) and pastes the three results in the PR: status, duration,
   `Errors` found or none. Fallback if `--repeat` is not available: three empty
   commits (`git commit --allow-empty`), one request each. `make ci` is the
   release gate, run at the end of the release chain by the same queue
   (`bin/verify release <x.y.z>`, Director 2026-10-04, proposal 2026-10-04-d3):
   the final run and its re-runs are the queue's, and agents never run it by
   hand. No remote CI anywhere: everything runs locally (Director
   2026-10-02; queue design in `docs/operating/verify-queue.md`).
5. **Tested at the lowest tier that can observe the change:** vitest,
   ui-integration, backend pytest (TDD, integration first), or an e2e-live journey
   (see inklyne `/create-pr` Step 2). New service/composable/store logic ships
   with tests.
6. **Ratchets:** no new function above CCN 15 (`make ci-fast` blocks it once
   inklyne #2366 lands; until then the reviewer runs `pr_metrics.py --strict`).
   Every `make pr-metrics` warning (a function new or worsened above CCN 10, a
   file new, crossing or still growing above its size threshold) is justified in
   the PR body, in a `## Cliquets` section: why, and the follow-up issue when one
   is due. An unjustified warning is a reviewer `blocker`. A backend file already
   above 600 lines that grows counts as a warning even under the script's
   30-line floor (#2366 removes it). See « Norms from the debt audit ».
7. **Conventions:** i18n EN+FR (`yarn i18n:check`), Lucide icons, semantic theme
   colours, strict TS without `any`. Comments carry the why, never the what, and
   never a changelog.
8. **Real render:** for user-facing changes, the captures or videos the issue's
   `preuve:` line asks for (ids of `core/etc/proofs.json`, each made by its
   `how`), in the contexts that line lists, else the catalogue's `defaults`
   (light, fr, desktop), attached to the review card.
9. **Plans are ephemeral:** `docs/plans/{feature}/` is deleted by the PR that ships
   the work.

## Review card (every PR)
First line of the body, above everything: **TL;DR** — one or two plain
sentences on what changes for the writer using Inklyne (what they see or can
do now that they couldn't), no code words. Internal-only change: say "No
visible change for writers" and what it makes possible. Then the size box
(`bin/sweep` keeps it current), then six lines:
**What / Why / Aligns-with (trace) / How to test / Risk / Screenshots**
"How to test" says where: the release's live stack once the PR is merged into
it (`bin/stack ls`), and the steps to follow there.

## Git flow (Director 2026-09-28, applies to every agent)
- **Never merge to update a branch.** To bring in a newer base (`main` into a
  release branch, a release branch into a feature branch), always **rebase**
  and push with `--force-with-lease`. No merge commits, ever.
- Feature PRs are **squash-merged** into the release branch.
- The release branch and the `auto/<date>` lot are **squash-merged into
  `main`** (the Director does it, Director 2026-10-07): one commit per release
  or lot in `main`.

## Release gates (Director 2026-10-02, every release, in-flight ones included)
1. **Grill before building.** A release's grill (tab *Grill*, `bin/grill`)
   puts its plan to the Director as questions. `bin/build` refuses the release
   until every high-stakes question has an answer that settles it (not
   « plus tard » or « à creuser ») and the governor has applied it
   (`bin/grill gate <x.y.z>`). Fixes on existing PRs aren't new builds.
   **One-off waiver (Director 2026-10-02):** 1.3.10 was fully built before the
   gate existed; its grill is waived (`bridge/grills/1.3.10.waived`, which
   `bin/grill gate` reads), so its review and the fixes it calls for go on.
2. **Review before shipping.** Once every PR is integrated and no milestone
   issue is left without one, the Director starts the release review
   (tab *Revue*, `bin/release-review`): product direction,
   implementation across PRs, technical debt added and removed, refactoring
   left to do, tests, risks, readiness for `main`. Each finding is fixed in
   the release, turned into a follow-up issue, or accepted by him; the release
   PR to `main` stays a draft while a blocker he hasn't accepted is open.
3. **In order before shipping.** The release's *Mise au carré* (tab, checks
   read from GitHub, `bin/straighten` for the fixes): the branch rebased on
   `main`, every milestone issue with one `dept:*` and a `type:*` and a merged
   PR, every PR at the release's milestone without a stale `pr:*` state
   label, the PR to `main` closing every milestone issue (`Closes #N`: GitHub
   closes an issue only on a merge into `main`) and its notes naming every
   merged PR, the live stack on the branch head. Then the final `make ci`
   (Director 2026-10-04): the governor requests it from the queue
   (`bin/verify release <x.y.z>`) once review and mise au carré are clean and
   no PR is open onto the release; green, the queue commits the metrics row
   it wrote, alone, to the release branch (never `main`). Red, each round is
   one issue (`make ci rouge sur <x.y.z> : <checks>`, release milestone,
   `type:bug`) and one builder, whose fix PR follows the normal path, then the
   run again on the new head; at most 3 red rounds, then it goes to the
   Director. A test « fixed » by weakening it (assertion removed, skip, longer
   timeout without cause) is a review `blocker`. The merge to `main` stays
   the Director's.
4. **Release notes (Director 2026-10-02, from 1.3.11).** Marketing writes
   the notes (FR + EN, `frontend/content/release-notes/v<x.y.z>.md` and
   `.en.md`) from the merged PRs, after the scope is frozen; Product
   validates that each bullet matches the code (a bullet with no merged PR
   blocks the release). The governor no longer writes or rewrites them: it
   opens the work for Marketing and Product (`--dept marketing`, then
   `--dept product`) once the release's PRs are integrated.
   **Length (Director 2026-10-10, ask c71a3f0980 A).** A fix holds in one
   sentence of at most 30 words, in the writer's words (what was wrong, and
   that it works now), with no mechanics (how, limits, edge cases); a new
   feature, two sentences at most. Nothing invisible to the writer gets a
   bullet, not even a generic one (his review of #2435, 2026-10-10).
   Marketing writes by it, Product checks it.

## Protected paths (never auto-merge, even onto `release/<id>`)
auth, billing, migrations, infra, AI prompts.

One bounded exception (Security, improve-2026-10-25-d3): when main gained a
migration since a release chained its own (two Alembic heads after its
rebase), its sync or mise au carré (`core/prompts/straightener.md` step
1) may push onto `release/<x.y.z>`, before Security reads it, the re-parent
of the release's migration chain on main's head, only through
`bin/lib/release_sync.py reparent`. That command rebases the release's head
before the rebase on `main` itself (a conflict: refused) and refuses the push
(nothing pushed, the branch at that head) unless: main has one Alembic head and
the release one root; the branch's tree differs from its own rebase only by
the root's `down_revision` and `Revises:` lines (its parent → main's head) and
its test's `PARENT_REVISION` line, each line whole: only the root moves, never
another migration of the release; main's migrations are `main`'s byte for
byte, and one the release edits is refused whether kept or put back at
`main`'s byte (its edit would drop unseen); and afterwards the root sits on
main's head and the tree has no more heads than main. What it pushes is its
own rebase plus one commit carrying that tree, whose diff is the one it mails
(none when the trees are equal), never the session's commits. Pushed, it mails
the governor that diff: Security reads it before the release goes to `main`.
Any other edit of a migration follows the rule above.

## Branches auto/<date> (Director 2026-10-03, proposal 2026-10-03-d17)
Work with no product stake runs on its own when the week would otherwise end
with quota unused, and the Director validates the whole batch once.
1. **When.** The tick mails the governor `from: auto` when a drive is due
   (whether its drive mail goes or nothing changed), `bin/usage` projects at least
   `AUTO_MIN_LOST_PCT` of the week lost at the reset at the last 24 h's rate
   or the week runs at least `AUTO_MIN_BEHIND_PCT` points behind the straight
   line (hours elapsed / hours of the week × 100 − % used),
   the 5-hour window is under its hold, chantiers are on (no `NO_BUILD`),
   fewer than `AUTO_MAX` auto chantiers run or wait in `runtime/spawn-queue/`
   (a start held there with `--release auto/…` counts, `guildery.conf`), and
   the state differs from the last `auto` mail's or that mail is 4 h old (1 h
   under a burn instruction, as the drive's own guard): the lot, the objective
   picked and its runs, the id:status of the lot's sessions, the mtimes of
   `operating/workers.json` and `core/etc/routines.json`
   (`runtime/drive/auto.key`, written only when the mail goes; proposal
   2026-10-23-d3).
2. **What.** An active objective of Réglages › Routines
   (`core/etc/routines.json`, the one the tick's `auto` mail names), on the
   files under `AUTO_PATHS` (test directories and test configs) plus, per
   objective, the file scope the Director sets on its card (`paths`: prefixes
   ending in `/`, else exact files; never a protected path, refused when
   saved). No scope: tests only (Director 2026-10-05, ask 1908e8d7a7 B). Never
   an issue of a milestone: it belongs to a release. A cause found in a file
   outside that scope is not fixed there: it becomes an issue for a release.
   **2b. Redundant tests (Director 2026-10-04, ask 1962330a3f, option B).**
   The `test-factorisation` routine removes more test lines than it adds, with
   the same assertions and the same coverage. It MAY delete a test only when
   another test covers the same lines with the same or stronger assertions;
   the PR body lists each deletion (`path::test — covered by path::test`) with
   the coverage before/after. This is the one exception to « assertion removed
   = blocker »: a deletion that is listed, covered and keeps every assertion's
   effect is not a weakening; an unlisted deletion, a covering test that
   asserts less, or lower coverage is a `blocker`. The list is carried into
   the `auto/<date>` → `main` PR (5) for the Director's check.
3. **Where.** `auto/<date>`, the date being the day of the next reset, cut
   from `main` by `bin/build --release auto/<date> --routine <objective id>`
   (which names the objective's scope to the builder). No grill gate (no
   product decision enters it). Issue labelled `auto`, PR onto `auto/<date>`,
   no milestone. Every other rule of this file holds.
   **3b. Lots of at most `AUTO_LOT_MAX_PRS` PRs (proposal 2026-10-06-d14).**
   A lot is closed when `AUTO_LOT_MAX_PRS` PRs (`guildery.conf`, 40) are
   merged on it (the tick, before its next `auto` mail) or when the Director
   closes it (« Clore ce lot et en ouvrir un nouveau », its Livraison tab):
   `runtime/auto-lots/auto-<lot>.closed`, by `seuil` or `director`, and a
   `from: auto` mail to the governor. The next default lot of the week is
   `auto/<date>-2`, then `-3`…, cut from `main` the same way. No new chantier
   starts on a closed lot; the PRs already in flight there are finished and
   merged there as in 4.
   **3c. Directed lots (proposal 2026-10-08-d7).** The Director opens a lot
   with its own direction (« ＋ Nouvelle release » › « Lot auto »): one or
   more active objectives that no other open lot holds, and a one-line
   direction, in `runtime/auto-lots/auto-<date>-<n>.json`. It works only those
   objectives; the default lot (the first of the week with neither a `.closed`
   nor a `.json` marker) works the active objectives no open directed lot
   holds. Each `auto` mail names the lot it goes to: among the open lots of
   the week with an active objective, the one with the fewest auto chantiers
   running, ties to the oldest (the first lot keeps the priority), and the
   objective among that lot's. Only the lot the mail names gets the chantier.
   A lot lives until the reset; closed (3b), a directed lot's objectives go
   back to the default lot.
4. **Merge into auto/<date>.** Only `bin/auto-merge <pr>`, a squash merge,
   only when every rule holds: base `auto/<date>[-<n>]` (never `main`, never
   `release/*`); every file of the diff under `AUTO_PATHS` or under the scope
   of the objective the PR serves (its line in `memory/log/routines.jsonl`, by
   PR then by issue; no line, an unknown objective or no scope: `AUTO_PATHS`
   only; Director 2026-10-05, ask 1908e8d7a7 B); no protected path (below),
   inside a scope too; `make ci-fast` green on the head commit
   (verification queue); the latest Guildery review newer than the last
   commit, `ready for Director`, no blocker; within the size caps. Otherwise
   the PR stays open and the digest names it. A test « fixed » by weakening
   it (assertion removed, skip) is a review `blocker`, except the listed
   deletions of 2b.
5. **Into main.** As soon as a closed lot (3b) has no PR open, or at the date
   for every lot still open (3c), the governor rebases the lot on `main` and
   opens one PR `auto/<date>[-<n>]` → `main` listing every PR it holds and
   every test deleted or skipped. The Director merges it or not: that is his
   validation of the batch. The Guildery never merges into `main`.
   **Preuve de la tête** (QA, proposition 2026-10-30-d1) : le patch-id ne
   remplace pas la preuve de la tête : une PR de lot ne part pas vers `main`
   sans `make ci` complet vert sur sa tête exacte (la Livraison de la console
   l'exige avant son merge : `_lot_ci_check`, `guildery.service._release_ship` ; la file le
   demande à chaque nouvelle tête : `bin/verify auto-scan`) ; le gouverneur en
   dit le résultat dans le corps de la PR et au digest (`governor.md` § Auto
   validation).

## Mises à jour de dépendances (Director 2026-10-04, proposal 2026-10-04-d28)
Dependabot's monthly frontend (npm) and backend (uv) lots, taken together and
made green by the Guildery; the Director merges.
1. **When.** The tick mails the governor `from: deps` on a due drive while a
   Dependabot frontend or backend PR is open onto `main`, no open PR carries
   the `deps` label and no `deps-*` session runs, once per lot. The governor
   starts `bin/build --deps <YYYY-MM>`.
2. **Where.** `deps/<YYYY-MM>`, cut from `main`; one PR onto `main`, label
   `deps`, no milestone, no grill gate. Never `bin/auto-merge` (manifests and
   lockfiles are outside `AUTO_PATHS`). Application code may change to fix what
   a bump breaks; every other rule of this file holds, and a test « fixed » by
   weakening it is a review `blocker`.
3. **Withdrawn bump.** A bump whose fix exceeds the size caps (400 added lines,
   15 files, lockfiles excluded), touches a protected path or needs a product
   decision keeps its previous version and becomes an issue without milestone.
4. **Green.** `make ci-fast` through the queue while working, then the full
   `make ci` on the pushed head (`bin/verify deps <YYYY-MM>`, the queue's own
   worktree, behind any release's run), green and given in the PR body
   (commit, date) before the Guildery review is asked for. The body lists the
   bumps taken and withdrawn, the fixes made and `Remplace #N` for each
   Dependabot PR.
5. **Into main.** The Director merges; the Guildery never does, nor closes a
   Dependabot PR: Dependabot closes its own once `main` has the versions
   (#1951). The actions, docker and devcontainers lots touch infra (protected)
   and stay the Director's.

## Director review verbs
Approve · Request-changes · Decide(A|B) · Push-back(with-context)

## Norms from the 1.3.10 review (Director 2026-10-02, option A of ask 633af36efb)
Source: `bridge/meetings/2026-10-02/committee-1849.md`, decision 9. Core of five;
the other five proposals (blocking screenshots, 600-line files, `north_star:`
source, notes lint, security validation at the grill) are not adopted. The
committee suggests making screenshots blocking once #1942 and #1552 are settled:
that comes back to the Director then.
1. **Scope frozen at the grill.** Once a release's grill has passed, its scope
   is frozen. After review round 1, only blockers enter the release; everything
   else becomes a follow-up issue for a later release.
2. **Default-state test in the DoD.** A PR that adds or changes a setting, a
   toggle or a stored preference ships a test of the default state, with a
   blank setting and with a remembered one (1.3.10 f1: the AI layer off by
   default showed nothing). Reviewers raise a missing one as a blocker.
3. **`make ci` logged, `main` green.** The release's `make ci` run (the queue's,
   `bin/verify release`) is logged (commit, date, result) and linked in the
   release PR to `main`. No release → `main` PR is opened for merge on a red `main`.
4. **A session is resumed only by its own role.** `--resume` continues a
   session with the same role that started it (a builder resumes a builder, a
   reviewer a reviewer); another role starts a new session with the prior
   one's output as input.
5. **Security follow-ups become issues.** Any security finding left as a
   follow-up is an issue labelled `dept:security` before the release merges,
   never only a line in a review or a journal.

## Norms from the 1.3.11 review (Director 2026-10-04, option A of ask 04a4219f75)
Source: `bridge/meetings/2026-10-04/committee-1359.md`, decision 9. Core of four;
the other six proposals (a P-id on every release section, blocking light/dark
captures and a11y checklist, red post-merge blocks the tag, an explicit model per
kind of chantier, `north_star:` cites its SQL, a same-day review slot for an
infra PR that closes an exposed port) are not adopted. The red-post-merge norm
waits on the `vue-tsc` OOM of #1842 being fixed.
1. **A data or privacy `should` has its issue before the merge.** A `should`
   finding (PR review or release review) that touches data (what is measured,
   stored or sent) or privacy is an issue before the PR merges into its
   release, or before the release PR merges into `main` for a release-review
   finding: labelled `dept:security` (privacy) or `dept:data` (measure), linked
   in the PR body or the finding's triage. A line in a review or a journal is
   not a trace. Reviewers name the missing issue in the finding.
2. **Disk floor and empty diff.** `bin/verify` starts no run (`ci-fast` or the
   release's `make ci`) and the tick sends no `from: auto` mail while `/` has
   less than 8 GiB free (`MIN_FREE_GIB`, `guildery.conf`); the run ends
   `error` (never `red`), the purge stays the Director's call. An auto
   chantier whose work ends in an empty diff (no order dependence found,
   nothing left to cover) stops there: no PR, its issue closed with the reason,
   no retry on the same target.
3. **A size waiver is written in the PR body.** A PR over a cap of § 3 carries,
   in its body, a `## Dérogation de taille` section: the reason it can't split
   and the split planned for what remains. Without it, the size is a reviewer
   `blocker`; with it, the reviewer judges the reason and raises no size
   finding. A waiver by the Director (ask, console) is quoted there with its date.
4. **The notes' date is the merge day.** The `date` of a release's notes
   (`frontend/content/release-notes/v<x.y.z>*.md`) is the day it merges into
   `main`. No session sets it earlier: until then it is the placeholder the
   notes carry, and the release's last commit before his merge (docs only, so
   it doesn't age the notes) writes the merge day. Marketing writes it, the
   straightener checks it.

## Norms from the debt audit (Director 2026-10-08, option A of ask 290ec1f7b8)
Source: Tech's audit `instance/guildery/departments/tech/audit-dette-1.3.10-1.3.12.md` (24 debt
issues opened in three releases, 0 closed at the merge of 1.3.12; stocks flat
since 1.3.8). Adopted: P1, P4, P3. P2 (one rule, one source: `find-mutualization`
on the diff, the L4 rule) comes after a first measurement of these; P5 (Tech's
KPIs) is not adopted now.
1. **The ratchet in the gate (P1).** DoD 6 above. Tooling: inklyne #2366
   (`ci-fast` runs `pr_metrics.py --strict`, no Python growth floor).
2. **The stock doesn't rise, release by release (P4).** A release's metrics row
   (`docs/architecture/metrics-history.md`) has Δ ≤ 0 on CCN>15, BE>600L and
   FE>500L, Δ vs `main` at the release's base (its merge-base with
   `origin/main`), not vs the last tag: a release merged untagged (v1.3.12)
   would otherwise hand its gains to the next as credit (Tech, 2026-10-08). A +
   is a `blocker` finding of the release review, unless the Director accepts it
   (his `accept` triage). Tooling: inklyne #2367 (`make metrics-ratchet`).
   Applies from 1.3.14 on.
3. **Debt-neutral releases (P3, cadrage).** Each release closes at least as
   many debt issues as its review opens, taking first the oldest ones in the
   zones it touches. The release review's debt dimension gives the balance
   (opened, closed); a deficit is a `should` finding. Product applies it, with
   Tech, to every scope it proposes from now on.

## No session to a production (Director, grill 1.3.13 q27 B, 2026-10-04)
Decided in the grill of 1.3.13, question q27, answer B (Product's mail,
2026-10-04 23:25Z). It covers every production, the Director's other activity's
(the bastions) as well as Inklyne's (the VPS).
1. **No agent opens a session to a production system, even read-only.** Not
   ssh, not `psql` or any other DB client, not an admin API, not a cloud
   console or CLI on a production account. This holds for every role (builder,
   reviewer, shaper, governor, departments, release sessions, the rest), each
   prompt under `core/prompts/` carries it as one line pointing here.
2. **When production data is useful, the agent writes, the Director runs.** The
   agent gives the exact query or command (target, statement, what to look
   for); the Director runs it himself and pastes the result back into the
   conversation. The agent works from what he pastes, never from a session of
   its own.
3. **Technical guard.** `IdentityAgent none` on the bastion hosts of
   `~/.ssh/config` (done by the governor, 2026-10-05), so an agent's ssh finds
   no agent to sign with (the key itself is passphrase-protected); and, on the
   Director's side (his to do), the key out of the GNOME keyring auto-unlock,
   so it is not available to a session he did not open. The rule stands on its
   own: the guard does not replace it.
