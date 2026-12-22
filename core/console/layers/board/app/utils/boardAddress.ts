import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { boardPath } from "./boards.ts";

export type BoardTab = "cards" | "delivered" | "journal" | "clone";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

export const BOARD_TABS: readonly { id: BoardTab; label: MessageKey; hint: MessageKey }[] = [
  { id: "cards", label: tk("board.tabs.cards"), hint: tk("board.tabs.cardsHint") },
  { id: "delivered", label: tk("board.tabs.delivered"), hint: tk("board.tabs.deliveredHint") },
  { id: "journal", label: tk("board.tabs.journal"), hint: tk("board.tabs.journalHint") },
  { id: "clone", label: tk("board.tabs.clone"), hint: tk("board.tabs.cloneHint") },
];
/** The views as the header's switch draws them, in the reader's language; the clone's only for a board that has a repository (`clone`, which may carry the `alert` its tab shows as a dot). */
export const boardTabs = ({ label }: Tongue, clone: boolean | { alert?: string } = false): { id: BoardTab; label: string; hint: string; alert?: string }[] =>
  BOARD_TABS.filter((t) => clone || t.id !== "clone").map((t) => ({ id: t.id, label: label(t.label), hint: label(t.hint), ...(t.id === "clone" && typeof clone === "object" && clone.alert ? { alert: clone.alert } : {}) }));

export function boardTab(query: RouteQuery, cloned = false): BoardTab {
  const v = Array.isArray(query.view) ? query.view[0] : query.view;
  return v === "journal" || v === "delivered" || (v === "clone" && cloned) ? v : "cards";
}

/** What goes into the URL: nothing for its cards, so that a board has a plain address. */
export const boardTabQuery = (tab: BoardTab): Record<string, string> => (tab === "cards" ? {} : { view: tab });

export function boardSearch(query: RouteQuery): string {
  const v = Array.isArray(query.q) ? query.q[0] : query.q;
  return v ?? "";
}

export const boardSearchQuery = (text: string): Record<string, string> => (text.trim() ? { q: text } : {});

export function boardAgent(query: RouteQuery): string {
  const v = Array.isArray(query.agent) ? query.agent[0] : query.agent;
  return v ?? "";
}

export const boardAgentQuery = (agent: string): Record<string, string> => (agent ? { agent } : {});

export function boardLot(query: RouteQuery): string {
  const v = Array.isArray(query.lot) ? query.lot[0] : query.lot;
  return v ?? "";
}

export const boardLotQuery = (lot: string): Record<string, string> => (lot ? { lot } : {});

export const boardStatePath = (board: string, state: string, search = "", agent = "", lot = ""): string => {
  const q = new URLSearchParams({ state, ...(search.trim() ? { q: search.trim() } : {}), ...(agent ? { agent } : {}), ...boardLotQuery(lot) });
  return `${boardPath(board)}/cards?${q}`;
};

export const boardFilterQuery = (search = "", agent = "", lot = ""): string => {
  const q = new URLSearchParams({ ...boardSearchQuery(search.trim()), ...boardAgentQuery(agent), ...boardLotQuery(lot) }).toString();
  return q ? `?${q}` : "";
};

export const boardAgentFilter = (current: string, clicked: string): string => (current === clicked ? "" : clicked);

/** The board's clone tab (the Card brick's region, read only), on its default repository unless `repository` is one of its ids. */
export const boardClonePath = (board: string, repository = ""): string =>
  `${boardPath(board)}?view=clone${repository ? `&repository=${encodeURIComponent(repository)}` : ""}`;

export const boardRoutinesPath = (board: string, routine = ""): string => {
  const q = new URLSearchParams({ rail: "routines", ...(routine ? { routine } : {}) });
  return `${boardPath(board)}?${q}`;
};

/** The routine the URL asks the page to show (`?rail=routines&routine=`): its id, empty when only the section is asked; null for any other rail or none. */
export function boardRoutineAsked(query: RouteQuery): string | null {
  const first = (v: RouteQuery[string]) => (Array.isArray(v) ? v[0] : v);
  return first(query.rail) === "routines" ? first(query.routine) ?? "" : null;
}
