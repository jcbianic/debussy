import type { CardAwaiting } from "../utils/cards";

// The other cards that await the Director, read again and again: what the header of a card's page offers, and where a decision leads.
// `others` leaves out the open card and the cards of other boards; `next` is the one that has waited longest (a decision never
// leads the Director to another board). The cards that wait for an answer come first (`answering` says which), then those that
// wait for a verdict, each by the longest wait: a core field for it comes with the card that tells the two waits apart.
export function useCardAwaiting(id: Ref<string>, board: () => string | undefined, answering: (a: CardAwaiting) => boolean = () => false) {
  const api = useCardsApi();
  const { data, refresh } = usePolledRead(() => "cards-awaiting", () => api.awaiting());
  const others = computed(() => cardAwaitingOrder(data.value?.cards ?? [], answering).filter((a) => String(a.card.id) !== id.value && a.card.board === (board() ?? "")));
  const next = computed(() => others.value[0]);
  return { others, next, refresh };
}
