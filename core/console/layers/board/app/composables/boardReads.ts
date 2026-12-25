// The reads of a board's page, each written once: its composables hold them, and the page's meta asks ahead those its first screen draws
// (`reads`, useRead).
import { BOARD_LIBRARY_KEY } from "../utils/boardLibrary";

export const boardReads = (api = useBoardsApi()) => ({
  list: (query = "") => ({ key: `boards:${query}`, fetch: () => api.list(query) }),
  /** What the sidebar says of each: its cards by state, and how many wait. */
  counts: () => ({ key: "boards-counts", fetch: () => api.counts().catch(() => null) }),
  /** The Library's boards (useLibraryRead). */
  offers: () => ({ key: BOARD_LIBRARY_KEY, fetch: () => soon(api.offers()), outside: true }),
  detail: (id: string) => ({ key: `board-${id}`, fetch: () => api.detail(id) }),
  /** `sought`: whether the answer is narrowed, by the search or by a lot. */
  cards: (id: string, search = "", agent = "", lot = "") => ({ key: `board-cards-${id}${boardFilterQuery(search, agent, lot)}`, fetch: () => api.cards(id, search, agent, lot).then((read) => ({ ...read, sought: !!search.trim() || !!lot })) }),
  /** What waits, whatever the reason, is the brick's reading of every card of the board: the search narrows the cards, never this. */
  waiting: (id: string) => ({ key: `board-waiting-${id}`, fetch: () => api.waiting(id) }),
  awaiting: (id: string) => ({ key: `board-awaiting-${id}`, fetch: () => api.awaiting(id) }),
  stewards: (id: string) => ({ key: `board-stewards-${id}`, fetch: () => api.stewards(id) }),
  recruits: (id: string) => ({ key: `board-recruits-${id}`, fetch: () => api.recruits(id) }),
  /** A lot's page: its cards, as the board's page reads them under `?lot=`, and the conversations of its steward. */
  lotCards: (id: string, lot: string) => ({ key: `board-lot-cards-${id}-${lot}`, fetch: () => api.cards(id, "", "", lot) }),
  lotTalk: (id: string, lot: string) => ({ key: `board-lot-talk-${id}-${lot}`, fetch: () => api.lotTalk(id, lot) }),
  stats: (id: string) => ({ key: `board-stats-${id}`, fetch: () => api.stats(id) }),
});
