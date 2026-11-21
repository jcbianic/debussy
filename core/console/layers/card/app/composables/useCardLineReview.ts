// The review of a file of text deposited on a card, line by line: the file as the brick numbers it (read once, when it has a margin),
// and the Director's comments on its lines, queued here, kept in `sessionStorage` per card and per artifact (as `useCardDiff` keeps the diff's),
// and nothing is asked of the gateway until `send` puts them all in one batch (all or none: a refusal keeps the queue). Sent, the card is read again.
import { cardKept, cardLineQueue, cardLineStore, type CardLineComment } from "../utils/cards";

export function useCardLineReview(card: () => string, artifact: () => number, active: () => boolean, refresh: () => Promise<unknown>) {
  const tongue = useTongue();
  const api = useCardsApi();
  const lines = ref<string[] | null>(null);   // null: not read (yet, or no margin)
  const failure = ref("");
  const queue = ref<CardLineComment[]>([]);   // the comments to send, in the order they were made
  const sending = useAct();
  const store = () => cardLineStore(card(), artifact());
  const load = () => { try { queue.value = cardLineQueue(globalThis.sessionStorage?.getItem(store()) ?? null); } catch { queue.value = []; } };
  const keep = () => {
    try {
      if (queue.value.length) globalThis.sessionStorage?.setItem(store(), cardKept(queue.value));
      else globalThis.sessionStorage?.removeItem(store());
    } catch { /* a browser that keeps nothing: the queue lives as long as the page */ }
  };
  const enqueue = (c: CardLineComment) => { queue.value = [...queue.value, c]; };
  const amend = (i: number, text: string, files?: File[]) => { queue.value = queue.value.map((c, j) => (j === i ? { ...c, text, ...(files ? { files } : {}) } : c)); };
  const discard = (i: number) => { queue.value = queue.value.filter((_, j) => j !== i); };
  /** The whole queue in one request; sent, it is emptied and the card read again (the comments come back under their lines), else it is kept and `sendFailure` says why. */
  const send = async () => {
    if (!queue.value.length) return false;
    const done = await sending.run(async () => { await api.comment(card(), queue.value); });
    if (done) { queue.value = []; await refresh(); }
    return done;
  };
  async function read() {
    lines.value = null;
    if (!active()) return;
    try {
      lines.value = (await api.source(card(), artifact())).lines;
      failure.value = "";
    } catch (e) {
      failure.value = errorText(e, tongue.value);
    }
  }
  const spot = () => `${card()}|${artifact()}`;
  watch(spot, load);
  watch(queue, keep, { deep: true });
  onMounted(load);
  onMounted(() => watch(() => `${spot()}|${active()}`, () => { void read(); }, { immediate: true }));
  return { lines, failure, queue, enqueue, amend, discard, send, sending: sending.busy, sendFailure: sending.failure };
}
