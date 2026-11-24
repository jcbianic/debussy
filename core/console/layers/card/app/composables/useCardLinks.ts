// The state of the links deposited on a card (a pull request: open, merged, closed), read through the gateway apart from the card, which
// the console polls: once when the page shows the links (and again when a new one is deposited), from the module Git's minute of memory;
// when the Director asks (`refresh`), read anew on GitHub.
import type { CardLinkState } from "../utils/cards";

export function useCardLinks(card: () => string, shown: () => readonly number[]) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const states = ref<Record<number, CardLinkState>>({});
  const read = (fresh = false) => run(async () => { states.value = cardLinkStates((await api.links(card(), fresh)).links); });
  onMounted(() => watch(() => [card(), ...shown()].join(","), () => { if (shown().length) void read(); else states.value = {}; }, { immediate: true }));
  /** « Relire » : what GitHub says now, not what was kept. */
  const refresh = () => read(true);
  return { states, busy, failure, read, refresh };
}
