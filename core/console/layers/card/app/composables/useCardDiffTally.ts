// It reads the diff under `card-diff-<n>` (useCardDiffRead), which the tab reads too: one request answers both. A run that ends (the card's `active` goes from true to false) reads it again, since a file whose lines changed is no longer seen; a cost that changes or a tick reads nothing.
import { cardDiffSeenAll, cardDiffSeenCount } from "../utils/cardDiffSeen";

export function useCardDiffTally(card: () => string) {
  const { diff, error, detail, codeless, refresh } = useCardDiffRead(card);
  const { seen } = useCardDiffSeen(card);
  const files = computed(() => diff.value?.files.length ?? null);
  /** Not read yet: its place is kept, so that the bar does not move when it comes. */
  const awaited = computed(() => !diff.value && !error.value && !codeless.value);
  const warned = computed(() => cardDiffUnread(diff.value?.sources ?? []).length);
  /** It was asked for and does not read, whole or in part: what the verdict's band says. */
  const unread = computed(() => !!error.value || warned.value > 0);
  const seenCount = computed(() => cardDiffSeenCount(diff.value?.files ?? [], seen.value));
  const all = computed(() => !warned.value && cardDiffSeenAll(diff.value?.files ?? [], seen.value));
  watch(() => detail.value?.activity.active, (now, was) => { if (was && !now) void refresh(); });
  return { files, awaited, warned, unread, seenCount, all };
}
