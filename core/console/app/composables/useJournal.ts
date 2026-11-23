// A journal read at a scope (`card:12`, `board:debussy`, `*`, ADR 0070): the page the gateway gives first (the last day that has lines),
// older ones on demand (`before` the oldest place held, 500 lines at most each, no cap on all of them), and, to stay fresh, only what is
// newer (`after` the newest place held). A card's page asks for the newer lines when the card's journal grew (`changed`); a board's page
// and the instance's ask on every tick of the polling (`poll`). A change of scope, of state, of the kinds kept (`kinds`: none, all of them) or of whose lines starts again from the first
// page. Beside the lines it holds the scope's digest (`digest`: the glance and the waits, T3b), whatever the state and whose lines: read at
// the start, and again only when a page of newer lines brought places. `goTo(day)` brings a UTC day into the lines (its page, and the days
// between it and what is held) and scrolls to it; `rhythmOpen` is false on a narrow screen. `shown` says when it is drawn (a fold opened, a tab
// chosen): until then it reads nothing, its digest neither, and polls nothing; a board's journal is up to 500 lines a day, dear to draw. It reads through the shell's gateway, as `useMentions` does, and calls no brick's composable.
import type { JournalDigest, JournalPage, JournalScope, JournalWho } from "~/utils/journal";

export function useJournal(scope: () => JournalScope, o: { state?: () => string | undefined; kinds?: () => readonly string[] | undefined; changed?: () => unknown; poll?: boolean; shown?: () => boolean } = {}) {
  const tongue = useTongue();
  const gateway = useGateway();   // with the Director's session (ADR 0027)
  const who = ref<JournalWho>("all");
  const state = () => o.state?.() ?? "";
  const kinds = () => o.kinds?.() ?? [];
  const shown = () => o.shown?.() ?? true;
  // Hidden, a key of its own that reads nothing: once shown, the key moves and the first page is read.
  const key = () => (shown() ? `journal-${scope()}-${state()}-${kinds().join(",")}-${who.value}` : `journal-${scope()}-hidden`);
  const read = usePolledRead<JournalPage | null>(
    key,
    () => (shown() ? gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, {}, state(), kinds()) }) : Promise.resolve(null)),
    { when: () => false },   // the first page is not read again: what is newer comes by `after`
  );
  // The glance reads the scope alone: no state, no person; what is newer than it asks for it again (`refreshNewer`).
  const digestRead = usePolledRead<JournalDigest | null>(
    () => (shown() ? `journal-digest-${scope()}` : `journal-digest-${scope()}-hidden`),
    () => (shown() ? gateway<JournalDigest>("/api/journal/digest", { query: { scope: scope() } }) : Promise.resolve(null)),
    { when: () => false },
  );
  const rhythmOpen = ref(true);
  onMounted(() => { if (window.matchMedia?.("(max-width: 639px)").matches) rhythmOpen.value = false; });
  const olders = ref<JournalPage[]>([]);   // the pages asked for after the first, oldest last
  const newers = ref<JournalPage[]>([]);   // what came since, oldest first
  const olderMore = ref<boolean | null>(null);   // whether older lines remain, once an older page said it; before, the first page's say
  const asking = ref(false);
  const failed = ref("");
  watch(key, () => { olders.value = []; newers.value = []; olderMore.value = null; failed.value = ""; });

  const lines = computed(() => journalMerge([...olders.value, ...(read.data.value ? [read.data.value] : []), ...newers.value]));
  const more = computed(() => olderMore.value ?? read.data.value?.more ?? false);
  const failure = computed(() => failed.value || (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const busy = computed(() => asking.value);

  /** Runs `ask` for the journal as it is now, and keeps its answer unless the scope, the state or whose lines changed meanwhile. */
  async function whileHere<T>(ask: () => Promise<T>, keep: (page: T) => void) {
    const at = key();
    try {
      const page = await ask();
      if (key() === at) keep(page);
    } catch (e) {
      if (key() === at) failed.value = errorText(e, tongue.value);
    }
  }

  /** One more page of older lines: before the oldest place held. */
  async function older() {
    const oldest = lines.value[0]?.id;
    if (!oldest || asking.value) return;
    asking.value = true;
    try {
      await whileHere(
        () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, { before: oldest }, state(), kinds()) }),
        (page) => { olders.value = [...olders.value, page]; olderMore.value = page.more; failed.value = ""; },
      );
    } finally { asking.value = false; }
  }

  /** A UTC day brought into the lines, then shown: read by `day` when no line of it is held, with the lines between it and the first held
   *  (asked `after` it, until a place already held), so that no day is missing between them. */
  async function goTo(day: string) {
    if (!lines.value.some((l) => l.at.startsWith(day)) && !asking.value) {
      asking.value = true;
      try {
        const held = new Set(lines.value.map((l) => l.id));
        await whileHere(async () => {
          const ask = (cursor: { day?: string; after?: number }) => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, cursor, state(), kinds()) });
          const first = await ask({ day });
          const got = [first];
          for (let last = first; last.lines.length && !last.lines.some((l) => held.has(l.id)) && (last === first || last.more);) {
            last = await ask({ after: Math.max(...last.lines.map((l) => l.id)) });
            got.push(last);
          }
          return got;
        }, (pages) => { olders.value = [...olders.value, ...pages]; olderMore.value = true; failed.value = ""; });
      } finally { asking.value = false; }
    }
    await nextTick();
    if (typeof document !== "undefined") document.querySelector(`[data-test=journal-day][data-day="${day}"]`)?.scrollIntoView?.({ block: "start" });
  }

  let refreshing = false;
  /** What is newer than the newest place held, asked again while a page says more remains; with no line held, the first page again. */
  async function refreshNewer() {
    if (refreshing || !shown()) return;   // hidden, nothing is asked: once shown, its key reads the first page
    refreshing = true;
    let grew = false;
    try {
      for (let more = true; more;) {
        const newest = lines.value.at(-1)?.id;
        if (!newest) {
          if (isNotFound(read.error.value)) return;   // a scope the gateway says is not there is not asked for again (usePolledRead's rule)
          await read.refresh();
          if (read.data.value?.lines.length) await digestRead.refresh();
          return;
        }
        more = false;
        await whileHere(
          () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, { after: newest }, state(), kinds()) }),
          (page) => { if (page.lines.length) { newers.value = [...newers.value, page]; grew = true; } more = page.more && page.lines.length > 0; },
        );
      }
    } finally { refreshing = false; }
    if (grew) await digestRead.refresh();   // a place that is new may change the glance: only then
  }

  if (o.poll) usePolling(refreshNewer, { key });
  if (o.changed) watch(o.changed, () => { void refreshNewer(); });

  return { ready: read.ready.then(() => digestRead.ready), who, lines, more, busy, failure, older, digest: computed(() => digestRead.data.value ?? undefined), goTo, rhythmOpen };
}
