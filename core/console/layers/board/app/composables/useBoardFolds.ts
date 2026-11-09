// What the viewer folds on a board's page: every card to a line at once (`dense`, remembered like the shell's preferences), or one card
// against that, for as long as the page is open. Nothing of it reaches the gateway.
export function useBoardFolds() {
  const dense = usePref<boolean>("board-dense", false);
  const folded = ref<Record<number, boolean>>({});
  /** One card folded or unfolded, against what `dense` says. */
  const fold = (card: number) => { folded.value = { ...folded.value, [card]: !(folded.value[card] ?? dense.value) }; };
  /** Every card folded, or every card unfolded: the cards folded one by one follow. */
  const foldAll = () => { dense.value = !dense.value; folded.value = {}; };
  return { dense, folded, fold, foldAll };
}
