// The grouping is a reading preference, kept by the browser for every card; the rest lasts the page. Where the reader is in the open file (`here`, told by the diff) is what `J` and `K` start from, and what they ask the diff to bring to the screen is `focus`.
import { cardDiffContents, CARD_DIFF_BY, type CardDiffBy } from "../utils/cardDiffContents";
import { cardDiffMove, type CardDiffAct, type CardDiffFocus, type CardDiffHere, type CardDiffSaid } from "../utils/cardDiffMove";
import { cardDiffIsSeen } from "../utils/cardDiffSeen";
import { cardChangeKey } from "../utils/cardReview";
import type { CardChange, CardDiffSource, CardReviewComment } from "../utils/cards";

const REST: CardDiffHere = { hunk: 0, past: false, end: false };
export const CARD_DIFF_BY_STORE = "debussy:diff-by";

const kept = (): CardDiffBy => {
  try {
    const raw = globalThis.localStorage?.getItem(CARD_DIFF_BY_STORE);
    return CARD_DIFF_BY.find((b) => b === raw) ?? "module";
  } catch { return "module"; }
};

export function useCardDiffReading(card: () => string, files: Ref<CardChange[] | null>, sources: Ref<CardDiffSource[]>, queue: Ref<CardReviewComment[]>) {
  const by = ref<CardDiffBy>("module");
  const filter = ref("");
  const toggled = ref<ReadonlySet<string>>(new Set());
  const chosen = ref<string | null>(null);
  const { seen, mark } = useCardDiffSeen(card);
  const here = ref<CardDiffHere>({ ...REST });
  const note = ref<{ path: string; row: number; k: number } | null>(null);
  const focus = ref<CardDiffFocus | null>(null);
  let sequence = 0;
  const contents = computed(() => cardDiffContents(files.value ?? [], sources.value, { by: by.value, filter: filter.value, toggled: toggled.value, queue: queue.value, seen: (c) => cardDiffIsSeen(seen.value, c) }));
  /** The open file: the one chosen while it is still there, even hidden by the filter, else the first of the order shown. */
  const selected = computed(() => files.value?.find((c) => cardChangeKey(c) === chosen.value) ?? contents.value.order[0]?.change ?? files.value?.[0] ?? null);
  const go = (to: CardChange, row: number | null, flash: CardDiffFocus["flash"] = null) => {
    if (to !== selected.value) here.value = { ...REST };
    note.value = null;
    chosen.value = cardChangeKey(to);
    focus.value = { path: to.path, row, seq: ++sequence, flash };
  };
  /** A comment is reached whatever the folds (the filter stays). */
  const reveal = (to: CardChange) => {
    const g = contents.value.sections.flatMap((x) => x.groups).find((x) => x.entries.some((e) => e.change === to));
    if (g?.folded) toggled.value = new Set(toggled.value).add(g.fold);
  };
  const noted = (move: { note: 1 | -1 } | { queued: number }): CardDiffSaid | null => {
    const arrival = cardDiffMove(contents.value, { open: selected.value, here: here.value, note: note.value }, move);
    if (!arrival.to) return arrival.said;
    reveal(arrival.to);
    go(arrival.to, arrival.row, arrival.flash ?? null);
    if (arrival.said && typeof arrival.said === "object" && arrival.row !== null) note.value = { path: arrival.to.path, row: arrival.row, k: arrival.said.note };
    return arrival.said;
  };
  const select = (key: string) => {
    const to = files.value?.find((c) => cardChangeKey(c) === key);
    if (to) go(to, null);
  };
  const step = (move: number) => {
    const to = cardDiffMove(contents.value, { open: selected.value }, { file: move < 0 ? -1 : 1 }).to;
    if (to) go(to, null);
  };
  const hunk = (move: 1 | -1): CardDiffSaid | null => {
    const arrival = cardDiffMove(contents.value, { open: selected.value, here: here.value }, { hunk: move });
    if (arrival.to) go(arrival.to, arrival.row);
    return arrival.said;
  };
  /** Taken again when it was seen, the file is put back unseen and stays open. */
  const seenNext = (): CardDiffSaid | null => {
    const open = selected.value;
    if (!open) return null;
    if (cardDiffIsSeen(seen.value, open)) { mark(open, false); return null; }
    mark(open, true);
    const arrival = cardDiffMove(contents.value, { open }, { unseen: true });
    if (arrival.to) go(arrival.to, null);
    return arrival.said;
  };
  const act = (a: CardDiffAct): CardDiffSaid | null => {
    if ("seen" in a) {
      const c = files.value?.find((x) => x.path === a.seen);
      if (c) mark(c, a.on);
    } else if ("here" in a) here.value = a.here;
    else if ("move" in a && "unseen" in a.move) return seenNext();
    else if ("move" in a && "hunk" in a.move) return hunk(a.move.hunk);
    else if ("move" in a && ("note" in a.move || "queued" in a.move)) return noted(a.move);
    else if ("by" in a) {
      by.value = a.by;
      try { globalThis.localStorage?.setItem(CARD_DIFF_BY_STORE, a.by); } catch { /* a browser that keeps nothing: the choice lasts the page */ }
    } else if ("filter" in a) filter.value = a.filter;
    else if ("fold" in a) { const t = new Set(toggled.value); if (!t.delete(a.fold)) t.add(a.fold); toggled.value = t; }
    else if ("move" in a && "file" in a.move) step(a.move.file);
    return null;
  };
  onMounted(() => { by.value = kept(); });
  watch(card, () => { chosen.value = null; note.value = null; here.value = { ...REST }; focus.value = null; toggled.value = new Set(); });
  return { contents, selected, select, step, by, filter, act, seenNext, focus };
}
