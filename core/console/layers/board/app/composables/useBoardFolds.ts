import type { CardSplit } from "../../../../app/utils/split";

// A mother's order is remembered per board in the cookie `board-parents-<board>`, which keeps only the mothers still on the page.
export function useBoardFolds(board: string, splits: () => CardSplit[], narrowed: () => boolean) {
  const dense = usePref<boolean>("board-dense", false);
  const folded = ref<Record<number, boolean>>({});
  const kept = usePref<Record<string, boolean> | null>(`board-parents-${board}`, null);
  const present = () => new Set(splits().map((s) => s.parent));
  const parents = computed(() => {
    const here = present();
    return Object.fromEntries(Object.entries(kept.value ?? {}).filter(([p, to]) => typeof to === "boolean" && here.has(Number(p)))) as Record<number, boolean>;
  });
  const fold = (card: number, to: boolean) => { folded.value = { ...folded.value, [card]: to }; };
  const foldSplit = (parent: number, to: boolean) => {
    const subs = new Set(splits().find((s) => s.parent === parent)?.cards.map((c) => c.id));
    folded.value = Object.fromEntries(Object.entries(folded.value).filter(([id]) => !subs.has(Number(id))));
    const here = present();
    const next = Object.fromEntries(Object.entries({ ...kept.value, [parent]: to }).filter(([p]) => narrowed() || here.has(Number(p))));
    kept.value = next as Record<string, boolean>;
  };
  const foldAll = () => { dense.value = !dense.value; folded.value = {}; kept.value = null; };
  const folds = computed<TileFolds>(() => ({ dense: dense.value, splits: parents.value, cards: folded.value }));
  return { dense, folds, fold, foldSplit, foldAll };
}
