// The clone page's model, without Vue or Nuxt: what the brick's `CloneTree` (`GET /api/cards/board/{board}/clone`) lets the page say of
// itself: the notice a state without a reading deserves, how old the last fetch is, and the counts of the header. The side of a branch, the
// choice of the ones drawn and their order are the brick's: nothing of them is computed here. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import { ago, type Tongue } from "../../../../app/utils/format.ts";

export type CloneTree = Schemas["CloneTree"];
export type CloneBranch = Schemas["CloneBranch"];
export type CloneWorktree = Schemas["CloneWorktree"];

/** How often the page reads the clone again: git is asked, outside the ledger, so no more than once a minute. */
export const CLONE_PERIOD_MS = 60_000;

/** A fetch older than this is said as a warning: the ↑ and ↓ measure remote refs the clone has not updated since. */
export const STALE_FETCH_MS = 24 * 3_600_000;

/** The notice of a state with nothing to draw (or, when git is mute, to draw from memory): the board has no repository, its clone is not
 *  there, git did not answer; none when read. */
export function cloneNotice(state: CloneTree["state"], { t }: Tongue): string | null {
  if (state === "absent") return t("card.clone.absent");
  if (state === "missing") return t("card.clone.missing");
  return state === "mute" ? t("card.clone.mute") : null;
}

/** When the clone was last fetched, in words, and whether that is stale (a day, or never). */
export function cloneFetch(fetchedAt: string, now: number, tongue: Tongue): { text: string; stale: boolean } {
  const { t } = tongue;
  const at = Date.parse(fetchedAt);
  if (Number.isNaN(at)) return { text: t("card.clone.neverFetched"), stale: true };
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

/** What a worktree's reading says, as a glyph, the sentence that spells it and a tone: ⊘ the folder is gone, ? git did not answer in it, ⚠ a
 *  conflict or a rebase or a merge under way, ● files modified, ✓ clean. */
export function cloneWorktree(w: CloneWorktree, { t }: Tongue): { glyph: string; text: string; tone: "ok" | "warn" | "bad" | "" } {
  if (w.missing) return { glyph: "⊘", text: t("card.clone.worktree.missing"), tone: "bad" };
  if (!w.answered) return { glyph: "?", text: t("card.clone.worktree.mute"), tone: "" };
  if (w.conflict) return { glyph: "⚠", text: t("card.clone.worktree.conflict"), tone: "bad" };
  if (w.operation === "rebase") return { glyph: "⚠", text: t("card.clone.worktree.rebase"), tone: "warn" };
  if (w.operation === "merge") return { glyph: "⚠", text: t("card.clone.worktree.merge"), tone: "warn" };
  if (w.modified) return { glyph: "●", text: t("card.clone.worktree.modified", { n: w.modified }), tone: "warn" };
  return { glyph: "✓", text: t("card.clone.worktree.clean"), tone: "ok" };
}
