import type { CardListing } from "../utils/cards";

/** What the Home draws of a board's cards, and no more: whole, a listing (thirty fields a card, its brief among them) was a third of the page the server sends. */
const drawn = ({ cards, activity }: CardListing) => ({
  cards: cards.map(({ id, title, state, state_at, created_at, learns, learns_name }) => ({ id, title, state, state_at, created_at, learns, learns_name })),
  activity: Object.fromEntries(Object.entries(activity).map(([id, { word, since, handler_name }]) => [id, { word, since, handler_name }])),
});

// One call for the boards' open cards and those that ended within `endedDays`, shared under a key made of the boards and read again when the ledger moves. When it fails, every board is
// `failed`: no card listed for it is then no proof that it has none.
export function useCardsOfBoards(boards: () => readonly string[], endedDays: number, during?: () => boolean) {
  const api = useCardsApi();
  const key = () => `cards-of:${boards().join(",")}`;
  const { ready, data, error, refresh } = usePolledRead(key, async () => {
    const asked = [...boards()];
    if (!asked.length) return [];
    // 200 is the gateway's most: a thread open for long must not fall off a page of the newest.
    const listings = await api.ofBoards(asked, endedDays, 200).catch(() => null);
    return asked.map((board, i) => { const listing = listings?.[i]; return { board, failed: !listing, listing: listing ? drawn(listing) : null }; });
  }, { during, watch: [boards] });
  return { ready, data, error, refresh };
}
