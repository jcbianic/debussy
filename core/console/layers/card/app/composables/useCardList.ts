// A list of cards, read again and again: the newest first (200 at most for now), those not archived or, when `shown` says so, the
// archived ones.
import type { CardsShown } from "../utils/cards";

export function useCardList(shown: Ref<CardsShown>) {
  const api = useCardsApi();
  const asyncData = useAsyncData(() => `cards:${shown.value}`, () => api.list(cardsListQuery(shown.value)));
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: "cards" });
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, cards, total, error, refresh };
}
