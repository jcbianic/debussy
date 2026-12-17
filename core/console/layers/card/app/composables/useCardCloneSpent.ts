// The spent group of a board's clone (card 554: the worktrees of finished cards, *à nettoyer*): the branches the brick put there, read by the
// page's own key (so one timer, one read) and narrowed by the page's filter. Nothing is decided here: the brick says which branches and why one stays.
import { cloneMatches } from "../utils/cardClone.ts";

export function useCardCloneSpent(board: MaybeRefOrGetter<string>, repository: MaybeRefOrGetter<string>, query: MaybeRefOrGetter<string>) {
  const clone = useCardClone(board, repository);
  const spent = computed(() => clone.tree.value?.spent ?? []);
  const shown = computed(() => spent.value.filter((b) => cloneMatches(b, toValue(query))));
  return { tree: clone.tree, spent, shown };
}
