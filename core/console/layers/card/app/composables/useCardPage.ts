// A card's page, on its board or on none: the card (useCard), its open tab (`?vue=`, else the one it opens on), the state put forward
// on its course (its journal then shows what was written while the card was there), its journal, and the texts of the open tab's
// deposits, and the state of its links (read from GitHub apart from the card). Both card pages orchestrate through here; the dashboard draws.
export function useCardPage(id: Ref<string>) {
  const route = useRoute();
  const card = useCard(id);
  const { data } = card;
  const waiting = useCardAwaiting(id);
  const focus = ref<string | null>(null);
  watch(id, () => { focus.value = null; });
  const journal = useCardJournal(() => ({ card: id.value, state: focus.value ?? undefined }), { changed: () => data.value?.journal.length });
  const tab = computed(() => cardTab(route.query.vue, data.value?.groups ?? []));
  /** Opens a tab; the address keeps it. */
  const setTab = (t: string) => navigateTo({ query: { ...route.query, vue: t } }, { replace: true });
  /** Puts a state of the course forward (none: takes it back); its journal shows it. */
  const setFocus = (s: string | null) => {
    focus.value = s;
    if (s && tab.value !== CARD_JOURNAL_TAB) void setTab(CARD_JOURNAL_TAB);
  };
  const moved = () => data.value && [data.value.activity.word, data.value.activity.active, data.value.activity.cost_usd, data.value.journal.length];
  const diff = useCardDiff(() => id.value, () => tab.value === CARD_DIFF_TAB, moved);
  const shelf = computed(() => data.value?.groups.flatMap((g) => g.types).find((t) => t.type === tab.value));
  const texts = useCardTexts(() => id.value, () => shelf.value?.versions.flatMap((v) => v.deposits) ?? []);
  const linked = () => data.value?.groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions.flatMap((v) => v.deposits.map((d) => d.id))) ?? [];
  const links = useCardLinks(() => id.value, linked);
  /** Decided, the Director is led to the card that has waited longest, if one waits; else the card stays. */
  const decide: typeof card.decide = async (choice) => {
    const done = await card.decide(choice);
    if (done) {
      await waiting.refresh();
      if (waiting.next.value) await navigateTo(cardPath(waiting.next.value.card));
    }
    return done;
  };
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([card.ready, journal.ready]).then(() => undefined);
  return { ...card, decide, others: waiting.others, ready, journal, tab, setTab, focus, setFocus, texts, links, diff };
}
