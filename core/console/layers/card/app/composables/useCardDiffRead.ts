// The one key (`card-diff-<n>`, `-<artifact>` on a pull request chosen) for the two regions that draw it (ADR 0104 D3): one request answers both. Read when it is shown and never on a timer: a diff asks `git`, which fetches the clone first when a minute went by, so the server waits for it a moment only, on the page
// its tab opens (`?vue=`), and the browser reads it elsewhere.
// A card that touches no code (`codes`, said by the brick) has no diff: `git` is not asked.
// The read says what the card was when it was made (`at`), which is how a region knows the card moved since: it reads under `card-<n>`, the key the page reads, so it costs no request more.
import type { CardDiff } from "../utils/cards";

export const cardDiffKey = (card: string, pull = 0) => `card-diff-${card}${pull > 0 ? `-${pull}` : ""}`;

export function useCardDiffRead(card: () => string, pull: () => number = () => 0) {
  const api = useCardsApi();
  const { data: detail, ready, refresh: reread } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card], fresh: true });
  /** What the card is now, as far as the Diff is concerned: a run that ended, a cost that came in, a journal that grew move it; a validation of a walkthrough's step (a line `walk`) does not, it changes nothing of the branch. */
  const moved = computed(() => (detail.value ? JSON.stringify([detail.value.activity.word, detail.value.activity.active, detail.value.activity.cost_usd, detail.value.journal.filter((l) => l.kind !== "walk").length]) : ""));
  const codeless = computed(() => detail.value?.codes === false);
  const drawn = useRoute().query.vue === CARD_DIFF_TAB;
  const { data, error, status, refresh } = useRead(() => cardDiffKey(card(), pull()), async () => {
    await ready;
    const at = moved.value, diff = codeless.value ? null : await soon(api.diff(card(), pull()));
    return diff === undefined ? undefined : { diff, at };
  }, { server: drawn });
  const diff = computed<CardDiff | null>(() => data.value?.diff ?? null);
  const stale = computed(() => !!data.value?.at && !!moved.value && data.value.at !== moved.value);
  // Where the server read nothing it draws « not read »; the browser starts the read before it hydrates the tab, so `pending` must not be shown until it has mounted, or it hydrates onto « Reading the diff… » (#1251).
  const mounted = ref(false);
  onMounted(() => { mounted.value = true; });
  return { diff, error, busy: computed(() => mounted.value && status.value === "pending"), refresh, reread, detail, codeless, moved, stale };
}
