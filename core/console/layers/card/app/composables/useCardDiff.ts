// What a card changed, and the file of it that is open on the right, for the Diff tab's region (ADR 0104 D3): read under `card-diff-<n>` (useCardDiffRead), when the tab opens,
// again when it opens after the card moved, and again while it is open when the card moves (a run ended, a cost came in, its journal grew), never on a tick: a diff asks `git`,
// which the console does not poll. And the Director's review: the comments on lines are queued here, kept in `sessionStorage` per card, and nothing is asked of the gateway
// until `send` puts them all in one batch. It gives the tab's commands (`v`, `J` and `K`, `m` and `M`, the next file) to the page while it is mounted.
import { cardKept } from "../utils/cardDrafts";
import { cardReviewQueue, cardReviewStore } from "../utils/cardReview";
import { cardDiffActs } from "../utils/cardCommands";
import type { CardChange, CardDiffSource, CardReviewComment } from "../utils/cards";

import { cardDiffSaidText, type CardDiffAct, type CardDiffSaid } from "../utils/cardDiffMove";
import { useCardDiffReading } from "./useCardDiffReading";

export function useCardDiff(card: () => string) {
  const tongue = useTongue();
  const route = useRoute();
  const api = useCardsApi();
  const mark = ref<{ count: number; warn: number } | null>(null);   // what the Diff tab says (its count, its warnings): kept from the last default read
  const queue = ref<CardReviewComment[]>([]);   // the comments to send, in the order they were made
  /** The pull request chosen, in the address (`?pull=<artifact>`): an integer above 0, else 0, the default read. */
  const pull = () => { const n = Number(route.query.pull); return Number.isInteger(n) && n > 0 ? n : 0; };
  const read = useCardDiffRead(card, pull);
  const files = computed(() => read.diff.value?.files ?? null);   // null: not read yet
  const branch = computed(() => read.diff.value?.branch ?? null);   // the branch read, "" when the card has none; null: not read yet
  const sources = computed(() => read.diff.value?.sources ?? []);   // what each repository was read on, and what is missing there
  const failure = computed(() => (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const sending = useAct();
  const toast = useToast();
  const reader = useCardDiffReading(card, files as Ref<CardChange[] | null>, sources as Ref<CardDiffSource[]>, queue);
  const { contents, selected, select, step, by, filter } = reader;
  /** What a walk that could not go on (to the next unseen file, to the next hunk) says is told in a toast; the other moves stay as they were. */
  const said = (s: CardDiffSaid | null) => { if (s && s !== "first" && s !== "last") toast.add({ title: cardDiffSaidText(s, tongue.value) }); };
  const seenNext = () => said(reader.seenNext());
  const act = (a: CardDiffAct) => said(reader.act(a));
  const hunk = (move: 1 | -1) => said(reader.act({ move: { hunk: move } }));
  const note = (move: 1 | -1) => said(reader.act({ move: { note: move } }));
  const reading = computed(() => ({ contents: contents.value, by: by.value, filter: filter.value, focus: reader.focus.value }));
  const load = () => { try { queue.value = cardReviewQueue(globalThis.sessionStorage?.getItem(cardReviewStore(card())) ?? null); } catch { queue.value = []; } };
  const keep = () => {
    try {
      if (queue.value.length) globalThis.sessionStorage?.setItem(cardReviewStore(card()), cardKept(queue.value));
      else globalThis.sessionStorage?.removeItem(cardReviewStore(card()));
    } catch { /* a browser that keeps nothing: the queue lives as long as the page */ }
  };
  const enqueue = (c: CardReviewComment) => { queue.value = [...queue.value, c]; };
  const amend = (i: number, text: string, files?: File[]) => { queue.value = queue.value.map((c, j) => (j === i ? { ...c, text, ...(files ? { files } : {}) } : c)); };
  const discard = (i: number) => { queue.value = queue.value.filter((_, j) => j !== i); };
  /** The whole queue in one request; sent, it is emptied and the diff read again (the comments come back under their lines), else it is kept and `sending.failure` says why. */
  const send = async () => {
    if (!queue.value.length) return false;
    const done = await sending.run(async () => { await api.review(card(), queue.value); });
    if (done) { queue.value = []; await read.refresh(); }
    return done;
  };
  watch(card, load);
  watch(queue, keep, { deep: true });
  onMounted(load);
  // Opened after the card moved, or moving while it is open: read again.
  onMounted(() => { if (read.stale.value && !read.busy.value) void read.refresh(); });
  watch(read.moved, () => { if (read.stale.value) void read.refresh(); });
  const walk = () => (files.value?.length ? { step: files.value.length > 1 ? reader.step : undefined, seen: seenNext, hunk, note } : undefined);
  useCommands(() => cardDiffActs(walk()));
  return { files, branch, sources, read: read.refresh, busy: read.busy, failure, selected, select, step, seenNext, hunk, note, reading, act, queue, enqueue, amend, discard, send, sending: sending.busy, sendFailure: sending.failure };
}
