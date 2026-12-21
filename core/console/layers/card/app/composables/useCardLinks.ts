// Read through the gateway apart from the card, which the console polls: once when the page shows the links (and again when a new one is deposited), from the module Git's minute of memory; `refresh` reads anew on GitHub.
import type { CardLinkState } from "../utils/cards";

export function useCardLinks(card: () => string, shown: () => readonly number[]) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const states = ref<Record<number, CardLinkState>>({});
  const read = (fresh = false) => run(async () => { states.value = cardLinkStates((await api.links(card(), fresh)).links); });
  onMounted(() => watch(() => [card(), ...shown()].join(","), () => { if (shown().length) void read(); else states.value = {}; }, { immediate: true }));
  const refresh = () => read(true);
  return { states, busy, failure, read, refresh };
}
