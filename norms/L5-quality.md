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
4. **Green:** `make ci-fast` passes on the branch (the only PR gate; no remote CI
   runs on PRs). `make ci` is the Director's release gate, and agents never run it.
5. **Tested at the lowest tier that can observe the change:** vitest,
   ui-integration, backend pytest (TDD, integration first), or an e2e-live journey
   (see inklyne `/create-pr` Step 2). New service/composable/store logic ships
   with tests.
6. **Ratchets:** no new function above CCN 15, and `make pr-metrics` is clean or its
   warnings are justified in the PR body.
7. **Conventions:** i18n EN+FR (`yarn i18n:check`), Lucide icons, semantic theme
   colours, strict TS without `any`. Comments carry the why, never the what, and
   never a changelog.
8. **Real render:** for user-facing changes, `yarn screens` captures in light and
   dark mode, attached to the review card.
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
- The release branch itself is **merged into `main`** (the Director does it),
  not squashed and not rebased.

## Release gates (Director 2026-10-02, every release, in-flight ones included)
1. **Grill before building.** A release's grill (`#grill/<x.y.z>`, `bin/grill`)
   puts its plan to the Director as questions. `bin/build` refuses the release
   until every high-stakes question has an answer that settles it (not
   « plus tard » or « à creuser ») and the governor has applied it
   (`bin/grill gate <x.y.z>`). Fixes on existing PRs aren't new builds.
   **One-off waiver (Director 2026-10-02):** 1.3.10 was fully built before the
   gate existed; its grill is waived (`bridge/grills/1.3.10.waived`, which
   `bin/grill gate` reads), so its review and the fixes it calls for go on.
2. **Review before shipping.** Once every PR is integrated and no milestone
   issue is left without one, the Director starts the release review
   (`#review/<x.y.z>`, `bin/release-review`): product direction,
   implementation across PRs, technical debt added and removed, refactoring
   left to do, tests, risks, readiness for `main`. Each finding is fixed in
   the release, turned into a follow-up issue, or accepted by him; the release
   PR to `main` stays a draft while a blocker he hasn't accepted is open.

## Protected paths (never auto-merge, even onto `release/<id>`)
auth, billing, migrations, infra, AI prompts.

## Director review verbs
Approve · Request-changes · Decide(A|B) · Push-back(with-context)
