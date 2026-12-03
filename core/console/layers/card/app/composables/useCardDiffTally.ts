// The Diff's line in the frieze (ADR 0104 D3): how many files the card changed and how many repositories have no base to read them from, from the diff read under
// `card-diff-<n>` (useCardDiffRead): the tab reads the same key, so one request answers both. `files` is null until the diff is read.
export function useCardDiffTally(card: () => string) {
  const { diff } = useCardDiffRead(card);
  const files = computed(() => diff.value?.files.length ?? null);
  const warned = computed(() => cardDiffWarned(diff.value?.sources ?? []));
  return { files, warned };
}
