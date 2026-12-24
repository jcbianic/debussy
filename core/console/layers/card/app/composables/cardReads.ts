// The reads the brick's pages are drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
import { CARDS_SHOWN_PAGE, cardListed, cardsListQuery, type CardListed, type CardsShown } from "../utils/cardLists";
import type { CardListing } from "../utils/cards";
import type { PlacedActivityWord } from "../../../../app/utils/tile";

const words = (activity: [string | number, { word: string }][]) => Object.fromEntries(activity.map(([id, a]) => [id, { word: a.word as PlacedActivityWord }]));

export interface CardsShownRead { shown: CardsShown; cards: CardListed[]; activity: Record<number, { word: PlacedActivityWord }>; outs?: CardListing["outs"]; total: number }

export const cardReads = (api = useCardsApi()) => ({
  awaiting: () => ({ key: "cards-awaiting", fetch: () => api.awaiting() }),
  stats: () => ({ key: "cards-stats", fetch: () => api.lines() }),
  detail: (id: string) => ({ key: `card-${id}`, fetch: () => api.detail(id) }),
  /** The cards of a filter of the page « Cartes », of which its rows draw the fields kept: what awaits the Director, whole, or a listing's latest `rows`. */
  shown: (shown: CardsShown, rows = CARDS_SHOWN_PAGE) => ({
    key: `cards-shown:${shown}:${rows}`,
    fetch: async (): Promise<CardsShownRead> => {
      if (shown === "mine") {
        const { cards } = await api.awaiting();
        return { shown, cards: cards.map((a) => cardListed(a.card)), activity: words(cards.map((a) => [a.card.id, a])), total: cards.length };
      }
      const { cards, activity, outs, total } = await api.list(cardsListQuery(shown, rows));
      return { shown, cards: cards.map(cardListed), activity: words(Object.entries(activity)), outs, total };
    },
  }),
});
