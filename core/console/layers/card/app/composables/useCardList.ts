// The list of cards, read again and again: the newest first (200 at most for now). The sidebar shares the same read (same key) for
// its badge.
export function useCardList() {
  const api = useCardsApi();
  const asyncData = useAsyncData("cards", () => api.list({ limit: 200 }));
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: "cards" });
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, cards, total, error, refresh };
}
