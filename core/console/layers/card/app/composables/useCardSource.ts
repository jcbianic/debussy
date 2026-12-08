// The source of a file of text deposited on a card, line by line: the file as the brick numbers it, read once when it has a margin (`active`).
// The Director's comments on its lines are not kept here: they go to the card's feedback buffer (`useCardFeedback`).
import type { CardSource } from "../utils/cards";
export function useCardSource(card: () => string, artifact: () => number, active: () => boolean) {
  const tongue = useTongue();
  const api = useCardsApi();
  const got = ref<CardSource | null>(null);   // null: not read (yet, or no margin)
  const lines = computed(() => got.value?.lines ?? null);
  const failure = ref("");
  async function read() {
    got.value = null;
    if (!active()) return;
    try {
      got.value = await api.source(card(), artifact());
      failure.value = "";
    } catch (e) {
      failure.value = errorText(e, tongue.value);
    }
  }
  onMounted(() => watch(() => `${card()}|${artifact()}|${active()}`, () => { void read(); }, { immediate: true }));
  return { lines, failure, source: got };
}
