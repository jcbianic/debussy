// A card's review queue, shared by the Diff tab, the walkthrough and the verdict band (cards 527, 560): the comments on lines are queued here, kept in `sessionStorage` per card (`cardReviewStore`), and
// nothing is asked of the gateway until `send` puts them all in one batch, or `carry` hands them to a verdict; sent, the queue is emptied and (for `send`) `reread` (the diff read) is asked again, so the comments come back under
// their lines. Every mount on the same card shares one queue; a verdict re-reads the diff by the journal's own growth (`useCardDiffRead.moved`), so `carry` never asks for it.
import { cardKept } from "../utils/cardDrafts";
import { cardReviewQueue, cardReviewStore } from "../utils/cardReview";
import type { CardReviewComment } from "../utils/cards";

/** The cards whose queue is going out with a verdict: a second `carry` of the same card does not start. */
const going = new Set<string>();
const shared = new Map<string, { queue: Ref<CardReviewComment[]>; users: number; read: boolean }>();

export function useCardReview(card: () => string, reread: () => Promise<unknown>) {
  const api = useCardsApi();
  const sending = useAct();
  const acquire = (c: string) => {
    const found = shared.get(c) ?? { queue: ref<CardReviewComment[]>([]), users: 0, read: false };
    found.users += 1;
    shared.set(c, found);
    return found;
  };
  const release = (c: string) => {
    const found = shared.get(c);
    if (found && --found.users <= 0) shared.delete(c);
  };
  let at = card();
  const buffer = shallowRef(acquire(at));
  const queue = computed({ get: () => buffer.value.queue.value, set: (q: CardReviewComment[]) => { buffer.value.queue.value = q; keep(); } });
  // The browser's storage is read once mounted, never in the setup (hydration): the server draws an empty queue, and so must the first render of the client.
  const load = () => {
    if (buffer.value.read) return;
    buffer.value.read = true;
    try { buffer.value.queue.value = cardReviewQueue(globalThis.sessionStorage?.getItem(cardReviewStore(at)) ?? null); } catch { buffer.value.queue.value = []; }
    keep();   // what was kept is rewritten as it was read back (a queue from before ranges, a broken one)
  };
  const keep = () => {
    try {
      if (queue.value.length) globalThis.sessionStorage?.setItem(cardReviewStore(at), cardKept(queue.value));
      else globalThis.sessionStorage?.removeItem(cardReviewStore(at));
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
  /** What goes with a verdict: the queue taken once, and the lock of the card (a second carry of it does not start). `act` receives the comments as they were frozen and says whether it went through; if so, those that went leave the
   *  queue, else it is kept whole. The diff is not read again here: the verdict moves the journal, which the Diff's read follows. */
  const carry = async (act: (comments: CardReviewComment[]) => Promise<boolean>) => {
    const key = at;
    if (going.has(key)) return false;
    going.add(key);
    try {
      const sent = queue.value;
      const done = await act(sent);
      if (done) queue.value = queue.value.filter((c) => !sent.includes(c));
      return done;
    } finally { going.delete(key); }
  };
  watch(card, (c) => { release(at); at = c; buffer.value = acquire(c); load(); });
  onMounted(load);
  onBeforeUnmount(() => release(at));
  return { queue, enqueue, amend, discard, send, carry, sending: sending.busy, sendFailure: sending.failure };
}
