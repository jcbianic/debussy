// The verdict band at a card's foot, in two faces (card 560, ADR 0104 D3).
// `useCardVerdictBand(card)` is the light one, read by the page and by what leads to the band: whether it waits (`cardVerdictWaits`), whether it is `shown` (it waits, or a refusal STALE is still to be read),
// and its fold, which is kept by card (`open`: the page's commands `d` and « Décider » act on it, another card opens it again).
// It also says what goes with the verdict (`carried`: the comments that wait in the review's buffer, those of the pieces and, with card 560's T2, of the diff) and leads to it (`go`: where the band is drawn, it unfolds and comes into view with
// the caret in the note; elsewhere, on an artifact's page, it leads to the card's page, where it is open).
// `useCardVerdict(card)` is the region's: it reads the card under the page's own key (`card-<n>`), decides (useCardDecide), keeps its consequences open or not (a session cookie, which the server rendering reads, so nothing jumps
// at hydration), and, once a decision is taken, leads to the first card that waits in the column the card was decided in (card 497).
import { cardVerdictWaits } from "../utils/cardVerdict";
import { cardLandings, cardOpensStages, type CardChoice } from "../utils/cards";

/** The fold of the band, by card number: absent, it is unfolded. Filled in the browser. */
const useFolds = () => useState<Record<string, boolean>>("card-verdict-open", () => ({}));

/** Whether the band is drawn in this page, by card number: its region says so when it mounts and when it goes. Filled in the browser. */
const useDrawn = () => useState<Record<string, boolean>>("card-verdict-drawn", () => ({}));

export function useCardVerdictBand(card: () => string) {
  const api = useCardsApi();
  const { data } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  const folds = useFolds();
  const read = useCardRead();
  const open = computed({ get: () => folds.value[card()] ?? true, set: (o) => { folds.value = { ...folds.value, [card()]: o }; } });
  watch(card, () => { open.value = true; });
  const waits = computed(() => !!data.value && cardVerdictWaits(data.value));
  const shown = computed(() => waits.value || !!read.value[card()]?.stale);
  const drawn = useDrawn();
  const feedback = useCardFeedback(card);
  const review = useCardReview(card, async () => {});   // the Diff's read follows the journal, which a verdict moves (`useCardDiffRead.moved`)
  const aside = useAside();
  const carried = computed(() => ({ pieces: feedback.sendable.value, diff: review.queue.value.length, going: feedback.sendable.value + review.queue.value.length }));
  /** Where the review leads to the band instead of sending: a verdict waits and something goes with it, from the pieces or the diff. The one rule of every place that leads there. */
  const leads = computed(() => waits.value && carried.value.going > 0);
  /** The review leads to the band: unfolded and in view, the note ready, or the card's page when this one does not draw it. */
  const go = async () => {
    open.value = true;
    if (!drawn.value[card()]) return void (await navigateTo(cardPath({ id: Number(card()) })));
    aside.open.value = false;   // under 1100 px the rail is a panel: it would hide the band
    await nextTick();
    const band = globalThis.document?.querySelector<HTMLElement>("[data-test=card-decisions]");
    band?.scrollIntoView?.({ block: "end" });
    band?.querySelector<HTMLElement>("textarea")?.focus();
  };
  return { open, waits, shown, carried, leads, go, drawn: { mount: () => { drawn.value = { ...drawn.value, [card()]: true }; }, leave: () => { drawn.value = { ...drawn.value, [card()]: false }; } }, unfold: () => { open.value = true; }, toggle: () => { open.value = !open.value; } };
}

export function useCardVerdict(card: () => string) {
  const api = useCardsApi();
  const { data, ready: read, refresh } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  const band = useCardVerdictBand(card);
  const decider = useCardDecide(card, () => data.value, refresh);
  const feedback = useCardFeedback(card);
  const review = useCardReview(card, async () => {});
  const consequences = useCookie<boolean>("card-consequences", { default: () => false, path: "/", sameSite: "lax" });
  const id = computed(() => card());
  const column = useCardColumn(id);
  const waiting = useCardAwaiting(id, () => data.value?.card.board);
  watch(band.open, (o) => { if (o) decider.catchUp(); });
  /** Decided, the Director is led to the first card that waits in the column the card was decided in (the brick's order), else to the first of the board; if none waits the card stays (card 497). */
  const decide = async (choice: CardChoice) => {
    const from = column.rows();   // before the verdict: the card decided leaves its column
    // what waits in the review goes with the verdict, whichever option, the pieces' comments and the diff's: all or none, both queues kept whole when it is refused (STALE included)
    const done = await feedback.carry((comments) => review.carry((lines) => decider.decide({ ...choice, ...(comments.length ? { comments } : {}), ...(lines.length ? { review: lines } : {}) })));
    if (done) {
      await waiting.refresh();
      const to = waiting.after(from);
      if (to) await navigateTo(cardPath(to.card));
    }
    return done;
  };
  const opens = computed(() => cardOpensStages(data.value?.course ?? []));
  const lands = computed(() => cardLandings(data.value?.course ?? []));
  const ready = Promise.all([read, column.ready]).then(() => undefined);
  return { detail: data, open: band.open, waits: band.waits, consequences, carried: band.carried, drawn: band.drawn, deciding: decider.deciding, stale: decider.stale, decide, dismiss: decider.dismiss, opens, lands, ready };
}
