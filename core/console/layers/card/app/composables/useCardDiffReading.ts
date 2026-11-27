// How the Director reads a card's Diff (card 201): the grouping they chose, the filter, the groups they folded and the file open, over the files
// and queue `useCardDiff` holds. The grouping is a reading preference, kept by the browser for every card; the rest lasts the page.
import { cardDiffContents, CARD_DIFF_BY, type CardDiffBy } from "../utils/cardDiffContents";
import { cardDiffMove, type CardDiffAct } from "../utils/cardDiffMove";
import { cardChangeKey, type CardChange, type CardDiffSource, type CardReviewComment } from "../utils/cards";

export const CARD_DIFF_BY_STORE = "debussy:diff-by";

/** The grouping kept, `module` when none is or the value is unknown. */
const kept = (): CardDiffBy => {
  try {
    const raw = globalThis.localStorage?.getItem(CARD_DIFF_BY_STORE);
    return CARD_DIFF_BY.find((b) => b === raw) ?? "module";
  } catch { return "module"; }
};

export function useCardDiffReading(card: () => string, files: Ref<CardChange[] | null>, sources: Ref<CardDiffSource[]>, queue: Ref<CardReviewComment[]>) {
  const by = ref<CardDiffBy>("module");
  const filter = ref("");
  const toggled = ref<ReadonlySet<string>>(new Set());   // the groups whose folding the Director turned over
  const chosen = ref<string | null>(null);   // the key of the file the Director chose
  const contents = computed(() => cardDiffContents(files.value ?? [], sources.value, { by: by.value, filter: filter.value, toggled: toggled.value, queue: queue.value }));
  /** The open file: the one chosen while it is still there, even hidden by the filter, else the first of the order shown. */
  const selected = computed(() => files.value?.find((c) => cardChangeKey(c) === chosen.value) ?? contents.value.order[0]?.change ?? files.value?.[0] ?? null);
  const select = (key: string) => { chosen.value = key; };
  const step = (move: number) => {
    const to = cardDiffMove(contents.value, { open: selected.value }, { file: move < 0 ? -1 : 1 }).to;
    if (to) chosen.value = cardChangeKey(to);
  };
  const act = (a: CardDiffAct) => {
    if ("by" in a) {
      by.value = a.by;
      try { globalThis.localStorage?.setItem(CARD_DIFF_BY_STORE, a.by); } catch { /* a browser that keeps nothing: the choice lasts the page */ }
    } else if ("filter" in a) filter.value = a.filter;
    else if ("fold" in a) { const t = new Set(toggled.value); if (!t.delete(a.fold)) t.add(a.fold); toggled.value = t; }
    else step(a.move.file);
  };
  onMounted(() => { by.value = kept(); });
  watch(card, () => { chosen.value = null; toggled.value = new Set(); });
  return { contents, selected, select, step, by, filter, act };
}
