// The clone page's model, without Vue or Nuxt: what the brick's `CloneTree` (`GET /api/cards/board/{board}/clone`) lets the page say of
// itself: the notice a state without a reading deserves, how old the last fetch is, and the counts of the header. The side of a branch, the
// choice of the ones drawn and their order are the brick's: nothing of them is computed here. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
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

/** The header's counts: every branch of the clone, the worktrees open on them (a detached one too), those at work, those off circuit, those
 *  spent (*à nettoyer*, card 554) and those at rest: a partition, the brick counts each branch once. */
export function cloneCounts(tree: Pick<CloneTree, "branches" | "others" | "off" | "spent" | "detached" | "at_work" | "at_spent" | "at_rest">) {
  const worktrees = [...tree.branches, ...tree.others, ...tree.off, ...tree.spent].filter((b) => b.worktree).length + tree.detached.length;
  return { branches: tree.at_work + tree.off.length + tree.at_spent + tree.at_rest, worktrees, work: tree.at_work, off: tree.off.length, spent: tree.at_spent, rest: tree.at_rest };
}

/** How many spent worktrees the list shows at first, and adds each time it is asked for more: the group may be hundreds. */
export const SPENT_LIST_LIMIT = 50;

/** What the region says of an off-circuit branch it is arming, or has armed: busy, done (the card it made), or failed (why, in the gateway's words). */
export type CloneOffRow = { phase: "busy" } | { phase: "done"; card: number } | { phase: "failed"; why: string };

/** What an off-circuit branch offers: `arm` (its open pull request may be armed), `held` (a card already holds it), `refused` (it may not be
 *  armed: a fork, closed…), `unknown` (GitHub did not answer: nothing is offered) or `none` (no pull request: the gesture to get one). */
export function cloneOffAction(b: CloneBranch, pullsWhy: string): "arm" | "held" | "refused" | "unknown" | "none" {
  if (b.armable) return !b.armable.refusal ? "arm" : b.armable.refusal === "HELD" ? "held" : "refused";
  return pullsWhy ? "unknown" : "none";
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

/** The page's commands (ADR 0031; its meta declares them): the selection moves with j and k or the arrows, Home and End; `f` goes to the filter
 *  and `y` copies the selected path (`/` and `c` are the console's: search, new card); Échap closes the panel. The instance rebinds them by id.
 *  Enter, which opens the panel, is the tree's own key: a shortcut on Enter would also fire on a button or a link the focus is on. */
export const CLONE_COMMANDS: PageCommands = { page: tk("card.clone.title"), list: [
  { id: "card.clone.next", label: tk("card.clone.commands.next"), icon: "i-lucide-chevron-down", keys: ["j", "arrowdown"] },
  { id: "card.clone.previous", label: tk("card.clone.commands.previous"), icon: "i-lucide-chevron-up", keys: ["k", "arrowup"] },
  { id: "card.clone.first", label: tk("card.clone.commands.first"), icon: "i-lucide-chevrons-up", keys: ["home"] },
  { id: "card.clone.last", label: tk("card.clone.commands.last"), icon: "i-lucide-chevrons-down", keys: ["end"] },
  { id: "card.clone.filter", label: tk("card.clone.commands.filter"), icon: "i-lucide-list-filter", keys: ["f"] },
  { id: "card.clone.copy", label: tk("card.clone.commands.copy"), icon: "i-lucide-copy", keys: ["y"] },
  { id: "card.clone.close", label: tk("card.clone.commands.close"), icon: "i-lucide-x", keys: ["escape"] },
] };

/** Their acts, each given only when it has something to do: `move` (a step, 1 or -1, or an end, `"first"` or `"last"`),
 *  `filter`, `copy` (a selected branch has a path) and `close` (a panel is open: without it Échap is left to the page). */
export const cloneActs = (o: { move?: (to: 1 | -1 | "first" | "last") => void; filter?: () => void; copy?: () => void; close?: () => void }) => ({
  "card.clone.next": o.move && (() => o.move!(1)),
  "card.clone.previous": o.move && (() => o.move!(-1)),
  "card.clone.first": o.move && (() => o.move!("first")),
  "card.clone.last": o.move && (() => o.move!("last")),
  "card.clone.filter": o.filter,
  "card.clone.copy": o.copy,
  "card.clone.close": o.close,
});

/** Whether a branch answers the filter: its name, the path of its worktree, its card (`#9`, its number or its title) or the agents and sessions
 *  working on it. An empty filter keeps everything; case does not count. */
export function cloneMatches(b: CloneBranch, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  const card = b.card ? [`#${b.card}`, String(b.card), b.card_title] : [];
  const sessions = b.sessions.flatMap((s) => [s.label, s.name, s.owner_name]);
  return [b.name, b.worktree, ...card, ...sessions].some((w) => w.toLowerCase().includes(q));
}

/** The legend's rows: the graph's marks (a `swatch`, which the CSS draws) and the leaf's indicators (a `glyph`, in a `tone`), each with its sentence. */
export const CLONE_LEGEND = {
  graph: [
    { swatch: "sides", label: tk("card.clone.legend.sides") },
    { swatch: "trunk", label: tk("card.clone.legend.trunk") },
    { swatch: "branch", label: tk("card.clone.legend.branch") },
    { swatch: "dots", label: tk("card.clone.legend.dots") },
    { swatch: "delay", label: tk("card.clone.legend.delay") },
    { swatch: "elided", label: tk("card.clone.legend.elided") },
    { swatch: "live", label: tk("card.clone.legend.live") },
    { swatch: "rest", label: tk("card.clone.legend.rest") },
  ],
  marks: [
    { glyph: "↑", tone: "info", label: tk("card.clone.legend.ahead") },
    { glyph: "↓", tone: "warn", label: tk("card.clone.legend.behind") },
    { glyph: "⇡", tone: "info", label: tk("card.clone.legend.unpushed") },
    { glyph: "◌", tone: "", label: tk("card.clone.legend.noUpstream") },
    { glyph: "⊘", tone: "bad", label: tk("card.clone.legend.gone") },
    { glyph: "⊘", tone: "bad", label: tk("card.clone.legend.missing") },
    { glyph: "✓", tone: "ok", label: tk("card.clone.legend.clean") },
    { glyph: "●", tone: "warn", label: tk("card.clone.legend.dirty") },
    { glyph: "⚠", tone: "warn", label: tk("card.clone.legend.alert") },
    { glyph: "?", tone: "", label: tk("card.clone.legend.mute") },
    { glyph: "⌀", tone: "", label: tk("card.clone.legend.detached") },
  ],
  /** The icons of the off-circuit group: the group itself, the arming, and the two steps that lead to a pull request. */
  off: [
    { icon: "i-lucide-unplug", label: tk("card.clone.legend.off") },
    { icon: "i-lucide-ticket-plus", label: tk("card.clone.legend.arm") },
    { icon: "i-lucide-upload", label: tk("card.clone.legend.push") },
    { icon: "i-lucide-git-pull-request-draft", label: tk("card.clone.legend.draft") },
  ],
} as const;

/** Where the selection goes from `current` (a name, or none) in the walked `names`: a step, or an end; it stays in the list, and starts at the first. */
export function cloneMove(names: readonly string[], current: string, to: 1 | -1 | "first" | "last"): string {
  if (!names.length) return "";
  const at = names.indexOf(current);
  if (to === "first") return names[0]!;
  if (to === "last") return names[names.length - 1]!;
  return names[at < 0 ? 0 : Math.max(0, Math.min(names.length - 1, at + to))]!;
}
