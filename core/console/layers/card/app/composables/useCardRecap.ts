// The recap of a finished card, a file read apart from the card (the page polls the card, never a file): read once the card says it has
// one (`recapped_at`) and again when a new one is written, never on a tick; an answer that says the same leaves the data as it is (keepSame).
import type { CardRecap } from "../utils/cards";

export function useCardRecap(id: Ref<string>, recappedAt: () => string | undefined) {
  const api = useCardsApi();
  const held: { data?: Ref<CardRecap | null | undefined> } = {};
  const written = computed(() => recappedAt() ?? "");
  const asyncData = useAsyncData(
    () => `card-recap-${id.value}`,
    async () => (written.value ? keepSame(held.data?.value, await api.recap(id.value)) : null),
    { watch: [id, written], lazy: true, server: false },
  );
  held.data = asyncData.data as Ref<CardRecap | null | undefined>;
  return { data: asyncData.data, error: asyncData.error };
}
