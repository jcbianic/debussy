// What a card changed, and the file of it that is open on the right, read once when the card's page opens, whatever the tab (the Diff tab's warning
// is in the course), then read again when the card moved (a run ended, a cost came in, its journal grew) only while the Diff tab is open, and once
// more when it is opened after a move, never on a tick: a diff asks `git`, which the console does not poll. And the Director's review: the comments
// on lines are queued here, kept in `sessionStorage` per card, and nothing is asked of the gateway until `send` puts them all in one batch.
import { cardChangeKey, cardKept, cardReviewQueue, cardReviewStore, type CardChange, type CardDiffSource, type CardReviewComment } from "../utils/cards";

export function useCardDiff(card: () => string, open: () => boolean, moved: () => unknown) {
  const tongue = useTongue();
  const api = useCardsApi();
  const files = ref<CardChange[] | null>(null);   // null: not read yet
  const branch = ref<string | null>(null);   // the branch read, "" when the card has none; null: not read yet
  const sources = ref<CardDiffSource[]>([]);   // what each repository was read on, and what is missing there
  const busy = ref(false);
  const failure = ref("");
  const chosen = ref<string | null>(null);   // the key of the file the Director chose
  /** The open file: the one chosen while it is still there (a new read keeps it), else the first. */
  const selected = computed(() => files.value?.find((c) => cardChangeKey(c) === chosen.value) ?? files.value?.[0] ?? null);
  const select = (key: string) => { chosen.value = key; };
  /** The next file (`by` 1) or the previous one (`by` −1), stopping at the ends. */
  const step = (by: number) => {
    const all = files.value ?? [];
    const i = all.findIndex((c) => c === selected.value);
    const to = all[Math.min(all.length - 1, Math.max(0, i + by))];
    if (to) chosen.value = cardChangeKey(to);
  };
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
  /** The whole queue in one request; sent, it is emptied and the diff read again (the comments come back under their lines), else it is kept and `sending.failure` says why. */
  const send = async () => {
    if (!queue.value.length) return false;
    const done = await sending.run(async () => { await api.review(card(), queue.value); });
    if (done) { queue.value = []; await read(); }
    return done;
  };
  async function read() {
    busy.value = true;
    try {
      const d = await api.diff(card());
      files.value = d.files;
      branch.value = d.branch;
      sources.value = d.sources;
      failure.value = "";
    } catch (e) {
      failure.value = errorText(e, tongue.value);
    } finally {
      busy.value = false;
    }
  }
  watch(card, () => { chosen.value = null; files.value = null; branch.value = null; sources.value = []; load(); void read(); });
  watch(queue, keep, { deep: true });
  onMounted(load);
  onMounted(() => {
    void read();
    let stale = false;   // the card moved while the Diff tab was shut: read again when it opens
    watch(() => JSON.stringify(moved()), () => { if (open()) void read(); else stale = true; });
    watch(open, (now) => { if (now && stale) { stale = false; void read(); } });
  });
  return { files, branch, sources, read, busy, failure, selected, select, step, queue, enqueue, amend, discard, send, sending: sending.busy, sendFailure: sending.failure };
}
