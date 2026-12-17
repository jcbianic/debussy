// A card's feedback buffer: everything the Director comments on its artifacts (a line of a file, a capture, a box of a dag) waits here until one send
// puts it all in one batch (`POST /cards/{id}/comments`, all or none, the handler told once). It is kept in `sessionStorage` per card, and shared by every
// mount on the same card (the card's tab and an artifact's page), so that going between them loses nothing; the files of an item are not kept (a browser
// keeps none): their names are, to say they were lost. An item marked pruned or gone stays in the buffer and is left out of the send.
import { cardFeedbackAdded, cardFeedbackComment, cardFeedbackGroups, cardFeedbackNumbers, cardFeedbackRead, cardFeedbackReading, cardFeedbackStore, cardFeedbackTo, type CardFeedbackItem, type CardReview, type CardSteps } from "../utils/cardFeedback";
import { cardKept } from "../utils/cardDrafts";
import type { Tongue } from "../../../../app/utils/format";
import type { CardComment, CardDetail } from "../utils/cards";

/** The cards whose review is going out: a second send of the same card (another button of the page) waits for nothing, it does not start. */
const going = new Set<string>();
const shared = new Map<string, { items: Ref<CardFeedbackItem[]>; focus: Ref<number | null>; target: Ref<{ index: number } | null>; strike: Ref<(() => void) | null>; steps: Ref<CardSteps | null>; users: number; read: boolean }>();

const stored = (card: string): CardFeedbackItem[] => {
  try { return cardFeedbackRead(globalThis.sessionStorage?.getItem(cardFeedbackStore(card)) ?? null); } catch { return []; }
};
const keep = (card: string, items: CardFeedbackItem[]) => {
  try {
    if (items.length) globalThis.sessionStorage?.setItem(cardFeedbackStore(card), cardKept(items));
    else globalThis.sessionStorage?.removeItem(cardFeedbackStore(card));
  } catch { /* a browser that keeps nothing: the buffer lives as long as the page */ }
};
/** What goes to the gateway: the comment alone, without where it was made nor what it quotes; its words are `cardFeedbackComment`'s (a strike says « Supprimer “…” »). */
const toComment = (item: CardFeedbackItem, tongue: Tongue): CardComment => (({ artifact, mark, line, end_line, box, zone, frame, files }) => ({ artifact, ...cardFeedbackComment(item, tongue), ...(mark !== undefined ? { mark } : {}), ...(line !== undefined ? { line } : {}), ...(end_line !== undefined && end_line > (line ?? 0) ? { end_line } : {}), ...(box !== undefined ? { box } : {}), ...(zone ? { zone } : {}), ...(frame ? { frame } : {}), ...(files?.length ? { files } : {}) }))(item);

/** `card` is the card's identifier. The composable reads the card itself, under the key the page reads (`card-<n>`: same data, same timer, not a request more,
 *  as useCardContract does) for the groups that say what an item is on and the handler it is sent to; sent, the card is read again. */
