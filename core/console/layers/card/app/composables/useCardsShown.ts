import { CARDS_SHOWN_PAGE, type CardsShown } from "../utils/cardLists";

const MOST = 200;   // what the gateway gives of a listing

/** The cards of the page « Cartes », every board: those of the filter its address says, `data.shown` being the one they answer. « À vous » is the brick's list of what
 *  awaits the Director, whole; the others are listings, whose latest fifty are read, then fifty more each time `further` is asked, by one read that grows: read apart, two
 *  pages would show a card twice when one is born meanwhile. The history's entry holds how many were read: a page returned to is as long as it was left. */
export function useCardsShown() {
  const api = useCardsApi();
  const app = useNuxtApp();
  const route = useRoute();
  const router = useRouter();
  const shown = computed(() => cardsShown(route.query));
  const show = (s: CardsShown) => router.replace({ query: cardsShownQuery(s), state: { rows: undefined } });
  const left = () => (import.meta.server || app.isHydrating ? CARDS_SHOWN_PAGE : Number((history.state as { rows?: number } | null)?.rows) || CARDS_SHOWN_PAGE);
  const grown = ref<{ shown: CardsShown; rows: number }>();
  const rows = computed(() => (grown.value?.shown === shown.value ? grown.value.rows : left()));
  watch(shown, () => { grown.value = undefined; });
  const { ready, data, error } = usePolledRead(...readOf(() => cardReads(api).shown(shown.value, rows.value)));
  const more = computed(() => !!data.value && data.value.cards.length < Math.min(data.value.total, MOST));
  function further() {
    if (!more.value || data.value!.cards.length < rows.value) return;   // those asked last are still being read
    grown.value = { shown: shown.value, rows: rows.value + CARDS_SHOWN_PAGE };
    history.replaceState({ ...history.state, rows: rows.value }, "");
  }
  return { shown, show, ready, data, error, more, further };
}
