// The clone page's model, without Vue or Nuxt: what the brick's `CloneTree` (`GET /api/cards/board/{board}/clone`) lets the page say of
// itself: the notice a state without a reading deserves, how old the last fetch is, and the counts of the header. The side of a branch, the
// choice of the ones drawn and their order are the brick's: nothing of them is computed here. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { ago, type Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type CloneTree = Schemas["CloneTree"];
export type CloneBranch = Schemas["CloneBranch"];
export type CloneWorktree = Schemas["CloneWorktree"];

/** How often the page reads the clone again: git is asked, outside the ledger, so no more than once a minute. */
export const CLONE_PERIOD_MS = 60_000;

/** A fetch older than this is said as a warning: the ↑ and ↓ measure remote refs the clone has not updated since. */
export const STALE_FETCH_MS = 24 * 3_600_000;

/** The notice of a state with nothing to draw: the board has no repository, its clone is not there, git did not answer; none when read. */
export const cloneNotice = (state: CloneTree["state"]): MessageKey | null =>
  ({ absent: tk("card.clone.absent"), missing: tk("card.clone.missing"), mute: tk("card.clone.mute"), read: null })[state];

/** When the clone was last fetched, in words, and whether that is stale (a day, or never). */
export function cloneFetch(fetchedAt: string, now: number, tongue: Tongue): { text: string; stale: boolean } {
  const at = Date.parse(fetchedAt);
  if (Number.isNaN(at)) return { text: tongue.t("card.clone.neverFetched"), stale: true };
  return { text: ago(fetchedAt, now, tongue), stale: now - at > STALE_FETCH_MS };
}

/** The header's counts: every branch of the clone, the worktrees open on them (a detached one too), those at work and those at rest. */
export function cloneCounts(tree: Pick<CloneTree, "branches" | "others" | "detached" | "at_work" | "at_rest">) {
  const worktrees = [...tree.branches, ...tree.others].filter((b) => b.worktree).length + tree.detached.length;
  return { branches: tree.at_work + tree.at_rest, worktrees, work: tree.at_work, rest: tree.at_rest };
}

/** The page shows the last reading that said `read` while git is mute, greyed: this keeps it, and says whether what it shows is that old one. */
export function cloneShown(latest: CloneTree | undefined, kept: CloneTree | undefined): { tree: CloneTree | undefined; stale: boolean } {
  if (latest?.state === "read") return { tree: latest, stale: false };
  return latest?.state === "mute" && kept ? { tree: kept, stale: true } : { tree: latest, stale: false };
}

/** What a worktree's reading says, as a glyph, the sentence that spells it (`n`: its parameter) and a tone: ⊘ the folder is gone, ? git did not
 *  answer in it, ⚠ a conflict or a rebase or a merge under way, ● files modified, ✓ clean. */
export function cloneWorktree(w: CloneWorktree): { glyph: string; key: MessageKey; n: number; tone: "ok" | "warn" | "bad" | "" } {
  if (w.missing) return { glyph: "⊘", key: tk("card.clone.worktree.missing"), n: 0, tone: "bad" };
  if (!w.answered) return { glyph: "?", key: tk("card.clone.worktree.mute"), n: 0, tone: "" };
  if (w.conflict) return { glyph: "⚠", key: tk("card.clone.worktree.conflict"), n: 0, tone: "bad" };
  if (w.operation) return { glyph: "⚠", key: w.operation === "rebase" ? tk("card.clone.worktree.rebase") : tk("card.clone.worktree.merge"), n: 0, tone: "warn" };
  if (w.modified) return { glyph: "●", key: tk("card.clone.worktree.modified"), n: w.modified, tone: "warn" };
  return { glyph: "✓", key: tk("card.clone.worktree.clean"), n: 0, tone: "ok" };
}
