// A card's review queue, shared by the Diff tab and the walkthrough (card 527): the comments on lines are queued here, kept in `sessionStorage` per card (`cardReviewStore`), and
// nothing is asked of the gateway until `send` puts them all in one batch; sent, the queue is emptied and `reread` (the diff read) is asked again, so the comments come back under their lines.
import { cardKept } from "../utils/cardDrafts";
import { cardReviewQueue, cardReviewStore } from "../utils/cardReview";
import type { CardReviewComment } from "../utils/cards";

export function useCardReview(card: () => string, reread: () => Promise<unknown>) {
  const api = useCardsApi();
  const queue = ref<CardReviewComment[]>([]);   // the comments to send, in the order they were made
  const sending = useAct();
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
  /** The whole queue in one request; sent, it is emptied and the diff read again, else it is kept and `sendFailure` says why. */
  const send = async () => {
    if (!queue.value.length) return false;
    const done = await sending.run(async () => { await api.review(card(), queue.value); });
    if (done) { queue.value = []; await reread(); }
    return done;
  };
  watch(card, load);
  watch(queue, keep, { deep: true });
  onMounted(load);
  return { queue, enqueue, amend, discard, send, sending: sending.busy, sendFailure: sending.failure };
}
