// A list of cards, read again and again: the newest first (200 at most for now), those not archived or, when `shown` says so, the
// archived ones.
import type { CardsShown } from "../utils/cards";

export function useCardList(shown: Ref<CardsShown>) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead(() => `cards:${shown.value}`, () => api.list(cardsListQuery(shown.value)));
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  return { ready, data, cards, total, error, refresh };
}
