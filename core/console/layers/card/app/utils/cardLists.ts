// The lists of cards, without Vue or Nuxt: which cards a list shows and what it asks of the gateway, as its address says. Tested by
// `pnpm test`.


/** Which cards the list shows: those not archived (the default), the ones that await the Director (« À vous », the brick's own list of them),
 * the archived ones, or the frozen ones (a card put aside: not archived, so « Actives » keeps showing it). It lives in the URL (`?mine=1`,
 * `?archived=1`, `?frozen=1`). */
export type CardsShown = "current" | "mine" | "archived" | "frozen";
type RouteQuery = Record<string, string | (string | null)[] | null | undefined>;

const flag = (v: string | (string | null)[] | null | undefined) => {
  const one = Array.isArray(v) ? v[0] : v;
  return one === "1" || one === "true";
};

/** What the URL asks the list to show; an odd value is the default, and the archive wins over « À vous ». */
export const cardsShown = (query: RouteQuery): CardsShown => (flag(query.archived) ? "archived" : flag(query.mine) ? "mine" : flag(query.frozen) ? "frozen" : "current");

/** The frozen cards of a list: those whose word of activity is `paused`, the one the tile's pill is drawn from. */
export const cardsFrozen = <C extends { id: number }>(cards: readonly C[], activity: Readonly<Record<number, { word: string }>>): C[] =>
  cards.filter((c) => activity[c.id]?.word === "paused");

/** What goes into the URL: nothing for the default, so that a plain list has a plain address. */
export const cardsShownQuery = (shown: CardsShown): Record<string, string> =>
  shown === "archived" ? { archived: "1" } : shown === "mine" ? { mine: "1" } : shown === "frozen" ? { frozen: "1" } : {};

/** The list as the gateway reads it: the newest 200, the archived ones alone when they are shown. */
export const cardsListQuery = (shown: CardsShown): Record<string, string | number> =>
  shown === "archived" ? { limit: 200, archived: "true" } : { limit: 200 };

/** The page of an end state's cards, as its address asks for it: the state, the search, the agent, the page (from 1) and its size. */
export interface CardStateList { state: string; q: string; agent: string; lot: string; page: number; size: number }
export const CARD_STATE_SIZES = [25, 50, 100] as const;
export function cardStateList(query: RouteQuery): CardStateList {
  const one = (v: string | (string | null)[] | null | undefined) => (Array.isArray(v) ? v[0] : v) ?? "";
  const size = Number(one(query.size));
  return { state: one(query.state), q: one(query.q), agent: one(query.agent), lot: one(query.lot), page: Math.max(1, Math.trunc(Number(one(query.page))) || 1), size: (CARD_STATE_SIZES as readonly number[]).includes(size) ? size : 50 };
}

/** The same page as the gateway reads it (`GET /cards`): the board's, the page as an offset; a search, an agent or a lot only when there is one. */
export const cardStateListQuery = (board: string, l: CardStateList): Record<string, string | number> => ({
  board, state: l.state, ...(l.q ? { q: l.q } : {}), ...(l.agent ? { agent: l.agent } : {}), ...(l.lot ? { lot: l.lot } : {}), limit: l.size, offset: (l.page - 1) * l.size,
});
