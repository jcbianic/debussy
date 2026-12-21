// `useCardVerdictBand(card)` is the light one, read by the page and by what leads to the band; `useCardVerdict(card)` is the region's: it decides (useCardDecide) and keeps its consequences open or not in a session cookie, which the server rendering reads, so nothing jumps at hydration (ADR 0104 D3).
// Where the band is drawn `go` unfolds it and brings it into view with the caret in the note; elsewhere it leads to the card's page, where it is open.
import { cardVerdictWaits } from "../utils/cardVerdict";
import { cardLandings, cardOpensStages, type CardChoice } from "../utils/cards";

const useFolds = () => useState<Record<string, boolean>>("card-verdict-open", () => ({}));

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
  const review = useCardReview(card, async () => {});
  const aside = useAside();
  const carried = computed(() => ({ pieces: feedback.sendable.value, diff: review.queue.value.length, going: feedback.sendable.value + review.queue.value.length }));
  const leads = computed(() => waits.value && carried.value.going > 0);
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
  const column = useCardColumn(id);   // read in the browser, and not awaited: it serves only the moment of deciding (card 596)
  const waiting = browserReads(() => useCardAwaiting(id, () => data.value?.card.board));   // what leads on, read in the browser (card 596)
  watch(band.open, (o) => { if (o) decider.catchUp(); });
  const decide = async (choice: CardChoice) => {
    const from = column.rows();   // before the verdict: the card decided leaves its column
    // what waits in the review goes with the verdict, whichever option: all or none, both queues kept whole when it is refused (STALE included)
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
  return { detail: data, open: band.open, waits: band.waits, consequences, carried: band.carried, drawn: band.drawn, deciding: decider.deciding, stale: decider.stale, decide, dismiss: decider.dismiss, opens, lands, ready: read };
}
