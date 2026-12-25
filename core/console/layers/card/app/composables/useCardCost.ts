// Read on demand: when the page shows it and when the card moved, never on a tick; hidden, it reads nothing, and an answer that says the same leaves the data as it is (keepSame), so nothing is drawn again.
// The server reads it once it has `read` the card, for a page `drawn` with it; elsewhere it is a figure of the rail, which the browser adds.
import type { CardCost } from "../utils/cards";

export function useCardCost(id: Ref<string>, shown: Ref<boolean>, moved: () => unknown, drawn: boolean, read: Promise<unknown>) {
  const api = useCardsApi();
  const held: { data?: Ref<CardCost | null | undefined> } = {};
  const changed = computed(() => JSON.stringify(moved()));
  const asyncData = useRead(
    () => `card-cost-${id.value}`,
    async () => (shown.value ? keepSame(held.data?.value, await api.cost(id.value)) : (held.data?.value ?? null)),
    { watch: [shown, changed], lazy: true, server: drawn, after: read },
  );
  held.data = asyncData.data as Ref<CardCost | null | undefined>;
  return { data: asyncData.data, error: asyncData.error };
}
