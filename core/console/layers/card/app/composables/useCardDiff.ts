// What a card changed, and the file of it that is open on the right, read when its Diff tab is open and read again when the card moved (a run ended, a cost came in, its
// journal grew), never on a tick: a diff asks the sessions' streams and `git`, which the console does not poll.
import { cardChangeKey, type CardChange } from "../utils/cards";

export function useCardDiff(card: () => string, open: () => boolean, moved: () => unknown) {
  const api = useCardsApi();
  const files = ref<CardChange[] | null>(null);   // null: not read yet
  const branch = ref<string | null>(null);   // the branch read, "" when the card has none; null: not read yet
  const busy = ref(false);
  const failure = ref("");
  const chosen = ref<string | null>(null);   // the key of the file the Director chose
  /** The open file: the one chosen while it is still there (a new read keeps it), else the first. */
  const selected = computed(() => files.value?.find((c) => cardChangeKey(c) === chosen.value) ?? files.value?.[0] ?? null);
  const select = (key: string) => { chosen.value = key; };
  /** The next file (`by` 1) or the previous one (`by` −1), stopping at the ends. */
  const step = (by: number) => {
    const all = files.value ?? [];
    const i = all.findIndex((c) => c === selected.value);
    const to = all[Math.min(all.length - 1, Math.max(0, i + by))];
    if (to) chosen.value = cardChangeKey(to);
  };
  async function read() {
    busy.value = true;
    try {
      const d = await api.diff(card());
      files.value = d.files;
      branch.value = d.branch;
      failure.value = "";
    } catch (e) {
      failure.value = errorText(e);
    } finally {
      busy.value = false;
    }
  }
  watch(card, () => { chosen.value = null; files.value = null; branch.value = null; });
  onMounted(() => watch(() => [card(), open(), JSON.stringify(moved())].join("|"), () => { if (open()) void read(); }, { immediate: true }));
  return { files, branch, busy, failure, selected, select, step };
}
