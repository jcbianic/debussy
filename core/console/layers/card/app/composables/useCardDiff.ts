// What a card changed, and the file of it that is open on the right, read once when the card's page opens, whatever the tab (the Diff tab's warning
// is in the course), then read again when the card moved (a run ended, a cost came in, its journal grew) only while the Diff tab is open, and once
// more when it is opened after a move, never on a tick: a diff asks `git`, which the console does not poll. And the Director's review: the comments
// on lines are queued here, kept in `sessionStorage` per card, and nothing is asked of the gateway until `send` puts them all in one batch.
import { cardKept } from "../utils/cardDrafts";
import { cardReviewQueue, cardReviewStore } from "../utils/cardReview";
import { cardDiffWarned, type CardChange, type CardDiffSource, type CardReviewComment } from "../utils/cards.ts";

import { cardDiffSaidText, type CardDiffAct, type CardDiffSaid } from "../utils/cardDiffMove";
import { useCardDiffReading } from "./useCardDiffReading";

export function useCardDiff(card: () => string, open: () => boolean, moved: () => unknown) {
  const tongue = useTongue();
  const route = useRoute();
  const api = useCardsApi();
  const mark = ref<{ count: number; warn: number } | null>(null);   // what the Diff tab says (its count, its warnings): kept from the last default read
  const queue = ref<CardReviewComment[]>([]);   // the comments to send, in the order they were made
  const files = ref<CardChange[] | null>(null);   // null: not read yet
  const branch = ref<string | null>(null);   // the branch read, "" when the card has none; null: not read yet
  const sources = ref<CardDiffSource[]>([]);   // what each repository was read on, and what is missing there
  const busy = ref(false);
  const failure = ref("");
  const sending = useAct();
  const toast = useToast();
  const reader = useCardDiffReading(card, files, sources, queue);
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
    if (done) { queue.value = []; await read(); }
    return done;
  };
  /** The pull request chosen, in the address (`?pull=<artifact>`): an integer above 0, else 0, the default read. */
  const pull = () => { const n = Number(route.query.pull); return Number.isInteger(n) && n > 0 ? n : 0; };
  let reads = 0;   // a read that comes back after a later one was asked is dropped
  /** The tab's mark when the page opened on a chosen pull request: the default read, asked for the mark alone. */
  async function markDefault() {
    const id = card();
    try {
      const d = await api.diff(id, 0);
      if (id === card() && !mark.value) mark.value = { count: d.files.length, warn: cardDiffWarned(d.sources) };
    } catch { /* the mark stays as it was: the chosen read tells its own failure */ }
  }
  async function read() {
    const mine = ++reads;
    if (pull() && !mark.value) void markDefault();
    busy.value = true;
    try {
      const d = await api.diff(card(), pull());
      if (mine !== reads) return;
      files.value = d.files;
      branch.value = d.branch;
      sources.value = d.sources;
      if (!pull()) mark.value = { count: d.files.length, warn: cardDiffWarned(d.sources) };   // the tab's mark is the default read's, whatever pull request is chosen
      failure.value = "";
    } catch (e) {
      if (mine === reads) failure.value = errorText(e, tongue.value);
    } finally {
      if (mine === reads) busy.value = false;
    }
  }
  watch(card, () => { mark.value = null; files.value = null; branch.value = null; sources.value = []; load(); void read(); });
  watch(() => route.query.pull, () => { void read(); });
  watch(queue, keep, { deep: true });
  onMounted(load);
  onMounted(() => {
    void read();
    let stale = false;   // the card moved while the Diff tab was shut: read again when it opens
    watch(() => JSON.stringify(moved()), () => { if (open()) void read(); else stale = true; });
    watch(open, (now) => { if (now && stale) { stale = false; void read(); } });
  });
  return { files, branch, sources, mark, read, busy, failure, selected, select, step, seenNext, hunk, note, reading, act, queue, enqueue, amend, discard, send, sending: sending.busy, sendFailure: sending.failure };
}
