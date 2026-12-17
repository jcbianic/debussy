// What a card changed, read under one key (`card-diff-<n>`, `-<artifact>` on a pull request chosen: card 319), for the two regions that draw it (ADR 0104 D3): the Diff tab and its line in the frieze. Whoever asks for the
// key gets the same data, so one request answers both; it is read in the browser only (a diff asks `git`) and never on a timer. The read says what the card was when it was
// made (`at`, the card's own read: its word, whether it runs, its cost, its journal), which is how a region knows the card moved since: it reads under `card-<n>`, the
// key the page reads, so it costs no request more.
import type { CardDiff } from "../utils/cards";

/** The key a card's diff is read under: `card-diff-<n>`, `-<artifact>` on a pull request chosen. Whoever reads the same diff names it so. */
export const cardDiffKey = (card: string, pull = 0) => `card-diff-${card}${pull > 0 ? `-${pull}` : ""}`;

export function useCardDiffRead(card: () => string, pull: () => number = () => 0) {
  const api = useCardsApi();
  const { data: detail, ready, refresh: reread } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card] });
  /** What the card is now, as far as the Diff is concerned: a run that ended, a cost that came in, a journal that grew move it (a validation of a walkthrough's step, a line `walk`, does not: it changes nothing of the branch). Empty until the card is read. */
  const moved = computed(() => (detail.value ? JSON.stringify([detail.value.activity.word, detail.value.activity.active, detail.value.activity.cost_usd, detail.value.journal.filter((l) => l.kind !== "walk").length]) : ""));
  const { data, error, status, refresh } = useRead(() => cardDiffKey(card(), pull()), async () => { await ready; const at = moved.value; return { diff: await api.diff(card(), pull()), at }; }, { server: false });
  const diff = computed<CardDiff | null>(() => data.value?.diff ?? null);
  /** The card moved since the diff was read: both are known, and they differ. */
  const stale = computed(() => !!data.value?.at && !!moved.value && data.value.at !== moved.value);
  // The server never reads (`server: false`) and draws « not read »; the browser starts the read before it hydrates the tab, so `pending` must not be shown
  // until it has mounted, or it hydrates onto « Reading the diff… » (#1251).
  const mounted = ref(false);
  onMounted(() => { mounted.value = true; });
  return { diff, error, busy: computed(() => mounted.value && status.value === "pending"), refresh, reread, detail, moved, stale };
}
