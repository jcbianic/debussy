import type { Tongue } from "../../../../app/utils/format.ts";
import type { NavItem, PipelineSegment } from "~/utils/nav";
import { boardIcon, boardPath, boardSelfTag, boardsOwn, type BoardCounts, type ListedBoard } from "./boards.ts";

type Listed = Pick<ListedBoard, "id" | "name" | "icon" | "color" | "is_self" | "group" | "group_rank" | "paused" | "problem" | "post" | "states" | "columns"> & Partial<Pick<ListedBoard, "hidden">>;

export function boardPipeline(b: Pick<ListedBoard, "states" | "columns">, counts: Readonly<Record<string, number>>): PipelineSegment[] {
  const labels = new Map(b.states.map((s) => [s.id, s.label]));
  const states = b.columns.flatMap((c) => c.states);
  return states.map((s, i) => ({ id: s, label: labels.get(s) ?? s, n: counts[s] ?? 0, progress: states.length > 1 ? Math.round((i / (states.length - 1)) * 100) : 0 }));
}

export const boardNavItems = (boards: readonly Listed[], counts: Readonly<BoardCounts> | null = null, { t }: Tongue): NavItem[] =>
  boardsOwn(boards).filter((b) => !b.hidden).map((b, n, own) => {
    const by = counts && !b.problem ? (counts.boards[b.id] ?? {}) : null;
    const waiting = counts && !b.problem && !b.paused ? (counts.awaiting[b.id] ?? 0) : 0;   // the brick leaves a paused board out: so does the console, until it is read again
    const total = by ? Object.values(by).reduce((sum, k) => sum + k, 0) : 0;
    const ends = new Set(b.states.filter((s) => s.end).map((s) => s.id));
    const open = by ? Object.entries(by).reduce((sum, [state, k]) => sum + (ends.has(state) ? 0 : k), 0) : 0;   // a card in no state of the board is open too
    const paused = b.paused && !b.problem;
    const hint = b.problem ? t("board.unreadableShort") : paused ? "" : by ? `${t("board.nav.cards", { n: total })} · ${t("board.page.open", { n: open })}` : "";
    const opens = n === 0 ? b.group !== "" : b.group_rank !== own[n - 1]!.group_rank;
    return { id: `board-${b.id}`, to: boardPath(b.id), match: boardPath(b.id), label: b.name, icon: boardIcon(b), ...(b.color && { tint: b.color }), hint,
      ...(opens && b.group && { heading: b.group }), ...(opens && !b.group && n > 0 && { divider: true }), ...(b.is_self && { tag: boardSelfTag }),
      ...(paused && { paused }), ...(b.problem && { framed: true }), ...(!b.problem && !paused && { room: true }), ...(waiting > 0 && { badge: waiting, badgeTone: "warn" as const, badgeLabel: t("board.nav.awaiting", { n: waiting }) }), ...(by && !paused && { pipeline: boardPipeline(b, by) }), ...(n === 0 && { keys: ["g b"] }) };
  });

export const BOARDS_NAV: NavItem = { id: "boards", to: "/instance/boards", match: "/instance/boards", label: "Gérer les boards", icon: "i-lucide-kanban" };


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
