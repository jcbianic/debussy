// The boards' entries in the sidebar (ADR 0104, D5): which boards it lists, how they are grouped and counted, and what the Director's
// « Gérer les boards » entry says. Without Vue or Nuxt, so `pnpm test` runs it under Node.
import type { Tongue } from "../../../../app/utils/format.ts";
import type { NavItem, PipelineSegment } from "~/utils/nav";
import { boardIcon, boardPath, boardSelfTag, boardsOwn, type BoardCounts, type BoardView, type ListedBoard } from "./boards.ts";

/** A board of the list; `hidden` is the reader's, and absent where the list is not the reader's (then none is hidden). */
type Listed = BoardView & Partial<Pick<ListedBoard, "hidden">>;

/** A board's cards spread by state in its columns' order (its definition's), empty states included, each placed along the flow. */
export function boardPipeline(b: Pick<BoardView, "states" | "columns">, counts: Readonly<Record<string, number>>): PipelineSegment[] {
  const labels = new Map(b.states.map((s) => [s.id, s.label]));
  const states = b.columns.flatMap((c) => c.states);
  return states.map((s, i) => ({ id: s, label: labels.get(s) ?? s, n: counts[s] ?? 0, progress: states.length > 1 ? Math.round((i / (states.length - 1)) * 100) : 0 }));
}

/** The boards' entries in the sidebar: one per board defined (most instances have one), in the list's order (by id), each with its
 * look (its icon, on a tile of its colour when it has one). Once its cards are counted (`counts`, by board id; null: not yet), a board
 * shows how many and how they are spread, and how many await the Director (a warning badge); the groups the instance sets (`[[groups]]`) are marked by a heading for a named group, a divider
 * between unnamed ones; the instance's own board (`is_self`) wears a `self` tag; a paused one, dimmed on one line with no hint (its tooltip says it), offers to resume; one whose definition no longer reads says so. The first is reached by « g b ». */
export const boardNavItems = (boards: readonly Listed[], counts: Readonly<BoardCounts> | null = null, { t }: Tongue): NavItem[] =>
  boardsOwn(boards).filter((b) => !b.hidden).map((b, n, own) => {
    const by = counts && !b.problem ? (counts.boards[b.id] ?? {}) : null;
    const waiting = counts && !b.problem && !b.paused ? (counts.awaiting[b.id] ?? 0) : 0;   // the brick leaves a paused board out: so does the console, until it is read again
    const total = by ? Object.values(by).reduce((sum, k) => sum + k, 0) : 0;
    const paused = b.paused && !b.problem;   // folded to one line: « en pause », no pipeline
    const hint = b.problem ? t("board.unreadableShort") : paused ? "" : by ? t("board.nav.cards", { n: total }) : "";
    const opens = n === 0 ? b.group !== "" : b.group_rank !== own[n - 1]!.group_rank;   // a group begins here (the brick says which: `group_rank`)
    return { id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: boardIcon(b), ...(b.color && { tint: b.color }), hint,
      ...(opens && b.group && { heading: b.group }), ...(opens && !b.group && n > 0 && { divider: true }), ...(b.is_self && { tag: boardSelfTag }),
      ...(paused && { paused }), ...(b.problem && { framed: true }), ...(!b.problem && !paused && { room: true }), ...(waiting > 0 && { badge: waiting, badgeTone: "warn" as const, badgeLabel: t("board.nav.awaiting", { n: waiting }) }), ...(by && !paused && { pipeline: boardPipeline(b, by) }), ...(n === 0 && { keys: ["g b"] }) };
  });

/** « Gérer les boards », the last entry of the Boards section: the page of the instance's boards (asking for one, configuring each). No key of its own;
 * its command is `go.instance.boards`, from its address. */
export const BOARDS_NAV: NavItem = { id: "boards", to: "/instance/boards", match: "/instance/boards", label: "Gérer les boards", icon: "i-lucide-kanban" };


/** The Boards section as a Director reads it: `items`, the boards they keep in their bar then « Gérer les boards » (saying how many are hidden, or that
 * all are), and `apart`, the boards they hid: no longer in the bar, but still destinations (the palette, the instance's `[shortcuts.go]`), with no
 * heading, key, badge nor pipeline. A post's board is in neither: it is not the Director's to hide. */
export function boardNav(boards: readonly Listed[], counts: Readonly<BoardCounts> | null | undefined, tongue: Tongue): { items: NavItem[]; apart: NavItem[] } {
  const { t } = tongue;
  const own = boardsOwn(boards);
  const hidden = own.filter((b) => b.hidden);
  const hint = hidden.length === 0 ? undefined : hidden.length === own.length ? t("board.nav.allHidden") : t("board.nav.hidden", { n: hidden.length });
  return {
    items: [...boardNavItems(boards, counts ?? null, tongue), { ...BOARDS_NAV, label: t("board.nav.manage"), ...(hint && { hint, framed: true }) }],
    apart: hidden.map((b) => ({ id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: boardIcon(b), ...(b.color && { tint: b.color }) })),
  };
}
