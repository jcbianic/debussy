// One send puts everything in one batch (`POST /cards/{id}/comments`, all or none, the handler told once). Stored in `sessionStorage` per card and shared by every mount on the same card, so that going between the card's tab and an artifact's page loses nothing; the files of an item are not kept (a browser keeps none), their names are, to say they were lost. An item marked pruned or gone stays in the buffer and is left out of the send.
import { cardFeedbackAdded, cardFeedbackComment, cardFeedbackGroups, cardFeedbackNumbers, cardFeedbackRead, cardFeedbackReading, cardFeedbackStore, cardFeedbackTo, type CardFeedbackItem, type CardReview, type CardSteps } from "../utils/cardFeedback";
import { cardKept } from "../utils/cardDrafts";
import { cardShared } from "./useCardShared";
import type { Tongue } from "../../../../app/utils/format";
import type { CardComment, CardDetail } from "../utils/cards";

type Buffer = { items: Ref<CardFeedbackItem[]>; focus: Ref<number | null>; target: Ref<{ index: number } | null>; strike: Ref<(() => void) | null>; steps: Ref<CardSteps | null> };
// The browser's storage is read once mounted (`cardShared`): the server draws an empty buffer, and so must the first render of the client (hydration).
const shared = cardShared<Buffer>(
  () => ({ items: ref<CardFeedbackItem[]>([]), focus: ref<number | null>(null), target: ref<{ index: number } | null>(null), strike: ref<(() => void) | null>(null), steps: ref<CardSteps | null>(null) }),
  (buffer, card) => { buffer.items.value = stored(card); },
);

const stored = (card: string): CardFeedbackItem[] => {
  try { return cardFeedbackRead(globalThis.sessionStorage?.getItem(cardFeedbackStore(card)) ?? null); } catch { return []; }
};
const keep = (card: string, items: CardFeedbackItem[]) => {
  try {
    if (items.length) globalThis.sessionStorage?.setItem(cardFeedbackStore(card), cardKept(items));
    else globalThis.sessionStorage?.removeItem(cardFeedbackStore(card));
  } catch { /* a browser that keeps nothing: the buffer lives as long as the page */ }
};
/** What goes to the gateway: the comment alone, without where it was made nor what it quotes. */
const toComment = (item: CardFeedbackItem, tongue: Tongue): CardComment => (({ artifact, mark, line, end_line, box, zone, frame, files }) => ({ artifact, ...cardFeedbackComment(item, tongue), ...(mark !== undefined ? { mark } : {}), ...(line !== undefined ? { line } : {}), ...(end_line !== undefined && end_line > (line ?? 0) ? { end_line } : {}), ...(box !== undefined ? { box } : {}), ...(zone ? { zone } : {}), ...(frame ? { frame } : {}), ...(files?.length ? { files } : {}) }))(item);

/** Reads the card itself, under the key the page reads (`card-<n>`: same data, same timer, not a request more) for the groups that say what an item is on and the handler it is sent to; sent, the card is read again. */
export function useCardFeedback(card: () => string) {
  const api = useCardsApi();
  const tongue = useTongue();
  const read = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card], fresh: true });
  const detail = () => read.data.value as CardDetail | null | undefined;
  const refresh = () => read.refresh();
  const sending = useAct();
  const { state: buffer, at: where } = shared.use(card);
  const items = computed(() => buffer.value.items.value);
  const focus = computed({ get: () => buffer.value.focus.value, set: (i: number | null) => { buffer.value.focus.value = i; } });
  const numbers = computed(() => cardFeedbackNumbers(items.value));
  /** A new object each time, so that the same item asked twice is heard twice. */
  const target = computed(() => buffer.value.target.value);
  const go = (index: number) => { buffer.value.target.value = { index }; };
  const hover = (index: number | null) => { buffer.value.focus.value = index; };
  const reveal = (index: number) => { buffer.value.focus.value = index; globalThis.document?.getElementById(`note-${index}`)?.scrollIntoView?.({ block: "nearest" }); };
  /** Given by the text while it holds a selection, shared by the mounts of the card; none otherwise, so that ⌫ is the browser's. */
  const strike = computed(() => buffer.value.strike.value ?? undefined);
  const pick = (act: (() => void) | null) => { buffer.value.strike.value = act; };
  /** Given by the text while it has threads, shared by the mounts of the card; only the mount that gave it takes it back. */
  const steps = computed(() => buffer.value.steps.value ?? undefined);
  const give = (act: CardSteps | null, own?: CardSteps) => { const b = buffer.value.steps; if (act) b.value = act; else if (!own || b.value === own) b.value = null; };
  const commit = (next: CardFeedbackItem[]) => {
    buffer.value.focus.value = null;
    buffer.value.items.value = next.map((i) => (i.files?.length ? { ...i, attached: i.files.map((f) => f.name) } : i));
    keep(where(), buffer.value.items.value);
  };
  const add = (item: CardFeedbackItem) => commit(cardFeedbackAdded(items.value, item));
  const amend = (i: number, text: string, files?: File[]) => commit(items.value.map((c, j) => (j === i ? { ...c, text, ...(files ? { files, attached: files.map((f) => f.name) } : {}) } : c)));
  const discard = (i: number) => commit(items.value.filter((_, j) => j !== i));
  const rows = computed(() => cardFeedbackGroups(items.value, detail()?.groups ?? []));
  const sendable = computed(() => rows.value.flatMap((g) => g.rows).filter((r) => r.sendable).sort((a, b) => a.index - b.index));
  /** The sendable items are taken once and the card is locked (a second send of the same card, from another button of the page, does not start). If `act` goes through, those that went leave the buffer, else the whole buffer is kept. */
  const carry = (act: (comments: CardComment[]) => Promise<boolean>) => shared.alone(where(), async () => {
    const sent = new Set(sendable.value.map((r) => r.index));
    const done = await act(sendable.value.map((r) => toComment(r.item, tongue.value)));
    if (done) commit(items.value.filter((_, j) => !sent.has(j)));
    return done;
  });
  /** Sent, the items leave the buffer and the card is read again, else the whole buffer is kept and `sendFailure` says why. */
  const send = (summary = "") => !sendable.value.length ? Promise.resolve(false) : carry(async (comments) => {
    const first = sendable.value[0]!.item.artifact;
    const done = await sending.run(() => api.comment(where(), [...(summary.trim() ? [{ artifact: first, text: summary.trim() }] : []), ...comments]));
    if (done) await refresh();
    return done;
  });
  const to = computed(() => {
    const first = sendable.value[0]?.item.artifact;
    const deposit = detail()?.groups.flatMap((g) => g.types).flatMap((s) => s.versions).flatMap((v) => v.deposits).find((d) => d.id === first);
    return cardFeedbackTo(detail()?.handler, deposit?.actor_kind === "session" ? deposit.actor_name : "");
  });
  const reading = computed(() => cardFeedbackReading(sendable.value.map((r) => r.item), tongue.value));
  const review = computed<CardReview>(() => ({ items: items.value, numbers: numbers.value, focus: focus.value, target: target.value, hover, reveal, pick, steps: give }));
  return { detail: computed(detail), items, numbers, reading, strike, steps, focus, target, go, hover, reveal, review, rows, to, count: computed(() => items.value.length), sendable: computed(() => sendable.value.length), add, amend, discard, send, carry, sending: sending.busy, sendFailure: sending.failure };
}
