// It reads the diff under `card-diff-<n>` (useCardDiffRead), which the tab reads too: one request answers both. A run that ends (the card's `active` goes from true to false) reads it again, since a file whose lines changed is no longer seen; a cost that changes or a tick reads nothing.
import { cardDiffSeenAll, cardDiffSeenCount } from "../utils/cardDiffSeen";

export function useCardDiffTally(card: () => string) {
  const { diff, detail, refresh } = useCardDiffRead(card);
  const { seen } = useCardDiffSeen(card);
  const files = computed(() => diff.value?.files.length ?? null);
  const warned = computed(() => cardDiffWarned(diff.value?.sources ?? []));
  const seenCount = computed(() => cardDiffSeenCount(diff.value?.files ?? [], seen.value));
  const all = computed(() => cardDiffSeenAll(diff.value?.files ?? [], seen.value));
  watch(() => detail.value?.activity.active, (now, was) => { if (was && !now) void refresh(); });
  return { files, warned, seenCount, all };
}
