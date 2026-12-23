// Without Vue or Nuxt.
import type { CardHead } from "./cards.ts";

/** Lives in the URL (`?mine=1`, `?archived=1`, `?frozen=1`). Frozen cards are not archived, so « Actives » keeps showing them. */
export type CardsShown = "current" | "mine" | "archived" | "frozen";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const flag = (v: string | (string | null)[] | null | undefined) => {
  const one = Array.isArray(v) ? v[0] : v;
  return one === "1" || one === "true";
};

/** The cards the page « Cartes » reads at a time. */
export const CARDS_SHOWN_PAGE = 50;

/** An odd value is the default, and the archive wins over « À vous ». */
export const cardsShown = (query: RouteQuery): CardsShown => (flag(query.archived) ? "archived" : flag(query.mine) ? "mine" : flag(query.frozen) ? "frozen" : "current");

/** A card as its row draws it. The gateway says ten times as much of it (its brief, all it is doing), which a page of cards would carry for nothing. */
export type CardListed = Pick<CardHead, "id" | "title" | "state" | "board" | "board_name" | "created_at">;
export const cardListed = ({ id, title, state, board, board_name, created_at }: CardHead): CardListed => ({ id, title, state, board, board_name, created_at });

export const cardsShownQuery = (shown: CardsShown): Record<string, string> =>
  shown === "archived" ? { archived: "1" } : shown === "mine" ? { mine: "1" } : shown === "frozen" ? { frozen: "1" } : {};

/** The latest `limit` cards of a filter (but « À vous », which is no listing: `/cards/awaiting`). */
export const cardsListQuery = (shown: CardsShown, limit: number): Record<string, string | number> =>
  ({ limit, ...(shown === "archived" ? { archived: "true" } : shown === "frozen" ? { paused: "true" } : {}) });

export interface CardStateList { state: string; q: string; agent: string; lot: string; page: number; size: number }
export const CARD_STATE_SIZES = [25, 50, 100] as const;
export function cardStateList(query: RouteQuery): CardStateList {
  const one = (v: string | (string | null)[] | null | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
  const size = Number(one(query.size));
  return { state: one(query.state), q: one(query.q), agent: one(query.agent), lot: one(query.lot), page: Math.max(1, Math.trunc(Number(one(query.page))) || 1), size: (CARD_STATE_SIZES as readonly number[]).includes(size) ? size : 50 };
}

export const cardStateListQuery = (board: string, l: CardStateList): Record<string, string | number> => ({
  board, state: l.state, ...(l.q ? { q: l.q } : {}), ...(l.agent ? { agent: l.agent } : {}), ...(l.lot ? { lot: l.lot } : {}), limit: l.size, offset: (l.page - 1) * l.size,
});
