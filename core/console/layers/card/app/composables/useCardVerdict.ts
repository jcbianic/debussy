// The verdict band at a card's foot, in two faces (card 560, ADR 0104 D3).
// `useCardVerdictBand(card)` is the light one, read by the page and by what leads to the band: whether it waits (`cardVerdictWaits`), whether it is `shown` (it waits, or a refusal STALE is still to be read),
// and its fold, which is kept by card (`open`: the page's commands `d` and « Décider » act on it, another card opens it again).
// `useCardVerdict(card)` is the region's: it reads the card under the page's own key (`card-<n>`), decides (useCardDecide), keeps its consequences open or not (a session cookie, which the server rendering reads, so nothing jumps
// at hydration), and, once a decision is taken, leads to the first card that waits in the column the card was decided in (card 497).
import { cardVerdictWaits } from "../utils/cardVerdict";
import { cardLandings, cardOpensStages, type CardChoice } from "../utils/cards";

/** The fold of the band, by card number: absent, it is unfolded. Filled in the browser. */
const useFolds = () => useState<Record<string, boolean>>("card-verdict-open", () => ({}));

export function useCardVerdictBand(card: () => string) {
  const api = useCardsApi();
  const { data } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  const folds = useFolds();
  const read = useCardRead();
  const open = computed({ get: () => folds.value[card()] ?? true, set: (o) => { folds.value = { ...folds.value, [card()]: o }; } });
  watch(card, () => { open.value = true; });
  const waits = computed(() => !!data.value && cardVerdictWaits(data.value));
  const shown = computed(() => waits.value || !!read.value[card()]?.stale);
  return { open, waits, shown, unfold: () => { open.value = true; }, toggle: () => { open.value = !open.value; } };
}

export function useCardVerdict(card: () => string) {
  const api = useCardsApi();
  const { data, ready: read, refresh } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  const band = useCardVerdictBand(card);
  const decider = useCardDecide(card, () => data.value, refresh);
  const consequences = useCookie<boolean>("card-consequences", { default: () => false, path: "/", sameSite: "lax" });
  const id = computed(() => card());
  const column = useCardColumn(id);
  const waiting = useCardAwaiting(id, () => data.value?.card.board);
  watch(band.open, (o) => { if (o) decider.catchUp(); });
  /** Decided, the Director is led to the first card that waits in the column the card was decided in (the brick's order), else to the first of the board; if none waits the card stays (card 497). */
  const decide = async (choice: CardChoice) => {
    const from = column.rows();   // before the verdict: the card decided leaves its column
    const done = await decider.decide(choice);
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
  return { detail: data, open: band.open, waits: band.waits, consequences, deciding: decider.deciding, stale: decider.stale, decide, dismiss: decider.dismiss, opens, lands, ready };
}
