// A file read apart from the card (the page polls the card, never a file): read once the card, `read`, says it has one (`recapped_at`) and again when a new one is written, never on a tick; an answer that says the same leaves the data as it is (keepSame).
// It opens the page of a finished card: the page is drawn with it, or all below it would move.
import type { CardRecap } from "../utils/cards";

export function useCardRecap(id: Ref<string>, recappedAt: () => string | undefined, read: Promise<unknown>) {
  const api = useCardsApi();
  const held: { data?: Ref<CardRecap | null | undefined> } = {};
  const written = computed(() => recappedAt() ?? "");
  const asyncData = useRead(
    () => `card-recap-${id.value}`,
    async () => (written.value ? keepSame(held.data?.value, await soon(api.recap(id.value))) : null),
    { watch: [written], after: read },
  );
  held.data = asyncData.data as Ref<CardRecap | null | undefined>;
  return { data: held.data, error: asyncData.error, ready: readSoon(readReady(asyncData), read) };
}
