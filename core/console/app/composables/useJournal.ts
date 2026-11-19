// A journal read at a scope (a card, a board, one of its states, every card): its last lines, everyone's or the Director's alone, older
// ones on demand. A card's page reads it again when the card's journal grew (`changed`); a board's page and the instance's poll it
// (`poll`), a read of the ledger. Pages call it, for a card's journal and for the lines of the cards of a board or of the instance.
// It reads through the shell's gateway, as `useMentions` does, and calls no brick's composable.
import type { JournalPage, JournalScope, JournalWho } from "~/utils/journal";

export function useJournal(scope: () => JournalScope, o: { changed?: () => unknown; poll?: boolean } = {}) {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const who = ref<JournalWho>("all");
  const limit = ref(JOURNAL_PAGE);
  const read = usePolledRead(
    () => `card-journal-${JSON.stringify(scope())}-${who.value}`,
    () => gateway<JournalPage>("/api/cards/journal", { query: journalQuery(scope(), who.value, limit.value) }),
    { when: () => o.poll === true },
  );
  watch(() => [JSON.stringify(scope()), who.value], () => { limit.value = JOURNAL_PAGE; });
  if (o.changed) watch(o.changed, () => { void read.refresh(); });

  const lines = computed(() => read.data.value?.lines ?? []);
  const more = computed(() => (read.data.value?.more ?? false) && limit.value < JOURNAL_MAX);
  const reading = ref(false);
  const busy = computed(() => reading.value);
  const failure = computed(() => (read.error.value ? errorText(read.error.value) : ""));
  /** One more page of older lines. */
  async function older() {
    limit.value = Math.min(limit.value + JOURNAL_PAGE, JOURNAL_MAX);
    reading.value = true;
    try { await read.refresh(); } finally { reading.value = false; }
  }

  return { ready: read.ready, who, lines, more, busy, failure, older };
}
