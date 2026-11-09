// A journal read at a scope (a card, a board, one of its states, every card): its last lines, everyone's or the Director's alone, older ones on
// demand. A card's page reads it again when the card's journal grew (`changed`); a board's page and the instance's poll it (`poll`),
// a read of the ledger. Pages call it, for a card's journal and for the lines of the cards of a board or of the instance.
import type { CardJournalScope, CardJournalWho } from "../utils/cards";

export function useCardJournal(scope: () => CardJournalScope, o: { changed?: () => unknown; poll?: boolean } = {}) {
  const api = useCardsApi();
  const who = ref<CardJournalWho>("all");
  const limit = ref(CARD_JOURNAL_PAGE);
  const read = useAsyncData(
    () => `card-journal-${JSON.stringify(scope())}-${who.value}`,
    () => api.journal(cardJournalQuery(scope(), who.value, limit.value)),
    { watch: [limit] },
  );
  watch(() => [JSON.stringify(scope()), who.value], () => { limit.value = CARD_JOURNAL_PAGE; });
  if (o.changed) watch(o.changed, () => { void read.refresh(); });
  if (o.poll) usePolling(read.refresh);

  const lines = computed(() => read.data.value?.lines ?? []);
  const more = computed(() => (read.data.value?.more ?? false) && limit.value < CARD_JOURNAL_MAX);
  const busy = computed(() => read.status.value === "pending");
  const failure = computed(() => (read.error.value ? errorText(read.error.value) : ""));
  /** One more page of older lines. */
  const older = () => { limit.value = Math.min(limit.value + CARD_JOURNAL_PAGE, CARD_JOURNAL_MAX); };

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = read.then(() => undefined);
  return { ready, who, lines, more, busy, failure, older };
}
