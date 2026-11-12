// What a card cost and how that splits, read on demand: when the page shows it and when the card moved (a run ended, a cost came in),
// never on a tick; hidden, it reads nothing, and an answer that says the same leaves the data as it is (keepSame), so nothing is drawn again.
import type { CardCost } from "../utils/cards";

export function useCardCost(id: Ref<string>, shown: Ref<boolean>, moved: () => unknown) {
  const api = useCardsApi();
  const held: { data?: Ref<CardCost | null | undefined> } = {};
  const changed = computed(() => JSON.stringify(moved()));
  const asyncData = useAsyncData(
    () => `card-cost-${id.value}`,
    async () => (shown.value ? keepSame(held.data?.value, await api.cost(id.value)) : (held.data?.value ?? null)),
    { watch: [shown, changed], lazy: true, server: false },
  );
  held.data = asyncData.data as Ref<CardCost | null | undefined>;
  return { data: asyncData.data, error: asyncData.error };
}
