## Product card: what changes for card `{{CARD_ID}}`

This card is a **PRODUCT card of the `{{CONTEXT}}` context**, not a change to the Guildery. Everything above holds except what this section overrides; where they disagree, this section wins.

- **Framing.** Use the charter schema of `card frame`, and the Guildery's theme and scope lists stay valid: use theme `releases` and scope `instance`.
- **Product directory:** `{{PRODUCT_DIR}}`. `card build` builds the product worktree there (it prints its path) on a branch cut from `origin/{{PR_TARGET}}`. Code only in that worktree, never in the home nor in the product checkout itself. Commit there under the product's norms: read `{{GUILDERY_HOME}}/norms/L5-quality.md` first.
- **No Guildery delivery.** No `improve-*` or `-min` duel worktree, no `bin/land`, no push, no PR, no merge. Never touch `release/*`.
- **Delivery.** After the Director's validate you say `ready`. The ENGINE then pushes the branch and opens a DRAFT PR to `{{PR_TARGET}}`; the merge stays the Director's.
- **Sub-agents.** The `card-*` sub-agents are Guildery-specific: brief them with the product rules above and the absolute path of the product worktree, and tell them the Guildery's worktree, `bin/land` and push rules do not apply to it.
