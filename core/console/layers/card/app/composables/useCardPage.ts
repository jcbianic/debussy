// Both card pages go through here; the dashboard draws. Timeline and cost split are read only when their tab opens, again when a line is written or a session's run starts or ends, and every 10 s while the card goes on. `?view=` is how texts are shown and is not `?vue=` (the open tab); `?v=` is the version of a type.
export function useCardPage(id: Ref<string>) {
  const tongue = useTongue();
  const route = useRoute();
  const card = useCard(id);
  const { data } = card;
  const waiting = browserReads(() => useCardAwaiting(id, () => data.value?.card.board));   // the pill arrives after the page, to the right of the title (card 596)
  // Read once its tab is open (a card never opens on it unless its address says so, `cardOpening`): its lines and their digest are the slowest reads of the page, and no other tab draws them.
  const journal = useJournal(() => `card:${id.value}`, { changed: () => data.value?.journal.length, shown: () => route.query.vue === CARD_JOURNAL_TAB });
  const talking = ref(false);   // whether the talk tab is open: set below, for the tab is computed from what is seen
  const pieces = computed(() => cardPieces(data.value ?? { course: [], groups: [] }, "").groups.flatMap((g) => g.lines.filter((l) => l.version > 0)));
  const shownPiece = ref<{ type: string; version: number } | null>(null);   // the piece the reading shows and its version, read once shown: set below, from the tab and its version
  const seen = useCardSeen(() => id.value, () => (data.value ? data.value.handler?.runs ?? 0 : undefined), () => talking.value, { pieces: () => pieces.value, shown: () => shownPiece.value }, import.meta.client && !useNuxtApp().isHydrating);
  // The tab it opens on is fixed once what was read is known: a verdict taken, or a message read, must not move the page off its tab.
  // Loaded directly (hydrating) it keeps the tab the server chose: what only the browser knows (a message not read, a piece new) is marked on the rail and does not change the tab under the Director's eyes.
  // A card reached from the console (not hydrating), and a card after it, take their news before they are drawn.
  let direct = import.meta.client && useNuxtApp().isHydrating;
  const opening = ref<string | null>(null);
  const opens = (news: CardNews) => (data.value ? cardOpening(data.value, news) : CARD_JOURNAL_TAB);
  const tab = computed(() => cardTab(route.query.vue, data.value?.groups ?? [], opening.value ?? opens({ talk: false, pieces: [] })));
  watch(id, () => { opening.value = null; direct = false; });
  watch(seen.taken, (t) => { if (t && opening.value === null) opening.value = opens(cardOpeningNews(!!direct, { opened: seen.opened.value, arrived: seen.arrived.value })); }, { immediate: true });   // immediate: a card that is not hydrating has taken its news at setup (useCardSeen `early`)
  watch(tab, (t) => { talking.value = t === CARD_TALK_TAB; }, { immediate: true });
  const setTab = (t: string) => {
    const { v: _, view: __, ...rest } = route.query;
    return navigateTo({ query: { ...rest, vue: t } }, { replace: true });
  };
  const shelf = computed(() => data.value?.groups.flatMap((g) => g.types).find((t) => t.type === tab.value));
  const version = useCardVersion(() => shelf.value, () => `${id.value}/${tab.value}`);
  watch(() => { const n = version.shown.value; return shelf.value && n && shelf.value.versions.some((v) => v.n === n) ? `${shelf.value.type}:${n}` : ""; },
    (at) => { const i = at.lastIndexOf(":"); shownPiece.value = at ? { type: at.slice(0, i), version: Number(at.slice(i + 1)) } : null; }, { immediate: true });
  /** Given on an artifact alone: the Échange and the Journal keep their three columns, and `f` is left to the browser. */
  const aside = useAside();
  const focus = () => (data.value && cardIsArtifact(data.value, tab.value) ? () => asideFocus(aside) : undefined);
  // What the browser alone knows of the card: a message not read, pieces new since last seen.
  const news = computed<CardNews>(() => ({ talk: seen.taken.value === id.value && seen.unread.value, pieces: seen.newPieces.value }));
  const forYouNext = () => {
    const awaited = data.value ? cardForYou(data.value) : [];
    return cardForYouNext(awaited, tab.value) ? () => { const to = cardForYouNext(awaited, tab.value); if (to) void setTab(to); } : undefined;
  };
  const box = ref("");
  watch([id, tab], () => { box.value = ""; });
  const dagNext = () => {
    const to = cardDagReady(shelf.value?.versions.at(-1)?.deposits.at(-1)?.nodes ?? [], box.value, 1);
    return to ? () => { box.value = to; } : undefined;
  };
  const dag = useCardDagNav(() => (shelf.value?.form === "dag" ? shelf.value.versions.at(-1)?.deposits.at(-1)?.nodes ?? [] : []), () => `${id.value}:${shelf.value?.type ?? ""}`, box);
  const widened = useCardContexts(() => cardContextDeposit(shelf.value, box.value));
  const band = useCardVerdictBand(() => id.value);
  // What the Director has read, for their decision (`seen`, ADR 0102): the card as it was when first read, and as it is when the band opens again; an act of their own, and the reading that follows a refusal, move it too (useCard, useCardDecide), a read the ledger's changes bring never does.
  let readCard = "";
  watch([id, () => data.value?.card.id], () => { if (import.meta.client && data.value && String(data.value.card.id) === id.value && readCard !== id.value) { readCard = id.value; card.catchUp(); } }, { immediate: true });
  const pausing = useCardPause(id, card.refresh);
  const theming = useCardTheme(id, card.refresh, () => data.value?.card.board ?? "");
  const motherPage = () => {
    const mother = data.value ? cardMother(data.value) : null;
    return mother ? () => void navigateTo(cardPath(mother)) : undefined;
  };
  const togglePause = () => (data.value?.activity.paused_since ? pausing.resume() : pausing.pause());
  // The card's commands (ADR 0031; the pages' meta declares them); the Diff tab's are its region's (useCardDiff).
  useCommands(() => ({
    ...cardActs(
      focus(),
      data.value && !data.value.card.archived_at ? togglePause : undefined,
      widened.toggle(),
      box.value ? () => { box.value = ""; } : undefined,
      shelf.value?.form === "dag" ? dagNext() : undefined,
      data.value && cardVerdictWaits(data.value) ? band.toggle : undefined,
      (by) => { const to = cardArtifactStep(data.value ?? { course: [], groups: [] }, tab.value, by); if (to) void setTab(to); },
      forYouNext(),
      motherPage(),
    ),
    ...dag.acts(),
    ...cardViewActs(data.value && ((to) => void setTab(to)), data.value?.groups.some((g) => g.types.some((t) => t.count)) ? cardArtifactsFocus : undefined),
  }));
  // A dag is always read at its last version (the boxes as they are now), whatever the version pinned.
  const texts = useCardTexts(() => id.value, () => (shelf.value?.form === "dag" ? shelf.value.versions.at(-1) : shelf.value?.versions.find((v) => v.n === version.shown.value))?.deposits.filter((d) => !d.pruned) ?? []);
  const sources = useCardSources(() => id.value, () => (shelf.value && cardLineCommentable(shelf.value.form) ? shelf.value.versions.find((v) => v.n === version.shown.value)?.deposits.filter((d) => !d.pruned) ?? [] : []));
  // What it offers is known once the sources are read, so the address is believed until then.
  const { view } = useCardView(() => {
    const open = shelf.value?.versions.find((v) => v.n === version.shown.value);
    return open && shelf.value && shelf.value.form !== "link" ? cardViewsOf(open.deposits, shelf.value.form, sources.value) : null;
  });
  const reading = computed(() => ({ texts: texts.value, sources: sources.value }));
  const linked = () => data.value?.groups.flatMap((g) => g.types).filter((t) => t.form === "link").flatMap((t) => t.versions.flatMap((v) => v.deposits.map((d) => d.id))) ?? [];
  const links = useCardLinks(() => id.value, linked);
  const api = useCardsApi();
  const metricsOpen = ref(false);
  const timing = computed(() => tab.value === CARD_TIMELINE_TAB || tab.value === CARD_METRICS_TAB || metricsOpen.value);
  const timed = usePolledRead(() => `card-timeline-${id.value}:${timing.value}`, () => (timing.value ? api.timeline(id.value) : Promise.resolve(null)), {
    watch: [id, timing], ms: 10_000, when: () => timing.value && !!data.value && !data.value.card.archived_at,
  });
  const timeline = computed(() => timed.data.value ?? null);
  const changes = computed(() => (data.value ? `${data.value.journal.length}|${data.value.sessions.map((s) => `${s.id}:${s.runs}:${s.status}`).join(",")}` : ""));
  const recapped = useCardRecap(id, () => data.value?.recapped_at);
  const costed = useCardCost(id, computed(() => !!data.value), () => changes.value);
  watch(changes, (now, before) => { if (before && now !== before && timing.value) void timed.refresh(); });
  const { lecture, centre } = useCardLecture();
  // The tree is drawn from the same reading, so it is read while either view is the one shown.
  const related = useCardRelations(() => id.value, () => tab.value === CARD_TALK_TAB && lecture.value !== "chat" && !!data.value?.handler,
    () => (data.value?.handler ? `${data.value.handler.runs}:${data.value.handler.status}` : null));
  // The exchange chosen (`a|b`) is held here, above the star and the tree, which both show it: it stays chosen from one view to the other.
  const pair = ref<string | null>(null);
  watch(id, () => { pair.value = null; });
  const joined = ref<string | null>(null);
  watch(id, () => { joined.value = null; });
  watch(lecture, (v) => { if (v !== "relations") joined.value = null; });
  const wanting = ref<string[]>([]);
  const runsOf = (key: string) => related.relations.value?.parties.find((p) => p.key === key)?.runs.map((r) => `${r.session}:${r.n}:${r.status}`).join(",") ?? "";
  const instrumented = useCardInstruments(() => id.value, () => wanting.value.map((party) => ({ party, signature: runsOf(party) })),
    () => tab.value === CARD_TALK_TAB && lecture.value === "relations" && !!related.relations.value);
  const wantInstruments = (parties: string[]) => { wanting.value = parties; };
  const inbox = useCardPrototypeInbox(() => id.value);
  const feedback = useCardFeedback(() => id.value);
  useCommands(() => ({ "card.text.strike": feedback.strike.value }));
  const drafts = useCardDrafts(() => id.value);
  const sendPrototype = async () => {
    const m = inbox.proposal.value;
    if (!m) return;
    inbox.drop();
    await card.prototyped(m);
  };
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([card.ready, journal.ready, timed.ready]).then(() => undefined);
  useCrumbs(() => (data.value ? cardCrumbs(data.value.card, data.value.board_name, tab.value, data.value.groups, tongue.value, cardMother(data.value)) : undefined));
  const answer: typeof card.answer = async (a) => {
    const done = await card.answer(a);
    if (done) box.value = "";
    return done;
  };
  return { ...card, band, box, dagLast: dag.last, dagFresh: dag.fresh, boxDrafts: drafts.boxes, answer, metricsOpen, pausing, theming, answerDrafts: drafts.answers, contexts: widened.contexts, feedback, frame: inbox.frame, proposal: inbox.proposal, dropPrototype: inbox.drop, sendPrototype, unread: seen.unread, news, pair, lecture, centre, joined, relations: related.relations, instruments: instrumented.reads, wantInstruments, awaitingCount: waiting.count, awaitingNext: waiting.next, ready, journal, tab, setTab, shown: version.shown, fresh: version.fresh, showVersion: version.show, reading, view, links, timeline, cost: costed.data, recap: recapped.data };
}
