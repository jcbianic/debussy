// The state of the links deposited on a card (a pull request: open, merged, closed), read from GitHub through the gateway apart from the
// card, which the console polls: once when the page shows the links (and again when a new one is deposited), then when the Director asks.
import type { CardLinkState } from "../utils/cards";

export function useCardLinks(card: () => string, shown: () => readonly number[]) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const states = ref<Record<number, CardLinkState>>({});
  const read = () => run(async () => { states.value = cardLinkStates((await api.links(card())).links); });
  onMounted(() => watch(() => [card(), ...shown()].join(","), () => { if (shown().length) void read(); else states.value = {}; }, { immediate: true }));
  return { states, busy, failure, read };
}
