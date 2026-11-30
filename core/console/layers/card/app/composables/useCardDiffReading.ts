// How the Director reads a card's Diff (card 201): the grouping they chose, the filter, the groups they folded and the file open, over the files
// and queue `useCardDiff` holds, and the files seen. The grouping is a reading preference, kept by the browser for every card; the files seen are kept
// for each card; the rest lasts the page. Where the reader is in the open file (`here`, told by the diff) is what `J` and `K` start from, and what they
// ask the diff to bring to the screen is `focus`.
import { cardDiffContents, CARD_DIFF_BY, type CardDiffBy } from "../utils/cardDiffContents";
import { cardDiffMove, type CardDiffAct, type CardDiffFocus, type CardDiffHere, type CardDiffSaid } from "../utils/cardDiffMove";
import { cardDiffIsSeen, cardDiffSeenRead, cardDiffSeenStore, cardDiffSeenWith, type CardDiffSeen } from "../utils/cardDiffSeen";
import { cardChangeKey } from "../utils/cardReview";
import type { CardChange, CardDiffSource, CardReviewComment } from "../utils/cards";

const REST: CardDiffHere = { hunk: 0, past: false, end: false };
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
  const seen = ref<CardDiffSeen>({});   // the files read, by path, with what they were when read
  const here = ref<CardDiffHere>({ ...REST });   // the hunk being read in the open file, as its diff last said
  const note = ref<{ path: string; row: number; k: number } | null>(null);   // the last comment `m` reached, where the next one starts from
  const focus = ref<CardDiffFocus | null>(null);   // what the open file's diff is asked to bring under its head
  let sequence = 0;
  const contents = computed(() => cardDiffContents(files.value ?? [], sources.value, { by: by.value, filter: filter.value, toggled: toggled.value, queue: queue.value, seen: (c) => cardDiffIsSeen(seen.value, c) }));
  /** The open file: the one chosen while it is still there, even hidden by the filter, else the first of the order shown. */
  const selected = computed(() => files.value?.find((c) => cardChangeKey(c) === chosen.value) ?? contents.value.order[0]?.change ?? files.value?.[0] ?? null);
  /** The file open on `to`, its `row` brought under its head (null: its top). Where the reader was in the file they leave is forgotten. */
  const go = (to: CardChange, row: number | null, flash: CardDiffFocus["flash"] = null) => {
    if (to !== selected.value) here.value = { ...REST };
    note.value = null;
    chosen.value = cardChangeKey(to);
    focus.value = { path: to.path, row, seq: ++sequence, flash };
  };
  /** The group a file is in, opened if it was folded: a comment is reached whatever the folds (the filter stays). */
  const reveal = (to: CardChange) => {
    const g = contents.value.sections.flatMap((x) => x.groups).find((x) => x.entries.some((e) => e.change === to));
    if (g?.folded) toggled.value = new Set(toggled.value).add(g.fold);
  };
  /** `m`, `M` and a click on the queue: a comment, its file opened and its lines lit; `m` and `M` remember where they got to. */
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
  /** `J` and `K`: the hunk asked for, in this file or the next one's. What the walk could not do says why. */
  const hunk = (move: 1 | -1): CardDiffSaid | null => {
    const arrival = cardDiffMove(contents.value, { open: selected.value, here: here.value }, { hunk: move });
    if (arrival.to) go(arrival.to, arrival.row);
    return arrival.said;
  };
  /** `v`: the open file marked seen, then the next unseen one of the order shown; taken again when it was seen, it is put back unseen and stays open.
   * What the walk could not do says why. */
  const seenNext = (): CardDiffSaid | null => {
    const open = selected.value;
    if (!open) return null;
    if (cardDiffIsSeen(seen.value, open)) { seen.value = cardDiffSeenWith(seen.value, open, false); return null; }
    seen.value = cardDiffSeenWith(seen.value, open, true);
    const arrival = cardDiffMove(contents.value, { open }, { unseen: true });
    if (arrival.to) go(arrival.to, null);
    return arrival.said;
  };
  const act = (a: CardDiffAct): CardDiffSaid | null => {
    if ("seen" in a) {
      const c = files.value?.find((x) => x.path === a.seen);
      if (c) seen.value = cardDiffSeenWith(seen.value, c, a.on);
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
  const load = () => { try { seen.value = cardDiffSeenRead(globalThis.localStorage?.getItem(cardDiffSeenStore(card())) ?? null); } catch { seen.value = {}; } };
  const keep = () => {
    try {
      if (Object.keys(seen.value).length) globalThis.localStorage?.setItem(cardDiffSeenStore(card()), JSON.stringify(seen.value));
      else globalThis.localStorage?.removeItem(cardDiffSeenStore(card()));
    } catch { /* a browser that keeps nothing: what is seen lasts the page */ }
  };
  onMounted(() => { by.value = kept(); load(); });
  watch(card, () => { chosen.value = null; note.value = null; here.value = { ...REST }; focus.value = null; toggled.value = new Set(); load(); });
  watch(seen, keep);
  return { contents, selected, select, step, by, filter, act, seenNext, focus };
}
