// What a card's sessions changed, read when its Diff tab is open and read again when the card moved (a run ended, a cost came in, its
// journal grew), never on a tick: a diff asks the sessions' streams and `git`, which the console does not poll.
import type { CardChange } from "../utils/cards";

export function useCardDiff(card: () => string, open: () => boolean, moved: () => unknown) {
  const api = useCardsApi();
  const files = ref<CardChange[] | null>(null);   // null: not read yet
  const busy = ref(false);
  const failure = ref("");
  async function read() {
    busy.value = true;
    try {
      files.value = (await api.diff(card())).files;
      failure.value = "";
    } catch (e) {
      failure.value = errorText(e);
    } finally {
      busy.value = false;
    }
  }
  onMounted(() => watch(() => [card(), open(), JSON.stringify(moved())].join("|"), () => { if (open()) void read(); }, { immediate: true }));
  return { files, busy, failure };
}
