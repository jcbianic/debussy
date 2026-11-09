// A list of cards, read again and again: the newest first (200 at most for now), those not archived or, when `shown` says so, the
// archived ones. The sidebar shares the read of those not archived (same key) for its badge; one timer refreshes both lists, whoever
// holds it, so that the badge stays fresh while the page shows the archived ones.
import type { CardsShown } from "../utils/cards";

const KEYS: Record<CardsShown, string> = { current: "cards", archived: "cards-archived" };

export function useCardList(shown: Ref<CardsShown> = ref("current")) {
  const api = useCardsApi();
  const asyncData = useAsyncData(() => KEYS[shown.value], () => api.list(cardsListQuery(shown.value)));
  const { data, error, refresh } = asyncData;
  usePolling(() => refreshNuxtData(Object.values(KEYS)), { key: "cards" });
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, cards, total, error, refresh };
}