export function useCardFeedback(card: () => string) {
  const api = useCardsApi();
  const tongue = useTongue();
  const read = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  const detail = () => read.data.value as CardDetail | null | undefined;
  const refresh = () => read.refresh();
  const sending = useAct();
  const acquire = (c: string) => {
    const found = shared.get(c) ?? { items: ref<CardFeedbackItem[]>([]), focus: ref<number | null>(null), target: ref<{ index: number } | null>(null), strike: ref<(() => void) | null>(null), steps: ref<CardSteps | null>(null), users: 0, read: false };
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
  // The browser's storage is read once mounted, never in the setup: the server draws an empty buffer, and so must the first render of the client (hydration).
  const load = () => { if (!buffer.value.read) { buffer.value.read = true; buffer.value.items.value = stored(at); } };
  onMounted(load);
  watch(card, (c) => { release(at); at = c; buffer.value = acquire(c); load(); });
  onBeforeUnmount(() => release(at));
  const items = computed(() => buffer.value.items.value);
  /** The item the rail and the text have lit up, by its place in the buffer: shared by every mount of the card, and put out whenever the buffer changes (the places move when an item goes). */
  const focus = computed({ get: () => buffer.value.focus.value, set: (i: number | null) => { buffer.value.focus.value = i; } });
  const numbers = computed(() => cardFeedbackNumbers(items.value));
  /** The rail asks the text to go to an item (a new object each time, so that the same one twice is heard twice); a click on a number in the text lights its card at the rail and brings it into view. */
  const target = computed(() => buffer.value.target.value);
  const go = (index: number) => { buffer.value.target.value = { index }; };
  const hover = (index: number | null) => { buffer.value.focus.value = index; };
  const reveal = (index: number) => { buffer.value.focus.value = index; globalThis.document?.getElementById(`note-${index}`)?.scrollIntoView?.({ block: "nearest" }); };
  /** The act of striking the text's selection (⌫), given by the text while it holds one (`review.pick`), shared by the mounts of the card; none otherwise, so that ⌫ is the browser's. */
  const strike = computed(() => buffer.value.strike.value ?? undefined);
  const pick = (act: (() => void) | null) => { buffer.value.strike.value = act; };
  /** The act of stepping through the margin's threads (j / k), given by the text while it has some (`review.steps`), shared by the mounts of the card; only the mount that gave it takes it back. */
  const steps = computed(() => buffer.value.steps.value ?? undefined);
  const give = (act: CardSteps | null, own?: CardSteps) => { const b = buffer.value.steps; if (act) b.value = act; else if (!own || b.value === own) b.value = null; };
  const commit = (next: CardFeedbackItem[]) => {
    buffer.value.focus.value = null;
    buffer.value.items.value = next.map((i) => (i.files?.length ? { ...i, attached: i.files.map((f) => f.name) } : i));
    keep(at, buffer.value.items.value);
  };
  const add = (item: CardFeedbackItem) => commit(cardFeedbackAdded(items.value, item));
  const amend = (i: number, text: string, files?: File[]) => commit(items.value.map((c, j) => (j === i ? { ...c, text, ...(files ? { files, attached: files.map((f) => f.name) } : {}) } : c)));
  const discard = (i: number) => commit(items.value.filter((_, j) => j !== i));
  const rows = computed(() => cardFeedbackGroups(items.value, detail()?.groups ?? []));
  const sendable = computed(() => rows.value.flatMap((g) => g.rows).filter((r) => r.sendable).sort((a, b) => a.index - b.index));
  /** What goes out with a verdict or alone: the sendable items, taken once, and the lock of the card (a second send of the same card, from another button of the page, does not start). `act` receives the comments as the gateway takes
   *  them and says whether it went through; if so, those that went leave the buffer, else the whole buffer is kept. The card's own read after the act is the act's (a verdict reads it again). */
  const carry = async (act: (comments: CardComment[]) => Promise<boolean>) => {
    const key = at;   // `at` follows the page to another card: the lock is released on the card it was taken on
    if (going.has(key)) return false;
    going.add(key);
    try {
      const sent = new Set(sendable.value.map((r) => r.index));
      const done = await act(sendable.value.map((r) => toComment(r.item, tongue.value)));
      if (done) commit(items.value.filter((_, j) => !sent.has(j)));
      return done;
    } finally { going.delete(key); }
  };
  /** The sendable items in one request (`POST /comments`, all or none), the review's summary first if one is written (a comment on the first item's artifact as a whole); sent,
   *  they leave the buffer and the card is read again, else the whole buffer is kept and `sendFailure` says why. */
  const send = (summary = "") => !sendable.value.length ? Promise.resolve(false) : carry(async (comments) => {
    const first = sendable.value[0]!.item.artifact;
    const done = await sending.run(() => api.comment(at, [...(summary.trim() ? [{ artifact: first, text: summary.trim() }] : []), ...comments]));
    if (done) await refresh();
    return done;
  });
  /** Whom the send names: the card's handler, else the session that made the artifact of the first item sent. */
  const to = computed(() => {
    const first = sendable.value[0]?.item.artifact;
    const deposit = detail()?.groups.flatMap((g) => g.types).flatMap((s) => s.versions).flatMap((v) => v.deposits).find((d) => d.id === first);
    return cardFeedbackTo(detail()?.handler, deposit?.actor_kind === "session" ? deposit.actor_name : "");
  });
  /** What the handler will read: each item that goes, its place and its words (`cardFeedbackReading`), the same rule as the send's. */
  const reading = computed(() => cardFeedbackReading(sendable.value.map((r) => r.item), tongue.value));
  /** The buffer as a text takes it (`CardReview`). */
  const review = computed<CardReview>(() => ({ items: items.value, numbers: numbers.value, focus: focus.value, target: target.value, hover, reveal, pick, steps: give }));
  return { items, numbers, reading, strike, steps, focus, target, go, hover, reveal, review, rows, to, count: computed(() => items.value.length), sendable: computed(() => sendable.value.length), add, amend, discard, send, carry, sending: sending.busy, sendFailure: sending.failure };
}
