// Without Vue or Nuxt.


/** Lives in the URL (`?mine=1`, `?archived=1`, `?frozen=1`). Frozen cards are not archived, so « Actives » keeps showing them. */
export type CardsShown = "current" | "mine" | "archived" | "frozen";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const flag = (v: string | (string | null)[] | null | undefined) => {
  const one = Array.isArray(v) ? v[0] : v;
  return one === "1" || one === "true";
};

/** An odd value is the default, and the archive wins over « À vous ». */
export const cardsShown = (query: RouteQuery): CardsShown => (flag(query.archived) ? "archived" : flag(query.mine) ? "mine" : flag(query.frozen) ? "frozen" : "current");

/** Those whose word of activity is `paused`, the one the tile's pill is drawn from. */
export const cardsFrozen = <C extends { id: number }>(cards: readonly C[], activity: Readonly<Record<number, { word: string }>>): C[] =>
  cards.filter((c) => activity[c.id]?.word === "paused");

export const cardsShownQuery = (shown: CardsShown): Record<string, string> =>
  shown === "archived" ? { archived: "1" } : shown === "mine" ? { mine: "1" } : shown === "frozen" ? { frozen: "1" } : {};

export const cardsListQuery = (shown: CardsShown): Record<string, string | number> =>
  shown === "archived" ? { limit: 200, archived: "true" } : { limit: 200 };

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
