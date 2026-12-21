// Shared by the Diff tab, the walkthrough and the verdict band. Stored in `sessionStorage` per card (`cardReviewStore`); nothing is asked of the gateway until `send` puts the queue in one batch, or `carry` hands it to a verdict.
// A verdict re-reads the diff by the journal's own growth (`useCardDiffRead.moved`), so `carry` never asks for it.
import { cardKept } from "../utils/cardDrafts";
import { cardShared } from "./useCardShared";
import { cardReviewQueue, cardReviewStore } from "../utils/cardReview";
import type { CardReviewComment } from "../utils/cards";

const loaded = (queue: Ref<CardReviewComment[]>, card: string) => {
  try { queue.value = cardReviewQueue(globalThis.sessionStorage?.getItem(cardReviewStore(card)) ?? null); } catch { queue.value = []; }
  keepQueue(card, queue.value);
};
const keepQueue = (card: string, queue: CardReviewComment[]) => {
  try {
    if (queue.length) globalThis.sessionStorage?.setItem(cardReviewStore(card), cardKept(queue));
    else globalThis.sessionStorage?.removeItem(cardReviewStore(card));
  } catch { /* a browser that keeps nothing: the queue lives as long as the page */ }
};
const shared = cardShared<Ref<CardReviewComment[]>>(() => ref<CardReviewComment[]>([]), loaded);

export function useCardReview(card: () => string, reread: () => Promise<unknown>) {
  const api = useCardsApi();
  const sending = useAct();
  const { state, at } = shared.use(card);
  const queue = computed({ get: () => state.value.value, set: (q: CardReviewComment[]) => { state.value.value = q; keepQueue(at(), q); } });
  const enqueue = (c: CardReviewComment) => { queue.value = [...queue.value, c]; };
  const amend = (i: number, text: string, files?: File[]) => { queue.value = queue.value.map((c, j) => (j === i ? { ...c, text, ...(files ? { files } : {}) } : c)); };
  const discard = (i: number) => { queue.value = queue.value.filter((_, j) => j !== i); };
  const send = async () => {
    if (!queue.value.length) return false;
    const done = await sending.run(async () => { await api.review(card(), queue.value); });
    if (done) { queue.value = []; await reread(); }
    return done;
  };
  /** What goes with a verdict: the queue taken once, and the lock of the card (a second carry of it does not start). If `act` goes through, those that went leave the queue, else it is kept whole. The diff is not read again here: the verdict moves the journal, which the Diff's read follows. */
  const carry = (act: (comments: CardReviewComment[]) => Promise<boolean>) => shared.alone(at(), async () => {
    const sent = queue.value;
    const done = await act(sent);
    if (done) queue.value = queue.value.filter((c) => !sent.includes(c));
    return done;
  });
  return { queue, enqueue, amend, discard, send, carry, sending: sending.busy, sendFailure: sending.failure };
}
