// What the viewer folds on a board's page: every card to a line at once (`dense`, remembered like the shell's preferences), a mother's
// sub-cards at once (`splits`), or one card against that, for as long as the page is open. Nothing of it reaches the gateway.
import type { CardSplit } from "../../../../app/utils/split";

// A mother's order is remembered per board in the cookie `board-parents-<board>`, which keeps only the mothers still on the page.
export function useBoardFolds(board: string, splits: () => CardSplit[], narrowed: () => boolean) {
  const dense = usePref<boolean>("board-dense", false);
  const folded = ref<Record<number, boolean>>({});
  const kept = usePref<Record<string, boolean> | null>(`board-parents-${board}`, null);
  const present = () => new Set(splits().map((s) => s.parent));
  /** The mothers on the page with an order: a mother gone and a value that is no boolean are ignored. */
  const parents = computed(() => {
    const here = present();
    return Object.fromEntries(Object.entries(kept.value ?? {}).filter(([p, to]) => typeof to === "boolean" && here.has(Number(p)))) as Record<number, boolean>;
  });
  /** One card folded or unfolded (`to`), against what `dense` and its state say. */
  const fold = (card: number, to: boolean) => { folded.value = { ...folded.value, [card]: to }; };
  /** A mother's sub-cards folded or unfolded: the gestures made on them are cleared, those on other cards stay. */
  const foldSplit = (parent: number, to: boolean) => {
    const subs = new Set(splits().find((s) => s.parent === parent)?.cards.map((c) => c.id));
    folded.value = Object.fromEntries(Object.entries(folded.value).filter(([id]) => !subs.has(Number(id))));
    // A search or an agent's filter hides mothers that are still there: nothing is dropped from the cookie while one narrows the page.
    const here = present();
    const next = Object.fromEntries(Object.entries({ ...kept.value, [parent]: to }).filter(([p]) => narrowed() || here.has(Number(p))));
    kept.value = next as Record<string, boolean>;
  };
  /** Every card folded, or every card unfolded: the mothers and the cards folded one by one follow. */
  const foldAll = () => { dense.value = !dense.value; folded.value = {}; kept.value = null; };
  /** What BaseColumns decides on. */
  const folds = computed<TileFolds>(() => ({ dense: dense.value, splits: parents.value, cards: folded.value }));
  return { dense, folds, fold, foldSplit, foldAll };
}
