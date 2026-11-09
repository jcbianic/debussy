// The list of cards, read again and again: the newest first (200 at most for now), all of them or those of a board's type. Unfiltered,
// the sidebar shares the same read (same key) for its badge.
import type { CardFilter } from "../utils/cards";

export function useCardList(filter: Ref<CardFilter> = ref({ board: "", type: "" })) {
  const api = useCardsApi();
  const key = computed(() => { const q = cardFilterQuery(filter.value); return q.type ? `cards-${q.board}-${q.type}` : "cards"; });
  const asyncData = useAsyncData(() => key.value, () => api.list({ limit: 200, ...cardFilterQuery(filter.value) }), { watch: [key] });
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: key.value });
  const cards = computed(() => data.value?.cards ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, cards, total, error, refresh };
}
