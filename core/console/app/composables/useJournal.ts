// A journal read at a scope (`card:12`, `board:debussy`, `*`, ADR 0070): the page the gateway gives first (the last day that has lines),
// older ones on demand (`before` the oldest place held, 500 lines at most each, no cap on all of them), and, to stay fresh, only what is
// newer (`after` the newest place held). A card's page asks for the newer lines when the card's journal grew (`changed`); a board's page
// and the instance's ask on every tick of the polling (`poll`). A change of scope, of state or of whose lines starts again from the first
// page. It reads through the shell's gateway, as `useMentions` does, and calls no brick's composable.
import type { JournalPage, JournalScope, JournalWho } from "~/utils/journal";

export function useJournal(scope: () => JournalScope, o: { state?: () => string | undefined; changed?: () => unknown; poll?: boolean } = {}) {
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const who = ref<JournalWho>("all");
  const state = () => o.state?.() ?? "";
  const key = () => `journal-${scope()}-${state()}-${who.value}`;
  const read = usePolledRead(
    key,
    () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, {}, state()) }),
    { when: () => false },   // the first page is not read again: what is newer comes by `after`
  );
  const olders = ref<JournalPage[]>([]);   // the pages asked for after the first, oldest last
  const newers = ref<JournalPage[]>([]);   // what came since, oldest first
  const olderMore = ref<boolean | null>(null);   // whether older lines remain, once an older page said it; before, the first page's say
  const asking = ref(false);
  const failed = ref("");
  watch(key, () => { olders.value = []; newers.value = []; olderMore.value = null; failed.value = ""; });

  const lines = computed(() => journalMerge([...olders.value, ...(read.data.value ? [read.data.value] : []), ...newers.value]));
  const more = computed(() => olderMore.value ?? read.data.value?.more ?? false);
  const failure = computed(() => failed.value || (read.error.value ? errorText(read.error.value) : ""));
  const busy = computed(() => asking.value);

  /** Runs `ask` for the journal as it is now, and keeps its answer unless the scope, the state or whose lines changed meanwhile. */
  async function whileHere<T>(ask: () => Promise<T>, keep: (page: T) => void) {
    const at = key();
    try {
      const page = await ask();
      if (key() === at) keep(page);
    } catch (e) {
      if (key() === at) failed.value = errorText(e);
    }
  }

  /** One more page of older lines: before the oldest place held. */
  async function older() {
    const oldest = lines.value[0]?.id;
    if (!oldest || asking.value) return;
    asking.value = true;
    try {
      await whileHere(
        () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, { before: oldest }, state()) }),
        (page) => { olders.value = [...olders.value, page]; olderMore.value = page.more; failed.value = ""; },
      );
    } finally { asking.value = false; }
  }

  let refreshing = false;
  /** What is newer than the newest place held, asked again while a page says more remains; with no line held, the first page again. */
  async function refreshNewer() {
    if (refreshing) return;
    refreshing = true;
    try {
      for (let more = true; more;) {
        const newest = lines.value.at(-1)?.id;
        if (!newest) { await read.refresh(); return; }
        more = false;
        await whileHere(
          () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, { after: newest }, state()) }),
          (page) => { if (page.lines.length) newers.value = [...newers.value, page]; more = page.more && page.lines.length > 0; },
        );
      }
    } finally { refreshing = false; }
  }

  if (o.poll) usePolling(refreshNewer, { key });
  if (o.changed) watch(o.changed, () => { void refreshNewer(); });

  return { ready: read.ready, who, lines, more, busy, failure, older };
}
