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
3. **Sized for review:** ≤ ~400 net LOC and ≤ ~15 files. Bigger → split, or stack
   only when the layers really are dependency-ordered.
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

## Review card (every PR answers six lines)
**What / Why / Aligns-with (trace) / How to test / Risk / Screenshots**

## Protected paths (never auto-merge, even onto `release/<id>`)
auth, billing, migrations, infra, AI prompts.

## Director review verbs
Approve · Request-changes · Decide(A|B) · Push-back(with-context)
