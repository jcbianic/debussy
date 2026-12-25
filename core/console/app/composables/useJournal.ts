import type { JournalDigest, JournalPage, JournalScope, JournalWho } from "~/utils/journal";

const NARROW = 640;

export function useJournal(scope: () => JournalScope, o: { state?: () => string | undefined; kinds?: () => readonly string[] | undefined; changed?: () => unknown; poll?: boolean; shown?: () => boolean } = {}) {
  const tongue = useTongue();
  const gateway = useGateway();
  const who = ref<JournalWho>("all");
  const state = () => o.state?.() ?? "";
  const kinds = () => o.kinds?.() ?? [];
  const shown = () => o.shown?.() ?? true;
  const key = () => (shown() ? `journal-${scope()}-${state()}-${kinds().join(",")}-${who.value}` : `journal-${scope()}-hidden`);
  const read = usePolledRead<JournalPage | null>(
    key,
    () => (shown() ? gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, {}, state(), kinds()) }) : Promise.resolve(null)),
    { when: () => false },   // the first page is not read again: what is newer comes by `after`
  );
  const digestRead = usePolledRead<JournalDigest | null>(
    () => (shown() ? `journal-digest-${scope()}` : `journal-digest-${scope()}-hidden`),
    () => (shown() ? gateway<JournalDigest>("/api/journal/digest", { query: { scope: scope() } }) : Promise.resolve(null)),
    { when: () => false },
  );
  const rhythmOpen = ref((useDrawnWidth().value ?? NARROW) >= NARROW);   // it pushes a phone's lines out of sight
  onMounted(() => { rhythmOpen.value = window.innerWidth >= NARROW; });   // drawn at the width the browser last said, another window's maybe, or at none
  const olders = ref<JournalPage[]>([]);
  const newers = ref<JournalPage[]>([]);
  const olderMore = ref<boolean | null>(null);
  const asking = ref(false);
  const failed = ref("");
  watch(key, () => { olders.value = []; newers.value = []; olderMore.value = null; failed.value = ""; });

  const lines = computed(() => journalMerge([...olders.value, ...(read.data.value ? [read.data.value] : []), ...newers.value]));
  const more = computed(() => olderMore.value ?? read.data.value?.more ?? false);
  const failure = computed(() => failed.value || (read.error.value ? errorText(read.error.value, tongue.value) : ""));
  const busy = computed(() => asking.value || (shown() && !read.data.value && !read.error.value));   // its first page too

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

  async function older() {
    if (asking.value) return;
    asking.value = true;
    try {
      await readAnswered(read.ready);   // the first page its server drew may be read again (`readRedrawn`): what is asked beside it waits for the one that stays
      const oldest = lines.value[0]?.id;
      if (oldest) await whileHere(
        () => gateway<JournalPage>("/api/journal", { query: journalQuery(scope(), who.value, { before: oldest }, state(), kinds()) }),
        (page) => { olders.value = [...olders.value, page]; olderMore.value = page.more; failed.value = ""; },
      );
    } finally { asking.value = false; }
  }

  /** A UTC day brought into the lines, then shown: read by `day` when no line of it is held, with the lines between it and the first held
   *  (asked `after` it, until a place already held), so that no day is missing between them. */
  async function goTo(day: string) {
    await readAnswered(read.ready);   // as above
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
    await listsDrawnTo();   // the day may be far below the lines drawn yet
    document.querySelector(`[data-test=journal-day][data-day="${day}"]`)?.scrollIntoView?.({ block: "start" });
  }

  let refreshing = false;
  async function refreshNewer() {
    if (refreshing || !shown()) return;
    refreshing = true;
    let grew = false;
    try {
      await readAnswered(read.ready);   // as above
      for (let more = true; more;) {
        const newest = lines.value.at(-1)?.id;
        if (!newest) {
          if (isNotFound(read.error.value)) return;   // a scope the gateway says is not there is not asked for again (usePolledRead's rule)
          const first = !read.data.value && !read.error.value;
          await read.refresh(first ? { dedupe: "defer" } : undefined);   // its first page still under way is waited for: asked again, its answer would be thrown away
          if (first && read.data.value) continue;   // what came meanwhile is `after` it, or in the page asked again if it was empty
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
  // What says it changed is itself read (a card): its first word is no change, the journal was asked beside it.
  if (o.changed) watch(o.changed, (_now, before) => { if (before !== undefined) void refreshNewer(); });

  return { ready: read.ready.then(() => digestRead.ready), who, lines, more, busy, failure, older, digest: computed(() => digestRead.data.value ?? undefined), goTo, rhythmOpen };
}
